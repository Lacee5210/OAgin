#!/usr/bin/env python3
"""Verify the complete OAgin RTCW ARM64 shared-library set and attest its hashes."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

EXPECTED = {
    "libRTCWSL.so", "libRTCWGL.so", "libRTCWMain.so", "libRTCWCG.so",
    "libRTCWQG.so", "libRTCWUI.so", "libc++_shared.so",
}
SYSTEM_LIBRARIES = {
    "libandroid.so", "libc.so", "libdl.so", "libm.so", "liblog.so", "libz.so",
    "libEGL.so", "libGLESv1_CM.so", "libGLESv2.so", "libGLESv3.so",
    "libOpenSLES.so", "libaaudio.so", "libjnigraphics.so", "libmediandk.so",
    "libnativewindow.so", "libsync.so", "libatomic.so", "libunwind.so",
}


def readelf(binary: str, *args: str) -> str:
    result = subprocess.run([binary, *args], check=True, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return result.stdout


def inspect(path: Path, binary: str) -> list[str]:
    header = readelf(binary, "-h", str(path))
    for pattern, label in ((r"Class:\s+ELF64", "ELF64"),
                           (r"Data:\s+2's complement, little endian", "little-endian"),
                           (r"Type:\s+DYN", "ET_DYN"),
                           (r"Machine:\s+AArch64", "AArch64")):
        if not re.search(pattern, header):
            raise SystemExit(f"{path.name} is not {label}.")
    program = readelf(binary, "-lW", str(path))
    loads = [line for line in program.splitlines() if re.match(r"\s*LOAD\s", line)]
    if not loads:
        raise SystemExit(f"{path.name} has no PT_LOAD segment.")
    for line in loads:
        fields = line.split()
        try:
            offset, virtual, alignment = int(fields[1], 16), int(fields[2], 16), int(fields[-1], 16)
        except (ValueError, IndexError):
            raise SystemExit(f"Could not parse PT_LOAD alignment in {path.name}: {line}")
        if alignment < 0x4000 or alignment & (alignment - 1) or offset % alignment != virtual % alignment:
            raise SystemExit(f"{path.name} has a PT_LOAD segment that is not 16 KB aligned: {line}")
    dynamic = readelf(binary, "-d", str(path))
    soname_match = re.search(r"\(SONAME\).*\[([^]]+)\]", dynamic)
    if soname_match and soname_match.group(1) != path.name:
        raise SystemExit(f"{path.name} declares an unexpected SONAME: {soname_match.group(1)}")
    needed = re.findall(r"\(NEEDED\).*\[([^]]+)\]", dynamic)
    for dep in needed:
        if not re.fullmatch(r"lib[A-Za-z0-9_+.-]+\.so", dep):
            raise SystemExit(f"Unsafe DT_NEEDED entry in {path.name}: {dep}")
    return needed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, default=Path("rtcw-runtime/src/main/jniLibs/arm64-v8a"))
    parser.add_argument("--manifest", type=Path, default=Path("rtcw-runtime/src/main/assets/rtcw/oagin-rtcw-runtime.json"))
    parser.add_argument("--readelf", required=True)
    parser.add_argument("--ndk-version", default="28.2.13676358")
    args = parser.parse_args()
    library_dir = args.library_dir.resolve()
    manifest_path = args.manifest.resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    # Invalidate the previous success receipt before inspecting new binaries.
    manifest["nativeBuildCompleted"] = False
    manifest["native16kAligned"] = False
    manifest["nativeBuildAbi"] = ""
    manifest["nativeBuildNdkVersion"] = ""
    manifest["nativeLibrariesPackaged"] = []
    manifest["nativeLibrarySha256"] = {}
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    if not library_dir.is_dir():
        raise SystemExit(f"RTCW native library directory is missing: {library_dir}")
    files = sorted(path for path in library_dir.iterdir() if path.name.endswith(".so"))
    names = {path.name for path in files}
    if names != EXPECTED or len(files) != len(EXPECTED):
        raise SystemExit(f"RTCW native inventory mismatch; missing={sorted(EXPECTED - names)}, extra={sorted(names - EXPECTED)}")
    dependencies: dict[str, list[str]] = {}
    hashes: dict[str, str] = {}
    for path in files:
        if path.is_symlink() or not path.is_file() or path.stat().st_size <= 0:
            raise SystemExit(f"RTCW native output is not a non-empty regular file: {path.name}")
        dependencies[path.name] = inspect(path, args.readelf)
        hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        print(f"PASS {path.name}: ELF64/AArch64 ET_DYN; every PT_LOAD is 16 KB aligned")
    for owner, needed in dependencies.items():
        unresolved = sorted({item for item in needed if item not in EXPECTED and item not in SYSTEM_LIBRARIES})
        if unresolved:
            raise SystemExit(f"Unresolved DT_NEEDED for {owner}: {unresolved}")
    entry_symbols = readelf(args.readelf, "-Ws", str(library_dir / "libRTCWMain.so"))
    if not re.search(r"\bSDL_main\b", entry_symbols):
        raise SystemExit("libRTCWMain.so does not export the SDL_main entrypoint.")
    if manifest.get("commercialGameDataBundled") is not False:
        raise SystemExit("The RTCW runtime must explicitly exclude all commercial game data.")
    if manifest.get("sourceCommit") != "438e7d413b5f7277187c35b032eb0ef9093ae778":
        raise SystemExit("The iortcw source pin in the provenance manifest is invalid.")
    if manifest.get("androidPortCommit") != "a96888bbd3c1ac42e7300d2526c4f71194371ed2":
        raise SystemExit("The Android port pin in the provenance manifest is invalid.")
    if manifest.get("androidActivityImported") is not True:
        raise SystemExit("The RTCW SDL Java/JNI namespace was not imported by the bootstrap step.")
    manifest["nativeBuildCompleted"] = True
    manifest["native16kAligned"] = True
    manifest["nativeBuildAbi"] = "arm64-v8a"
    manifest["nativeBuildNdkVersion"] = args.ndk_version
    manifest["nativeLibrariesExpected"] = sorted(EXPECTED)
    manifest["nativeLibrariesPackaged"] = sorted(EXPECTED)
    manifest["nativeLibrarySha256"] = hashes
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("PASS: RTCW exact native inventory, DT_NEEDED closure, SDL_main and SHA-256 provenance.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
