#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APK="${1:-$ROOT/app/build/outputs/apk/debug/app-debug.apk}"
[[ -f "$APK" ]] || { echo "OAgin APK not found: $APK" >&2; exit 2; }
python3 - "$APK" <<'PY'
import hashlib, json, re, sys, zipfile
from pathlib import Path

apk_path = Path(sys.argv[1])
asset_name = 'assets/xash/oagin-xash3d-runtime.json'
with zipfile.ZipFile(apk_path) as apk:
    names = set(apk.namelist())
    if asset_name not in names:
        raise SystemExit('Xash3D provenance manifest is missing from the OAgin APK.')
    manifest = json.loads(apk.read(asset_name).decode('utf-8'))
    if manifest.get('schemaVersion') != 2 or not manifest.get('nativeBuildCompleted'):
        raise SystemExit('Xash3D provenance schema/build status is invalid.')
    if manifest.get('nativeBuildAbi') != 'arm64-v8a' or manifest.get('native16kAligned') is not True:
        raise SystemExit('Xash3D provenance does not attest an ARM64 16 KB-aligned build.')
    descriptor_activity = b'Lsu/xash/engine/XashActivity;'
    descriptor_sdl = b'Lorg/libsdl/app/SDLActivity;'
    dex_files = [n for n in names if re.fullmatch(r'classes(\d*)\.dex', n)]
    if not dex_files:
        raise SystemExit('No DEX file was found in the OAgin APK.')
    dex_data = b''.join(apk.read(n) for n in dex_files)
    if descriptor_activity not in dex_data or descriptor_sdl not in dex_data:
        raise SystemExit('OAgin XashActivity or SDLActivity class is missing from DEX.')

    apk_native = sorted(n.rsplit('/', 1)[-1] for n in names if n.startswith('lib/arm64-v8a/') and n.endswith('.so'))
    expected = sorted(manifest.get('nativeLibrariesExpected', []))
    attested = sorted(manifest.get('nativeLibrariesPackaged', []))
    # This is one engine module inside a combined APK. The global OAgin APK verifier
    # checks the exact eleven-engine inventory; this verifier checks only that every
    # Xash3D library declared by its own provenance is present in that global inventory.
    if not expected or len(expected) != len(set(expected)) or expected != attested or not set(expected).issubset(set(apk_native)):
        raise SystemExit('APK is missing one or more Xash3D libraries declared by the verified provenance.')
    if not {'libXSH2.so', 'libxash.so'}.issubset(expected):
        raise SystemExit('Xash3D provenance is missing required libXSH2.so or libxash.so.')
    hashes = manifest.get('nativeLibrarySha256')
    if not isinstance(hashes, dict) or sorted(hashes) != expected:
        raise SystemExit('Xash3D provenance SHA-256 inventory is incomplete.')
    for library in expected:
        entry = 'lib/arm64-v8a/' + library
        actual = hashlib.sha256(apk.read(entry)).hexdigest()
        expected_hash = hashes.get(library, '')
        if not re.fullmatch(r'[0-9a-f]{64}', expected_hash) or actual != expected_hash:
            raise SystemExit('APK native-library SHA-256 mismatch: ' + library)

    suspicious_data = [n for n in names if re.search(r'(^|/)(valve|gearbox|bshift)/pak[0-9]+\.pak$', n, re.I)]
    if suspicious_data or manifest.get('commercialGameDataBundled') is not False:
        raise SystemExit('Commercial GoldSrc game data must not be bundled in OAgin.')

print('PASS OAgin APK contains XashActivity and SDLActivity DEX classes.')
print('PASS APK ARM64 library inventory and SHA-256 hashes match provenance.')
print('PASS commercial GoldSrc game data is not bundled.')
PY
