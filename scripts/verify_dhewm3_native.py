#!/usr/bin/env python3
"""Verify dhewm3 Android ARM64 shared-library inventory, dependencies, entry points and 16 KB ELF alignment."""
from __future__ import annotations
import argparse, re, subprocess, sys
from pathlib import Path
EXPECTED = {"libD3SL.so", "libdhewm3.so", "libdhewm3roe.so", "libc++_shared.so"}
SYSTEM = {
    "libandroid.so", "libc.so", "libdl.so", "libm.so", "liblog.so", "libz.so",
    "libEGL.so", "libGLESv1_CM.so", "libGLESv2.so", "libGLESv3.so", "libOpenSLES.so",
    "libaaudio.so", "libvulkan.so", "libjnigraphics.so", "libmediandk.so",
    "libnativewindow.so", "libsync.so", "libatomic.so", "libc++_shared.so",
    "libunwind.so", "libbinder_ndk.so", "libcamera2ndk.so", "libOpenMAXAL.so",
}
def run(tool: str, *args: str) -> str:
    return subprocess.run([tool, *args], check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout

def inspect(path: Path, tool: str) -> tuple[list[str], set[str]]:
    issues=[]
    header=run(tool,"-h",str(path))
    if not re.search(r"Class:\s+ELF64",header): issues.append("not ELF64")
    if not re.search(r"Data:\s+2's complement, little endian",header): issues.append("not little-endian")
    if not re.search(r"Machine:\s+AArch64",header): issues.append("not AArch64")
    if not re.search(r"Type:\s+DYN",header): issues.append("not ET_DYN")
    phdr=run(tool,"-lW",str(path))
    loads=[line for line in phdr.splitlines() if re.match(r"\s*LOAD\s",line)]
    if not loads: issues.append("no PT_LOAD segments")
    for line in loads:
        try: align=int(line.split()[-1],16)
        except (ValueError,IndexError): issues.append("could not parse PT_LOAD alignment"); continue
        if align < 0x4000 or align % 0x4000: issues.append(f"PT_LOAD alignment below 16 KB ({align:#x})")
    dynamic=run(tool,"-d",str(path))
    soname=re.search(r"SONAME.*\[([^]]+)\]",dynamic)
    if not soname or soname.group(1)!=path.name: issues.append(f"DT_SONAME is missing or wrong (expected {path.name})")
    needed=set(re.findall(r"Shared library: \[([^]]+)\]",dynamic))
    if "libSDL2.so" in needed: issues.append("legacy libSDL2.so dependency remains")
    if "libGL.so" in needed: issues.append("GL4ES must be linked statically; libGL.so dependency is forbidden")
    if "libopenal.so" in {x.lower() for x in needed}: issues.append("OpenAL Soft must be linked statically; runtime libopenal dependency is forbidden")
    if path.name in {"libdhewm3.so","libdhewm3roe.so"} and "libD3SL.so" not in needed: issues.append("engine is not linked against its unique SDL SONAME libD3SL.so")
    return issues, needed

def main() -> int:
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--directory",type=Path,required=True); p.add_argument("--readelf",default="llvm-readelf"); a=p.parse_args()
    if not a.directory.is_dir(): print("FAIL: native directory missing",file=sys.stderr); return 2
    actual={x.name for x in a.directory.glob("*.so")}
    if actual!=EXPECTED: print(f"FAIL: expected {sorted(EXPECTED)}, found {sorted(actual)}",file=sys.stderr); return 2
    failures=[]; inventories={}
    for name in sorted(EXPECTED):
        path=a.directory/name; issues,needed=inspect(path,a.readelf); inventories[name]=needed
        failures.extend(f"{name}: {issue}" for issue in issues)
    for name,needed in inventories.items():
        unknown=sorted(x for x in needed if x not in EXPECTED and x not in SYSTEM)
        if unknown: failures.append(f"{name}: unresolved DT_NEEDED: {', '.join(unknown)}")
    for name in ("libdhewm3.so","libdhewm3roe.so"):
        symbols=run(a.readelf,"--dyn-syms","-W",str(a.directory/name))
        if not re.search(r"\bGLOBAL\s+DEFAULT\s+\d+\s+SDL_main$",symbols,re.M): failures.append(f"{name}: exported SDL_main entry not found")
    if failures:
        for item in failures: print("FAIL:",item,file=sys.stderr)
        return 1
    print("PASS: dhewm3 exact four-library Android ARM64 inventory, ELF64/AArch64, SONAMEs, dependency closure, SDL_main exports and 16 KB PT_LOAD alignment.")
    return 0
if __name__ == "__main__": raise SystemExit(main())
