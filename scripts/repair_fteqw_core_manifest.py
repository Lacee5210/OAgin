#!/usr/bin/env python3
"""Repair and republish the existing verified FTEQW Core without compiling it.

The original FTEQW build verifier recorded the packaged library name but omitted
its SHA-256 map. The Android installer correctly rejects that incomplete
provenance. This utility rechecks the existing ARM64 ELF and support assets,
adds the missing hash, and emits a strict USTAR Core archive.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
NATIVE_REL = Path("fteqw-runtime/src/main/jniLibs/arm64-v8a/libftedroid.so")
MANIFEST_REL = Path("fteqw-runtime/src/main/assets/fte/oagin-fteqw-runtime.json")
ASSET_ROOT_REL = Path("fteqw-runtime/src/main/assets/fte")
SOURCE_REL = Path("third_party/sources/fteqw-master.zip")
EXPECTED = ["libftedroid.so"]
ALLOWED_NEEDED = {
    "libandroid.so", "liblog.so", "libEGL.so", "libGLESv2.so", "libOpenSLES.so",
    "libm.so", "libdl.so", "libc.so", "libz.so", "libmediandk.so",
    "libjnigraphics.so", "libGLESv1_CM.so", "libvulkan.so", "libc++_shared.so",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_elf(path: Path, readelf: str) -> None:
    def run(*args: str) -> str:
        return subprocess.check_output([readelf, *args, str(path)], text=True, stderr=subprocess.STDOUT)

    header = run("-h")
    if not re.search(r"^\s*Class:\s+ELF64\s*$", header, re.M):
        raise SystemExit("FTEQW Core library is not ELF64.")
    if not re.search(r"^\s*Data:\s+2's complement, little endian\s*$", header, re.M):
        raise SystemExit("FTEQW Core library is not little-endian.")
    if not re.search(r"^\s*Machine:\s+AArch64\s*$", header, re.M):
        raise SystemExit("FTEQW Core library is not AArch64.")
    loads = []
    for line in run("-lW").splitlines():
        if re.match(r"\s*LOAD\s", line):
            match = re.search(r"\s(0x[0-9a-fA-F]+)\s*$", line)
            if not match:
                raise SystemExit(f"Cannot parse FTEQW PT_LOAD alignment: {line}")
            loads.append(int(match.group(1), 16))
    if not loads or any(value < 0x4000 or value % 0x4000 for value in loads):
        raise SystemExit("FTEQW Core library does not pass 16 KB PT_LOAD alignment.")
    needed = set(re.findall(r"Shared library: \[([^]]+)\]", run("-d")))
    unknown = sorted(needed - ALLOWED_NEEDED)
    if unknown:
        raise SystemExit("FTEQW Core has unapproved native dependencies: " + ", ".join(unknown))


def repair_manifest(root: Path, readelf: str, source_build_run_id: str) -> dict:
    library = root / NATIVE_REL
    manifest_path = root / MANIFEST_REL
    source = root / SOURCE_REL
    asset_root = root / ASSET_ROOT_REL
    if not library.is_file() or library.is_symlink() or library.stat().st_size == 0:
        raise SystemExit("The previously built libftedroid.so is missing or unsafe.")
    if not source.is_file() or source.is_symlink():
        raise SystemExit("The retained FTEQW source archive is missing.")
    if not manifest_path.is_file() or manifest_path.is_symlink():
        raise SystemExit("The FTEQW runtime provenance manifest is missing.")
    metadata = json.loads(manifest_path.read_text(encoding="utf-8"))
    if metadata.get("nativeLibrariesExpected") != EXPECTED:
        raise SystemExit("FTEQW expected native-library inventory is not exactly libftedroid.so.")
    if metadata.get("nativeBuildCompleted") is not True:
        raise SystemExit("The original FTEQW build manifest does not confirm a completed build.")
    if metadata.get("nativeBuildAbi") != "arm64-v8a" or metadata.get("native16kAligned") is not True:
        raise SystemExit("The original FTEQW build manifest does not attest ARM64 and 16 KB alignment.")
    if metadata.get("commercialGameDataBundled") is not False:
        raise SystemExit("FTEQW manifest must explicitly exclude commercial game data.")
    if sha256(source) != metadata.get("sourceArchiveSha256"):
        raise SystemExit("Retained FTEQW source archive does not match the recorded provenance.")
    assets = metadata.get("engineAssets")
    asset_hashes = metadata.get("engineAssetSha256")
    if not isinstance(assets, list) or not assets or not isinstance(asset_hashes, dict) or set(assets) != set(asset_hashes):
        raise SystemExit("FTEQW support-asset inventory/checksum map is incomplete.")
    for relative in assets:
        if not isinstance(relative, str) or not relative.startswith("fte/"):
            raise SystemExit(f"Unsafe FTEQW support-asset path: {relative!r}")
        safe = PurePosixPath(relative)
        if safe.is_absolute() or any(part in ("", ".", "..") for part in safe.parts):
            raise SystemExit(f"Unsafe FTEQW support-asset path: {relative!r}")
        item = asset_root / Path(*safe.parts[1:])
        if not item.is_file() or sha256(item) != asset_hashes[relative]:
            raise SystemExit(f"FTEQW support asset missing or hash mismatch: {relative}")
    verify_elf(library, readelf)
    metadata["nativeBuildMethod"] = metadata.get("nativeBuildMethod") or "oagin-cmake-ndk-r27"
    metadata["nativeLibrariesPackaged"] = EXPECTED
    metadata["nativeLibrarySha256"] = {"libftedroid.so": sha256(library)}
    metadata["nativeArtifactSourceRunId"] = source_build_run_id
    manifest_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return metadata


def create_archive(root: Path, output: Path, build_number: int) -> tuple[Path, Path]:
    output.mkdir(parents=True, exist_ok=True)
    name = f"OAgin-ARM64-fteqw-{build_number}.tar.gz"
    archive_path = output / name
    checksum_path = output / (name + ".sha256")
    entries = (NATIVE_REL, MANIFEST_REL)
    with tarfile.open(archive_path, "w:gz", format=tarfile.USTAR_FORMAT) as archive:
        for relative in entries:
            source = root / relative
            info = archive.gettarinfo(str(source), arcname=relative.as_posix())
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            info.mtime = 0
            info.pax_headers = {}
            with source.open("rb") as stream:
                archive.addfile(info, stream)
    with tarfile.open(archive_path, "r:gz") as check:
        members = check.getmembers()
        names = [member.name for member in members]
        expected = sorted(item.as_posix() for item in entries)
        if sorted(names) != expected or any(not member.isfile() or member.pax_headers for member in members):
            raise SystemExit("Generated FTEQW Core archive is not the exact regular-file USTAR payload.")
        if any(PurePosixPath(member.name).is_absolute() or any(part in ("", ".", "..") for part in PurePosixPath(member.name).parts) for member in members):
            raise SystemExit("Generated FTEQW Core archive contains an unsafe path.")
    checksum_path.write_text(f"{sha256(archive_path)}  {name}\n", encoding="ascii")
    return archive_path, checksum_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-number", type=int, required=True, help="New immutable Core Release build number.")
    parser.add_argument("--source-build-run-id", required=True, help="Original successful native engine build run being reused.")
    parser.add_argument("--readelf", default="llvm-readelf")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist/fteqw-core")
    args = parser.parse_args()
    if args.build_number <= 0 or not args.source_build_run_id.isdecimal() or int(args.source_build_run_id) <= 0:
        raise SystemExit("Core build number and source native build run ID must be positive integers.")
    metadata = repair_manifest(ROOT, args.readelf, args.source_build_run_id)
    archive, checksum = create_archive(ROOT, args.output_dir, args.build_number)
    print(f"PASS: FTEQW manifest now contains the verified SHA-256 for libftedroid.so ({metadata['nativeLibrarySha256']['libftedroid.so']}).")
    print(f"PASS: created {archive} ({archive.stat().st_size} bytes) and {checksum}.")
    print("No native engine compilation was performed.")


if __name__ == "__main__":
    main()
