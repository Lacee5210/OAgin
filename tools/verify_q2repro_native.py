#!/usr/bin/env python3
"""Verify the exact Q2REPRO Android ARM64 Core native inventory."""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys

EXPECTED = {
    "libOQ2SDL3.so": "libOQ2SDL3.so",
    "libOQ2Cxx.so": "libOQ2Cxx.so",
    "libq2repro.so": "libq2repro.so",
    "libOQ2Game.so": "libOQ2Game.so",
}
SYSTEM_NEEDED = {
    "libc.so", "libm.so", "libdl.so", "liblog.so", "libandroid.so",
    "libEGL.so", "libGLESv2.so", "libGLESv3.so", "libGLESv1_CM.so",
    "libz.so", "libOpenSLES.so", "libaaudio.so", "libvulkan.so",
    "libjnigraphics.so", "libmediandk.so", "libatomic.so", "libsync.so",
    "libnativewindow.so", "libcutils.so", "libutils.so", "libbase.so",
    "libhardware.so", "libcamera2ndk.so", "libcamera2ndk.so",
}


def run(argv: list[str]) -> str:
    result = subprocess.run(argv, check=False, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode:
        raise SystemExit(f"ERROR: {' '.join(argv)} failed:\n{result.stdout}{result.stderr}")
    return result.stdout


def verify_one(path: pathlib.Path, readelf: str) -> dict:
    header = run([readelf, "-h", str(path)])
    if not re.search(r"Class:\s+ELF64", header) or not re.search(r"Machine:\s+AArch64", header):
        raise SystemExit(f"ERROR: {path.name} is not ELF64/AArch64.")
    if not re.search(r"Type:\s+DYN", header):
        raise SystemExit(f"ERROR: {path.name} is not an Android shared object.")

    program_headers = run([readelf, "-lW", str(path)])
    loads = []
    for line in program_headers.splitlines():
        match = re.match(
            r"\s*LOAD\s+0x([0-9a-fA-F]+)\s+0x([0-9a-fA-F]+)\s+0x([0-9a-fA-F]+).*?\s+0x([0-9a-fA-F]+)\s*$",
            line,
        )
        if not match:
            continue
        offset, vaddr, _, alignment = (int(value, 16) for value in match.groups())
        if alignment < 0x4000 or alignment % 0x4000 or alignment & (alignment - 1):
            raise SystemExit(f"ERROR: {path.name} has a PT_LOAD alignment below 16 KB.")
        if offset % 0x4000 != vaddr % 0x4000:
            raise SystemExit(f"ERROR: {path.name} has incongruent PT_LOAD offset/address.")
        loads.append(alignment)
    if not loads:
        raise SystemExit(f"ERROR: {path.name} has no readable PT_LOAD segments.")

    dynamic = run([readelf, "-dW", str(path)])
    soname_match = re.search(r"\(SONAME\).*?\[(.*?)\]", dynamic)
    if not soname_match or soname_match.group(1) != EXPECTED[path.name]:
        raise SystemExit(f"ERROR: {path.name} does not declare its unique expected SONAME.")
    needed = re.findall(r"\(NEEDED\).*?\[(.*?)\]", dynamic)
    allowed = set(EXPECTED) | SYSTEM_NEEDED
    unexpected = sorted(set(needed) - allowed)
    if unexpected:
        raise SystemExit(f"ERROR: {path.name} has unexpected DT_NEEDED libraries: {unexpected}")
    if "libc++_shared.so" in needed or any(value.startswith("libSDL3.so") for value in needed):
        raise SystemExit(f"ERROR: {path.name} retains a non-private SDL/C++ SONAME dependency.")
    return {"soname": soname_match.group(1), "needed": needed, "loadAlignments": loads, "size": path.stat().st_size}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=pathlib.Path, required=True)
    parser.add_argument("--readelf", default="llvm-readelf")
    parser.add_argument("--nm", default="llvm-nm")
    parser.add_argument("--report", type=pathlib.Path)
    args = parser.parse_args()
    directory = args.library_dir.resolve()
    if not directory.is_dir():
        raise SystemExit(f"ERROR: native library directory does not exist: {directory}")
    actual = {path.name for path in directory.glob("*.so") if path.is_file()}
    if actual != set(EXPECTED):
        raise SystemExit(f"ERROR: native inventory mismatch; expected {sorted(EXPECTED)}, found {sorted(actual)}")

    report = {}
    for name in sorted(EXPECTED):
        path = directory / name
        if path.is_symlink() or path.stat().st_size <= 0:
            raise SystemExit(f"ERROR: missing, empty or symlinked native library: {name}")
        report[name] = verify_one(path, args.readelf)

    symbols = run([args.nm, "-D", "--defined-only", str(directory / "libq2repro.so")])
    game_symbols = run([args.nm, "-D", "--defined-only", str(directory / "libOQ2Game.so")])
    if not re.search(r"\bGetGameAPI$", game_symbols, re.MULTILINE):
        raise SystemExit("ERROR: rerelease game module does not export GetGameAPI.")
    if not re.search(r"\bSDL_main$", symbols, re.MULTILINE):
        raise SystemExit("ERROR: libq2repro.so does not export the SDL_main entry point.")
    if "libOQ2SDL3.so" not in report["libq2repro.so"]["needed"]:
        raise SystemExit("ERROR: Q2REPRO client is not linked against the private SDL3 SONAME.")
    if "libOQ2Cxx.so" not in report["libOQ2Game.so"]["needed"]:
        raise SystemExit("ERROR: rerelease game module is not linked against the private NDK C++ runtime.")

    document = {
        "passed": True,
        "abi": "arm64-v8a",
        "androidApi": 29,
        "pageSize": 16384,
        "nativeLibraries": report,
        "checks": ["ELF64", "AArch64", "ET_DYN", "16KB_PT_LOAD", "SONAME", "DT_NEEDED", "SDL_main"],
    }
    serialized = json.dumps(document, indent=2) + "\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(serialized, encoding="utf-8")
    print(serialized, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
