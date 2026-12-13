#!/usr/bin/env python3
"""Verify ioquake3 Android native ELF architecture, SONAMEs, JNI entry and 16 KB segments."""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

REQUIRED = {"libQ3SL.so", "libioquake3.so"}
OPTIONAL_SHARED = {"libc++_shared.so"}
ALLOWED = REQUIRED | OPTIONAL_SHARED
SYSTEM_LIBRARIES = {
    "libandroid.so", "libc.so", "libdl.so", "libm.so", "liblog.so", "libz.so",
    "libEGL.so", "libGLESv1_CM.so", "libGLESv2.so", "libGLESv3.so",
    "libOpenSLES.so", "libaaudio.so", "libvulkan.so", "libjnigraphics.so",
    "libmediandk.so", "libnativewindow.so", "libsync.so", "libatomic.so",
    "libc++_shared.so", "libcamera2ndk.so", "libbinder_ndk.so",
}


def run(readelf: str, *args: str) -> str:
    return subprocess.run([readelf, *args], check=True, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE).stdout


def inspect(path: Path, readelf: str) -> list[str]:
    issues: list[str] = []
    header = run(readelf, "-h", str(path))
    if not re.search(r"Class:\s+ELF64", header): issues.append("not ELF64")
    if not re.search(r"Data:\s+2's complement, little endian", header): issues.append("not little-endian")
    if not re.search(r"Machine:\s+AArch64", header): issues.append("not AArch64")
    if not re.search(r"Type:\s+DYN", header): issues.append("not ET_DYN")
    phdr = run(readelf, "-lW", str(path))
    loads = [line for line in phdr.splitlines() if re.match(r"\s*LOAD\s", line)]
    if not loads: issues.append("no PT_LOAD segments")
    for line in loads:
        tokens = line.split()
        try: alignment = int(tokens[-1], 16)
        except (ValueError, IndexError):
            issues.append("unreadable PT_LOAD alignment")
            continue
        if alignment < 0x4000 or alignment % 0x4000: issues.append(f"PT_LOAD alignment is not 16 KB: {alignment:#x}")
    dynamic = run(readelf, "-d", str(path))
    soname = re.search(r"SONAME.*\[([^]]+)\]", dynamic)
    if not soname or soname.group(1) != path.name:
        issues.append(f"DT_SONAME missing or incorrect (expected {path.name})")
    needed = set(re.findall(r"Shared library: \[([^]]+)\]", dynamic))
    if "libSDL2.so" in needed: issues.append("legacy libSDL2.so dependency remains")
    if path.name == "libioquake3.so" and "libQ3SL.so" not in needed:
        issues.append("engine does not link against its unique SDL SONAME libQ3SL.so")
    if path.name == "libQ3SL.so" and "libioquake3.so" in needed:
        issues.append("SDL library must not depend back on the engine")
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--readelf", default="llvm-readelf")
    args = parser.parse_args()
    if not args.directory.is_dir():
        print("FAIL: native library directory is missing", file=sys.stderr); return 2
    actual = {p.name for p in args.directory.glob("*.so")}
    if not REQUIRED.issubset(actual) or not actual.issubset(ALLOWED):
        print(f"FAIL: expected required {sorted(REQUIRED)} with optional shared runtime {sorted(OPTIONAL_SHARED)}, found {sorted(actual)}", file=sys.stderr); return 2
    all_needed: dict[str, set[str]] = {}
    failures: list[str] = []
    for name in sorted(actual):
        path = args.directory / name
        issues = inspect(path, args.readelf)
        if issues: failures.extend(f"{name}: {issue}" for issue in issues)
        dynamic = run(args.readelf, "-d", str(path))
        all_needed[name] = set(re.findall(r"Shared library: \[([^]]+)\]", dynamic))
    local = actual
    for name, needed in all_needed.items():
        unresolved = sorted(dep for dep in needed if dep not in local and dep not in SYSTEM_LIBRARIES)
        if unresolved: failures.append(f"{name}: unresolved DT_NEEDED {', '.join(unresolved)}")
    symbols = run(args.readelf, "--dyn-syms", "-W", str(args.directory / "libioquake3.so"))
    if not re.search(r"\bGLOBAL\s+DEFAULT\s+\d+\s+SDL_main$", symbols, re.MULTILINE):
        failures.append("libioquake3.so: exported SDL_main entry point not found in .dynsym")
    if failures:
        for issue in failures: print("FAIL:", issue, file=sys.stderr)
        return 1
    print(f"PASS: ioquake3 native inventory has {len(actual)} AArch64 ELF64 ET_DYN libraries (including any unified shared C++ runtime), matching SONAMEs, closed dependencies, exported SDL_main and 16 KB PT_LOAD alignment.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
