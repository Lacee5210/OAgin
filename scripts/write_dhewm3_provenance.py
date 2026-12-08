#!/usr/bin/env python3
"""Write dhewm3 native provenance only after the independent ELF checks pass."""
from __future__ import annotations
import argparse, hashlib, json, re, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
MANIFEST=ROOT/"dhewm3-runtime/src/main/assets/dhewm3/oagin-dhewm3-runtime.json"
LIBDIR=ROOT/"dhewm3-runtime/src/main/jniLibs/arm64-v8a"
EXPECTED=["libD3SL.so","libdhewm3.so","libdhewm3roe.so","libc++_shared.so"]
def sha(p:Path)->str:
    h=hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""): h.update(block)
    return h.hexdigest()
def main()->int:
    ap=argparse.ArgumentParser();ap.add_argument("--ndk-version",required=True);ap.add_argument("--readelf",required=True);args=ap.parse_args()
    if args.ndk_version!="28.2.13676358": raise SystemExit("Only the pinned NDK 28.2.13676358 may attest this build.")
    subprocess.run(["python3",str(ROOT/"scripts/verify_dhewm3_native.py"),"--directory",str(LIBDIR),"--readelf",args.readelf],check=True)
    actual=sorted(p.name for p in LIBDIR.glob("*.so"))
    if actual!=sorted(EXPECTED): raise SystemExit("Exact dhewm3 native library inventory mismatch.")
    symbols=subprocess.run([args.readelf,"--dyn-syms","-W",str(LIBDIR/"libdhewm3.so")],check=True,text=True,stdout=subprocess.PIPE).stdout
    if "SDL_main" not in symbols: raise SystemExit("SDL_main entry point not exported.")
    data=json.loads(MANIFEST.read_text())
    data.update({"nativeBuildCompleted":True,"nativeBuildNdkVersion":args.ndk_version,"nativeBuildAbi":"arm64-v8a",
        "native16kAligned":True,"androidApi29BuildVerified":True,"sdlJavaJniNamespaceRelocated":True,
        "sourceCmakePatched":True,"offlineNetworkStubVerified":True,"nativeEntryPointVerified":True,
        "nativeSonameInventoryVerified":True,"nativeLibrariesPackaged":EXPECTED,
        "nativeLibrarySha256":{n:sha(LIBDIR/n) for n in EXPECTED}})
    MANIFEST.write_text(json.dumps(data,indent=2)+"\n")
    print("PASS: dhewm3 native provenance manifest updated after verification.")
    return 0
if __name__=="__main__": raise SystemExit(main())
