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
        'libjampgame.so', 'libcgame.so', 'libui.so', 'librd-vanilla.so', 'libopenjk_mp.so',
        'libjk2mpgame_arm64.so', 'libcgame_arm64.so', 'libui_arm64.so',
        'libjk2mvmenu_arm64.so', 'libjk2mvmp.so', 'libc++_shared.so',
    }
    if set(expected) != required_libs or any(not re.fullmatch(r'lib[A-Za-z0-9_+.-]+\.so', n) for n in expected):
        raise SystemExit('ERROR: APK provenance does not list the complete Jedi Outcast/Academy SP and Jedi Academy MP ARM64 runtime.')
    apk_native = sorted(n.rsplit('/', 1)[-1] for n in names
                        if n.startswith('lib/arm64-v8a/') and n.endswith('.so'))
    if not set(expected).issubset(set(apk_native)):
        raise SystemExit('ERROR: APK is missing one or more verified OpenJK ARM64 native libraries.')
    if any(n.startswith('lib/') and n.endswith('.so') and not n.startswith('lib/arm64-v8a/') for n in names):
        raise SystemExit('ERROR: unexpected non-ARM64 native ABI was packaged.')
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
    lock_entry = 'assets/openjk/jk2mv-source-lock.json'
    if lock_entry not in names:
        raise SystemExit('ERROR: APK is missing the pinned JK2MV/MVSDK source lock.')
    lock = json.loads(zf.read(lock_entry))
    jk2mv_lock = lock.get('jk2mv', {})
    mvsdk_lock = lock.get('mvsdk', {})
    if (jk2mv_lock.get('commit') != data.get('jk2mvSourceCommit')
            or mvsdk_lock.get('commit') != data.get('mvsdkSourceCommit')):
        raise SystemExit('ERROR: JK2MV/MVSDK source commits do not match the packaged lock file.')
    if jk2mv_lock.get('repository') != 'https://github.com/mvdevs/jk2mv.git':
        raise SystemExit('ERROR: unexpected JK2MV upstream repository in the source lock.')
    if mvsdk_lock.get('repository') != 'https://github.com/mvdevs/mvsdk.git':
        raise SystemExit('ERROR: unexpected MVSDK upstream repository in the source lock.')
    if data.get('jk2mvAssetsStagedFileName') != 'assetsmv.pk3':
        raise SystemExit('ERROR: JK2MV profile staging must use the exact assetsmv.pk3 basename.')
    if data.get('jk2mvAssetsBuilt') is not True:
        raise SystemExit('ERROR: APK provenance does not attest the generated JK2MV menu PK3.')
    asset_name = data.get('jk2mvAssetsFileName', '')
    asset_entry = 'assets/jk2mv/base/' + asset_name
    if (asset_name != 'oagin-jk2mv-assetsmv-7d6014-4c7c46.pk3'
            or data.get('jk2mvAssetsStagedFileName') != 'assetsmv.pk3'
            or asset_entry not in names):
        raise SystemExit('ERROR: APK does not contain the expected pinned JK2MV menu/compatibility PK3 or staged filename attestation.')
    asset_bytes = zf.read(asset_entry)
    if len(asset_bytes) != data.get('jk2mvAssetsSize') or hashlib.sha256(asset_bytes).hexdigest() != data.get('jk2mvAssetsSha256'):
        raise SystemExit('ERROR: JK2MV menu/compatibility PK3 does not match the attested SHA-256/size.')
    try:
        import io
        with zipfile.ZipFile(io.BytesIO(asset_bytes)) as addon:
            if addon.testzip() is not None or not addon.namelist():
                raise SystemExit('ERROR: JK2MV menu/compatibility PK3 failed ZIP integrity verification.')
    except zipfile.BadZipFile as exc:
        raise SystemExit('ERROR: JK2MV add-on asset is not a valid PK3: ' + str(exc))
    dex_names = [n for n in names if re.fullmatch(r'classes(?:[0-9]+)?\.dex', n)]
    if not dex_names:
        raise SystemExit('ERROR: APK contains no DEX bytecode.')
    dex = b''.join(zf.read(n) for n in dex_names)
    if data.get('sdlSoname') != 'libOJK2.so' or data.get('sdlLoadLibraryName') != 'OJK2':
        raise SystemExit('ERROR: OpenJK SDL SONAME/Java loader namespace mismatch.')
    if b'OJK2' not in dex:
        raise SystemExit('ERROR: OpenJK DEX does not load the unique OJK2 SDL runtime.')
    if b'jk2mpgame_arm64' not in dex or b'jk2mvmp' not in dex:
        raise SystemExit('ERROR: OpenJK DEX does not contain the dedicated JK2MV multiplayer library load plan.')
    for classname in (b'Lcom/oagin/openjk/OpenJkActivity;',
                      b'Lcom/oagin/openjk/OpenJkSdlActivity;',
                      b'Lcom/oagin/openjk/OpenJkTouchControls;',
                      b'Lcom/oagin/openjk/sdl/SDLActivity;'):
        if classname not in dex:
            raise SystemExit('ERROR: required SDL/OpenJK Android DEX class is missing: ' + classname.decode())
