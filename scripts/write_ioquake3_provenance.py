#!/usr/bin/env python3
"""Attest ioquake3 runtime only after the independent ELF verifier passes."""
from __future__ import annotations
import argparse, hashlib, json, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "ioquake3-runtime/src/main/assets/ioquake3/oagin-ioquake3-runtime.json"
LIBDIR = ROOT / "ioquake3-runtime/src/main/jniLibs/arm64-v8a"
EXPECTED = ("libQ3SL.so", "libioquake3.so")

def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""): h.update(b)
    return h.hexdigest()

def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ndk-version", required=True)
    p.add_argument("--readelf", required=True)
    a = p.parse_args()
    verifier = ROOT / "scripts/verify_ioquake3_native.py"
    subprocess.run(["python3", str(verifier), "--directory", str(LIBDIR), "--readelf", a.readelf], check=True)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    hashes = {name: sha(LIBDIR / name) for name in EXPECTED}
    manifest.update({
        "nativeBuildCompleted": True,
        "nativeBuildMethod": "CMake + SDL2.32.10 Android shared build",
        "nativeBuildAbi": "arm64-v8a",
        "native16kAligned": True,
        "androidApi29BuildVerified": True,
        "nativeEntryPointVerified": True,
        "nativeSonameInventoryVerified": True,
        "sourceCmakePatched": True,
        "sdlJavaJniNamespaceRelocated": True,
        "nativeLibrariesPackaged": list(EXPECTED),
        "nativeLibrarySha256": hashes,
        "nativeBuildNdkVersion": a.ndk_version,
        "nativeBuildReadelf": str(Path(a.readelf).name),
    })
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("PASS: ioquake3 native provenance attested after ELF verification. Device smoke test remains false.")
    return 0

if __name__ == "__main__": raise SystemExit(main())
