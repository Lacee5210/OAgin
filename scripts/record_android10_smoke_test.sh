#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MANIFEST="$ROOT/gzdoom-runtime/src/main/assets/oagin-gzdoom-runtime.json"
if [[ "${1:-}" != "--confirm-after-successful-api29-device-test" ]]; then
  cat >&2 <<'MSG'
This script only records a completed Android 10 (API 29) test; it does not perform the test.
First build/install OAgin on a real Android 10 device or API-29 emulator and verify:
  1. app launch and SDL Game activity startup
  2. loading one IWAD without mods
  3. loading a PK3 mod and a DEH/BEX patch
  4. touch, hardware back, pause/resume and returning to OAgin
  5. save a game, force-stop OAgin, relaunch the same profile and load the save
Then rerun with:
  scripts/record_android10_smoke_test.sh --confirm-after-successful-api29-device-test
MSG
  exit 2
fi
[[ -s "$MANIFEST" ]] || { echo "ERROR: runtime provenance manifest is missing; import and build the upstream runtime first." >&2; exit 3; }
python3 - "$MANIFEST" <<'PY'
import json, pathlib, sys
p = pathlib.Path(sys.argv[1])
data = json.loads(p.read_text())
if not data.get("nativeBuildCompleted"):
    raise SystemExit("ERROR: native build is not marked complete; run scripts/build_gzdoom_native.sh first.")
if data.get("native16kAligned") is not True:
    raise SystemExit("ERROR: native 16 KB ELF alignment is not verified; fix it before recording device compatibility.")
if not isinstance(data.get("engineAssetSha256"), dict) or len(data["engineAssetSha256"]) != 6:
    raise SystemExit("ERROR: engine resource checksum manifest is incomplete; re-import the runtime.")
data["androidApi29Verified"] = True
p.write_text(json.dumps(data, indent=2) + "\n")
PY
echo "Recorded Android 10 (API 29) smoke-test confirmation. Rebuild and reinstall the APK so the updated manifest is packaged."
