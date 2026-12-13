#!/usr/bin/env python3
"""Verify Serious Sam native libraries and provenance in a merged OAgin APK."""
from __future__ import annotations
import hashlib
import json
import sys
import zipfile
from pathlib import Path

EXPECTED = {"libSeriousSamOagin.so", "libc++_shared.so"}
MANIFEST_PATH = "assets/serioussam/oagin-serioussam-runtime.json"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: verify_serioussam_apk.py path/to/app.apk", file=sys.stderr)
        return 2
    apk = Path(sys.argv[1])
    if not apk.is_file():
        print(f"ERROR: APK does not exist: {apk}", file=sys.stderr)
        return 2
    try:
        with zipfile.ZipFile(apk) as archive:
            names = set(archive.namelist())
            prefix = "lib/arm64-v8a/"
            actual = {name[len(prefix):] for name in names if name.startswith(prefix) and name.endswith(".so")}
            if not EXPECTED.issubset(actual):
                raise ValueError(f"APK is missing Serious Sam ARM64 libraries: {sorted(EXPECTED - actual)}")
            manifest = json.loads(archive.read(MANIFEST_PATH).decode("utf-8"))
            if manifest.get("nativeBuildCompleted") is not True or manifest.get("native16kAligned") is not True:
                raise ValueError("APK embeds a Serious Sam runtime manifest that is not fully attested.")
            if manifest.get("commercialGameDataBundled") is not False:
                raise ValueError("Commercial GRO game data must not be bundled in the APK.")
            hashes = manifest.get("nativeLibrarySha256", {})
            for name in EXPECTED:
                data = archive.read(prefix + name)
                if sha256(data).lower() != str(hashes.get(name, "")).lower():
                    raise ValueError(f"APK native library hash does not match provenance: {name}")
            forbidden = [name for name in names if name.lower().endswith((".gro", ".jks", ".keystore"))]
            if forbidden:
                raise ValueError("APK contains proprietary game archives or signing material: " + ", ".join(forbidden[:8]))
    except (OSError, zipfile.BadZipFile, KeyError, ValueError, json.JSONDecodeError) as exc:
        print(f"FAIL Serious Sam APK verification: {exc}", file=sys.stderr)
        return 1
    print("PASS Serious Sam APK: ARM64 libraries, manifest hashes and no commercial GRO/signing material")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
