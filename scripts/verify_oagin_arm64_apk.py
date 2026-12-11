#!/usr/bin/env python3
"""Verify that a merged OAgin APK contains the complete attested ARM64 runtimes."""
from __future__ import annotations

import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = {
    "GZDoom": "gzdoom-runtime/src/main/assets/oagin-gzdoom-runtime.json",
    "FTEQW": "fteqw-runtime/src/main/assets/fte/oagin-fteqw-runtime.json",
    "Xash3D": "xash3d-runtime/src/main/assets/xash/oagin-xash3d-runtime.json",
    "OpenJK": "openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json",
    "Jedi Outcast MP": "openjk-runtime/src/main/assets/openjk/jk2mv/oagin-jk2mv-runtime.json",
    "Chocolate Doom": "chocolate-doom-runtime/src/main/assets/chocolate/oagin-chocolate-doom-runtime.json",
    "uHexen2": "uhexen2-runtime/src/main/assets/uhexen2/oagin-uhexen2-runtime.json",
    "Serious Sam": "serioussam-runtime/src/main/assets/serioussam/oagin-serioussam-runtime.json",
    "QuakeSpasm": "quakespasm-runtime/src/main/assets/quakespasm/oagin-quakespasm-runtime.json",
    "ioquake3": "ioquake3-runtime/src/main/assets/ioquake3/oagin-ioquake3-runtime.json",
    "dhewm3": "dhewm3-runtime/src/main/assets/dhewm3/oagin-dhewm3-runtime.json",
    "Yamagi Quake II": "yamagi-runtime/src/main/assets/yamagi/oagin-yamagi-runtime.json",
}
EXTERNAL_LIBRARY_DIRS = {
    "Jedi Outcast MP": {
        "libOJK2.so": "openjk-runtime/src/main/jniLibs/arm64-v8a/libOJK2.so",
        "libGL.so": "openjk-runtime/src/main/jniLibs/arm64-v8a/libGL.so",
        "libc++_shared.so": "openjk-runtime/src/main/jniLibs/arm64-v8a/libc++_shared.so",
    },
}
LIBRARY_DIRS = {
    "GZDoom": "gzdoom-runtime/src/main/jniLibs/arm64-v8a",
    "FTEQW": "fteqw-runtime/src/main/jniLibs/arm64-v8a",
    "Xash3D": "xash3d-runtime/src/main/jniLibs/arm64-v8a",
    "OpenJK": "openjk-runtime/src/main/jniLibs/arm64-v8a",
    "Jedi Outcast MP": "openjk-runtime/src/main/jniLibs-jk2mv/arm64-v8a",
    "Chocolate Doom": "chocolate-doom-runtime/src/main/jniLibs/arm64-v8a",
    "uHexen2": "uhexen2-runtime/src/main/jniLibs/arm64-v8a",
    "Serious Sam": "serioussam-runtime/src/main/jniLibs/arm64-v8a",
    "QuakeSpasm": "quakespasm-runtime/src/main/jniLibs/arm64-v8a",
    "ioquake3": "ioquake3-runtime/src/main/jniLibs/arm64-v8a",
    "dhewm3": "dhewm3-runtime/src/main/jniLibs/arm64-v8a",
    "Yamagi Quake II": "yamagi-runtime/src/main/jniLibs/arm64-v8a",
}


ASSET_DIRS = {
    "Jedi Outcast MP": "openjk-runtime/src/main/assets",
}


