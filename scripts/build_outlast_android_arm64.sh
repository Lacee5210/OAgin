#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"
JOBS="${OAGIN_BUILD_JOBS:-2}"
SOURCE="${OAGIN_OUTLAST_SOURCE:-$ROOT/.cache/outlast-upstream}"
LIBDIR="$ROOT/outlast-runtime/src/main/jniLibs/arm64-v8a"
MANIFEST="$ROOT/outlast-runtime/src/main/assets/outlast/oagin-outlast-runtime.json"

fail() { echo "ERROR: $*" >&2; exit 2; }
[[ -n "$SDK" && -d "$SDK" ]] || fail "ANDROID_SDK_ROOT must point to the installed Android SDK."
[[ -n "$NDK" && -f "$NDK/source.properties" ]] || fail "ANDROID_NDK_HOME must point to the selected NDK."
ACTUAL_NDK="$(sed -n 's/^Pkg.Revision[[:space:]]*=[[:space:]]*//p' "$NDK/source.properties" | head -n1)"
[[ "$ACTUAL_NDK" == "27.3.13750724" ]] || fail "Outlast requires NDK 27.3.13750724; found ${ACTUAL_NDK:-unknown}."
command -v cargo >/dev/null 2>&1 || fail "Rust cargo is required."
command -v rustup >/dev/null 2>&1 || fail "rustup is required to install aarch64-linux-android target."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."
[[ -x "$SDK/cmake/3.31.6/bin/cmake" && -x "$SDK/cmake/3.31.6/bin/ninja" ]] || fail "Android SDK CMake 3.31.6 and Ninja are required."

source "$ROOT/scripts/android_ndk_host.sh"
oagin_ndk_init "$NDK" || fail "Could not initialize NDK host tools."
export ANDROID_HOME="$SDK" ANDROID_SDK_ROOT="$SDK" ANDROID_NDK_HOME="$NDK" ANDROID_NDK_ROOT="$NDK"
export JOBS="$JOBS" OAGIN_BUILD_JOBS="$JOBS"
export CARGO_TARGET_AARCH64_LINUX_ANDROID_LINKER="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android29-clang"
export CC_aarch64_linux_android="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android29-clang"
export AR_aarch64_linux_android="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-ar"
[[ -x "$CARGO_TARGET_AARCH64_LINUX_ANDROID_LINKER" ]] || fail "Android ARM64 API-29 Rust linker is missing."

echo "==> [1/4] Import pinned Outlast + checksum-verified SDL2 sources"
OAGIN_OUTLAST_SOURCE="$SOURCE" bash "$ROOT/scripts/import_outlast_runtime.sh"
rustup target add aarch64-linux-android

echo "==> [2/4] Build only the Outlast Cranelift ARM64 static JIT"
( cd "$SOURCE/jit" && cargo build --locked --release --target aarch64-linux-android --lib )
[[ -s "$SOURCE/jit/target/aarch64-linux-android/release/liboljit.a" ]] || fail "Cranelift did not produce liboljit.a."

echo "==> [3/4] Build only Outlast libmain.so + libSDL2.so"
rm -rf "$SOURCE/android/app/src/main/jniLibs/arm64-v8a"
mkdir -p "$SOURCE/android/app/src/main/jniLibs/arm64-v8a"
OAGIN_OUTLAST_SOURCE="$SOURCE" ANDROID_SDK="$SDK" ANDROID_NDK_HOME="$NDK" JOBS="$JOBS" \\
  bash "$SOURCE/tools/build_android_so.sh"
UPSTREAM_LIBS="$SOURCE/android/app/src/main/jniLibs/arm64-v8a"
[[ -s "$UPSTREAM_LIBS/libmain.so" && -s "$UPSTREAM_LIBS/libSDL2.so" ]] || fail "Outlast ARM64 shared-library outputs are incomplete."
rm -rf "$LIBDIR"
mkdir -p "$LIBDIR"
install -m 0644 "$UPSTREAM_LIBS/libmain.so" "$LIBDIR/libmain.so"
install -m 0644 "$UPSTREAM_LIBS/libSDL2.so" "$LIBDIR/libSDL2.so"

echo "==> [4/4] Verify exact ARM64 libraries, JNI namespace, offline HLE policy and 16 KB ELF alignment"
READELF="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-readelf"
python3 "$ROOT/scripts/verify_outlast_native.py" --directory "$LIBDIR" --readelf "$READELF" --manifest "$MANIFEST"

RUN_ID="${GITHUB_RUN_ID:-local}"
OUT="$ROOT/.build/outlast/releases"
mkdir -p "$OUT"
ARCHIVE="$OUT/OAgin-ARM64-outlast-${RUN_ID}.tar.gz"
tar -czf "$ARCHIVE" -C "$ROOT/outlast-runtime/src/main" jniLibs/arm64-v8a assets/outlast
( cd "$OUT" && sha256sum "$(basename "$ARCHIVE")" > "$(basename "$ARCHIVE").sha256" )
echo "PASS: isolated Outlast ARM64 native bundle built without invoking another engine compiler."
ls -lh "$ARCHIVE" "$ARCHIVE.sha256"
