#!/usr/bin/env bash
# Build ioquake3 + SDL 2.32.10 for OAgin Android arm64-v8a using native GLES2.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"
EXPECTED_NDK="28.2.13676358"
WORK="$ROOT/.build/ioquake3"
OUT="$WORK/out"
RUNTIME="$ROOT/ioquake3-runtime"
READELF=""
fail() { echo "ERROR: $*" >&2; exit 2; }
[[ -n "$SDK" && -d "$SDK" ]] || fail "Set ANDROID_SDK_ROOT to an installed Android SDK."
[[ -f "$SDK/platforms/android-36/android.jar" ]] || fail "Install Android SDK Platform 36."
[[ -n "$NDK" && -f "$NDK/source.properties" ]] || fail "Set ANDROID_NDK_HOME to Android NDK $EXPECTED_NDK."
grep -Fq "Pkg.Revision = $EXPECTED_NDK" "$NDK/source.properties" || fail "ioquake3 requires NDK $EXPECTED_NDK."
[[ -f "$NDK/build/cmake/android.toolchain.cmake" ]] || fail "NDK CMake toolchain is missing."
source "$ROOT/scripts/android_ndk_host.sh"
oagin_ndk_init "$NDK" || fail "NDK host tools are missing."
READELF="$OAGIN_NDK_READELF"
command -v cmake >/dev/null || fail "CMake 3.25 or newer is required."
command -v ninja >/dev/null || fail "Ninja is required."
python3 "$ROOT/scripts/prepare_ioquake3_source.py" --work-dir "$WORK"
SOURCE="$WORK/source/ioq3-main"
SDL="$WORK/deps/SDL2-2.32.10"
[[ -f "$SOURCE/cmake/client.cmake" && -f "$SDL/CMakeLists.txt" ]] || fail "Prepared ioquake3/SDL source tree is incomplete."
mkdir -p "$OUT"
cmake -S "$SOURCE" -B "$WORK/build" -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" \
  -DANDROID_NDK="$NDK" -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-29 \
  -DANDROID_STL=c++_shared -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON \
  -DOAGIN_SDL_SOURCE_DIR="$SDL" -DOAGIN_NATIVE_OUTPUT_DIR="$OUT" \
  -DBUILD_SERVER=OFF -DBUILD_CLIENT=ON -DBUILD_RENDERER_GL1=OFF -DBUILD_RENDERER_GL2=ON \
  -DBUILD_GAME_LIBRARIES=OFF -DBUILD_GAME_QVMS=OFF -DUSE_RENDERER_DLOPEN=OFF \
  -DUSE_OPENAL=OFF -DUSE_OPENAL_DLOPEN=OFF -DUSE_HTTP=OFF -DUSE_CODEC_VORBIS=OFF \
  -DUSE_CODEC_OPUS=OFF -DUSE_VOIP=OFF -DUSE_MUMBLE=OFF -DUSE_FREETYPE=OFF \
  -DUSE_INTERNAL_LIBS=ON -DUSE_INTERNAL_ZLIB=ON -DCMAKE_BUILD_TYPE=Release
cmake --build "$WORK/build" --target ioquake3 SDL2 --parallel "${JOBS:-2}"
for name in libQ3SL.so libioquake3.so; do
  [[ -s "$OUT/$name" ]] || fail "Native build did not produce $name."
done
mkdir -p "$RUNTIME/src/main/jniLibs/arm64-v8a"
rm -f "$RUNTIME/src/main/jniLibs/arm64-v8a/"*.so
cp "$OUT/libQ3SL.so" "$OUT/libioquake3.so" "$RUNTIME/src/main/jniLibs/arm64-v8a/"
python3 "$ROOT/scripts/verify_ioquake3_native.py" --directory "$RUNTIME/src/main/jniLibs/arm64-v8a" --readelf "$READELF"
python3 "$ROOT/scripts/write_ioquake3_provenance.py" --ndk-version "$EXPECTED_NDK" --readelf "$READELF"
echo "PASS: ioquake3 arm64-v8a native libraries built and independently verified."
echo "PENDING: physical-device renderer/audio/input and suspend/resume tests."
