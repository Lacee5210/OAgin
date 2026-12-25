#!/usr/bin/env bash
# Build only the Star Wars: Shadows of the Empire PC ABI-v1 Core plugin.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SDK_ROOT="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-$HOME/Android/Sdk}}"
if [[ ! -d "$SDK_ROOT" && -d /usr/local/lib/android/sdk ]]; then
  SDK_ROOT="/usr/local/lib/android/sdk"
fi
NDK_ROOT="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-$SDK_ROOT/ndk/28.2.13676358}}"
EXPECTED_NDK="28.2.13676358"
JOBS="${OAGIN_BUILD_JOBS:-2}"

fail() { echo "ERROR: $*" >&2; exit 2; }
[[ -d "$SDK_ROOT" ]] || fail "Android SDK was not found."
[[ -s "$NDK_ROOT/source.properties" ]] || fail "Android NDK source.properties was not found."
command -v cmake >/dev/null 2>&1 || fail "CMake is required."
command -v ninja >/dev/null 2>&1 || fail "Ninja is required."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."

ACTUAL_NDK="$(sed -n 's/^Pkg.Revision[[:space:]]*=[[:space:]]*//p' "$NDK_ROOT/source.properties" | head -n1)"
[[ "$ACTUAL_NDK" == "$EXPECTED_NDK" ]] ||   fail "SOTE requires NDK $EXPECTED_NDK; found ${ACTUAL_NDK:-unknown}."
[[ -s "$NDK_ROOT/build/cmake/android.toolchain.cmake" ]] ||   fail "The selected NDK Android CMake toolchain is missing."

if [[ -n "${RUNNER_TEMP:-}" ]]; then
  BUILD_PARENT="$RUNNER_TEMP"
else
  BUILD_PARENT="${TMPDIR:-/tmp}"
fi
BUILD_ROOT="$BUILD_PARENT/oagin-sote-native-arm64-${GITHUB_RUN_ID:-local}"
case "$BUILD_ROOT" in
  "$BUILD_PARENT"/oagin-sote-native-arm64-*) ;;
  *) fail "Refusing to clean a build directory outside the SOTE temporary namespace." ;;
esac
rm -rf "$BUILD_ROOT"
mkdir -p "$BUILD_ROOT"

echo "============================================================"
echo "OAgin isolated Star Wars: Shadows of the Empire ARM64 build"
echo "Engine: star-wars-shadows"
echo "NDK: $ACTUAL_NDK"
echo "ABI: arm64-v8a"
echo "Android API: 29"
echo "Parallel jobs: $JOBS"
echo "Only the SOTE Core plugin is built."
echo "============================================================"

cmake -S "$ROOT/sote-runtime" -B "$BUILD_ROOT" -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$NDK_ROOT/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a \
  -DANDROID_PLATFORM=android-29 \
  -DOAGIN_CORE_HOST_SDK="$ROOT/core-host-sdk" \
  -DSOTE_BUILD_TESTS=OFF \
  -DCMAKE_BUILD_TYPE=Release

cmake --build "$BUILD_ROOT" --target star_wars_shadows_oagin_plugin --parallel "$JOBS"

PLUGIN="$BUILD_ROOT/libstar_wars_shadows_oagin_plugin.so"
[[ -s "$PLUGIN" ]] || fail "The SOTE Core plugin library was not produced."
READELF="$NDK_ROOT/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-readelf"
NM="$NDK_ROOT/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-nm"
[[ -x "$READELF" && -x "$NM" ]] || fail "NDK ELF inspection tools are missing."

python3 "$ROOT/scripts/verify_sote_native_elf.py" \
  --readelf "$READELF" --nm "$NM" --plugin "$PLUGIN"

echo "PASS: only the Star Wars: Shadows of the Empire ARM64 ABI-v1 foundation was built."
echo "NOT PLAYABLE: DATAxx decoding, game loop, renderer, audio and input mapping remain incomplete."
