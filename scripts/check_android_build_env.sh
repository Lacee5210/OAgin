#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$ROOT/scripts/android_ndk_host.sh"
_oagin_detect_ndk_host || exit $?
EXE_SUFFIX="$OAGIN_NDK_EXE_SUFFIX"
fail=0
check_cmd() {
  if command -v "$1" >/dev/null 2>&1; then
    printf '[OK] %-18s %s\n' "$1" "$(command -v "$1")"
  else
    printf '[MISSING] %s\n' "$1" >&2
    fail=1
  fi
}

check_cmd java
check_cmd python3
check_cmd cmake
check_cmd ninja
check_cmd "adb$EXE_SUFFIX"
check_cmd "zipalign$EXE_SUFFIX"

if command -v java >/dev/null 2>&1; then
  java_version="$(java -version 2>&1 | awk -F '[".]' '/version/ {print $2; exit}')"
  if [[ "${java_version:-0}" =~ ^[0-9]+$ ]] && (( java_version >= 17 )); then
    printf '[OK] Java major        %s\n' "$java_version"
  else
    printf '[FAIL] Java 17+ required (detected: %s)\n' "${java_version:-unknown}" >&2
    fail=1
  fi
fi

SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"
if [[ -z "$SDK" || ! -d "$SDK" ]]; then
  printf '[MISSING] ANDROID_SDK_ROOT (or ANDROID_HOME) must point to an Android SDK directory\n' >&2
  fail=1
else
  printf '[OK] Android SDK       %s\n' "$SDK"
  [[ -d "$SDK/platforms/android-36" ]] || { echo '[MISSING] Android SDK Platform 36' >&2; fail=1; }
  [[ -x "$SDK/build-tools/36.0.0/zipalign$EXE_SUFFIX" ]] || { echo '[MISSING] Build Tools 36.0.0 zipalign' >&2; fail=1; }
fi

if [[ -z "$NDK" || ! -f "$NDK/source.properties" ]]; then
  printf '[MISSING] ANDROID_NDK_HOME must point to an installed NDK r27+ directory\n' >&2
  fail=1
else
  revision="$(sed -n 's/^Pkg.Revision *= *//p' "$NDK/source.properties" | head -n1)"
  major="${revision%%.*}"
  if [[ "$major" =~ ^[0-9]+$ ]] && (( major >= 27 )) && [[ -f "$NDK/build/cmake/android.toolchain.cmake" ]]; then
    printf '[OK] Android NDK      %s (%s)\n' "$revision" "$NDK"
  else
    printf '[FAIL] NDK r27+ with CMake toolchain required (detected: %s)\n' "${revision:-unknown}" >&2
    fail=1
  fi
fi

if (( fail != 0 )); then
  echo 'Environment check FAILED. Resolve the missing items before building.' >&2
  exit 2
fi

echo 'Environment check PASSED. This checks tool availability only; it does not prove that the engine builds.'
