#!/usr/bin/env python3
"""Package a verified RTCW ARM64 build as an independent OAgin Engine Core.

This script does not invoke a compiler. It re-checks the native payload and packages
only pinned native libraries, runtime provenance, and required upstream license notices.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
NATIVE_RELATIVE = Path(".cache/rtcw/native-output/arm64-v8a")
MANIFEST_NAME = "oagin-rtcw-runtime.json"
LICENSE_RELATIVE = Path("rtcw-runtime/src/main/assets/rtcw/licenses")
EXPECTED = (
    "libRTCWSL.so", "libRTCWGL.so", "libRTCWMain.so",
    "libRTCWCG.so", "libRTCWQG.so", "libRTCWUI.so",
    "libc++_shared.so",
)
LICENSES = (
    "3DRTCW-GPL-3.0.txt",
    "3DRTCW-NOTICE.txt",
    "iortcw-COPYING.txt",
    "SDL-LICENSE.txt",
    "GL4ES-LICENSE.txt",
)
RTCW_COMMIT = "a96888bbd3c1ac42e7300d2526c4f71194371ed2"
IORTCW_COMMIT = "438e7d413b5f7277187c35b032eb0ef9093ae778"
SDL_COMMIT = "0aef2c3612294b8ed4fb9626b8426f4c9c835c6d"
GL4ES_COMMIT = "a025615bc79ac43ec911dced8fe5b8eb45a0b72d"
NDK_VERSION = "28.2.13676358"


def fail(message: str) -> "NoReturn":
    raise SystemExit("ERROR: " + message)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_relative_path(name: str) -> None:
    normalized = name[:-1] if name.endswith("/") else name
    if (not normalized or normalized.startswith("/") or normalized.startswith("\\")
            or "\\" in normalized or re.match(r"^[A-Za-z]:", normalized)
            or len(normalized) > 240):
        fail(f"Core archive contains an unsafe or unsupported path: {name!r}")
    if any(part in ("", ".", "..") for part in normalized.split("/")):
        fail(f"Core archive contains a path traversal component: {name!r}")


def strict_ustar_filter(info: tarfile.TarInfo) -> tarfile.TarInfo:
    validate_relative_path(info.name)
    if not (info.isfile() or info.isdir()):
        fail(f"Core archive contains a link/device entry: {info.name!r}")
    if info.issym() or info.islnk() or info.isdev() or info.isfifo():
        fail(f"Core archive contains an unsupported file type: {info.name!r}")
    info.uid = 0
    info.gid = 0
    info.uname = ""
    info.gname = ""
    info.mtime = 0
    info.pax_headers = {}
    return info


def write_core_archive(archive_path: Path, sources: list[tuple[Path, str]]) -> None:
    """Write strict USTAR and reopen it to reject PAX/GNU headers and duplicate paths."""
    with tarfile.open(archive_path, "w:gz", format=tarfile.USTAR_FORMAT) as archive:
        for source, arcname in sources:
            validate_relative_path(arcname)
            archive.add(source, arcname=arcname, recursive=True, filter=strict_ustar_filter)

    seen: set[str] = set()
    with tarfile.open(archive_path, "r:gz") as archive:
        members = archive.getmembers()
        if not members:
            fail("RTCW Core archive is empty.")
        for member in members:
            validate_relative_path(member.name)
            normalized = member.name.rstrip("/")
            if normalized in seen:
                fail(f"RTCW Core archive contains a duplicate path: {normalized}")
            seen.add(normalized)
            if member.pax_headers or not (member.isfile() or member.isdir()):
                fail(f"RTCW Core archive is not compatible with the Android USTAR extractor: {member.name}")


def validate_licenses(license_dir: Path) -> None:
    required = {
        "3DRTCW-GPL-3.0.txt": ("GNU GENERAL PUBLIC LICENSE", "Version 3"),
        "3DRTCW-NOTICE.txt": ("3DRTCW",),
        "iortcw-COPYING.txt": ("GNU GENERAL PUBLIC LICENSE",),
        "SDL-LICENSE.txt": ("Permission is granted to anyone to use this software",),
        "GL4ES-LICENSE.txt": ("Permission is hereby granted",),
    }
    for name in LICENSES:
        path = license_dir / name
        if not path.is_file() or path.is_symlink() or path.stat().st_size <= 0 or path.stat().st_size > 2 * 1024 * 1024:
            fail(f"Required upstream license/notice is missing or unsafe: {name}")
        text = path.read_text(encoding="utf-8", errors="replace")
        for clause in required[name]:
            if clause.casefold() not in text.casefold():
                fail(f"Upstream license/notice {name} is missing the expected clause: {clause}")


def load_and_validate_manifest(manifest_path: Path, build_number: int) -> dict:
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        fail(f"RTCW Core runtime manifest is missing or invalid: {error}")
    if not isinstance(manifest, dict):
        fail("RTCW runtime manifest must be a JSON object.")

    expected_pins = {
        "upstreamCommit": RTCW_COMMIT,
        "iortcwCommit": IORTCW_COMMIT,
        "sdlCommit": SDL_COMMIT,
        "gl4esCommit": GL4ES_COMMIT,
        "sourceRevision": "3drtcw:" + RTCW_COMMIT,
    }
    for key, value in expected_pins.items():
        if manifest.get(key) != value:
            fail(f"RTCW runtime manifest has an unexpected {key}.")
    if manifest.get("schemaVersion") != 1 or manifest.get("engineId") != "rtcw":
        fail("RTCW runtime manifest identity/schema is invalid.")
    if manifest.get("nativeBuildAbi") != "arm64-v8a" or manifest.get("nativeBuildNdkVersion") != NDK_VERSION:
        fail("RTCW runtime manifest does not attest the pinned ARM64 NDK build.")
    for key in ("nativeBuildCompleted", "native16kAligned", "androidApi29BuildVerified",
                "androidActivityImported", "androidSdlHostVerified"):
        if manifest.get(key) is not True:
            fail(f"RTCW build manifest does not attest {key}=true.")
    if manifest.get("androidSdlJavaPackageVerified") != "com.oagin.rtcw.sdl":
        fail("RTCW SDL Java/JNI namespace was not verified.")
    if manifest.get("commercialGameDataBundled") is not False:
        fail("Commercial RTCW game data must never be bundled in the Engine Core.")

    hashes = manifest.get("nativeLibrarySha256")
    if not isinstance(hashes, dict) or set(hashes) != set(EXPECTED):
        fail("RTCW Core manifest SHA-256 inventory is incomplete or unexpected.")
    for name in EXPECTED:
        if not re.fullmatch(r"[0-9a-f]{64}", str(hashes.get(name, "")).lower()):
            fail(f"RTCW Core manifest has an invalid SHA-256 for {name}.")
    if manifest.get("nativeLibrariesExpected") != list(EXPECTED):
        fail("RTCW Core expected native library inventory is incorrect.")
    if manifest.get("nativeLibrariesPackaged") != list(EXPECTED):
        fail("RTCW Core packaged native library inventory is incorrect.")

    manifest["nativeLibrariesPackagedVerified"] = True
    manifest["nativeCorePackage"] = True
    manifest["coreBuildNumber"] = build_number
    manifest["nativeCorePackageFormat"] = "POSIX-USTAR"
    manifest["nativeCorePackageIncludesGameData"] = False
    manifest["nativeCorePackageIncludesLicenses"] = True
    manifest["coreArchiveSchema"] = 1
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-number", type=int, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.build_number <= 0:
        fail("RTCW Core build number must be a positive integer.")

    native_dir = ROOT / NATIVE_RELATIVE
    manifest_path = native_dir / MANIFEST_NAME
    license_dir = ROOT / LICENSE_RELATIVE
    if not native_dir.is_dir() or native_dir.is_symlink() or not manifest_path.is_file():
        fail("Verified RTCW native output directory or runtime manifest is missing.")

    actual = sorted(path.name for path in native_dir.glob("*.so") if path.is_file() and not path.is_symlink())
    if actual != sorted(EXPECTED):
        fail(f"RTCW native library inventory mismatch: {actual}")
    if any(path.is_symlink() for path in native_dir.iterdir()):
        fail("RTCW native output contains a symbolic link.")

    manifest = load_and_validate_manifest(manifest_path, args.build_number)
    for name in EXPECTED:
        path = native_dir / name
        if path.stat().st_size <= 0 or sha256_file(path) != manifest["nativeLibrarySha256"][name].lower():
            fail(f"RTCW native library is empty or differs from its verified SHA-256: {name}")

    validate_licenses(license_dir)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    archive_name = f"OAgin-ARM64-rtcw-{args.build_number}.tar.gz"
    archive_path = args.output_dir / archive_name
    # Build into a temporary copy so a failed archive write cannot leave a false
    # nativeLibrariesPackagedVerified attestation in the native build output.
    with tempfile.TemporaryDirectory(prefix=".rtcw-core-stage-", dir=args.output_dir) as temporary:
        staged_manifest = Path(temporary) / MANIFEST_NAME
        staged_manifest.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        sources = [(native_dir / name, f"rtcw/arm64-v8a/{name}") for name in EXPECTED]
        sources.extend([
            (staged_manifest, f"rtcw/{MANIFEST_NAME}"),
            (license_dir, "rtcw/licenses"),
        ])
        write_core_archive(archive_path, sources)

    # Check the completed archive independently, including its exact library and notice set.
    with tarfile.open(archive_path, "r:gz") as archive:
        members = archive.getmembers()
        names = {member.name for member in members if member.isfile()}
        runtime_manifests = [name for name in names if Path(name).name.startswith("oagin-")
                             and name.endswith("-runtime.json")]
        if runtime_manifests != [f"rtcw/{MANIFEST_NAME}"]:
            fail(f"RTCW Core must contain exactly one runtime manifest: {runtime_manifests}")
        for name in EXPECTED:
            if f"rtcw/arm64-v8a/{name}" not in names:
                fail(f"RTCW Core archive omitted {name}.")
        for name in LICENSES:
            if f"rtcw/licenses/{name}" not in names:
                fail(f"RTCW Core archive omitted upstream notice {name}.")
        if any(name.lower().endswith((".pk3", ".pak", ".exe")) for name in names):
            fail("RTCW Core archive unexpectedly contains commercial game data.")

    digest = sha256_file(archive_path)
    checksum_path = args.output_dir / (archive_name + ".sha256")
    checksum_path.write_text(f"{digest}  {archive_name}\n", encoding="ascii")
    print(f"PASS: packaged independently installable RTCW Core {args.build_number}.")
    print("PASS: seven verified ARM64 libraries, pinned provenance and five upstream notices.")
    print("PASS: POSIX USTAR archive; no game data; SHA-256 " + digest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
