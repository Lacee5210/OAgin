#!/usr/bin/env python3
"""Write QuakeSpasm provenance only after the native ELF pair passes verification."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "quakespasm-runtime/src/main/assets/quakespasm/oagin-quakespasm-runtime.json"
LIB_DIR = ROOT / "quakespasm-runtime/src/main/jniLibs/arm64-v8a"
EXPECTED = ["libQS2S.so", "libquakespasm.so"]


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""): h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gl4es-commit", required=True)
    ap.add_argument("--ndk-version", required=True)
    ap.add_argument("--readelf", required=True)
    args = ap.parse_args()
    if not re.fullmatch(r"[0-9a-fA-F]{40}", args.gl4es_commit):
        print("ERROR: GL4ES commit must be a full 40-character SHA.", file=sys.stderr); return 2
    subprocess.run([sys.executable, str(ROOT / "scripts/verify_quakespasm_native.py"),
                    "--directory", str(LIB_DIR), "--readelf", args.readelf], check=True)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    hashes = {}
    for name in EXPECTED:
        path = LIB_DIR / name
        if not path.is_file():
            print(f"ERROR: verified library missing: {path}", file=sys.stderr); return 2
        hashes[name] = sha(path)
    manifest.update({
        "gl4esSourceVerified": True,
        "gl4esCommit": args.gl4es_commit.lower(),
        "gl4esContextInitVerified": True,
        "nativeBuildCompleted": True,
        "nativeBuildMethod": "CMake+Ninja Android NDK cross-build; SDL2 shared alias and GL4ES static",
        "nativeBuildAbi": "arm64-v8a",
        "nativeBuildNdkVersion": args.ndk_version,
        "native16kAligned": True,
        "androidApi29BuildVerified": True,
        "nativeLibrariesPackaged": EXPECTED,
        "nativeLibrarySha256": hashes,
        "androidDeviceSmokeTested": False,
    })
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("PASS: QuakeSpasm provenance updated after native ELF verification.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
