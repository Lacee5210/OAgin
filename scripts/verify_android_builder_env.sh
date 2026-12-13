#!/usr/bin/env bash
# Strict preflight for the complete OAgin Android ARM64 native build matrix.
set -euo pipefail

SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$ROOT/scripts/android_ndk_host.sh"
_oagin_detect_ndk_host || exit $?
HOST_TAG="$OAGIN_NDK_HOST_TAG"
EXE_SUFFIX="$OAGIN_NDK_EXE_SUFFIX"
failures=0
ok() { printf '[OK]      %s\n' "$1"; }
missing() { printf '[MISSING] %s\n' "$1" >&2; failures=$((failures + 1)); }

version_at_least() {
  local actual="$1" minimum="$2"
  [[ -n "$actual" ]] || return 1
  [[ "$(printf '%s\n%s\n' "$minimum" "$actual" | sort -V | head -n1)" == "$minimum" ]]
}
check_cmd() {
  local command_name="$1"
  if command -v "$command_name" >/dev/null 2>&1; then ok "$command_name: $(command -v "$command_name")"; else missing "$command_name"; fi
}
check_file() { [[ -s "$1" ]] && ok "$2" || missing "$2 ($1)"; }
check_executable() { [[ -x "$1" ]] && ok "$2" || missing "$2 (not executable: $1)"; }

for cmd in java javac python3 cmake ninja git unzip zip; do check_cmd "$cmd"; done

if command -v java >/dev/null 2>&1; then
  java_major="$(java -version 2>&1 | sed -nE 's/.*version "([0-9]+).*/\1/p' | head -n1)"
  if [[ "$java_major" == 21 ]]; then ok "JDK 21"; else missing "JDK 21 (found ${java_major:-unknown})"; fi
fi
if command -v cmake >/dev/null 2>&1; then
  cmake_version="$(cmake --version | sed -n '1s/.*version //p')"
  if version_at_least "$cmake_version" 3.31.0; then ok "host CMake $cmake_version (>= 3.31.0)"; else missing "host CMake >= 3.31.0 (found ${cmake_version:-unknown})"; fi
fi
if command -v ninja >/dev/null 2>&1; then
  ninja_version="$(ninja --version)"
  ok "Ninja $ninja_version"
fi

if [[ -z "$SDK" || ! -d "$SDK" ]]; then
  missing 'ANDROID_SDK_ROOT / ANDROID_HOME'
