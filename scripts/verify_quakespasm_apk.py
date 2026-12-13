#!/usr/bin/env python3
"""Verify QuakeSpasm native libraries and provenance embedded in a merged OAgin APK."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "quakespasm-runtime/src/main/assets/quakespasm/oagin-quakespasm-runtime.json"
LIB_DIR = ROOT / "quakespasm-runtime/src/main/jniLibs/arm64-v8a"
EXPECTED = ("libQS2S.so", "libquakespasm.so")
ASSET = "assets/quakespasm/oagin-quakespasm-runtime.json"


def fail(message: str) -> None:
    raise SystemExit("ERROR: " + message)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    parser.add_argument("--readelf", required=True)
    args = parser.parse_args()
    apk_path = args.apk.resolve()
    if not apk_path.is_file() or not MANIFEST.is_file():
        fail("APK or QuakeSpasm source manifest is missing.")
    if not zipfile.is_zipfile(apk_path):
        fail("Input is not a valid APK/ZIP archive.")

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if manifest.get("nativeBuildCompleted") is not True:
        fail("QuakeSpasm manifest does not attest nativeBuildCompleted=true.")
    if manifest.get("nativeBuildAbi") != "arm64-v8a" or manifest.get("native16kAligned") is not True:
        fail("QuakeSpasm manifest does not attest ARM64 and 16 KB ELF alignment.")
    if manifest.get("androidApi29BuildVerified") is not True:
        fail("QuakeSpasm manifest does not attest the Android API 29+ build.")
    if manifest.get("gl4esSourceVerified") is not True or manifest.get("gl4esContextInitVerified") is not True:
        fail("QuakeSpasm manifest does not attest its pinned GL4ES source and context initialization.")
    commit = manifest.get("gl4esCommit", "")
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        fail("QuakeSpasm manifest has no reviewed full GL4ES commit SHA.")
    if tuple(sorted(manifest.get("nativeLibrariesExpected", []))) != tuple(sorted(EXPECTED)):
        fail("QuakeSpasm manifest expected native inventory differs from the reviewed contract.")
    if tuple(sorted(manifest.get("nativeLibrariesPackaged", []))) != tuple(sorted(EXPECTED)):
        fail("QuakeSpasm manifest packaged native inventory is incomplete.")
    hashes = manifest.get("nativeLibrarySha256")
    if not isinstance(hashes, dict) or set(hashes) != set(EXPECTED):
        fail("QuakeSpasm manifest SHA-256 inventory is incomplete.")
    if not LIB_DIR.is_dir():
        fail("QuakeSpasm source native library directory is missing.")

    with zipfile.ZipFile(apk_path) as apk:
        entries = apk.infolist()
        names = [entry.filename for entry in entries]
        if len(names) != len(set(names)):
            fail("APK contains duplicate ZIP entry names.")
        if ASSET not in names:
            fail("APK is missing the QuakeSpasm runtime provenance asset.")
        embedded = json.loads(apk.read(ASSET).decode("utf-8"))
        if embedded != manifest:
            fail("Embedded QuakeSpasm provenance differs from the attested source manifest.")
        apk_lib_names = {
            name.rsplit("/", 1)[-1] for name in names
            if name.startswith("lib/arm64-v8a/") and name.endswith(".so")
        }
        missing = sorted(set(EXPECTED) - apk_lib_names)
        if missing:
            fail("APK is missing QuakeSpasm ARM64 libraries: " + ", ".join(missing))

        with tempfile.TemporaryDirectory(prefix="oagin-quakespasm-apk-") as temp:
            extracted = Path(temp)
            for name in EXPECTED:
                data = apk.read("lib/arm64-v8a/" + name)
                expected_hash = hashes.get(name, "")
                if not isinstance(expected_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_hash):
                    fail("Invalid manifest SHA-256 for " + name)
                if sha256(data) != expected_hash:
                    fail("APK library differs from the QuakeSpasm attestation: " + name)
                source = LIB_DIR / name
                if not source.is_file() or sha256(source.read_bytes()) != expected_hash:
                    fail("Workspace library differs from the QuakeSpasm attestation: " + name)
                (extracted / name).write_bytes(data)

            result = subprocess.run([
                sys.executable, str(ROOT / "scripts/verify_quakespasm_native.py"),
                "--directory", str(extracted), "--readelf", args.readelf,
            ], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if result.returncode != 0:
                fail("Extracted APK native libraries failed ELF verification: " + result.stdout.strip())

        dex_blobs = [apk.read(name) for name in names if re.fullmatch(r"classes(?:[0-9]+)?\.dex", name)]
        if not dex_blobs:
            fail("APK contains no DEX bytecode.")
        required_classes = (
            b"com/oagin/quakespasm/QuakeSpasmActivity",
            b"com/oagin/quakespasm/sdl/SDLActivity",
        )
        all_dex = b"\n".join(dex_blobs)
        for class_name in required_classes:
            if class_name not in all_dex:
                fail("APK DEX is missing QuakeSpasm Activity class: " + class_name.decode("ascii"))

    print("PASS: APK contains libQS2S.so and libquakespasm.so with matching embedded provenance.")
    print("PASS: extracted APK ELF files pass AArch64, SONAME, DT_NEEDED and 16 KB checks.")
    print("PASS: QuakeSpasm Activity and relocated SDL Java classes are present in DEX.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
