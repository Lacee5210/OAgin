#!/usr/bin/env python3
"""Give the openQ4 NDK C++ runtime a unique SONAME without shifting ELF strings."""
from __future__ import annotations
import argparse
from pathlib import Path
import re
import subprocess

OLD = b"libc++_shared.so"
NEW = b"libc++_q4.so"
SYSTEM = {
    "libandroid.so", "libc.so", "libdl.so", "libm.so", "liblog.so", "libz.so",
    "libEGL.so", "libGLESv1_CM.so", "libGLESv2.so", "libGLESv3.so",
    "libOpenSLES.so", "libaaudio.so", "libvulkan.so", "libjnigraphics.so",
    "libmediandk.so", "libnativewindow.so", "libsync.so", "libcamera2ndk.so",
    "libatomic.so", "libbinder_ndk.so", "libunwind.so", "libamidi.so",
    "libneuralnetworks.so", "libOpenMAXAL.so",
}

def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--directory", type=Path, required=True)
    p.add_argument("--readelf", required=True)
    a = p.parse_args()
    root = a.directory.resolve()
    runtime = root / "libc++_shared.so"
    if not runtime.is_file() or len(NEW) >= len(OLD):
        raise SystemExit("ERROR: NDK libc++_shared.so is missing or alias is not shorter.")
    patched = 0
    for so in sorted(root.glob("*.so")):
        data = so.read_bytes()
        count = data.count(OLD)
        if count:
            so.write_bytes(data.replace(OLD, NEW + b"\0" * (len(OLD) - len(NEW))))
            patched += count
    if not patched:
        raise SystemExit("ERROR: no libc++_shared.so ELF references found.")
    runtime.rename(root / "libc++_q4.so")
    names = {p.name for p in root.glob("*.so")}
    for so in sorted(root.glob("*.so")):
        dynamic = subprocess.run([a.readelf, "-d", str(so)], check=True, text=True,
                                 capture_output=True).stdout
        if "libc++_shared.so" in dynamic:
            raise SystemExit("ERROR: stale libc++ reference in " + so.name)
        soname_match = re.search(r"SONAME.*\\[([^]]+)\\]", dynamic)
        if not soname_match or soname_match.group(1) != so.name:
            raise SystemExit("ERROR: DT_SONAME does not match " + so.name)
        for dep in re.findall(r"Shared library: \[([^]]+)\]", dynamic):
            if dep not in names and dep not in SYSTEM:
                raise SystemExit(so.name + " has unresolved DT_NEEDED " + dep)
    print("PASS: isolated libc++ as libc++_q4.so (" + str(patched) + " strings).")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
