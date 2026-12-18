#!/usr/bin/env python3
"""Package a previously verified Yamagi ARM64 build as an independently installable OAgin Core.

This script never compiles native code. It validates the existing build artifact,
adds its build provenance and redistributable notices, then creates the exact
archive/checksum pair consumed by EngineCoreInstaller.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
NATIVE_RELATIVE = Path("yamagi-runtime/src/main/jniLibs/arm64-v8a")
MANIFEST_RELATIVE = Path("yamagi-runtime/src/main/assets/yamagi/oagin-yamagi-runtime.json")
LICENSE_RELATIVE = Path("yamagi-runtime/src/main/assets/yamagi/licenses")
EXPECTED = ("libYQ2S.so", "libyquake2.so", "libref_gles3.so", "libgame.so")
YAMAGI_SOURCE = ROOT / "yamagi-runtime/src/main/cpp/vendor/quake2-8.70"
SDL_ARCHIVE = ROOT / "third_party/sources/SDL2-2.32.10.tar.gz"
YAMAGI_LICENSE = YAMAGI_SOURCE / "LICENSE"
YAMAGI_SOURCE_SHA256 = "f1d7168b82f95f2f33c6ae935dad0b476bf9b9f54eb63947a5dbdd5e1b1732a5"
SDL_SOURCE_SHA256 = "5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165"
SDL_LICENSE_SHA256 = "97f35b302b361680ec1e891e95d2d52097bb95abff361434916d99dc1305f127"
NDK_VERSION = "28.2.13676358"


def fail(message: str) -> "NoReturn":
    raise SystemExit("ERROR: " + message)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_manifest(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        fail(f"Yamagi runtime manifest is missing or invalid: {error}")
    if not isinstance(value, dict):
        fail("Yamagi runtime manifest root must be a JSON object.")
    return value


def extract_sdl_license(source_dir: Path, destination: Path) -> None:
    if not SDL_ARCHIVE.is_file() or sha256_file(SDL_ARCHIVE) != SDL_SOURCE_SHA256:
        fail("Pinned SDL 2.32.10 source archive is missing or has a SHA-256 mismatch.")
    source_root = source_dir.resolve()
    license_path = source_root / "LICENSE.txt"
    if not license_path.is_file() or license_path.is_symlink():
        fail("Pinned SDL 2.32.10 source tree has no regular top-level LICENSE.txt.")
    if not (source_root / "CMakeLists.txt").is_file() or not (source_root / "include/SDL.h").is_file():
        fail("SDL license source directory is not the prepared 2.32.10 source tree.")
    payload = license_path.read_bytes()
    if not payload or len(payload) > 1024 * 1024:
        fail("SDL 2.32.10 license is empty or unexpectedly large.")
    if sha256_file(license_path) != SDL_LICENSE_SHA256:
        fail("SDL 2.32.10 LICENSE.txt SHA-256 does not match the pinned upstream license.")
    text = payload.decode("utf-8", errors="strict")
    required_clauses = (
        "Copyright (C) 1997",
        "provided 'as-is'",
        "Permission is granted to anyone to use this software",
        "This notice may not be removed or altered from any source distribution.",
    )
    if any(clause not in text for clause in required_clauses):
        fail("SDL 2.32.10 LICENSE.txt does not match the expected zlib license terms.")
    destination.write_bytes(payload)


def validate_archive_path(name: str) -> None:
    normalized = name[:-1] if name.endswith("/") else name
    if (not normalized or normalized.startswith("/") or normalized.startswith("\\")
            or "\\" in normalized or re.match(r"^[A-Za-z]:", normalized)
            or len(normalized) > 255):
        fail(f"Core archive contains an unsafe or unsupported path: {name!r}")
    if any(part in ("", ".", "..") for part in normalized.split("/")):
        fail(f"Core archive contains a path traversal component: {name!r}")


def strict_ustar_filter(info: tarfile.TarInfo) -> tarfile.TarInfo:
    validate_archive_path(info.name)
    if not (info.isfile() or info.isdir()):
        fail(f"Core archive contains an unsupported link/device entry: {info.name!r}")
    info.uid = 0
    info.gid = 0
    info.uname = ""
    info.gname = ""
    info.mtime = 0
    # Filesystem atime/ctime values can otherwise survive as PAX extended fields.
    info.pax_headers = {}
    return info


def write_core_archive(archive_path: Path, sources: list[tuple[Path, str]]) -> None:
    """Write the Core Store's strict TAR subset (regular files/directories, USTAR only).

    The Android installer intentionally rejects PAX/GNU extension records. Python's
    PAX_FORMAT emits a synthetic '././@PaxHeader' path, which its safe extractor
    correctly rejects as a traversal component. Every Yamagi archive path fits USTAR.
    """
    with tarfile.open(archive_path, "w:gz", format=tarfile.USTAR_FORMAT) as archive:
        for source, arcname in sources:
            validate_archive_path(arcname)
            archive.add(source, arcname=arcname, recursive=True, filter=strict_ustar_filter)

    seen: set[str] = set()
    with tarfile.open(archive_path, "r:gz") as archive:
        members = archive.getmembers()
        if not members:
            fail("Yamagi Core archive is empty.")
        for member in members:
            validate_archive_path(member.name)
            normalized = member.name.rstrip("/")
            if normalized in seen:
                fail(f"Yamagi Core archive contains a duplicate path: {normalized}")
            seen.add(normalized)
            if member.pax_headers or not (member.isfile() or member.isdir()):
                fail(f"Yamagi Core archive is not compatible with the strict Android TAR extractor: {member.name}")


def validate_and_annotate_manifest(manifest_path: Path, source_run: int) -> dict:
    manifest = read_manifest(manifest_path)
    required_true = (
        "sourceCmakePatched", "androidGles3RendererConfigured",
        "nativeBuildCompleted", "native16kAligned",
        "androidApi29BuildVerified", "nativeLibrariesPackagedVerified",
    )
    for field in required_true:
        if manifest.get(field) is not True:
            fail(f"Existing Yamagi build artifact does not attest {field}=true.")
    if manifest.get("upstreamVersion") != "8.70":
        fail("Yamagi source version is not the reviewed 8.70 release.")
    if manifest.get("sourceArchiveSha256", "").lower() != YAMAGI_SOURCE_SHA256:
        fail("Yamagi source archive SHA-256 does not match the pinned source.")
    if manifest.get("sdlVersion") != "2.32.10":
        fail("Yamagi SDL source version is not 2.32.10.")
    if manifest.get("sdlSourceArchiveSha256", "").lower() != SDL_SOURCE_SHA256:
        fail("Yamagi SDL source archive SHA-256 does not match.")
    if manifest.get("nativeBuildAbi") != "arm64-v8a" or manifest.get("renderer") != "GLES3":
        fail("Existing Yamagi build is not the required ARM64/GLES3 runtime.")
    if manifest.get("commercialGameDataBundled") is not False:
        fail("Commercial Quake II data must never be bundled in the engine Core.")
    if manifest.get("externalModsEnabled") is not False:
        fail("External Yamagi mods must remain disabled until path isolation is verified.")
    if manifest.get("nativeLibrariesExpected") != list(EXPECTED):
        fail("Yamagi expected native-library inventory is incorrect.")
    if manifest.get("nativeLibrariesPackaged") != list(EXPECTED):
        fail("Existing Yamagi build does not package the exact four required libraries.")
    hashes = manifest.get("nativeLibrarySha256")
    if not isinstance(hashes, dict) or set(hashes) != set(EXPECTED):
        fail("Yamagi library SHA-256 inventory is incomplete.")
    for name in EXPECTED:
        if not re.fullmatch(r"[0-9a-f]{64}", str(hashes.get(name, "")).lower()):
            fail(f"Yamagi manifest has an invalid SHA-256 for {name}.")

    manifest["engineId"] = "yamagi"
    manifest["engineDisplayName"] = "Yamagi Quake II"
    manifest["nativeBuildNdkVersion"] = NDK_VERSION
    manifest["nativeSonameInventoryVerified"] = True
    manifest["nativeBuildWorkflowRun"] = source_run
    manifest["nativeBuildProvenance"] = "previously verified isolated ARM64 engine build; no native rebuild in this packaging run"
    manifest["nativeCorePackage"] = True
    manifest["commercialGameDataBundled"] = False
    manifest["androidDeviceSmokeTested"] = False
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-number", type=int, required=True,
                        help="numeric Core version/build ID used in the Release tag and asset names")
    parser.add_argument("--source-build-run", type=int, required=True,
                        help="GitHub Actions run ID that produced the already verified native libraries")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--sdl-source-dir", type=Path, required=True,
                        help="prepared, hash-verified SDL 2.32.10 source tree")
    parser.add_argument("--llvm-nm", default="llvm-nm")
    args = parser.parse_args()
    if args.build_number <= 0 or args.source_build_run <= 0:
        fail("Build number and source build run must be positive integers.")

    native_dir = ROOT / NATIVE_RELATIVE
    manifest_path = ROOT / MANIFEST_RELATIVE
    if not native_dir.is_dir() or not manifest_path.is_file():
        fail("Restored Yamagi native artifact or runtime manifest is missing.")
    actual_files = {item.name for item in native_dir.iterdir() if item.is_file() and item.suffix == ".so"}
    if actual_files != set(EXPECTED):
        fail(f"Yamagi native library directory has an unexpected inventory: {sorted(actual_files)}")

    # Re-run the native verifier against the existing binaries. This is a
    # verification-only step: no CMake configure, compilation or linking occurs.
    verifier = ROOT / "tools/verify_yamagi_native.py"
    report = args.output_dir / "yamagi-native-verification.json"
    args.output_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [sys.executable, str(verifier), "--library-dir", str(native_dir),
         "--nm", args.llvm_nm, "--report", str(report)],
        cwd=ROOT, check=True,
    )

    manifest = validate_and_annotate_manifest(manifest_path, args.source_build_run)
    hashes = manifest["nativeLibrarySha256"]
    for name in EXPECTED:
        path = native_dir / name
        if not path.is_file() or path.is_symlink() or path.stat().st_size <= 0:
            fail(f"Yamagi native library is missing, a symlink, or empty: {name}")
        if sha256_file(path) != hashes[name].lower():
            fail(f"Yamagi native library SHA-256 differs from the verified manifest: {name}")

    if not YAMAGI_LICENSE.is_file():
        fail("Upstream Yamagi LICENSE file is missing; refusing a license-incomplete Core.")
    yamagi_license = YAMAGI_LICENSE.read_text(encoding="utf-8", errors="replace")
    if "GNU GENERAL PUBLIC LICENSE" not in yamagi_license or "Version 2" not in yamagi_license:
        fail("Upstream Yamagi LICENSE does not contain the GPL-2.0 text.")
    license_dir = ROOT / LICENSE_RELATIVE
    license_dir.mkdir(parents=True, exist_ok=True)
    (license_dir / "YAMAGI-LICENSE").write_text(yamagi_license, encoding="utf-8")
    extract_sdl_license(args.sdl_source_dir, license_dir / "SDL2-LICENSE.txt")

    archive_name = f"OAgin-ARM64-yamagi-{args.build_number}.tar.gz"
    archive_path = args.output_dir / archive_name
    manifest_archive_path = MANIFEST_RELATIVE.as_posix()
    native_archive_path = NATIVE_RELATIVE.as_posix()
    licenses_archive_path = LICENSE_RELATIVE.as_posix()
    write_core_archive(archive_path, [
        (native_dir, native_archive_path),
        (manifest_path, manifest_archive_path),
        (license_dir, licenses_archive_path),
    ])

    digest = sha256_file(archive_path)
    checksum_path = args.output_dir / (archive_name + ".sha256")
    checksum_path.write_text(f"{digest}  {archive_name}\n", encoding="ascii")
    print(f"PASS: packaged independently installable Yamagi Core {args.build_number}.")
    print(f"PASS: reused native build run {args.source_build_run}; no native compilation was run.")
    print(f"PASS: four ARM64 libraries and license notices archived; SHA-256 {digest}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
