#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 || ! -s "$1" ]]; then
  echo "Usage: $0 path/to/OAgin.apk" >&2
  exit 2
fi
APK="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
SDK_ROOT="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
[[ -n "$SDK_ROOT" && -d "$SDK_ROOT/build-tools" ]] || { echo "Set ANDROID_SDK_ROOT to an installed Android SDK." >&2; exit 3; }
ZIPALIGN="${ZIPALIGN:-}"
if [[ -z "$ZIPALIGN" ]]; then
  ZIPALIGN="$(python3 - "$SDK_ROOT/build-tools" <<'PY'
import pathlib, re, sys
choices = list(pathlib.Path(sys.argv[1]).glob('*/zipalign')) + list(pathlib.Path(sys.argv[1]).glob('*/zipalign.exe'))
def version(path):
    match = re.search(r'(\d+(?:\.\d+)+)', path.parent.name)
    return tuple(map(int, match.group(1).split('.'))) if match else (0,)
print(max(choices, key=version) if choices else '')
PY
)"
fi
[[ -n "$ZIPALIGN" && -x "$ZIPALIGN" ]] || { echo "Could not find zipalign." >&2; exit 4; }

python3 - "$APK" "$ROOT" <<'PY'
from pathlib import Path
import hashlib, json, sys, zipfile
apk, root = Path(sys.argv[1]), Path(sys.argv[2])
module = root / 'fteqw-runtime/src/main'
lib = module / 'jniLibs/arm64-v8a/libftedroid.so'
manifest_path = module / 'assets/fte/oagin-fteqw-runtime.json'
if not lib.is_file() or not manifest_path.is_file():
    raise SystemExit('FTEQW native output or provenance manifest is missing from the source tree.')
manifest = json.loads(manifest_path.read_text())
if manifest.get('nativeBuildCompleted') is not True or manifest.get('native16kAligned') is not True:
    raise SystemExit('Source provenance does not mark a verified native build and 16 KB ELF alignment.')
if manifest.get('nativeBuildAbi') != 'arm64-v8a' or manifest.get('nativeLibrariesPackaged') != ['libftedroid.so']:
    raise SystemExit('Source provenance does not identify exactly libftedroid.so for arm64-v8a.')
if hashlib.sha256((root / 'third_party/sources/fteqw-master.zip').read_bytes()).hexdigest() != manifest.get('sourceArchiveSha256'):
    raise SystemExit('Retained upstream source archive hash differs from provenance.')
required_assets = set(manifest.get('engineAssets', []))
if len(required_assets) != 10 or required_assets != set(manifest.get('engineAssetSha256', {})):
    raise SystemExit('Provenance must list exactly ten checksummed FTEQW support assets.')
with zipfile.ZipFile(apk) as archive:
    names = set(archive.namelist())
    native_entry = 'lib/arm64-v8a/libftedroid.so'
    manifest_entry = 'assets/fte/oagin-fteqw-runtime.json'
    expected = {f'assets/{asset}' for asset in required_assets} | {native_entry, manifest_entry}
    missing = sorted(expected - names)
    if missing:
        raise SystemExit('APK is missing entries: ' + ', '.join(missing))
    apk_manifest = json.loads(archive.read(manifest_entry))
    if apk_manifest.get('sourceArchiveSha256') != manifest.get('sourceArchiveSha256'):
        raise SystemExit('APK source archive provenance differs from the verified source tree.')
    if set(apk_manifest.get('engineAssets', [])) != required_assets:
        raise SystemExit('APK FTEQW asset inventory differs from source provenance.')
    for key in ('nativeBuildCompleted', 'native16kAligned'):
        if apk_manifest.get(key) is not True:
            raise SystemExit(f'APK manifest does not confirm {key}.')
    if apk_manifest.get('nativeBuildAbi') != 'arm64-v8a':
        raise SystemExit('APK manifest ABI is not arm64-v8a.')
    if apk_manifest.get('nativeBuildMethod') != 'oagin-cmake-ndk-r27':
        raise SystemExit('APK manifest does not record the verified OAgin CMake/NDK build.')
    if apk_manifest.get('nativeLibrariesPackaged') != ['libftedroid.so']:
        raise SystemExit('APK manifest native library inventory is incomplete.')
    if archive.read(native_entry) != lib.read_bytes():
        raise SystemExit('APK libftedroid.so differs from the verified module output.')
    for asset in required_assets:
        actual = hashlib.sha256(archive.read('assets/' + asset)).hexdigest()
        if actual != manifest.get('engineAssetSha256', {}).get(asset):
            raise SystemExit(f'APK engine asset checksum mismatch: {asset}')
print('OK: APK includes the recorded FTEQW runtime, support assets and ARM64 native library.')
PY

"$ZIPALIGN" -v -c -P 16 4 "$APK"
echo "OK: APK passed 16 KB native-library ZIP alignment verification."
