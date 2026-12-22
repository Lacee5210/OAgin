#!/usr/bin/env bash
# Build exactly one OAgin Android ARM64 engine in an isolated CI job.
# The selected engine is the only native builder invoked by this script.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENGINE="${1:-}"
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"
JOBS="${OAGIN_BUILD_JOBS:-2}"

fail() { echo "ERROR: $*" >&2; exit 2; }
[[ -n "$ENGINE" ]] || fail "Usage: $0 <chocolate-doom|uhexen2|serioussam|quakespasm|ioquake3|dhewm3|yamagi|fteqw|gzdoom|openjk|quake4|doom3bfg|nfsmw-xbox|nfsmw-pc|outlast|rtcw>"
[[ -n "$SDK" && -d "$SDK" ]] || fail "ANDROID_SDK_ROOT must point to the installed Android SDK."
[[ -n "$NDK" && -f "$NDK/source.properties" ]] || fail "ANDROID_NDK_HOME must point to the selected Android NDK."
command -v cmake >/dev/null 2>&1 || fail "CMake is required."
command -v ninja >/dev/null 2>&1 || fail "Ninja is required."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."
command -v git >/dev/null 2>&1 || fail "Git is required."

case "$ENGINE" in
  chocolate-doom|gzdoom) EXPECTED_NDK="27.2.12479018" ;;
  uhexen2|serioussam|quakespasm|ioquake3|dhewm3|yamagi|fteqw|openjk|doom3bfg|nfsmw-xbox|nfsmw-pc) EXPECTED_NDK="28.2.13676358" ;;
  quake4) EXPECTED_NDK="30.0.16248370" ;;
  outlast) EXPECTED_NDK="27.3.13750724" ;;
  rtcw) EXPECTED_NDK="28.2.13676358" ;;
  *) fail "Unknown or not-yet-enabled engine: $ENGINE" ;;
esac
ACTUAL_NDK="$(sed -n 's/^Pkg.Revision[[:space:]]*=[[:space:]]*//p' "$NDK/source.properties" | head -n1)"
[[ "$ACTUAL_NDK" == "$EXPECTED_NDK" ]] || fail "$ENGINE requires NDK $EXPECTED_NDK; found ${ACTUAL_NDK:-unknown}."
[[ -f "$NDK/build/cmake/android.toolchain.cmake" ]] || fail "NDK CMake toolchain is missing."

source "$ROOT/scripts/android_ndk_host.sh"
oagin_ndk_init "$NDK" || fail "Could not initialize the selected NDK host tools."

export ANDROID_SDK_ROOT="$SDK"
export ANDROID_HOME="$SDK"
export ANDROID_NDK_HOME="$NDK"
export ANDROID_NDK_ROOT="$NDK"
export CMAKE_BUILD_PARALLEL_LEVEL="$JOBS"
export MAKEFLAGS="-j$JOBS"
export JOBS
export OAGIN_BUILD_JOBS="$JOBS"

echo "============================================================"
echo "OAgin isolated Android ARM64 engine build"
echo "Engine: $ENGINE"
echo "NDK: $ACTUAL_NDK"
echo "ABI: arm64-v8a"
echo "Parallel jobs: $JOBS"
echo "SDK: $SDK"
echo "============================================================"

case "$ENGINE" in
  chocolate-doom)
    bash "$ROOT/scripts/build_chocolate_doom_android_arm64.sh"
    ;;
  uhexen2)
    bash "$ROOT/scripts/build_uhexen2_android_arm64.sh"
    ;;
  serioussam)
    bash "$ROOT/scripts/build_serioussam_android_arm64.sh"
    ;;
  quakespasm)
    LOCK="$ROOT/openjk-runtime/src/main/assets/openjk/native-dependencies.json"
    GL4ES_COMMIT="$(python3 - "$LOCK" <<'PY'
import json, pathlib, re, sys
lock = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
commit = lock.get("gl4es", {}).get("commit", "")
if not isinstance(commit, str) or re.fullmatch(r"[0-9a-f]{40}", commit) is None:
    raise SystemExit("Invalid GL4ES commit in the reviewed native-dependencies.json lock.")
