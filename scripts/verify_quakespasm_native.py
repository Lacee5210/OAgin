#!/usr/bin/env python3
"""Verify the QuakeSpasm Android arm64-v8a SDL2/GL4ES native library pair."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

EXPECTED = {"libQS2S.so", "libquakespasm.so"}
SYSTEM = {
    "libandroid.so", "libc.so", "libdl.so", "libm.so", "liblog.so", "libz.so",
    "libEGL.so", "libGLESv1_CM.so", "libGLESv2.so", "libGLESv3.so",
    "libOpenSLES.so", "libaaudio.so", "libvulkan.so", "libjnigraphics.so",
    "libmediandk.so", "libnativewindow.so", "libsync.so", "libatomic.so",
    "libunwind.so", "libc++_shared.so",
}


def run(readelf: str, option: str, path: Path) -> str:
    return subprocess.run([readelf, option, str(path)], check=True, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def inspect(path: Path, readelf: str) -> list[str]:
    issues: list[str] = []
    header = run(readelf, "-h", path)
    if not re.search(r"Class:\s+ELF64", header): issues.append("not ELF64")
    if not re.search(r"Data:\s+2's complement, little endian", header): issues.append("not little-endian")
    if not re.search(r"Machine:\s+AArch64", header): issues.append("not AArch64")
    if not re.search(r"Type:\s+DYN", header): issues.append("not ET_DYN")
    program = run(readelf, "-lW", path)
    loads = [line for line in program.splitlines() if re.match(r"\s*LOAD\s", line)]
    if not loads: issues.append("no PT_LOAD segment")
    for line in loads:
        try: align = int(line.split()[-1], 16)
        except (ValueError, IndexError):
            issues.append("could not parse PT_LOAD alignment")
            continue
        if align < 0x4000 or align % 0x4000:
            issues.append(f"PT_LOAD alignment below 16 KB ({align:#x})")
    dynamic = run(readelf, "-d", path)
    soname_match = re.search(r"SONAME.*\[([^]]+)\]", dynamic)
    needed = re.findall(r"Shared library: \[([^]]+)\]", dynamic)
    expected_soname = path.name
    if not soname_match or soname_match.group(1) != expected_soname:
        issues.append(f"DT_SONAME must be {expected_soname}")
    if "libSDL2.so" in needed: issues.append("legacy DT_NEEDED libSDL2.so remains")
    if "libGL.so" in needed: issues.append("GL4ES must be static; dynamic libGL.so is forbidden")
    if path.name == "libquakespasm.so" and "libQS2S.so" not in needed:
        issues.append("engine DT_NEEDED does not reference libQS2S.so")
    unresolved = sorted({dep for dep in needed if dep not in EXPECTED and dep not in SYSTEM})
    if unresolved: issues.append("unresolved DT_NEEDED: " + ", ".join(unresolved))
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--readelf", required=True)
    args = parser.parse_args()
    if not args.directory.is_dir():
        print(f"ERROR: native output directory is missing: {args.directory}", file=sys.stderr)
        return 2
    actual = {p.name for p in args.directory.glob("*.so") if p.is_file()}
    if actual != EXPECTED:
        print(f"FAIL: expected exactly {sorted(EXPECTED)}, found {sorted(actual)}")
        return 1
    failed = False
    for name in sorted(EXPECTED):
        path = args.directory / name
        problems = inspect(path, args.readelf)
        if problems:
            failed = True
            print(f"FAIL {name}: " + "; ".join(problems))
        else:
            print(f"PASS {name}: ELF64/AArch64 ET_DYN, SONAME, dependencies, 16 KB PT_LOAD, sha256={sha256(path)}")
    return 1 if failed else 0

if __name__ == "__main__":
    raise SystemExit(main())
