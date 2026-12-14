#!/usr/bin/env bash
# Resolve llvm-readelf from an Android NDK, including symlinked tool binaries.
set -Eeuo pipefail

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 <android-ndk-root>" >&2
  exit 2
fi

NDK="$1"
[[ -d "$NDK/toolchains/llvm/prebuilt" ]] || {
  echo "ERROR: NDK LLVM prebuilt toolchain directory is missing: $NDK" >&2
  exit 2
}

for candidate in "$NDK"/toolchains/llvm/prebuilt/*/bin/llvm-readelf; do
  if [[ -x "$candidate" ]]; then
    printf '%s\n' "$candidate"
    exit 0
  fi
done

echo "ERROR: executable llvm-readelf was not found under $NDK/toolchains/llvm/prebuilt/*/bin." >&2
exit 2
