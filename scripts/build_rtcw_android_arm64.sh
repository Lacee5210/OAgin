#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"
NDK_REQUIRED="28.2.13676358"
JOBS="${OAGIN_BUILD_JOBS:-2}"
BUILD_ROOT="$ROOT/.cache/rtcw-build/arm64-v8a/$NDK_REQUIRED"
LIB_OUT="$ROOT/rtcw-runtime/src/main/jniLibs/arm64-v8a"
PORT="$ROOT/.cache/rtcw-android/3DsbsRTCW"

fail() { echo "ERROR: $*" >&2; exit 2; }
[[ -n "$SDK" && -d "$SDK" ]] || fail "Set ANDROID_SDK_ROOT to the installed Android SDK."
[[ -n "$NDK" && -f "$NDK/source.properties" ]] || fail "Set ANDROID_NDK_HOME to the installed Android NDK."
ACTUAL_NDK="$(sed -n 's/^Pkg.Revision[[:space:]]*=[[:space:]]*//p' "$NDK/source.properties" | head -n1)"
[[ "$ACTUAL_NDK" == "$NDK_REQUIRED" ]] || fail "RTCW requires Android NDK $NDK_REQUIRED; found ${ACTUAL_NDK:-unknown}."
[[ -f "$NDK/build/cmake/android.toolchain.cmake" ]] || fail "The NDK CMake toolchain is missing."
[[ -x "$SDK/cmake/3.22.1/bin/cmake" ]] || fail "Android SDK CMake 3.22.1 is missing."
command -v ninja >/dev/null 2>&1 || fail "Ninja is required."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."
command -v java >/dev/null 2>&1 || fail "JDK 17+ is required for the RTCW Android module."
[[ "$JOBS" =~ ^[1-8]$ ]] || fail "OAGIN_BUILD_JOBS must be between 1 and 8."

export ANDROID_SDK_ROOT="$SDK" ANDROID_HOME="$SDK" ANDROID_NDK_HOME="$NDK" ANDROID_NDK_ROOT="$NDK"
export PATH="$SDK/cmake/3.22.1/bin:$PATH"

echo "[RTCW] Preparing the pinned Android source tree..."
bash "$ROOT/scripts/bootstrap_rtcw_android_dependencies.sh"
IORTCW="$PORT/engine/iortcw"
SDL="$PORT/engine/SDL"
GL4ES="$PORT/engine/gl4es"
[[ -s "$IORTCW/SP/code/qcommon/vm.c" && -s "$SDL/CMakeLists.txt" && -s "$GL4ES/CMakeLists.txt" ]] || fail "Pinned RTCW dependency sources are incomplete."

rm -rf "$BUILD_ROOT"
mkdir -p "$BUILD_ROOT"
cmake -S "$ROOT/rtcw-runtime/src/main/jni" -B "$BUILD_ROOT" -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-29 -DANDROID_STL=c++_shared \
  -DCMAKE_BUILD_TYPE=Release \
  -DOAGIN_RTCW_IORTCW_SOURCE="$IORTCW" \
  -DOAGIN_RTCW_SDL2_SOURCE="$SDL" \
  -DOAGIN_RTCW_GL4ES_SOURCE="$GL4ES"
cmake --build "$BUILD_ROOT" --parallel "$JOBS"

BUILT_DIR="$BUILD_ROOT/oagin-native-libs"
[[ -d "$BUILT_DIR" ]] || fail "RTCW CMake did not create its isolated native output directory."
mkdir -p "$LIB_OUT"
rm -f "$LIB_OUT"/libRTCW*.so "$LIB_OUT"/libc++_shared.so
for name in libRTCWSL.so libRTCWGL.so libRTCWMain.so libRTCWCG.so libRTCWQG.so libRTCWUI.so; do
  [[ -s "$BUILT_DIR/$name" ]] || fail "RTCW native build is missing $name."
  install -m 0644 "$BUILT_DIR/$name" "$LIB_OUT/$name"
done
LIBCXX="$(find "$NDK/toolchains/llvm/prebuilt" -type f -path '*/sysroot/usr/lib/aarch64-linux-android/libc++_shared.so' -print -quit)"
[[ -s "$LIBCXX" ]] || fail "NDK libc++_shared.so for AArch64 was not found."
install -m 0644 "$LIBCXX" "$LIB_OUT/libc++_shared.so"

READELF="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-readelf"
if [[ ! -x "$READELF" ]]; then
  READELF="$(command -v llvm-readelf || true)"
fi
[[ -n "$READELF" && -x "$READELF" ]] || fail "NDK llvm-readelf is missing (checked the NDK toolchain bin directory and PATH)."
python3 "$ROOT/tools/verify_rtcw_native.py" --library-dir "$LIB_OUT" \
  --manifest "$ROOT/rtcw-runtime/src/main/assets/rtcw/oagin-rtcw-runtime.json" \
  --readelf "$READELF" --ndk-version "$ACTUAL_NDK"

echo "[RTCW] Compiling the Android library module against the verified native payload..."
GRADLE_WORKERS="${OAGIN_GRADLE_MAX_WORKERS:-2}"
[[ "$GRADLE_WORKERS" =~ ^[1-8]$ ]] || fail "OAGIN_GRADLE_MAX_WORKERS must be between 1 and 8."
bash "$ROOT/gradlew" --no-daemon --max-workers="$GRADLE_WORKERS" :rtcw-runtime:assembleDebug
echo "PASS: RTCW ARM64 native libraries verified and rtcw-runtime Android module assembled."
echo "PENDING: physical-device rendering, audio, touch/controller input and pause/resume tests."