print('PASS: APK contains Jedi Outcast SP/MP, Jedi Academy SP/MP, SDL2 host and touchscreen class.')
print('PASS: pinned JK2MV/MVSDK commits and menu/compatibility PK3 match APK provenance.')
print('PASS: every packaged native library matches its provenance SHA-256.')
print('PASS: no commercial Jedi PK3 game data is bundled.')
if not data.get('androidSdlHostVerified', False):
    print('PENDING: install and manually test Jedi Outcast SP, Jedi Academy SP/MP, networking, controls, audio and suspend/resume before release.')
else:
    print('PASS: device smoke-test attestation is present.')
PY

# OAgin 0.5.47 regression gate: the relocated Java HIDDeviceManager methods must resolve from libOJK2.so.
# Verify that the relocated Java HIDDeviceManager methods have real exports in libOJK2.so.
# Source-level patching alone is insufficient: this checks the actual packaged ELF.
NDK_ROOT="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-$SDK_ROOT/ndk/28.2.13676358}}"
READELF=""
if [[ -n "$NDK_ROOT" && -f "$NDK_ROOT/source.properties" ]]; then
  # Use the shared resolver so the APK verifier works with Linux, macOS and Windows NDK hosts.
  # shellcheck source=scripts/android_ndk_host.sh
  source "$ROOT/scripts/android_ndk_host.sh"
  oagin_ndk_init "$NDK_ROOT"
  READELF="$OAGIN_NDK_READELF"
else
  READELF="$(command -v llvm-readelf || true)"
fi
[[ -n "$READELF" && -x "$READELF" ]] || {
  echo "ERROR: llvm-readelf is required to verify OpenJK HID JNI exports." >&2; exit 5;
}
TMP_NATIVE_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_NATIVE_DIR"' EXIT
unzip -p "$APK" lib/arm64-v8a/libOJK2.so > "$TMP_NATIVE_DIR/libOJK2.so"
SYMBOL_TABLE="$("$READELF" --dyn-syms --wide "$TMP_NATIVE_DIR/libOJK2.so")"
for symbol in \
  Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceRegisterCallback \
  Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceReleaseCallback; do
  if ! awk -v expected="$symbol" '
      $4 == "FUNC" && $5 == "GLOBAL" && $6 == "DEFAULT" && $8 == expected { found = 1 }
      END { exit !found }
    ' <<< "$SYMBOL_TABLE"; then
    echo "ERROR: libOJK2.so does not export the required relocated JNI symbol: $symbol" >&2
    exit 6
  fi
  echo "PASS: libOJK2.so exports $symbol"
done
if awk '
    $4 == "FUNC" && $5 == "GLOBAL" && $6 == "DEFAULT" &&
    $8 ~ /^Java_org_libsdl_app_HIDDeviceManager_HIDDevice(Register|Release)Callback$/ { stale = 1 }
    END { exit !stale }
  ' <<< "$SYMBOL_TABLE"; then
  echo "ERROR: libOJK2.so still exports stale org.libsdl.app HID JNI symbols." >&2
  exit 7
fi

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
