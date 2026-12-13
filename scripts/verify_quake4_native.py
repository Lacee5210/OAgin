#!/usr/bin/env python3
"""Verify the independently built openQ4 ARM64 native runtime and its DT_NEEDED closure."""
from __future__ import annotations
import argparse, re, subprocess, sys
from pathlib import Path
EXPECTED = {"libOQ4Cxx.so", "libSDL3.so", "libquake4.so", "librenderer-gles_arm64.so", "libgame-sp_arm64.so", "libgame-mp_arm64.so", "libOQ4OpenAL.so"}
SYSTEM = {"libandroid.so", "libc.so", "libdl.so", "libm.so", "liblog.so", "libz.so", "libEGL.so", "libGLESv1_CM.so", "libGLESv2.so", "libGLESv3.so", "libOpenSLES.so", "libaaudio.so", "libvulkan.so", "libjnigraphics.so", "libmediandk.so", "libnativewindow.so", "libsync.so", "libatomic.so", "libunwind.so", "libbinder_ndk.so", "libcamera2ndk.so", "libOpenMAXAL.so", "libdl_android.so"}
def run(tool, *args):
    return subprocess.run([tool, *args], check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--readelf", default="llvm-readelf")
    args = parser.parse_args()
    if not args.directory.is_dir():
        print(f"FAIL: native directory missing: {args.directory}", file=sys.stderr); return 2
    files = sorted(p for p in args.directory.glob("*.so") if p.is_file() and not p.is_symlink())
    actual = {p.name for p in files}
    if actual != EXPECTED:
        print(f"FAIL: exact seven-library inventory required; missing={sorted(EXPECTED-actual)}, extra={sorted(actual-EXPECTED)}", file=sys.stderr); return 2
    errors, dependencies = [], {}
    for path in files:
        name = path.name
        header = run(args.readelf, "-h", str(path))
        for pattern, reason in [(r"Class:\s+ELF64","not ELF64"),(r"Data:\s+2's complement, little endian","not little-endian"),(r"Machine:\s+AArch64","not AArch64"),(r"Type:\s+DYN","not ET_DYN")]:
            if not re.search(pattern, header): errors.append(f"{name}: {reason}")
        phdr = run(args.readelf, "-lW", str(path))
        loads = [line for line in phdr.splitlines() if re.match(r"\s*LOAD\s", line)]
        if not loads: errors.append(f"{name}: no PT_LOAD segments")
        for line in loads:
            try:
                align = int(line.split()[-1], 16)
                if align < 0x4000 or align % 0x4000: errors.append(f"{name}: PT_LOAD alignment below 16 KB ({align:#x})")
            except (ValueError, IndexError): errors.append(f"{name}: could not parse PT_LOAD alignment")
        dynamic = run(args.readelf, "-d", str(path))
        soname = re.search(r"SONAME.*\[([^]]+)\]", dynamic)
        if not soname or soname.group(1) != name: errors.append(f"{name}: DT_SONAME does not match packaged filename")
        needed = set(re.findall(r"Shared library: \[([^]]+)\]", dynamic)); dependencies[name] = needed
        if "libc++_shared.so" in needed: errors.append(f"{name}: NDK r30 libc++ was not isolated as libOQ4Cxx.so")
        if "libopenal.so" in needed:
            failures.append(f"{name}: conflicting shared libopenal.so dependency remains")
        if "libSDL2.so" in needed: errors.append(f"{name}: unexpected SDL2 dependency")
        if "libGL.so" in needed: errors.append(f"{name}: desktop GL dependency is forbidden on Android")
    for name, needed in dependencies.items():
        unresolved = sorted(x for x in needed if x not in EXPECTED and x not in SYSTEM)
        if unresolved: errors.append(f"{name}: unresolved DT_NEEDED: {', '.join(unresolved)}")
    symbols = run(args.readelf, "--dyn-syms", "-W", str(args.directory / "libquake4.so"))
    if not re.search(r"\bGLOBAL\s+DEFAULT\s+\d+\s+SDL_main$", symbols, re.M): errors.append("libquake4.so: SDL_main entry point is not exported")
    if errors:
        for error in errors: print("FAIL:", error, file=sys.stderr)
        return 1
    print("PASS: openQ4 exact seven-library ARM64 inventory, ELF64/AArch64, SONAMEs, dependency closure, SDL_main and 16 KB PT_LOAD alignment.")
    return 0
if __name__ == "__main__": raise SystemExit(main())