def fail(message: str) -> None:
    raise SystemExit("ERROR: " + message)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    if len(sys.argv) != 2:
        fail("Usage: verify_oagin_arm64_apk.py path/to/app-debug.apk")
    apk_path = Path(sys.argv[1]).resolve()
    if not apk_path.is_file():
        fail(f"APK not found: {apk_path}")

    expected_files: dict[str, str] = {}
    expected_assets: dict[str, str] = {}
    for engine, relative in MANIFESTS.items():
        path = ROOT / relative
        if not path.is_file():
            fail(f"{engine} provenance manifest is missing: {relative}")
        manifest = json.loads(path.read_text(encoding="utf-8"))
        for field in ("nativeBuildCompleted", "native16kAligned"):
            if manifest.get(field) is not True:
                fail(f"{engine} manifest does not attest {field}=true")
        if manifest.get("nativeBuildAbi") != "arm64-v8a":
            fail(f"{engine} manifest does not attest arm64-v8a")
        expected = manifest.get("nativeLibrariesExpected")
        packaged = manifest.get("nativeLibrariesPackaged")
        if not isinstance(expected, list) or not expected or sorted(expected) != sorted(packaged or []):
            fail(f"{engine} manifest expected/packaged native-library inventory is inconsistent")
        hashes = manifest.get("nativeLibrarySha256", {})
        if not isinstance(hashes, dict):
            fail(f"{engine} SHA-256 inventory is missing")
        if sorted(hashes) != sorted(expected):
            fail(f"{engine} SHA-256 inventory does not cover every native library")
        for name in expected:
            if not isinstance(name, str) or not re.fullmatch(r"lib[A-Za-z0-9_+.-]+\.so", name):
                fail(f"{engine} manifest contains an invalid native filename: {name!r}")
            digest_value = hashes.get(name, "") if isinstance(hashes, dict) else ""
            external_path = EXTERNAL_LIBRARY_DIRS.get(engine, {}).get(name)
            source_library = ROOT / external_path if external_path else ROOT / LIBRARY_DIRS[engine] / name
            if not source_library.is_file():
                fail(f"{engine} source native library is missing: {name}")
            source_digest = digest(source_library.read_bytes())
            if not re.fullmatch(r"[0-9a-f]{64}", digest_value or ""):
                fail(f"{engine} manifest has no valid SHA-256 for native library: {name}")
            if digest_value != source_digest:
                fail(f"{engine} source native library checksum differs from its manifest: {name}")
            previous = expected_files.get(name)
            if previous and previous != source_digest:
                fail(f"Two runtimes declare different contents for the same native SONAME: {name}")
            expected_files[name] = source_digest

        asset_items = manifest.get("engineAssets", [])
        if not isinstance(asset_items, list):
            fail(f"{engine} engineAssets inventory is malformed")
        asset_hashes = manifest.get("engineAssetSha256", {})
        if not isinstance(asset_hashes, dict):
            fail(f"{engine} engineAssetSha256 inventory is malformed")
        module_asset_root = ROOT / ASSET_DIRS.get(
            engine, LIBRARY_DIRS[engine].replace("/jniLibs/arm64-v8a", "/assets")
        )
        for asset in asset_items:
            if not isinstance(asset, str) or not asset or asset.startswith("/") or ".." in Path(asset).parts:
                fail(f"{engine} manifest contains an unsafe engine asset path: {asset!r}")
            apk_asset = "assets/" + asset
            source_asset = module_asset_root / asset
            if not source_asset.is_file():
                fail(f"{engine} source engine asset is missing: {asset}")
            asset_hash = asset_hashes.get(asset, "")
            source_asset_digest = digest(source_asset.read_bytes())
            if asset_hash and asset_hash != source_asset_digest:
                fail(f"{engine} source engine asset checksum differs from its manifest: {asset}")
            previous_asset_hash = expected_assets.get(apk_asset, "")
            if previous_asset_hash and source_asset_digest != previous_asset_hash:
                fail(f"Two runtimes provide different content for the same APK asset path: {apk_asset}")
            expected_assets[apk_asset] = source_asset_digest

    with zipfile.ZipFile(apk_path) as archive:
        names = set(archive.namelist())
        dex_files = sorted(name for name in names if re.fullmatch(r"classes(?:\d+)?\.dex", name))
        if not dex_files:
            fail("APK contains no DEX bytecode; Android runtime Activities cannot be loaded.")
        dex_data = b"".join(archive.read(name) for name in dex_files)
        required_gzdoom_classes = (
            b"Lcom/msa/freedoom/Game;",
            b"Lcom/oagin/gzdoom/sdl2012/SDLActivity;",
            b"Lcom/oagin/gzdoom/sdl/NativeLib;",
        )
        for descriptor in required_gzdoom_classes:
            if descriptor not in dex_data:
                fail("APK is missing the imported GZDoom Android host class: " + descriptor.decode("ascii"))
        for symbol in (b"jk2mvmp", b"jk2mvmenu", b"jko-mp"):
            if symbol not in dex_data:
                fail("APK is missing Jedi Outcast Multiplayer routing symbol: " + symbol.decode("ascii"))

        actual_arm64 = sorted(
            name.rsplit("/", 1)[-1]
            for name in names
            if name.startswith("lib/arm64-v8a/") and name.endswith(".so")
        )
        if len(actual_arm64) != len(set(actual_arm64)):
            fail("APK contains duplicate native library basenames")
        missing_libs = sorted(set(expected_files) - set(actual_arm64))
        unexpected_libs = sorted(set(actual_arm64) - set(expected_files))
        if missing_libs:
            fail("APK is missing ARM64 runtime libraries: " + ", ".join(missing_libs))
        if unexpected_libs:
            fail("APK contains undeclared ARM64 runtime libraries: " + ", ".join(unexpected_libs))

        for name, expected_hash in expected_files.items():
            apk_name = "lib/arm64-v8a/" + name
            content = archive.read(apk_name)
            if expected_hash and digest(content) != expected_hash:
                fail(f"APK native library differs from the attested runtime: {name}")

        missing_assets = sorted(set(expected_assets) - names)
        if missing_assets:
            fail("APK is missing runtime support assets: " + ", ".join(missing_assets[:20]))
        for asset_name, expected_hash in expected_assets.items():
            if digest(archive.read(asset_name)) != expected_hash:
                fail(f"APK runtime support asset differs from the imported source: {asset_name}")
        if any(name.startswith("lib/") and name.endswith(".so") and not name.startswith("lib/arm64-v8a/") for name in names):
            fail("APK unexpectedly contains non-ARM64 native libraries")

    print(f"PASS: combined OAgin APK includes {len(expected_files)} declared ARM64 native libraries.")
    print("PASS: native library names and attested checksums match the runtime manifests.")
    print("PASS: no non-ARM64 .so payloads or undeclared native files were packaged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
