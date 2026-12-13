#!/usr/bin/env python3
"""Verify the ioquake3 SDL/JNI package and native payload inside a merged OAgin APK."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "ioquake3-runtime/src/main/assets/ioquake3/oagin-ioquake3-runtime.json"
LIBDIR = ROOT / "ioquake3-runtime/src/main/jniLibs/arm64-v8a"
ASSET_IN_APK = "assets/ioquake3/oagin-ioquake3-runtime.json"
ANDROID_SUPPORT_PACK_IN_APK = "assets/ioquake3/pak7-android.pk3"
REQUIRED = {"libQ3SL.so", "libioquake3.so"}
OPTIONAL_SHARED = {"libc++_shared.so"}
ALLOWED = REQUIRED | OPTIONAL_SHARED


def fail(message: str) -> None:
    raise SystemExit("ERROR: " + message)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    parser.add_argument("--readelf", required=True)
    args = parser.parse_args()
    apk = args.apk.resolve()
    if not apk.is_file(): fail(f"APK not found: {apk}")
    if not MANIFEST.is_file(): fail("ioquake3 runtime manifest is missing")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if manifest.get("nativeBuildCompleted") is not True or manifest.get("native16kAligned") is not True:
        fail("ioquake3 manifest has not attested completed native/16 KB verification")
    if manifest.get("nativeBuildAbi") != "arm64-v8a": fail("ioquake3 manifest ABI is not arm64-v8a")
    expected = set(manifest.get("nativeLibrariesExpected", []))
    packaged = set(manifest.get("nativeLibrariesPackaged", []))
    if not REQUIRED.issubset(expected) or not expected.issubset(ALLOWED):
        fail("ioquake3 expected native inventory differs from the reviewed contract")
    if packaged != expected:
        fail("ioquake3 packaged native inventory differs from its manifest")
    hashes = manifest.get("nativeLibrarySha256", {})
    if set(hashes) != expected: fail("ioquake3 native SHA-256 manifest is incomplete")
    for name in expected:
        path = LIBDIR / name
        if not path.is_file(): fail(f"source ARM64 library is missing: {name}")
        if sha(path.read_bytes()) != hashes[name]: fail(f"source library hash mismatch: {name}")

    with zipfile.ZipFile(apk) as archive:
        names = set(archive.namelist())
        required_dex = ["Lcom/oagin/ioquake3/Ioquake3Activity;", "Lcom/oagin/ioquake3/sdl/SDLActivity;"]
        dex_data = b"\n".join(archive.read(name) for name in names if re.fullmatch(r"classes(?:\d+)?\.dex", name))
        for descriptor in required_dex:
            if descriptor.encode("ascii") not in dex_data:
                fail(f"APK dex is missing required ioquake3 class: {descriptor}")
        if ASSET_IN_APK not in names: fail("APK is missing the ioquake3 provenance asset")
        packed_manifest = json.loads(archive.read(ASSET_IN_APK).decode("utf-8"))
        if packed_manifest != manifest: fail("APK ioquake3 provenance asset differs from source manifest")
        if manifest.get("androidSupportPackaged") is not True:
            fail("ioquake3 manifest does not attest the Android support pack")
        if ANDROID_SUPPORT_PACK_IN_APK not in names:
            fail("APK is missing the OpenArena Android support pak7-android.pk3")
        support_pack = archive.read(ANDROID_SUPPORT_PACK_IN_APK)
        if len(support_pack) != manifest.get("androidSupportPackSizeBytes"):
            fail("OpenArena Android support pak size differs from its manifest")
        if sha(support_pack) != manifest.get("androidSupportPackSha256"):
            fail("OpenArena Android support pak SHA-256 differs from its manifest")
        actual = {Path(name).name for name in names if name.startswith("lib/arm64-v8a/") and name.endswith(".so")}
        if not expected.issubset(actual): fail("APK is missing one or more ioquake3 native libraries")
        for name in expected:
            packed_name = "lib/arm64-v8a/" + name
            if packed_name not in names: fail(f"APK is missing {packed_name}")
            if sha(archive.read(packed_name)) != hashes[name]: fail(f"APK native library hash mismatch: {name}")
        if any(name.startswith("lib/arm64-v8a/libSDL2.so") for name in names):
            fail("APK contains the forbidden shared libSDL2.so basename")

    verifier = ROOT / "scripts/verify_ioquake3_native.py"
    with tempfile.TemporaryDirectory(prefix="oagin-ioq3-apk-") as temporary:
        directory = Path(temporary)
        with zipfile.ZipFile(apk) as archive:
            for name in expected:
                (directory / name).write_bytes(archive.read("lib/arm64-v8a/" + name))
        subprocess.run(["python3", str(verifier), "--directory", str(directory), "--readelf", args.readelf], check=True)
    print(f"PASS: ioquake3 APK contains its unique SDL/JNI classes, unchanged provenance asset, verified OpenArena Android support pak and {len(expected)} attested ARM64 libraries.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
