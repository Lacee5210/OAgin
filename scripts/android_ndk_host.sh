#!/usr/bin/env bash
# Shared Android NDK host resolver. Source this file from OAgin build scripts.
# Supports Linux, macOS and Windows shells such as MSYS2 / Git Bash (without WSL).

_oagin_detect_ndk_host() {
  local os
  os="$(uname -s 2>/dev/null || printf 'unknown')"
  case "$os" in
    MINGW*|MSYS*|CYGWIN*|Windows_NT*) OAGIN_NDK_HOST_TAG="windows-x86_64"; OAGIN_NDK_EXE_SUFFIX=".exe" ;;
    Darwin*) OAGIN_NDK_HOST_TAG="darwin-x86_64"; OAGIN_NDK_EXE_SUFFIX="" ;;
    Linux*) OAGIN_NDK_HOST_TAG="linux-x86_64"; OAGIN_NDK_EXE_SUFFIX="" ;;
    *) echo "ERROR: unsupported NDK build host: $os" >&2; return 2 ;;
  esac
}

oagin_ndk_init() {
  local ndk_root="${1:-${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}}"
  [[ -n "$ndk_root" && -f "$ndk_root/source.properties" ]] || {
    echo "ERROR: ANDROID_NDK_HOME/ANDROID_NDK_ROOT is not a valid NDK: ${ndk_root:-unset}" >&2
    return 2
  }
  _oagin_detect_ndk_host || return $?
  OAGIN_NDK_ROOT="$ndk_root"
  OAGIN_NDK_PREBUILT="$OAGIN_NDK_ROOT/toolchains/llvm/prebuilt/$OAGIN_NDK_HOST_TAG"
  OAGIN_NDK_BIN="$OAGIN_NDK_PREBUILT/bin"
  OAGIN_NDK_READELF="$OAGIN_NDK_BIN/llvm-readelf$OAGIN_NDK_EXE_SUFFIX"
  OAGIN_NDK_NM="$OAGIN_NDK_BIN/llvm-nm$OAGIN_NDK_EXE_SUFFIX"
  OAGIN_NDK_CLANG="$OAGIN_NDK_BIN/clang$OAGIN_NDK_EXE_SUFFIX"
  OAGIN_NDK_CXX_RUNTIME="$OAGIN_NDK_PREBUILT/sysroot/usr/lib/aarch64-linux-android/libc++_shared.so"
  [[ -x "$OAGIN_NDK_READELF" ]] || { echo "ERROR: NDK llvm-readelf is missing: $OAGIN_NDK_READELF" >&2; return 3; }
  [[ -x "$OAGIN_NDK_NM" ]] || { echo "ERROR: NDK llvm-nm is missing: $OAGIN_NDK_NM" >&2; return 3; }
  [[ -x "$OAGIN_NDK_CLANG" ]] || { echo "ERROR: NDK clang is missing: $OAGIN_NDK_CLANG" >&2; return 3; }
  export OAGIN_NDK_HOST_TAG OAGIN_NDK_EXE_SUFFIX OAGIN_NDK_ROOT OAGIN_NDK_PREBUILT
  export OAGIN_NDK_BIN OAGIN_NDK_READELF OAGIN_NDK_NM OAGIN_NDK_CLANG OAGIN_NDK_CXX_RUNTIME
  # Several Python verifier entry points resolve llvm-readelf/llvm-nm by name.
  # Prepend this host's NDK tools so Windows .exe variants are found as well.
  PATH="$OAGIN_NDK_BIN:$PATH"
  export PATH
}
