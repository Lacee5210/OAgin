#!/usr/bin/env python3
"""Verify the existing Q2REPRO Android Core artifact before GitHub Release publication."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
NATIVE_VERIFIER = ROOT / "tools/verify_q2repro_native.py"
UPSTREAM = "d9b759715e798cdba37200998607152480231850"
GAME = "e4e233a5f38bd0a7c2c143916723386051241091"
Q2PROTO = "17cdce41baa1032dee9e79cfe2f110a90f7b13e8"
SDL_VERSION = "3.4.14"
SDL_SHA = "30d4aa2b3037718142b32dffd4e72f917ebb6cc5227150e7bb9c45efb2153aeb"
NDK = "28.2.13676358"
LIBS = ("libOQ2SDL3.so", "libOQ2Cxx.so", "libq2repro.so", "libOQ2Game.so")
ROOT_PATH = "q2repro-runtime/src/main"
MANIFEST = ROOT_PATH + "/assets/q2repro/oagin-q2repro-runtime.json"
LICENSES = ROOT_PATH + "/assets/q2repro/licenses"
NATIVE = ROOT_PATH + "/jniLibs/arm64-v8a"
REQUIRED = {
    MANIFEST,
    ROOT_PATH + "/assets/q2repro/UPSTREAM-README.md",
    LICENSES + "/Q2REPRO-LICENSE",
    LICENSES + "/SDL3-LICENSE.txt",
    *(NATIVE + "/" + name for name in LIBS),
}
OPTIONAL = {LICENSES + "/RERELEASE-GAME-LICENSE"}


def fail(message: str) -> "NoReturn":
    raise SystemExit("ERROR: " + message)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_path(name: str) -> str:
    if not isinstance(name, str) or not name or len(name) > 1024:
        raise ValueError("Empty or excessive TAR path.")
    if name.startswith(("/", "\\")) or "\\" in name or re.match(r"^[A-Za-z]:", name):
        raise ValueError("Absolute or non-POSIX TAR path: " + repr(name))
    value = name[:-1] if name.endswith("/") else name
    if not value or any(part in ("", ".", "..") for part in value.split("/")):
        raise ValueError("Path traversal or empty TAR path component: " + repr(name))
    return value


def archive_name(build: int) -> str:
    if isinstance(build, bool) or build <= 0:
        raise ValueError("Build number must be positive.")
    return f"OAgin-ARM64-q2repro-{build}.tar.gz"


def inspect_archive_pair(archive_path: Path, checksum_path: Path, build: int) -> dict:
    filename = archive_name(build)
    if not archive_path.is_file() or archive_path.is_symlink() or archive_path.name != filename:
        raise ValueError("Missing or incorrectly named Core archive: " + filename)
    if archive_path.stat().st_size <= 0 or archive_path.stat().st_size > 128 * 1024 * 1024:
        raise ValueError("Core archive size is outside safe limits.")
    if not checksum_path.is_file() or checksum_path.is_symlink() or checksum_path.stat().st_size > 4096:
        raise ValueError("Missing or unsafe SHA-256 sidecar.")
    side = checksum_path.read_text(encoding="ascii").strip()
    match = re.fullmatch(r"([0-9a-fA-F]{64})\s+\*?" + re.escape(filename), side)
    if not match:
        raise ValueError("SHA-256 sidecar does not name expected archive.")
    digest = sha256_file(archive_path)
    if digest != match.group(1).lower():
        raise ValueError("Core archive SHA-256 does not match sidecar.")

    allowed = REQUIRED | OPTIONAL
    expected_dirs = {
        str(parent) for name in REQUIRED
        for parent in PurePosixPath(name).parents if str(parent) not in ("", ".")
    }
    seen: set[str] = set()
    files: dict[str, bytes] = {}
    directories: set[str] = set()
    expanded = 0
    count = 0
    with tarfile.open(archive_path, "r:gz") as tar:
        for member in tar:
            count += 1
            if count > 128:
                raise ValueError("Too many TAR entries.")
            if member.pax_headers:
                raise ValueError("PAX metadata is unsupported; plain USTAR required.")
            name = safe_path(member.name)
            if name in seen:
                raise ValueError("Duplicate TAR path: " + name)
            seen.add(name)
            if member.type == tarfile.DIRTYPE:
                if member.size != 0 or name not in expected_dirs:
                    raise ValueError("Unexpected TAR directory: " + name)
                directories.add(name)
                continue
            if member.type not in (tarfile.REGTYPE, tarfile.AREGTYPE) or not member.isfile():
                raise ValueError("Unsupported TAR entry type: " + name)
            if name not in allowed:
                raise ValueError("Unexpected Core payload file: " + name)
            if member.size <= 0 or member.size > 256 * 1024 * 1024:
                raise ValueError("Unsafe TAR file size: " + name)
            expanded += member.size
            if expanded > 512 * 1024 * 1024:
                raise ValueError("Expanded Core payload exceeds size limit.")
            stream = tar.extractfile(member)
            if stream is None:
                raise ValueError("Could not read TAR member: " + name)
            content = stream.read(member.size + 1)
            if len(content) != member.size:
                raise ValueError("Truncated or oversized TAR member: " + name)
            files[name] = content

    missing = REQUIRED - set(files)
    if missing:
        raise ValueError("Missing required Core files: " + ", ".join(sorted(missing)))
    missing_dirs = expected_dirs - directories
    if missing_dirs:
        raise ValueError("Missing required Core directories: " + ", ".join(sorted(missing_dirs)))
    try:
        manifest = json.loads(files[MANIFEST].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Invalid runtime manifest: " + str(error)) from error

    if not isinstance(manifest, dict):
        raise ValueError("Runtime manifest root must be a JSON object.")
    exact = {
        "schemaVersion": 1,
        "engineId": "q2repro",
        "sourceCommit": UPSTREAM,
        "rereleaseGameCommit": GAME,
        "q2protoCommit": Q2PROTO,
        "sdlVersion": SDL_VERSION,
        "sdlSourceArchiveSha256": SDL_SHA,
        "sdlJavaPackage": "com.oagin.q2repro.sdl",
        "sdlNativeJniPrefix": "com_oagin_q2repro_sdl",
        "renderer": "GLES3",
        "nativeBuildAbi": "arm64-v8a",
        "nativeBuildNdkVersion": NDK,
        "androidApi": 29,
    }
    for key, expected in exact.items():
        if manifest.get(key) != expected:
            raise ValueError(f"Manifest {key} mismatch: expected {expected!r}.")
    for key in ("sdlJniNamespaceRelocated", "androidGles3RendererConfigured",
                "nativeBuildCompleted", "nativeSonameInventoryVerified",
                "native16kAligned", "nativeLibrariesPackagedVerified"):
        if manifest.get(key) is not True:
            raise ValueError("Manifest must attest " + key + "=true.")
    for key in ("commercialGameDataBundled", "externalModsEnabled", "androidDeviceSmokeTested"):
        if manifest.get(key) is not False:
            raise ValueError("Manifest must explicitly set " + key + "=false.")
    for key in ("nativeLibrariesExpected", "nativeLibrariesPackaged"):
        if manifest.get(key) != list(LIBS):
            raise ValueError("Manifest " + key + " differs from the four-library inventory.")
    if manifest.get("requiredGameFiles") != ["baseq2/pak0.pak"] or manifest.get("gameDataDirectories") != ["baseq2"]:
        raise ValueError("Enhanced Core must require only baseq2/pak0.pak and provision baseq2.")
    hashes = manifest.get("nativeLibrarySha256")
    if not isinstance(hashes, dict) or set(hashes) != set(LIBS):
        raise ValueError("Manifest native SHA-256 inventory is incomplete.")
    for name in LIBS:
        expected = hashes.get(name)
        actual = hashlib.sha256(files[NATIVE + "/" + name]).hexdigest()
        if not isinstance(expected, str) or actual != expected:
            raise ValueError("Manifest library SHA-256 mismatch: " + name)
    for key in ("engine", "gameDataFormat", "buildNotes"):
        if not isinstance(manifest.get(key), str) or not manifest[key].strip():
            raise ValueError("Manifest is missing descriptive field: " + key)
    if "Quake II Enhanced" not in manifest["engine"]:
        raise ValueError("Manifest does not identify Quake II Enhanced.")

    return {
        "archive": filename,
        "archiveSizeBytes": archive_path.stat().st_size,
        "archiveSha256": digest,
        "engineId": "q2repro",
        "nativeLibraries": list(LIBS),
        "requiredGameFiles": ["baseq2/pak0.pak"],
        "commercialGameDataBundled": False,
        "androidDeviceSmokeTested": False,
        "tarEntries": count,
        "expandedBytes": expanded,
    }


def verify_elf(archive_path: Path, readelf: str, nm: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="oagin-q2repro-core-verify-") as directory:
        libdir = Path(directory) / "arm64-v8a"
        libdir.mkdir()
        with tarfile.open(archive_path, "r:gz") as tar:
            for member in tar:
                if member.isfile():
                    name = safe_path(member.name)
                    if name.startswith(NATIVE + "/") and name.endswith(".so"):
                        stream = tar.extractfile(member)
                        if stream is None:
                            raise ValueError("Could not extract " + name)
                        (libdir / PurePosixPath(name).name).write_bytes(stream.read(member.size))
        report = Path(directory) / "native-verification.json"
        subprocess.run(
            [sys.executable, str(NATIVE_VERIFIER), "--library-dir", str(libdir),
             "--readelf", readelf, "--nm", nm, "--report", str(report)],
            check=True,
        )
        result = json.loads(report.read_text(encoding="utf-8"))
        if result.get("passed") is not True or result.get("abi") != "arm64-v8a":
            raise ValueError("ELF verifier did not report a passing ARM64 build.")
        return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--checksum", type=Path, required=True)
    parser.add_argument("--build-number", type=int, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--readelf", default="llvm-readelf")
    parser.add_argument("--nm", default="llvm-nm")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-fA-F]{40}", args.source_commit):
        fail("Source workflow commit must be a full Git SHA.")
    try:
        archive_report = inspect_archive_pair(args.archive.resolve(), args.checksum.resolve(), args.build_number)
        elf_report = verify_elf(args.archive.resolve(), args.readelf, args.nm)
    except (OSError, ValueError, subprocess.CalledProcessError, json.JSONDecodeError) as error:
        fail(str(error))
    result = {
        "passed": True,
        "sourceWorkflowRun": args.build_number,
        "sourceWorkflowCommit": args.source_commit.lower(),
        "nativeVerification": elf_report,
        "coreArchive": archive_report,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
