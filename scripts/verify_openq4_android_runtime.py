#!/usr/bin/env python3
"""Fail-closed structural and cryptographic verification for the openQ4 ARM64 module."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

LIBS = {"libSDL3.so", "libquake4.so", "librenderer-gles_arm64.so",
        "libgame-sp_arm64.so", "libgame-mp_arm64.so", "libopenal.so", "libc++_q4.so"}
SYSTEM = {"libandroid.so", "libc.so", "libdl.so", "libm.so", "liblog.so", "libz.so",
          "libEGL.so", "libGLESv1_CM.so", "libGLESv2.so", "libGLESv3.so", "libOpenSLES.so",
          "libaaudio.so", "libvulkan.so", "libjnigraphics.so", "libmediandk.so", "libnativewindow.so",
          "libsync.so", "libcamera2ndk.so", "libatomic.so", "libbinder_ndk.so", "libunwind.so",
          "libamidi.so", "libneuralnetworks.so", "libOpenMAXAL.so"}

def run(cmd: list[str]) -> str:
    return subprocess.run(cmd, check=True, text=True, capture_output=True).stdout

def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""): h.update(b)
    return h.hexdigest()

def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--module-root", type=Path, required=True)
    p.add_argument("--readelf", required=True)
    p.add_argument("--api", type=int, required=True)
    a = p.parse_args()
    root = a.module_root.resolve()
    native = root / "src/main/jniLibs/arm64-v8a"
    assets = root / "src/main/assets"
    manifest = json.loads((assets / "openq4/oagin-openq4-runtime.json").read_text(encoding="utf-8"))
    if a.api != 29 or manifest.get("androidApi") != 29: raise SystemExit("FAIL: API 29 must be attested.")
    if manifest.get("nativeBuildCompleted") is not True or manifest.get("native16kAligned") is not True:
        raise SystemExit("FAIL: native build/16 KB gate is not attested.")
    if {p.name for p in native.glob("*.so")} != LIBS: raise SystemExit("FAIL: ARM64 library inventory mismatch.")
    hashes = manifest.get("nativeLibrarySha256")
    if not isinstance(hashes, dict) or set(hashes) != LIBS: raise SystemExit("FAIL: native hash inventory malformed.")
    for so in sorted(native.glob("*.so")):
        hdr = run([a.readelf, "-h", str(so)])
        if not re.search(r"Class:\s+ELF64", hdr) or not re.search(r"Machine:\s+AArch64", hdr):
            raise SystemExit("FAIL: not ELF64/AArch64: " + so.name)
        if not re.search(r"Data:\s+2's complement, little endian", hdr): raise SystemExit("FAIL: endian mismatch.")
        ph = run([a.readelf, "-lW", str(so)])
        loads = [x for x in ph.splitlines() if re.match(r"\s*LOAD\s", x)]
        if not loads: raise SystemExit("FAIL: PT_LOAD missing: " + so.name)
        for line in loads:
            align = int(line.split()[-1], 16)
            if align < 0x4000 or align % 0x4000: raise SystemExit("FAIL: 16 KB alignment: " + so.name)
        dyn = run([a.readelf, "-d", str(so)])
        soname = re.search(r"SONAME.*\[([^]]+)\]", dyn)
        if not soname or soname.group(1) != so.name: raise SystemExit("FAIL: DT_SONAME mismatch: " + so.name)
        if "libc++_shared.so" in dyn: raise SystemExit("FAIL: shared libc++ collision: " + so.name)
        for dep in re.findall(r"Shared library: \[([^]]+)\]", dyn):
            if dep not in LIBS and dep not in SYSTEM: raise SystemExit("FAIL: unresolved dependency " + dep)
        if sha(so) != hashes.get(so.name): raise SystemExit("FAIL: SHA-256 mismatch: " + so.name)
    if set(manifest.get("nativeLibrariesExpected", [])) != LIBS or set(manifest.get("nativeLibrariesPackaged", [])) != LIBS:
        raise SystemExit("FAIL: declared native inventories differ.")
    if manifest.get("sdlJavaJniNamespaceRelocated") is not True: raise SystemExit("FAIL: SDL3 package not relocated.")
    if manifest.get("commercialGameDataBundled") is not False: raise SystemExit("FAIL: commercial assets packaged.")
    required = [root / "src/main/java/com/oagin/openq4/OpenQ4Activity.java",
                root / "src/main/java/com/oagin/openq4/RetailData.java",
                root / "src/main/java/com/oagin/openq4/sdl/SDLActivity.java",
                assets / "openq4/openq4-package-version.txt",
                assets / "openq4/openq4-package-manifest.txt"]
    for f in required:
        if not f.is_file() or not f.stat().st_size: raise SystemExit("FAIL: runtime file missing: " + str(f))
    names, asset_hashes = manifest.get("engineAssets"), manifest.get("engineAssetSha256")
    if not isinstance(names, list) or not isinstance(asset_hashes, dict) or len(names) != len(set(names)):
        raise SystemExit("FAIL: engine asset inventory malformed.")
    for name in names:
        f = assets / name
        if not f.is_file() or sha(f) != asset_hashes.get(name): raise SystemExit("FAIL: support asset hash mismatch: " + name)
    print("PASS: seven ELF64/AArch64 libraries, SONAMEs, dependency closure and 16 KB alignment.")
    print("PASS: SDL3 host/JNI, source inventory, hashed overlay and retail-data exclusion.")
    print("NOTE: no physical-device gameplay claim.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
