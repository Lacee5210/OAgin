#!/usr/bin/env bash
# Build and verify only the Shadows of the Empire PE32/DATA reader foundation.
# This is a static library, not a playable game Core or a Windows-code loader.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE="$ROOT/shadows-runtime/src/main/jni"
CACHE_ROOT="${OAGIN_SHADOWS_BUILD_CACHE:-$ROOT/.cache/shadows-data-reader}"
HOST_BUILD="$CACHE_ROOT/host"
ANDROID_BUILD="$CACHE_ROOT/android-arm64"
NDK_VERSION="28.2.13676358"
API="29"
ABI="arm64-v8a"
JOBS="${OAGIN_BUILD_JOBS:-2}"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"

fail() { echo "ERROR: $*" >&2; exit 2; }
for tool in cmake ctest python3 df awk; do
  command -v "$tool" >/dev/null 2>&1 || fail "Required host tool is missing: $tool"
done
[[ -f "$SOURCE/CMakeLists.txt" ]] || fail "Shadows PE32 reader source tree is missing."
[[ "$JOBS" =~ ^[1-8]$ ]] || fail "OAGIN_BUILD_JOBS must be an integer from 1 through 8."

if [[ -z "$NDK" ]]; then
  SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-$HOME/Android/Sdk}}"
  NDK="$SDK/ndk/$NDK_VERSION"
fi
[[ -f "$NDK/source.properties" ]] || fail "Android NDK $NDK_VERSION is required for the isolated ARM64 cross-build."
ACTUAL_NDK="$(sed -n 's/^Pkg.Revision[[:space:]]*=[[:space:]]*//p' "$NDK/source.properties" | head -n1)"
[[ "$ACTUAL_NDK" == "$NDK_VERSION" ]] || fail "Expected NDK $NDK_VERSION; found ${ACTUAL_NDK:-unknown}."
[[ -f "$NDK/build/cmake/android.toolchain.cmake" ]] || fail "NDK CMake toolchain is missing."

# Protect the runner's shared disk. Existing engine caches are never cleaned here.
AVAILABLE_KB="$(df -Pk "$ROOT" | awk 'NR==2 {print $4}')"
[[ "$AVAILABLE_KB" =~ ^[0-9]+$ ]] || fail "Could not determine available runner disk space."
if (( AVAILABLE_KB < 8 * 1024 * 1024 )); then
  fail "At least 8 GiB free disk space is required; refusing to build or remove unrelated caches."
fi
echo "Runner free-space check: PASS (at least 8 GiB available)."

mkdir -p "$HOST_BUILD" "$ANDROID_BUILD"

# Host-side synthetic tests use fabricated PE32 fixtures only; no private game files are copied.
cmake -S "$SOURCE" -B "$HOST_BUILD" \
  -DOAGIN_SHADOWS_BUILD_TESTS=ON \
  -DCMAKE_BUILD_TYPE=Release
cmake --build "$HOST_BUILD" --target oagin_shadows_data_reader_tests --parallel "$JOBS"
cmake --build "$HOST_BUILD" --target oagin_shadows_data_probe --parallel "$JOBS"
ctest --test-dir "$HOST_BUILD" --output-on-failure

# Cross-compile the same parser as a position-independent Android ARM64 static archive.
cmake -S "$SOURCE" -B "$ANDROID_BUILD" -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI="$ABI" \
  -DANDROID_PLATFORM="android-$API" \
  -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
  -DOAGIN_SHADOWS_BUILD_TESTS=OFF
cmake --build "$ANDROID_BUILD" --target oagin_shadows_data_reader --parallel "$JOBS"

ARCHIVE="$ANDROID_BUILD/liboagin_shadows_data_reader.a"
OBJECT="$ANDROID_BUILD/CMakeFiles/oagin_shadows_data_reader.dir/src/pe32_image.cpp.o"
READELF="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-readelf"
[[ -s "$ARCHIVE" ]] || fail "Android ARM64 static archive was not produced."
[[ -s "$OBJECT" ]] || fail "Android ARM64 parser object was not produced."
[[ -x "$READELF" ]] || fail "Pinned NDK llvm-readelf is missing."
HEADER="$("$READELF" -h "$OBJECT")"
grep -Eq 'Class:[[:space:]]+ELF64' <<<"$HEADER" || fail "Parser object is not ELF64."
grep -Eq 'Machine:[[:space:]]+AArch64' <<<"$HEADER" || fail "Parser object is not AArch64."

echo "PASS: Shadows PE32/DATA reader host regression suite passed."
echo "PASS: isolated Android $ABI static library verified (API $API, NDK $ACTUAL_NDK)."
echo "Static archive: $ARCHIVE"
echo "No other Engine Core, APK package workflow or game-data file was modified."
