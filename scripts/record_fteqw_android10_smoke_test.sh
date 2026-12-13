#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
MANIFEST="$ROOT/fteqw-runtime/src/main/assets/fte/oagin-fteqw-runtime.json"
if [[ "${1:-}" != "--confirm-after-successful-api29-device-test" ]]; then
  cat >&2 <<'MSG'
This script records a completed Android 10 (API 29) device/emulator test. It does not perform the test.
Before confirming, build/install the APK on API 29 and verify:
  1. OAgin launches the internal FTENativeActivity without a null-JNI crash.
  2. Quake or Quake II starts from a complete original data directory.
  3. A Quake I mission pack / Quake II expansion loads with its base game files.
  4. A PK3/PAK add-on loads, and touch + hardware input work.
  5. Pause/resume, orientation, hardware Back and return to OAgin work.
  6. Save/load works after force-stop and relaunch of the same profile.
Then rerun with:
  scripts/record_fteqw_android10_smoke_test.sh --confirm-after-successful-api29-device-test
MSG
  exit 2
fi
[[ -s "$MANIFEST" ]] || { echo "FTEQW provenance manifest is missing; import and build the runtime first." >&2; exit 3; }
python3 - "$MANIFEST" <<'PY'
import json, pathlib, sys
p = pathlib.Path(sys.argv[1])
data = json.loads(p.read_text())
if data.get('nativeBuildCompleted') is not True or data.get('nativeBuildAbi') != 'arm64-v8a':
    raise SystemExit('Native build is not verified; run scripts/build_fteqw_native.sh first.')
if data.get('native16kAligned') is not True:
    raise SystemExit('16 KB ELF alignment has not been verified.')
if data.get('nativeLibrariesPackaged') != ['libftedroid.so']:
    raise SystemExit('The verified ARM64 native library inventory is incomplete.')
if not isinstance(data.get('engineAssetSha256'), dict) or len(data['engineAssetSha256']) != 10:
    raise SystemExit('FTEQW engine asset checksums are incomplete.')
data['androidApi29Verified'] = True
p.write_text(json.dumps(data, indent=2) + '\n')
PY
echo "Recorded Android 10 (API 29) smoke-test confirmation. Rebuild/reinstall the APK so the updated manifest is packaged."
