#!/usr/bin/env python3
"""Generate and validate the BYOG Outlast Core runtime manifest."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

EXPECTED = ("libOLSL.so", "liboutlast.so")
UPSTREAM_REPOSITORY = "https://github.com/zwaetschge/outlast-android"
SDL_REPOSITORY = "https://github.com/libsdl-org/SDL"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_elf(path: Path) -> None:
    data = path.read_bytes()
    if len(data) < 64 or data[:4] != b"\x7fELF" or data[4:6] != b"\x02\x01":
        raise SystemExit(f"{path.name}: expected a little-endian ELF64 shared object")
    if struct.unpack_from("<H", data, 16)[0] != 3:
        raise SystemExit(f"{path.name}: expected ET_DYN shared object")
    if struct.unpack_from("<H", data, 18)[0] != 183:
        raise SystemExit(f"{path.name}: expected EM_AARCH64")
    phoff = struct.unpack_from("<Q", data, 32)[0]
    phentsize, phnum = struct.unpack_from("<HH", data, 54)
    if phentsize < 56 or phnum == 0 or phnum > 4096 or phoff + phentsize * phnum > len(data):
        raise SystemExit(f"{path.name}: invalid program header table")
    loads = 0
    for index in range(phnum):
        fields = struct.unpack_from("<IIQQQQQQ", data, phoff + index * phentsize)
        p_type, p_offset, p_vaddr, p_align = fields[0], fields[2], fields[3], fields[7]
        if p_type != 1:
            continue
        loads += 1
        if p_align < 16384 or p_offset % 16384 != p_vaddr % 16384:
            raise SystemExit(f"{path.name}: PT_LOAD does not meet 16 KB alignment")
    if loads == 0:
        raise SystemExit(f"{path.name}: no PT_LOAD segments found")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-dir", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--upstream-commit", required=True)
    parser.add_argument("--sdl-commit", required=True)
    parser.add_argument("--ndk-version", required=True)
    parser.add_argument("--readelf", required=True, type=Path)
    args = parser.parse_args()

    if not re.fullmatch(r"[0-9a-f]{40}", args.upstream_commit):
        raise SystemExit("Upstream source commit must be a full lowercase 40-character SHA.")
    if not re.fullmatch(r"[0-9a-f]{40}", args.sdl_commit):
        raise SystemExit("SDL source commit must be a full lowercase 40-character SHA.")
    if not args.readelf.is_file():
        raise SystemExit(f"NDK llvm-readelf not found: {args.readelf}")

    directory = args.native_dir.resolve()
    found = sorted(path.name for path in directory.glob("*.so") if path.is_file())
    if tuple(found) != tuple(sorted(EXPECTED)):
        raise SystemExit(f"Unexpected native-library inventory: {found!r}")
    hashes = {}
    for name in EXPECTED:
        path = directory / name
        verify_elf(path)
        import subprocess
        info = subprocess.run(
            [str(args.readelf), "-d", str(path)],
            check=True, capture_output=True, text=True,
        ).stdout
        if name == "libOLSL.so":
            if "Library soname: [libOLSL.so]" not in info:
                raise SystemExit("SDL2 SONAME was not namespaced as libOLSL.so.")
            if "libSDL2.so" in info:
                raise SystemExit("SDL2 retained its shared SONAME after namespacing.")
        elif "Library soname: [liboutlast.so]" not in info:
            raise SystemExit("Outlast entry library SONAME is not liboutlast.so.")
        hashes[name] = sha256(path)

    manifest = {
        "schemaVersion": 1,
        "engineId": "outlast",
        "engineDisplayName": "Outlast (Linux x86-64 / Unreal Engine 3)",
        "nativeBuildAbi": "arm64-v8a",
        "nativeBuildNdkVersion": args.ndk_version,
        "native16kAligned": True,
        "nativeSonameInventoryVerified": True,
        "nativeBuildCompleted": True,
        "commercialGameDataBundled": False,
        "executionMode": "clean-room-cranelift-lazy-jit",
        "linuxExecutableRelativePath": "Binaries/Linux/OLGame.x86_64",
        "linuxExecutableArchitecture": "x86_64",
        "gameDataDirectories": ["Outlast"],
        "nativeLibrariesExpected": list(EXPECTED),
        "nativeLibrariesPackaged": list(EXPECTED),
        "nativeLibrarySha256": hashes,
        "upstreamRepository": UPSTREAM_REPOSITORY,
        "upstreamCommit": args.upstream_commit,
        "upstreamLicense": "MIT",
        "sdlRepository": SDL_REPOSITORY,
        "sdlVersion": "2.32.10",
        "sdlCommit": args.sdl_commit,
        "sdlLicense": "zlib",
        "sourceAttributionRequired": True,
        "androidHostNamespace": "com.oagin.app.engine.outlast",
        "sdlJavaNamespace": "com.oagin.outlast.sdl",
        "sdlSoname": "libOLSL.so",
        "mainLibrary": "liboutlast.so",
        "androidLaunchHostIntegrated": True,
        "androidDeviceSmokeTested": False,
        "notes": [
            "The public Core contains only redistributable runtime code.",
            "The user must supply their own GOG Linux installation; game files are never downloaded or bundled.",
            "The Windows OLGame.exe is not a supported substitute for Binaries/Linux/OLGame.x86_64.",
            "AOT code derived from a personal game executable is not built or distributed; execution uses Lazy JIT."
        ]
    }
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("PASS: Outlast runtime manifest generated with exact SHA-256 and 16 KB ELF checks.")


if __name__ == "__main__":
    main()
