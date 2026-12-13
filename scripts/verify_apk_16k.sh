#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 || ! -s "$1" ]]; then
  echo "Usage: $0 path/to/OAgin.apk" >&2
  exit 2
fi
APK="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SDK_ROOT="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
if [[ -z "$SDK_ROOT" || ! -d "$SDK_ROOT/build-tools" ]]; then
  echo "ERROR: Set ANDROID_SDK_ROOT (or ANDROID_HOME) to an installed Android SDK." >&2
  exit 3
fi

ZIPALIGN="${ZIPALIGN:-}"
if [[ -z "$ZIPALIGN" ]]; then
  ZIPALIGN="$(python3 - "$SDK_ROOT/build-tools" <<'PY'
import pathlib, re, sys
root = pathlib.Path(sys.argv[1])
choices = list(root.glob("*/zipalign")) + list(root.glob("*/zipalign.exe"))
def version(path):
    match = re.search(r"(\d+(?:\.\d+)+)", str(path.parent.name))
    return tuple(int(part) for part in match.group(1).split(".")) if match else (0,)
print(max(choices, key=version) if choices else "")
PY
)"
fi
if [[ -z "$ZIPALIGN" || ! -x "$ZIPALIGN" ]]; then
  echo "ERROR: Could not find an executable zipalign under $SDK_ROOT/build-tools." >&2
  exit 4
fi

python3 - "$APK" "$ROOT" <<'PY'
import json, pathlib, sys, zipfile
apk = sys.argv[1]
project = pathlib.Path(sys.argv[2]).resolve()
libdir = project / "gzdoom-runtime/src/main/jniLibs/arm64-v8a"
packaged = sorted(path.name for path in libdir.glob("*.so") if path.is_file())
if not packaged:
    print("ERROR: no verified ARM64 native libraries exist in the runtime module.", file=sys.stderr)
    raise SystemExit(5)
required = {"libhidapi.so", "libsaffal.so", "libopenal.so", "libzmusic_uz.so", "libtouchcontrols.so", "libGZDM.so", "libuzdoom.so"}
if not required.issubset(set(packaged)):
    print("ERROR: native build output is missing a required SDL/Game Activity library.", file=sys.stderr)
    raise SystemExit(5)
with zipfile.ZipFile(apk) as archive:
    names = set(archive.namelist())
    manifest_name = "assets/oagin-gzdoom-runtime.json"
    if manifest_name not in names:
        print("ERROR: APK is missing runtime provenance manifest.", file=sys.stderr)
        raise SystemExit(5)
    manifest = json.loads(archive.read(manifest_name))
    if manifest.get("nativeBuildCompleted") is not True or manifest.get("native16kAligned") is not True:
        print("ERROR: APK manifest does not record a successful native build and 16 KB ELF verification.", file=sys.stderr)
        raise SystemExit(5)
    if manifest.get("nativeBuildAbi") != "arm64-v8a":
        print("ERROR: APK manifest does not identify the verified arm64-v8a build ABI.", file=sys.stderr)
        raise SystemExit(5)
    if manifest.get("nativeBuildMethod") not in {"upstream-prebuilt-imported", "oagin-ndk-r27"}:
        print("ERROR: APK manifest has no recognized native build/import provenance.", file=sys.stderr)
        raise SystemExit(5)
    recorded = manifest.get("nativeLibrariesPackaged")
    if not isinstance(recorded, list) or sorted(recorded) != packaged:
        print("ERROR: APK build manifest does not match the complete verified native library set.", file=sys.stderr)
        raise SystemExit(5)
    required_assets = {
        "assets/uzdoom.pk3", "assets/uzdoom_game_support.pk3", "assets/lights.pk3",
        "assets/brightmaps.pk3", "assets/game_widescreen_gfx.pk3", "assets/gzdoom.sf2",
    }
    required_entries = {f"lib/arm64-v8a/{name}" for name in packaged} | required_assets | {manifest_name}
    missing = sorted(required_entries - names)
if missing:
    print("ERROR: APK is missing required GZDoom runtime entries:", file=sys.stderr)
    for item in missing:
        print("  " + item, file=sys.stderr)
    raise SystemExit(5)
print(f"OK: APK contains all {len(packaged)} verified GZDoom ARM64 libraries and engine support assets.")
PY
"$ZIPALIGN" -v -c -P 16 4 "$APK"
echo "OK: APK ZIP entries meet 16 KB native-library alignment requirements."
