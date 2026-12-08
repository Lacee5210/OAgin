#!/usr/bin/env bash
# Build dhewm3 base DOOM 3 and Resurrection of Evil as offline-only ARM64 SDL hosts.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"
EXPECTED_NDK="28.2.13676358"
WORK="$ROOT/.build/dhewm3"
OUT="$WORK/out"
RUNTIME="$ROOT/dhewm3-runtime"
GL4ES_SOURCE="${GL4ES_SOURCE_DIR:-$ROOT/openjk-runtime/src/main/jni/gl4es}"
READELF=""
fail() { echo "ERROR: $*" >&2; exit 2; }
[[ -n "$SDK" && -d "$SDK" ]] || fail "Set ANDROID_SDK_ROOT to an installed Android SDK."
[[ -f "$SDK/platforms/android-36/android.jar" ]] || fail "Install Android SDK Platform 36."
[[ -n "$NDK" && -f "$NDK/source.properties" ]] || fail "Set ANDROID_NDK_HOME to Android NDK $EXPECTED_NDK."
grep -Fq "Pkg.Revision = $EXPECTED_NDK" "$NDK/source.properties" || fail "dhewm3 requires NDK $EXPECTED_NDK."
[[ -f "$NDK/build/cmake/android.toolchain.cmake" ]] || fail "NDK CMake toolchain is missing."
source "$ROOT/scripts/android_ndk_host.sh"
oagin_ndk_init "$NDK" || fail "NDK host tools are missing."
READELF="$OAGIN_NDK_READELF"
command -v cmake >/dev/null || fail "CMake 3.25 or newer is required."
command -v ninja >/dev/null || fail "Ninja is required."
[[ -f "$GL4ES_SOURCE/include/gl4esinit.h" && -f "$GL4ES_SOURCE/src/CMakeLists.txt" ]] || fail "The vendored GL4ES source checkout is incomplete."

cd "$ROOT"
python3 scripts/prepare_dhewm3_source.py --work-dir "$WORK"
SOURCE="$WORK/source/dhewm3-master/neo"
SDL="$WORK/deps/sdl/SDL2-2.32.10"
OPENAL="$WORK/deps/openal/openal-soft-1.25.2"
[[ -f "$SOURCE/CMakeLists.txt" && -f "$SDL/CMakeLists.txt" && -f "$OPENAL/CMakeLists.txt" ]] || fail "Prepared dhewm3/SDL/OpenAL sources are incomplete."
mkdir -p "$OUT/base" "$OUT/roe"
common=(
  -G Ninja
  -DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake"
  -DANDROID_NDK="$NDK" -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-29
  -DANDROID_STL=c++_shared -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON
  -DCMAKE_PROJECT_dhewm3_INCLUDE="$ROOT/dhewm3-runtime/src/main/cpp/oagin_android_dependencies.cmake"
  -DOAGIN_SDL_SOURCE_DIR="$SDL" -DOAGIN_OPENAL_SOURCE_DIR="$OPENAL"
  -DGL4ES_SOURCE_DIR="$GL4ES_SOURCE" -DOAGIN_NATIVE_OUTPUT_DIR="$OUT/base"
  -DCORE=ON -DDEDICATED=OFF -DTOOLS=OFF -DTRACY=OFF -DIMGUI=OFF
  -DSDL2=ON -DSDL3=OFF -DHARDLINK_GAME=ON -DCURL_FOUND=OFF
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_STANDARD=11
)

printf '\n[1/3] Configure and build DOOM 3 base executable as shared library (Android arm64-v8a)\n'
cmake -S "$SOURCE" -B "$WORK/build-base" "${common[@]}" \
  -DDHEWM3BINARY=dhewm3 -DBASE=ON -DD3XP=OFF
cmake --build "$WORK/build-base" --target dhewm3 --parallel "${JOBS:-2}"

printf '\n[2/3] Configure and build Resurrection of Evil as a separate shared library\n'
roe_args=("${common[@]}")
for ((i=0; i<${#roe_args[@]}; i++)); do
  if [[ "${roe_args[$i]}" == "-DOAGIN_NATIVE_OUTPUT_DIR=$OUT/base" ]]; then roe_args[$i]="-DOAGIN_NATIVE_OUTPUT_DIR=$OUT/roe"; fi
done
cmake -S "$SOURCE" -B "$WORK/build-roe" "${roe_args[@]}" \
  -DDHEWM3BINARY=dhewm3roe -DBASE=OFF -DD3XP=ON
cmake --build "$WORK/build-roe" --target dhewm3roe --parallel "${JOBS:-2}"

printf '\n[3/3] Verify native outputs and update provenance\n'
BASE_LIB="$OUT/base/libdhewm3.so"
ROE_LIB="$OUT/roe/libdhewm3roe.so"
SDL_LIB="$OUT/base/libD3SL.so"
CXX_LIB="$OAGIN_NDK_CXX_RUNTIME"
for output in "$BASE_LIB" "$ROE_LIB" "$SDL_LIB" "$CXX_LIB"; do
  [[ -s "$output" ]] || fail "Native build output missing: $output"
done
mkdir -p "$RUNTIME/src/main/jniLibs/arm64-v8a"
rm -f "$RUNTIME/src/main/jniLibs/arm64-v8a/"*.so
cp "$SDL_LIB" "$BASE_LIB" "$ROE_LIB" "$CXX_LIB" "$RUNTIME/src/main/jniLibs/arm64-v8a/"
python3 scripts/verify_dhewm3_native.py --directory "$RUNTIME/src/main/jniLibs/arm64-v8a" --readelf "$READELF"
python3 scripts/write_dhewm3_provenance.py --ndk-version "$EXPECTED_NDK" --readelf "$READELF"
echo "PASS: dhewm3 base and Resurrection of Evil offline-only Android ARM64 libraries built, verified and staged."
echo "PENDING: physical-device renderer/audio/touch/suspend tests; multiplayer is intentionally unavailable."
