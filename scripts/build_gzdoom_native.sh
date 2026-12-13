#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE="${OAGIN_GZDOOM_SOURCE:-$ROOT/third_party/GZDoom-Android-2026}"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"

if [[ ! -d "$SOURCE/.git" ]]; then
  echo "ERROR: Upstream source is not imported. Run scripts/import_gzdoom_runtime.sh first." >&2
  exit 2
fi
if [[ -z "$NDK" || ! -d "$NDK" ]]; then
  echo "ERROR: Set ANDROID_NDK_HOME to Android NDK r27 (or ANDROID_NDK_ROOT)." >&2
  exit 3
fi
if [[ ! -x "$SOURCE/build_native.sh" ]]; then
  echo "ERROR: Upstream build_native.sh is missing or not executable." >&2
  exit 4
fi
NDK_REVISION="$(awk -F= '/^Pkg.Revision[[:space:]]*=/ { gsub(/[[:space:]]/, "", $2); print $2; exit }' "$NDK/source.properties" 2>/dev/null || true)"
if [[ "$NDK_REVISION" != 27.* ]]; then
  echo "ERROR: This upstream build is pinned to NDK r27; detected '${NDK_REVISION:-unknown}' at $NDK." >&2
  exit 5
fi

MANIFEST="$ROOT/gzdoom-runtime/src/main/assets/oagin-gzdoom-runtime.json"
if [[ -s "$MANIFEST" ]]; then
  python3 - "$MANIFEST" <<'PYINVALIDATE'
import json, pathlib, sys
p = pathlib.Path(sys.argv[1]); data = json.loads(p.read_text())
data["nativeBuildCompleted"] = False
data["native16kAligned"] = False
data["nativeBuildAbi"] = ""
data["nativeLibrariesPackaged"] = []
data["androidApi29Verified"] = False
p.write_text(json.dumps(data, indent=2) + "\n")
PYINVALIDATE
fi

bash "$ROOT/scripts/prepare_gzdoom_native_build.sh"
UPSTREAM_LIBS="$SOURCE/doom/src/main/libs"
DEST="$ROOT/gzdoom-runtime/src/main/jniLibs"
# Delete stale products before invoking upstream build so a failed or incomplete build
# cannot accidentally pass verification using libraries from an older commit/build.
rm -rf "$UPSTREAM_LIBS/arm64-v8a" "$DEST"
export ANDROID_NDK_HOME="$NDK"
export ANDROID_NDK_ROOT="$NDK"
( cd "$SOURCE" && ./build_native.sh )

if [[ ! -d "$UPSTREAM_LIBS/arm64-v8a" ]]; then
  echo "ERROR: Native build did not produce doom/src/main/libs/arm64-v8a." >&2
  exit 5
fi
rm -rf "$DEST"
mkdir -p "$DEST/arm64-v8a"
cp -a "$UPSTREAM_LIBS/arm64-v8a/." "$DEST/arm64-v8a/"
python3 "$ROOT/tools/namespace_sdl_elf.py" "$DEST/arm64-v8a" --alias libGZDM.so
bash "$ROOT/scripts/verify_gzdoom_runtime.sh"

MANIFEST="$ROOT/gzdoom-runtime/src/main/assets/oagin-gzdoom-runtime.json"
if [[ -f "$MANIFEST" ]]; then
  python3 - "$MANIFEST" <<'PY'
import json, pathlib, sys
p = pathlib.Path(sys.argv[1])
data = json.loads(p.read_text())
data["nativeBuildCompleted"] = True
data["nativeBuildAbi"] = "arm64-v8a"
data["nativeBuildMethod"] = "oagin-ndk-r27"
p.write_text(json.dumps(data, indent=2) + "\n")
PY
fi

echo "GZDoom Android native libraries copied and structurally verified. APK/device testing is still required."
