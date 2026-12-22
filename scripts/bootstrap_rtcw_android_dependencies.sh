#!/usr/bin/env bash
# Fetch and prepare only the pinned Return to Castle Wolfenstein single-player runtime.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE_ROOT="${OAGIN_RTCW_SOURCE_ROOT:-$ROOT/.cache/rtcw/3drtcw}"
RTCW_COMMIT="a96888bbd3c1ac42e7300d2526c4f71194371ed2"
IORTCW_COMMIT="438e7d413b5f7277187c35b032eb0ef9093ae778"
SDL_COMMIT="0aef2c3612294b8ed4fb9626b8426f4c9c835c6d"
GL4ES_COMMIT="a025615bc79ac43ec911dced8fe5b8eb45a0b72d"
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
# The upstream setup script is idempotent only while its patch hunks remain untouched.
# OAgin's Android/Core patches intentionally edit the same iortcw files after upstream
# patches are applied. On Gradle preBuild, do not replay the upstream patch set over
# that already-prepared tree: validate every pinned dependency and OAgin marker instead.
rtcw_source_is_prepared() {
  local engine="$SOURCE_ROOT/engine/iortcw"
  local sdl="$SOURCE_ROOT/engine/SDL"
  local gl4es="$SOURCE_ROOT/engine/gl4es"
  [[ -d "$engine/.git" && -d "$sdl/.git" && -d "$gl4es/.git" ]] || return 1
  [[ "$(git -C "$engine" rev-parse HEAD 2>/dev/null || true)" == "$IORTCW_COMMIT" ]] || return 1
  [[ "$(git -C "$sdl" rev-parse HEAD 2>/dev/null || true)" == "$SDL_COMMIT" ]] || return 1
  [[ "$(git -C "$gl4es" rev-parse HEAD 2>/dev/null || true)" == "$GL4ES_COMMIT" ]] || return 1
  grep -Fq "OAGIN_RTCW_TARGET_NAMES" "$SOURCE_ROOT/app/app/jni/CMakeLists.txt" || return 1
  grep -Fq "OAGIN_RTCW_PRIVATE_PATHS" "$engine/SP/code/sys/sys_main.c" || return 1
  grep -Fq "OAGIN_RTCW_CORE_DIRECTORY" "$engine/SP/code/sys/sys_main.c" || return 1
  grep -Fq "OAGIN_RTCW_NATIVE_MODULE_NAMES" "$engine/SP/code/qcommon/vm.c" || return 1
  return 0
}

if rtcw_source_is_prepared; then
  echo "PASS: pinned RTCW dependencies and OAgin source patches are already prepared; skipping upstream patch replay."
else
  bash "$SOURCE_ROOT/scripts/setup.sh"
fi

python3 "$ROOT/tools/prepare_rtcw_android.py" \
  --source-root "$SOURCE_ROOT" \
  --generated-java "$ROOT/rtcw-runtime/build/generated/rtcw-sdl-java" \
  --generated-res "$ROOT/rtcw-runtime/build/generated/rtcw-sdl-res"

echo "PASS: RTCW, iortcw, SDL2 and GL4ES pinned inputs prepared in the isolated .cache/rtcw tree."