#!/usr/bin/env bash
# Build only the new executable-free Outlast UE3 runtime foundation for Android ARM64.
# This target is independent from the existing Linux x86-64 Lazy-JIT Outlast Core.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"
JOBS="${OAGIN_BUILD_JOBS:-2}"
EXPECTED_NDK="27.3.13750724"
BUILD_ROOT="${OAGIN_OUTLAST_NATIVE_BUILD:-${RUNNER_TEMP:-/tmp}/oagin-outlast-native-${GITHUB_RUN_ID:-local}}"

fail() { echo "ERROR: $*" >&2; exit 2; }

[[ -n "$SDK" && -d "$SDK" ]] || fail "ANDROID_SDK_ROOT must point to an installed SDK."
[[ -n "$NDK" && -f "$NDK/source.properties" ]] || fail "ANDROID_NDK_HOME must point to the selected NDK."
command -v cmake >/dev/null 2>&1 || fail "CMake 3.22+ is required."
command -v ninja >/dev/null 2>&1 || fail "Ninja is required."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."

ACTUAL_NDK="$(sed -n 's/^Pkg.Revision[[:space:]]*=[[:space:]]*//p' "$NDK/source.properties" | head -n1)"
[[ "$ACTUAL_NDK" == "$EXPECTED_NDK" ]] || fail "Outlast-native requires NDK $EXPECTED_NDK; found ${ACTUAL_NDK:-unknown}."
[[ -f "$NDK/build/cmake/android.toolchain.cmake" ]] || fail "NDK CMake toolchain is missing."

source "$ROOT/scripts/android_ndk_host.sh"
oagin_ndk_init "$NDK" || fail "Could not initialize NDK host tools."

# The build root is deliberately engine-specific; never clean another engine's cache.
case "$BUILD_ROOT" in
  *oagin-outlast-native-*) ;;
  *) fail "Refusing to clean a build directory outside the Outlast-native namespace: $BUILD_ROOT" ;;
esac
rm -rf "$BUILD_ROOT"
mkdir -p "$BUILD_ROOT"

echo "Building only outlast-native UE3 runtime foundation."
echo "ABI: arm64-v8a"
echo "NDK: $ACTUAL_NDK"
echo "Build root: $BUILD_ROOT"

cmake -S "$ROOT/outlast-native-runtime" -B "$BUILD_ROOT/android" -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a \
  -DANDROID_PLATFORM=android-29 \
  -DANDROID_STL=c++_static \
  -DCMAKE_BUILD_TYPE=Release \
  -DOUTLAST_BUILD_TESTS=OFF

cmake --build "$BUILD_ROOT/android" --target outlast_ue3 --parallel "$JOBS"

UE3_ARCHIVE="$BUILD_ROOT/android/liboutlast_ue3.a"
LZO_ARCHIVE="$BUILD_ROOT/android/liboutlast_lzokay.a"
[[ -s "$UE3_ARCHIVE" ]] || fail "Android ARM64 UE3 runtime archive was not produced."
[[ -s "$LZO_ARCHIVE" ]] || fail "Android ARM64 LZO decoder archive was not produced."
"$OAGIN_NDK_BIN/llvm-ar" t "$UE3_ARCHIVE" > "$BUILD_ROOT/ue3-archive-members.txt"
"$OAGIN_NDK_BIN/llvm-ar" t "$LZO_ARCHIVE" > "$BUILD_ROOT/lzo-archive-members.txt"
grep -q 'package_reader' "$BUILD_ROOT/ue3-archive-members.txt" || fail "Package reader object is missing from its archive."
grep -q 'lzokay' "$BUILD_ROOT/lzo-archive-members.txt" || fail "Pinned LZO decoder object is missing from its archive."

mkdir -p "$BUILD_ROOT/verify-objects/ue3" "$BUILD_ROOT/verify-objects/lzo"
(
  cd "$BUILD_ROOT/verify-objects/ue3"
  "$OAGIN_NDK_BIN/llvm-ar" x "$UE3_ARCHIVE"
  found=0
  for object in *.o; do
    [[ -s "$object" ]] || continue
    "$OAGIN_NDK_BIN/llvm-readelf" -h "$object" | grep -q 'AArch64' || fail "Non-AArch64 UE3 object: $object"
    found=$((found + 1))
  done
  [[ "$found" -ge 1 ]] || fail "No UE3 runtime object was found."
)
(
  cd "$BUILD_ROOT/verify-objects/lzo"
  "$OAGIN_NDK_BIN/llvm-ar" x "$LZO_ARCHIVE"
  found=0
  for object in *.o; do
    [[ -s "$object" ]] || continue
    "$OAGIN_NDK_BIN/llvm-readelf" -h "$object" | grep -q 'AArch64' || fail "Non-AArch64 LZO object: $object"
    found=$((found + 1))
  done
  [[ "$found" -ge 1 ]] || fail "No LZO decoder object was found."
)

echo "PASS: outlast-native UE3 runtime foundation compiled for arm64-v8a."
echo "No APK, Engine Core archive, game data or other engine was built or modified."
