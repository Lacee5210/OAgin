#!/usr/bin/env python3
"""Verify Chocolate Doom's attested ARM64 libraries are present unchanged in an APK."""
from __future__ import annotations
import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = 'assets/chocolate/oagin-chocolate-doom-runtime.json'
LIBRARY_PREFIX = 'lib/arm64-v8a/'


def verify_apk(apk: Path, manifest_file: Path) -> list[str]:
    issues: list[str] = []
    try:
        manifest = json.loads(manifest_file.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as exc:
        return [f'cannot read native provenance manifest: {exc}']
    if not manifest.get('nativeBuildCompleted'):
        issues.append('nativeBuildCompleted is not true')
    if manifest.get('nativeBuildAbi') != 'arm64-v8a':
        issues.append('nativeBuildAbi is not arm64-v8a')
    if not manifest.get('native16kAligned'):
        issues.append('native16kAligned is not true')
    if manifest.get('nativeBuildMethod') != 'oagin-cmake-android-ndk':
        issues.append('nativeBuildMethod is not the reviewed OAgin NDK pipeline')
    expected = manifest.get('nativeLibrariesExpected')
    packaged = manifest.get('nativeLibrariesPackaged')
    hashes = manifest.get('nativeLibrarySha256')
    if not isinstance(expected, list) or not expected:
        issues.append('nativeLibrariesExpected is missing')
        expected = []
    if packaged != expected:
        issues.append('nativeLibrariesPackaged does not match the expected inventory')
    if not isinstance(hashes, dict) or set(hashes) != set(expected):
        issues.append('nativeLibrarySha256 does not match the expected inventory')
        hashes = {}
    try:
        with zipfile.ZipFile(apk) as archive:
            bad = archive.testzip()
            if bad:
                issues.append(f'APK ZIP CRC check failed at {bad}')
            names = archive.namelist()
            if names.count(MANIFEST_PATH) != 1:
                issues.append(f'APK must contain exactly one {MANIFEST_PATH}')
            elif archive.read(MANIFEST_PATH) != manifest_file.read_bytes():
                issues.append('APK runtime manifest differs from the source attestation')
            for name in expected:
                path = LIBRARY_PREFIX + name
                if names.count(path) != 1:
                    issues.append(f'APK must contain exactly one {path}')
                    continue
                digest = hashlib.sha256(archive.read(path)).hexdigest()
                if digest.lower() != str(hashes.get(name, '')).lower():
                    issues.append(f'APK native hash mismatch for {name}')
            if any(name.endswith('/libSDL2.so') for name in names):
                issues.append('generic libSDL2.so leaked into APK; Chocolate Doom must use libCDSL.so')
            if not any(name.startswith('classes') and name.endswith('.dex') for name in names):
                issues.append('APK contains no DEX bytecode')
    except (OSError, zipfile.BadZipFile, KeyError) as exc:
        issues.append(f'cannot read APK: {exc}')
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apk', type=Path)
    parser.add_argument('--manifest', type=Path, default=ROOT / 'chocolate-doom-runtime/src/main/assets/chocolate/oagin-chocolate-doom-runtime.json')
    args = parser.parse_args()
    issues = verify_apk(args.apk, args.manifest)
    if issues:
        for issue in issues:
            print('FAIL: ' + issue)
        return 1
    print('PASS: APK contains the exact, attested Chocolate Doom arm64-v8a native libraries and runtime manifest.')
    print('PASS: libCDSL.so is packaged; no generic libSDL2.so collision is present.')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
