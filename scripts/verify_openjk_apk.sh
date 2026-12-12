#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APK="${1:-$ROOT/app/build/outputs/apk/debug/app-debug.apk}"
SDK_ROOT="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
[[ -s "$APK" ]] || { echo "ERROR: APK does not exist: $APK" >&2; exit 2; }
command -v unzip >/dev/null || { echo "ERROR: unzip is required." >&2; exit 2; }

python3 - "$APK" <<'PY'
import hashlib, json, pathlib, re, sys, zipfile
apk = pathlib.Path(sys.argv[1])
with zipfile.ZipFile(apk) as zf:
    names = set(zf.namelist())
    manifest_name = 'assets/openjk/oagin-openjk-runtime.json'
    if manifest_name not in names:
        raise SystemExit('ERROR: OpenJK runtime provenance asset is missing from APK.')
    data = json.loads(zf.read(manifest_name))
    required = {
        'nativeBuildCompleted': True,
        'native16kAligned': True,
        'nativeBuildAbi': 'arm64-v8a',
        'androidActivityImported': True,
        'commercialGameDataBundled': False,
    }
    for key, expected_value in required.items():
        if data.get(key) != expected_value:
            raise SystemExit(f'ERROR: APK provenance {key} expected {expected_value!r}, found {data.get(key)!r}.')
    archive_sha = data.get('sourceArchiveSha256', '')
    valid_source = data.get('sourceCommit', '').lower()
    archive_revision = data.get('sourceRevision', '')
    if not re.fullmatch(r'[0-9a-f]{40}', valid_source) and archive_revision != 'archive-sha256:' + archive_sha:
        raise SystemExit('ERROR: APK provenance has no valid source revision.')

    expected = data.get('nativeLibrariesExpected')
    packaged = data.get('nativeLibrariesPackaged')
    if not isinstance(expected, list) or not isinstance(packaged, list) or not expected:
        raise SystemExit('ERROR: APK provenance native-library inventory is missing.')
    if len(expected) != len(set(expected)) or sorted(expected) != sorted(packaged):
        raise SystemExit('ERROR: APK expected/packaged native-library inventories are invalid.')
    required_libs = {
        'libOJK2.so', 'libGL.so', 'libjagame.so', 'librdsp-vanilla.so', 'libopenjk_sp.so',
        'libjospgame.so', 'librdjosp-vanilla.so', 'libopenjo_sp.so',
        'libjampgame.so', 'libcgame.so', 'libui.so', 'librd-vanilla.so', 'libopenjk_mp.so', 'libc++_shared.so',
    }
    if set(expected) != required_libs or any(not re.fullmatch(r'lib[A-Za-z0-9_+.-]+\.so', n) for n in expected):
        raise SystemExit('ERROR: APK provenance does not list the complete Jedi Outcast/Academy SP and Jedi Academy MP ARM64 runtime.')
    apk_native = sorted(n.rsplit('/', 1)[-1] for n in names
                        if n.startswith('lib/arm64-v8a/') and n.endswith('.so'))
    if not set(expected).issubset(set(apk_native)):
        raise SystemExit('ERROR: APK is missing one or more verified OpenJK ARM64 native libraries.')
    if any(n.startswith('lib/') and n.endswith('.so') and not n.startswith('lib/arm64-v8a/') for n in names):
        raise SystemExit('ERROR: unexpected non-ARM64 native ABI was packaged.')
    # Verify HIDAPI callback names alongside file hashes: SDL creates the
    # relocated HIDDeviceManager during Activity creation, before SDL_main starts.
    openjk_sdl = zf.read('lib/arm64-v8a/libOJK2.so')
    required_hid_callbacks = (
        b'Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceRegisterCallback',
        b'Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceReleaseCallback',
        b'Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceConnected',
        b'Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceOpenPending',
        b'Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceOpenResult',
        b'Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceDisconnected',
        b'Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceInputReport',
        b'Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceFeatureReport',
    )
    missing_hid = [name.decode('ascii') for name in required_hid_callbacks if name not in openjk_sdl]
    if missing_hid:
        raise SystemExit('ERROR: APK OpenJK SDL lacks relocated HIDAPI JNI callbacks: ' + ', '.join(missing_hid))
    if b'Java_org_libsdl_app_HIDDeviceManager_' in openjk_sdl:
        raise SystemExit('ERROR: APK OpenJK SDL still uses obsolete org.libsdl.app HIDAPI JNI callbacks.')

    hashes = data.get('nativeLibrarySha256')
    if not isinstance(hashes, dict) or sorted(hashes) != sorted(expected):
        raise SystemExit('ERROR: APK SHA-256 inventory is incomplete or contains extras.')
    for library in expected:
        entry = 'lib/arm64-v8a/' + library
        digest = hashlib.sha256(zf.read(entry)).hexdigest()
        if not re.fullmatch(r'[0-9a-f]{64}', hashes.get(library, '')) or hashes[library] != digest:
            raise SystemExit('ERROR: native library SHA-256 mismatch: ' + library)

    if any(re.search(r'(^|/)base/assets[0-9]+\.pk3$', n, re.IGNORECASE) for n in names):
        raise SystemExit('ERROR: commercial Jedi game data appears to be bundled in the APK.')
    dex_names = [n for n in names if re.fullmatch(r'classes(?:[0-9]+)?\.dex', n)]
    if not dex_names:
        raise SystemExit('ERROR: APK contains no DEX bytecode.')
    dex = b''.join(zf.read(n) for n in dex_names)
    if data.get('sdlSoname') != 'libOJK2.so' or data.get('sdlLoadLibraryName') != 'OJK2':
        raise SystemExit('ERROR: OpenJK SDL SONAME/Java loader namespace mismatch.')
    if b'OJK2' not in dex:
        raise SystemExit('ERROR: OpenJK DEX does not load the unique OJK2 SDL runtime.')
    for classname in (b'Lcom/oagin/openjk/OpenJkActivity;',
                      b'Lcom/oagin/openjk/OpenJkSdlActivity;',
                      b'Lcom/oagin/openjk/OpenJkTouchControls;',
                      b'Lcom/oagin/openjk/sdl/SDLActivity;'):
        if classname not in dex:
            raise SystemExit('ERROR: required SDL/OpenJK Android DEX class is missing: ' + classname.decode())
