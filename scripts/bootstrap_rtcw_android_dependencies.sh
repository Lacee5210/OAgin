#!/usr/bin/env bash
# Fetch and prepare only the pinned Return to Castle Wolfenstein single-player runtime.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE_ROOT="${OAGIN_RTCW_SOURCE_ROOT:-$ROOT/.cache/rtcw/3drtcw}"
RTCW_COMMIT="a96888bbd3c1ac42e7300d2526c4f71194371ed2"
fail() { echo "ERROR: $*" >&2; exit 2; }

command -v git >/dev/null 2>&1 || fail "git is required to fetch the pinned RTCW Android port."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required to prepare the RTCW sources."

mkdir -p "$(dirname "$SOURCE_ROOT")"
if [[ ! -d "$SOURCE_ROOT/.git" ]]; then
  rm -rf "$SOURCE_ROOT"
  git clone --filter=blob:none --no-checkout https://github.com/Noneawe/3DsbsRTCW.git "$SOURCE_ROOT"
fi
git -C "$SOURCE_ROOT" fetch --depth 1 origin "$RTCW_COMMIT"
git -C "$SOURCE_ROOT" checkout --force --detach "$RTCW_COMMIT"
ACTUAL_COMMIT="$(git -C "$SOURCE_ROOT" rev-parse HEAD)"
[[ "$ACTUAL_COMMIT" == "$RTCW_COMMIT" ]] || fail "3DRTCW source revision mismatch: $ACTUAL_COMMIT"

test -s "$SOURCE_ROOT/scripts/setup.sh" || fail "Pinned 3DRTCW setup script is missing."
test -s "$SOURCE_ROOT/app/app/jni/CMakeLists.txt" || fail "Pinned RTCW Android CMake source is missing."

# Fetch iortcw, SDL2 and GL4ES at the full commit IDs pinned by the reviewed upstream setup script.
bash "$SOURCE_ROOT/scripts/setup.sh"

python3 "$ROOT/tools/prepare_rtcw_android.py" \
  --source-root "$SOURCE_ROOT" \
  --generated-java "$ROOT/rtcw-runtime/build/generated/rtcw-sdl-java" \
  --generated-res "$ROOT/rtcw-runtime/build/generated/rtcw-sdl-res"

echo "PASS: RTCW, iortcw, SDL2 and GL4ES pinned inputs prepared in the isolated .cache/rtcw tree."