else
  ok "Android SDK: $SDK"
  check_file "$SDK/platforms/android-35/android.jar" 'Android SDK Platform 35 (Xash3D upstream build)'
  check_file "$SDK/platforms/android-36/android.jar" 'Android SDK Platform 36 (OAgin compileSdk)'
  check_executable "$SDK/build-tools/36.0.0/aapt2$EXE_SUFFIX" 'Build-Tools 36.0.0 aapt2'
  check_executable "$SDK/build-tools/36.0.0/zipalign$EXE_SUFFIX" 'Build-Tools 36.0.0 zipalign'
  check_executable "$SDK/platform-tools/adb$EXE_SUFFIX" 'Android Platform-Tools adb'
  check_executable "$SDK/cmake/3.22.1/bin/cmake$EXE_SUFFIX" 'Android SDK CMake 3.22.1 (OpenJK build requirement)'
  if [[ "$HOST_TAG" == windows-x86_64 ]]; then
    check_file "$SDK/build-tools/36.0.0/apksigner.bat" 'Build-Tools 36.0.0 apksigner.bat'
    check_file "$SDK/cmdline-tools/latest/bin/sdkmanager.bat" 'Android SDK command-line tools sdkmanager.bat'
  else
    check_executable "$SDK/build-tools/36.0.0/apksigner" 'Build-Tools 36.0.0 apksigner'
    check_executable "$SDK/cmdline-tools/latest/bin/sdkmanager" 'Android SDK command-line tools sdkmanager'
  fi

  ndk27="$SDK/ndk/27.2.12479018"
  ndk28="$SDK/ndk/28.2.13676358"
  if [[ -s "$ndk27/source.properties" ]]; then
    revision="$(sed -n 's/^Pkg.Revision[[:space:]]*=[[:space:]]*//p' "$ndk27/source.properties" | head -n1)"
    if [[ "$revision" == '27.2.12479018' ]]; then ok "Android NDK r27c ($revision)"; else missing "NDK r27c expected 27.2.12479018, found ${revision:-unknown}"; fi
    check_file "$ndk27/build/cmake/android.toolchain.cmake" 'NDK r27 CMake toolchain'
    check_file "$ndk27/sources/android/cpufeatures/cpu-features.c" 'NDK r27 cpufeatures source (Chocolate Doom/SDL2)'
    check_file "$ndk27/toolchains/llvm/prebuilt/$HOST_TAG/bin/llvm-readelf$EXE_SUFFIX" 'NDK r27 llvm-readelf'
    check_file "$ndk27/toolchains/llvm/prebuilt/$HOST_TAG/bin/clang$EXE_SUFFIX" 'NDK r27 host Clang'
  else
    missing "Android NDK r27c at $ndk27"
  fi
  if [[ -s "$ndk28/source.properties" ]]; then
    revision="$(sed -n 's/^Pkg.Revision[[:space:]]*=[[:space:]]*//p' "$ndk28/source.properties" | head -n1)"
    if [[ "$revision" == '28.2.13676358' ]]; then ok "Android NDK r28c ($revision)"; else missing "NDK r28c expected 28.2.13676358, found ${revision:-unknown}"; fi
    check_file "$ndk28/build/cmake/android.toolchain.cmake" 'NDK r28 CMake toolchain'
    check_file "$ndk28/toolchains/llvm/prebuilt/$HOST_TAG/bin/llvm-readelf$EXE_SUFFIX" 'NDK r28 llvm-readelf'
    check_file "$ndk28/toolchains/llvm/prebuilt/$HOST_TAG/bin/llvm-nm$EXE_SUFFIX" 'NDK r28 llvm-nm'
    check_file "$ndk28/toolchains/llvm/prebuilt/$HOST_TAG/bin/clang$EXE_SUFFIX" 'NDK r28 host Clang'
    check_file "$ndk28/toolchains/llvm/prebuilt/$HOST_TAG/sysroot/usr/lib/aarch64-linux-android/libc++_shared.so" 'NDK r28 ARM64 libc++_shared.so'
  else
    missing "Android NDK r28c at $ndk28"
  fi

  ndk30="$SDK/ndk/30.0.16248370"
  if [[ -s "$ndk30/source.properties" ]]; then
    revision="$(sed -n 's/^Pkg.Revision[[:space:]]*=[[:space:]]*//p' "$ndk30/source.properties" | head -n1)"
    if [[ "$revision" == '30.0.16248370' ]]; then ok "Android NDK 30.0.16248370 (openQ4)"; else missing "NDK expected 30.0.16248370, found $revision"; fi
    check_file "$ndk30/build/cmake/android.toolchain.cmake" 'NDK r30 CMake toolchain'
    check_file "$ndk30/toolchains/llvm/prebuilt/$HOST_TAG/bin/llvm-readelf$EXE_SUFFIX" 'NDK r30 llvm-readelf'
    check_file "$ndk30/toolchains/llvm/prebuilt/$HOST_TAG/bin/clang$EXE_SUFFIX" 'NDK r30 host Clang'
    check_file "$ndk30/toolchains/llvm/prebuilt/$HOST_TAG/sysroot/usr/lib/aarch64-linux-android/libc++_shared.so" 'NDK r30 ARM64 libc++_shared.so'
  else
    missing "Android NDK 30.0.16248370 at $ndk30 (openQ4)"
  fi
  ndk29="$SDK/ndk/29.0.14206865"
  if [[ -s "$ndk29/source.properties" ]]; then
    revision="$(sed -n 's/^Pkg.Revision[[:space:]]*=[[:space:]]*//p' "$ndk29/source.properties" | head -n1)"
    if [[ "$revision" == '29.0.14206865' ]]; then ok "Android NDK 29.0.14206865 (Xash3D upstream)"; else missing "NDK expected 29.0.14206865, found ${revision:-unknown}"; fi
    check_file "$ndk29/build/cmake/android.toolchain.cmake" 'NDK r29 CMake toolchain'
    check_file "$ndk29/toolchains/llvm/prebuilt/$HOST_TAG/bin/llvm-readelf$EXE_SUFFIX" 'NDK r29 llvm-readelf'
    check_file "$ndk29/toolchains/llvm/prebuilt/$HOST_TAG/bin/clang$EXE_SUFFIX" 'NDK r29 host Clang'
  else
    missing "Android NDK 29.0.14206865 at $ndk29 (Xash3D upstream)"
  fi
fi

if (( failures > 0 )); then
  printf '\nFAIL: Android builder environment is incomplete (%d issue(s)).\n' "$failures" >&2
  exit 2
fi
printf '\nPASS: Android builder environment is ready for SDK/NDK preflight.\n'
printf 'Host toolchain: %s\n' "$HOST_TAG"
printf 'NOTE: this does not validate upstream Git checkouts, native compilation, APK packaging or device playability.\n'