print('PASS: APK contains Jedi Outcast SP, Jedi Academy SP/MP, SDL2 host and touchscreen class.')
print('PASS: every packaged native library matches its provenance SHA-256.')
print('PASS: no commercial Jedi PK3 game data is bundled.')
if not data.get('androidSdlHostVerified', False):
    print('PENDING: install and manually test Jedi Outcast SP, Jedi Academy SP/MP, networking, controls, audio and suspend/resume before release.')
else:
    print('PASS: device smoke-test attestation is present.')
PY

if [[ -n "$SDK_ROOT" ]]; then
  ZIPALIGN="$(python3 - "$SDK_ROOT/build-tools" <<'PYZIP'
import pathlib, re, sys
root = pathlib.Path(sys.argv[1])
choices = list(root.glob("*/zipalign")) + list(root.glob("*/zipalign.exe"))
def version(path):
    match = re.search(r"(\d+(?:\.\d+)+)", path.parent.name)
    return tuple(int(part) for part in match.group(1).split(".")) if match else (0,)
print(max(choices, key=version) if choices else "")
PYZIP
)"
else
  ZIPALIGN="$(command -v zipalign || true)"
fi
[[ -n "$ZIPALIGN" && -x "$ZIPALIGN" ]] || {
  echo "ERROR: zipalign is required for 16 KB APK alignment verification." >&2; exit 4;
}
"$ZIPALIGN" -c -P 16 4 "$APK"
echo "PASS: APK ZIP alignment verified for 16 KB page sizes."