print(commit)
PY
)"
    GL4ES_SOURCE="$ROOT/.cache/gl4es-quakespasm"
    mkdir -p "$(dirname "$GL4ES_SOURCE")"
    if [[ ! -d "$GL4ES_SOURCE/.git" ]]; then
      rm -rf "$GL4ES_SOURCE"
      git clone --filter=blob:none --no-checkout https://github.com/ptitSeb/gl4es.git "$GL4ES_SOURCE"
    fi
    git -C "$GL4ES_SOURCE" fetch --depth 1 origin "$GL4ES_COMMIT"
    git -C "$GL4ES_SOURCE" checkout --detach "$GL4ES_COMMIT"
    GL4ES_SOURCE_DIR="$GL4ES_SOURCE" GL4ES_EXPECTED_COMMIT="$GL4ES_COMMIT" \
      bash "$ROOT/scripts/build_quakespasm_android_arm64.sh"
    ;;
  ioquake3)
    bash "$ROOT/scripts/build_ioquake3_android_arm64.sh"
    ;;
  dhewm3)
    LOCK="$ROOT/openjk-runtime/src/main/assets/openjk/native-dependencies.json"
    GL4ES_COMMIT="$(python3 - "$LOCK" <<'PY'
import json, pathlib, re, sys
lock = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
commit = lock.get("gl4es", {}).get("commit", "")
if not isinstance(commit, str) or re.fullmatch(r"[0-9a-f]{40}", commit) is None:
    raise SystemExit("Invalid GL4ES commit in the reviewed native-dependencies.json lock.")
print(commit)
PY
)"
    GL4ES_SOURCE="$ROOT/.cache/gl4es-dhewm3"
    mkdir -p "$(dirname "$GL4ES_SOURCE")"
    if [[ ! -d "$GL4ES_SOURCE/.git" ]]; then
      rm -rf "$GL4ES_SOURCE"
      git clone --filter=blob:none --no-checkout https://github.com/ptitSeb/gl4es.git "$GL4ES_SOURCE"
    fi
    git -C "$GL4ES_SOURCE" fetch --depth 1 origin "$GL4ES_COMMIT"
    git -C "$GL4ES_SOURCE" checkout --detach "$GL4ES_COMMIT"
    GL4ES_SOURCE_DIR="$GL4ES_SOURCE" \
      bash "$ROOT/scripts/build_dhewm3_android_arm64.sh"
    ;;
  yamagi)
    bash "$ROOT/tools/build_yamagi_android_arm64.sh"
    ;;
  fteqw)
    bash "$ROOT/scripts/build_fteqw_native.sh"
    ;;
  openjk)
    OAGIN_SKIP_APK_BUILD=1 bash "$ROOT/scripts/build_openjk_android.sh"
    ;;
  quake4)
    bash "$ROOT/scripts/build_quake4_android_arm64.sh"
    ;;
  doom3bfg)
    bash "$ROOT/scripts/build_doom3bfg_android_arm64.sh"
    ;;
  outlast)
    bash "$ROOT/scripts/build_outlast_android_arm64.sh"
    ;;
  rtcw)
    bash "$ROOT/scripts/build_rtcw_android_arm64.sh"
    ;;
  nfsmw-xbox)
    bash "$ROOT/scripts/build_nfsmw_xbox_android_arm64.sh"
    ;;
  nfsmw-pc)
    bash "$ROOT/scripts/build_nfsmw_pc_android_arm64.sh"
    ;;
  gzdoom)
    OAGIN_GZDOOM_COMMIT=d207c89484b8b8a1a801073c82a5121d1a42a6b5 \
      bash "$ROOT/scripts/import_gzdoom_runtime.sh"
    ANDROID_NDK_HOME="$NDK" ANDROID_NDK_ROOT="$NDK" \
      bash "$ROOT/scripts/build_gzdoom_native.sh"
    ;;
esac

echo "PASS: selected engine build script completed: $ENGINE"
