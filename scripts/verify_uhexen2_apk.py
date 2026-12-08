#!/usr/bin/env python3
"""Verify the uHexen2 ARM64 libraries and provenance embedded in a merged APK."""
from __future__ import annotations
import hashlib
import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'uhexen2-runtime/src/main/assets/uhexen2/oagin-uhexen2-runtime.json'
EXPECTED = ('libH2SL.so', 'libuhexen2.so')
ASSET_IN_APK = 'assets/uhexen2/oagin-uhexen2-runtime.json'


def fail(message: str) -> None:
    raise SystemExit('ERROR: ' + message)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    if len(sys.argv) != 2:
        fail('Usage: verify_uhexen2_apk.py path/to/app-debug.apk')
    apk_path = Path(sys.argv[1]).resolve()
    if not apk_path.is_file() or not MANIFEST.is_file():
        fail('APK or uHexen2 source provenance manifest is missing.')
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    if manifest.get('nativeBuildCompleted') is not True or manifest.get('nativeBuildAbi') != 'arm64-v8a':
        fail('uHexen2 manifest does not attest a completed ARM64 build.')
    if manifest.get('native16kAligned') is not True or manifest.get('androidApi29Verified') is not True:
        fail('uHexen2 manifest does not attest 16 KB alignment and Android API 29 target.')
    if tuple(sorted(manifest.get('nativeLibrariesExpected', []))) != tuple(sorted(EXPECTED)):
        fail('uHexen2 manifest expected native inventory differs from the reviewed contract.')
    if tuple(sorted(manifest.get('nativeLibrariesPackaged', []))) != tuple(sorted(EXPECTED)):
        fail('uHexen2 manifest packaged native inventory is incomplete.')
    hashes = manifest.get('nativeLibrarySha256')
    if not isinstance(hashes, dict) or set(hashes) != set(EXPECTED):
        fail('uHexen2 manifest native SHA-256 inventory is incomplete.')
    if not zipfile.is_zipfile(apk_path):
        fail('Input is not a valid APK/ZIP archive.')

    from verify_uhexen2_runtime import inspect
    readelf = shutil.which('llvm-readelf') or shutil.which('readelf')
    if not readelf:
        fail('llvm-readelf or readelf is required to inspect APK native libraries.')

    with zipfile.ZipFile(apk_path) as apk, tempfile.TemporaryDirectory(prefix='oagin-uhexen2-apk-') as temp:
        names = [entry.filename for entry in apk.infolist()]
        if len(names) != len(set(names)):
            fail('APK contains duplicate ZIP entry names.')
        actual = set(name.rsplit('/', 1)[-1] for name in names
                     if name.startswith('lib/arm64-v8a/') and name.endswith('.so'))
        missing = sorted(set(EXPECTED) - actual)
        if missing:
            fail('APK is missing uHexen2 ARM64 libraries: ' + ', '.join(missing))
        manifest_entry = apk.getinfo(ASSET_IN_APK) if ASSET_IN_APK in names else None
        if manifest_entry is None:
            fail('APK is missing the uHexen2 runtime provenance asset.')
        embedded = json.loads(apk.read(ASSET_IN_APK).decode('utf-8'))
        if embedded != manifest:
            fail('APK uHexen2 provenance asset differs from the build attestation.')

        inventory = set(EXPECTED)
        for name in EXPECTED:
            data = apk.read('lib/arm64-v8a/' + name)
            if digest(data) != hashes.get(name):
                fail('APK checksum differs from uHexen2 build attestation: ' + name)
            extracted = Path(temp) / name
            extracted.write_bytes(data)
            problems = inspect(extracted, readelf, inventory)
            if problems:
                fail(name + ' in APK failed ELF validation: ' + '; '.join(problems))

    print('PASS: APK includes uHexen2 SDL alias libH2SL.so and engine libuhexen2.so.')
    print('PASS: embedded provenance, SHA-256, AArch64 ELF, SONAME and DT_NEEDED checks match.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
