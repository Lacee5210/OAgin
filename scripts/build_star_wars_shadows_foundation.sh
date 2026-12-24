#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SOURCE="$ROOT/star-wars-shadows-runtime"
NDK_VERSION="${OAGIN_STAR_WARS_NDK_VERSION:-28.2.13676358}"
SDK_ROOT="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-$HOME/Android/Sdk}}"
NDK="${ANDROID_NDK_HOME:-$SDK_ROOT/ndk/$NDK_VERSION}"
READ_ELF="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-readelf"
[[ -f "$NDK/build/cmake/android.toolchain.cmake" ]] || {
  echo "ERROR: Android NDK $NDK_VERSION is not installed at the selected SDK path." >&2
  exit 2
}
[[ -x "$READ_ELF" ]] || { echo "ERROR: NDK llvm-readelf is missing." >&2; exit 2; }

SOURCE_REV="${GITHUB_SHA:-$(git -C "$ROOT" rev-parse HEAD)}"
BUILD_ROOT="${OAGIN_STAR_WARS_BUILD_ROOT:-${RUNNER_WORKSPACE:-$HOME}/oagin-engine-builds/star-wars-shadows}"
HOST_BUILD="$BUILD_ROOT/$SOURCE_REV/host"
ANDROID_BUILD="$BUILD_ROOT/$SOURCE_REV/android-arm64-v8a"
mkdir -p "$HOST_BUILD" "$ANDROID_BUILD"

echo "Shadows engine ID: star-wars-shadows"
echo "Source revision: $SOURCE_REV"
echo "Isolated build root: $BUILD_ROOT/$SOURCE_REV"
echo "Android NDK: $NDK_VERSION"

echo "[1/4] Configure isolated host tests"
cmake -S "$SOURCE" -B "$HOST_BUILD" -DCMAKE_BUILD_TYPE=Debug -DBUILD_TESTING=ON
echo "[2/4] Build and run synthetic parser/plugin tests"
cmake --build "$HOST_BUILD" --target sote_game_data_tests sote_plugin_api_tests --parallel "${CMAKE_BUILD_PARALLEL_LEVEL:-2}"
ctest --test-dir "$HOST_BUILD" --output-on-failure

echo "[3/4] Configure and build only the Shadows ARM64 ABI foundation"
cmake -S "$SOURCE" -B "$ANDROID_BUILD" \
  -DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" \
  -DANDROID_NDK="$NDK" \
  -DANDROID_ABI=arm64-v8a \
  -DANDROID_PLATFORM=android-29 \
  -DBUILD_TESTING=OFF \
  -DCMAKE_BUILD_TYPE=Release
cmake --build "$ANDROID_BUILD" --target star_wars_shadows_oagin_plugin --parallel "${CMAKE_BUILD_PARALLEL_LEVEL:-2}"
PLUGIN="$ANDROID_BUILD/native-libs/arm64-v8a/libstar_wars_shadows_oagin_plugin.so"
test -s "$PLUGIN"

echo "[4/4] Verify ABI symbol, ARM64 ELF and 16 KB page alignment"
python3 "$ROOT/scripts/verify_star_wars_shadows_arm64.py" --readelf "$READ_ELF" --plugin "$PLUGIN"
sha256sum "$PLUGIN"
echo "PASS: Shadows development foundation built independently."
echo "NOTE: this plugin deliberately rejects create(); it is not a playable or distributable Core."
