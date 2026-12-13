#!/usr/bin/env bash
# Build the OAgin Serious Engine 1 Android native entrypoint for arm64-v8a.
# Does not bundle any commercial GRO files or signing credentials.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODULE="$ROOT/serioussam-runtime"
SOURCE="$MODULE/src/main/jni/SeriousSam"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"
fail() { echo "ERROR: $*" >&2; exit 2; }
[[ -n "$NDK" && -f "$NDK/source.properties" ]] || fail "Set ANDROID_NDK_HOME to Android NDK 28.2.13676358."
REVISION="$(sed -n 's/^Pkg.Revision[[:space:]]*=[[:space:]]*//p' "$NDK/source.properties" | head -n 1)"
[[ "$REVISION" == "28.2.13676358" ]] || fail "Serious Sam LP64 port is reviewed against NDK 28.2.13676358 (found ${REVISION:-unknown})."
TOOLCHAIN="$NDK/build/cmake/android.toolchain.cmake"
[[ -f "$TOOLCHAIN" ]] || fail "NDK CMake toolchain file is missing."
command -v cmake >/dev/null 2>&1 || fail "CMake is required."
command -v ninja >/dev/null 2>&1 || fail "Ninja is required."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required for native attestation."
[[ -f "$SOURCE/CMakeLists.txt" && -s "$SOURCE/libs/glm/glm-0.9.9.3.7z" ]] || fail "Curated Serious Engine source/dependency tree is incomplete."

source "$ROOT/scripts/android_ndk_host.sh"
oagin_ndk_init "$NDK" || exit $?
READELF="$OAGIN_NDK_READELF"
NM="$OAGIN_NDK_NM"
CXX_RUNTIME="$OAGIN_NDK_CXX_RUNTIME"
[[ -s "$CXX_RUNTIME" ]] || fail "NDK libc++_shared.so for aarch64-linux-android is missing."

BUILD="$MODULE/build/oagin-arm64"
OUT="$BUILD/lib"
DEST="$MODULE/src/main/jniLibs/arm64-v8a"
rm -rf "$BUILD"
mkdir -p "$OUT" "$DEST"

cmake -S "$SOURCE" -B "$BUILD" -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$TOOLCHAIN" \
  -DANDROID_ABI=arm64-v8a \
  -DANDROID_PLATFORM=android-29 \
  -DANDROID_STL=c++_shared \
  -DSTATIC_LINKING=ON \
  -DENABLE_NETWORK=OFF \
  -DENABLE_SPLITSCREEN=OFF \
  -DSSA_VERSION=0.5.19-oagin \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_LIBRARY_OUTPUT_DIRECTORY="$OUT" \
  -DCMAKE_SHARED_LINKER_FLAGS="-Wl,-z,max-page-size=16384 -Wl,-z,common-page-size=16384"
cmake --build "$BUILD" --parallel "${OAGIN_BUILD_JOBS:-2}" --target SeriousSamNatives

ENGINE_LIB="$OUT/libSeriousSamOagin.so"
if [[ ! -s "$ENGINE_LIB" ]]; then
  ENGINE_LIB="$(find "$BUILD" -type f -name libSeriousSamOagin.so -print -quit)"
fi
[[ -n "$ENGINE_LIB" && -s "$ENGINE_LIB" ]] || fail "CMake completed but libSeriousSamOagin.so was not produced."
cp "$ENGINE_LIB" "$DEST/libSeriousSamOagin.so"
cp "$CXX_RUNTIME" "$DEST/libc++_shared.so"
python3 "$ROOT/scripts/verify_serioussam_runtime.py" --directory "$DEST" --readelf "$READELF" --nm "$NM" --attest

echo "PASS: Serious Engine 1 ARM64 library compiled, JNI symbols and 16 KB ELF layout verified."
echo "PENDING: physical-device graphics/audio/touch/suspend-resume smoke test and licensed game-data testing."
