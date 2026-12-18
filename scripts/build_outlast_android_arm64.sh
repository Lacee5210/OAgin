#!/usr/bin/env bash
# Build only the Outlast Linux x86-64 -> Android ARM64 Core.
# No proprietary game executable/assets are downloaded, built, or packaged.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UPSTREAM_REPO="https://github.com/zwaetschge/outlast-android.git"
UPSTREAM_COMMIT="92f2795cac9b265b83dd58441b2623380ec7436d"
SDL_REPOSITORY="https://github.com/libsdl-org/SDL.git"
SDL_COMMIT="5d249570393f7a37e037abf22cd6012a4cc56a71"
SDL_ROOT="$CACHE_ROOT/third_party/SDL2-2.32.10-src"
CACHE_ROOT="${OAGIN_OUTLAST_CACHE:-$ROOT/.cache/outlast-android}"
BUILD_ROOT="${OAGIN_OUTLAST_BUILD:-$ROOT/.cache/outlast-build-arm64}"
OUTPUT_ROOT="$ROOT/outlast-core"
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"
JOBS="${OAGIN_BUILD_JOBS:-2}"

fail() { echo "ERROR: $*" >&2; exit 2; }
[[ -n "$SDK" && -d "$SDK" ]] || fail "ANDROID_SDK_ROOT must point to an installed SDK."
[[ -n "$NDK" && -f "$NDK/source.properties" ]] || fail "ANDROID_NDK_HOME must point to the selected NDK."
command -v cmake >/dev/null 2>&1 || fail "CMake 3.22+ is required."
command -v ninja >/dev/null 2>&1 || fail "Ninja is required."
command -v git >/dev/null 2>&1 || fail "Git is required."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."
command -v curl >/dev/null 2>&1 || fail "curl is required."

ACTUAL_NDK="$(sed -n 's/^Pkg.Revision[[:space:]]*=[[:space:]]*//p' "$NDK/source.properties" | head -n1)"
[[ "$ACTUAL_NDK" == "27.3.13750724" ]] || fail "Outlast requires Android NDK 27.3.13750724, found ${ACTUAL_NDK:-unknown}."
[[ -f "$NDK/build/cmake/android.toolchain.cmake" ]] || fail "NDK CMake toolchain is missing."

source "$ROOT/scripts/android_ndk_host.sh"
oagin_ndk_init "$NDK" || fail "Could not initialize NDK host tools."

mkdir -p "$(dirname "$CACHE_ROOT")" "$BUILD_ROOT"
if [[ ! -d "$CACHE_ROOT/.git" ]]; then
  git clone --filter=blob:none --no-checkout "$UPSTREAM_REPO" "$CACHE_ROOT"
fi
git -C "$CACHE_ROOT" fetch --depth 1 origin "$UPSTREAM_COMMIT"
git -C "$CACHE_ROOT" checkout --force --detach "$UPSTREAM_COMMIT"
[[ "$(git -C "$CACHE_ROOT" rev-parse HEAD)" == "$UPSTREAM_COMMIT" ]] || fail "Upstream source commit does not match the reviewed pin."

# The upstream port must remain a pristine, game-data-free source checkout.
python3 "$CACHE_ROOT/scripts/audit-clean-tree.py"
test -s "$CACHE_ROOT/LICENSE"
test -s "$CACHE_ROOT/jit/Cargo.toml"
test -s "$CACHE_ROOT/android/native/CMakeLists.txt"
test -s "$CACHE_ROOT/android/native/android_main.c"
test -s "$ROOT/tools/relocate_sdl_java_package.py"
test -s "$ROOT/tools/namespace_sdl_elf.py"

# The pinned Outlast project references SDL2 2.32.10 but does not vendor its source tree.
# Fetch the corresponding official SDL release as a separate pinned dependency.
if [[ -d "$SDL_ROOT" && ! -d "$SDL_ROOT/.git" ]]; then
  rm -rf "$SDL_ROOT"
fi
mkdir -p "$(dirname "$SDL_ROOT")"
if [[ ! -d "$SDL_ROOT/.git" ]]; then
  git clone --filter=blob:none --no-checkout "$SDL_REPOSITORY" "$SDL_ROOT"
fi
git -C "$SDL_ROOT" fetch --depth 1 origin "$SDL_COMMIT"
git -C "$SDL_ROOT" checkout --force --detach "$SDL_COMMIT"
[[ "$(git -C "$SDL_ROOT" rev-parse HEAD)" == "$SDL_COMMIT" ]] || fail "SDL source commit does not match the reviewed pin."
test -s "$SDL_ROOT/CMakeLists.txt"
test -s "$SDL_ROOT/LICENSE.txt"
grep -Eq '^set\\(SDL_MAJOR_VERSION 2\\)' "$SDL_ROOT/CMakeLists.txt" || fail "Pinned SDL source is not SDL 2.x."
grep -Eq '^set\\(SDL_MINOR_VERSION 32\\)' "$SDL_ROOT/CMakeLists.txt" || fail "Pinned SDL source is not SDL 2.32."
grep -Eq '^set\\(SDL_MICRO_VERSION 10\\)' "$SDL_ROOT/CMakeLists.txt" || fail "Pinned SDL source is not SDL 2.32.10."
# Use a per-job Rust installation/cache so the host runner's other toolchains are untouched.
export RUSTUP_HOME="${RUNNER_TEMP:-/tmp}/oagin-outlast-rustup"
export CARGO_HOME="${RUNNER_TEMP:-/tmp}/oagin-outlast-cargo"
export PATH="$CARGO_HOME/bin:$PATH"
if [[ ! -x "$CARGO_HOME/bin/rustup" || ! -x "$CARGO_HOME/bin/cargo" ]]; then
  mkdir -p "$CARGO_HOME" "$RUSTUP_HOME"
  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain stable --no-modify-path
fi
[[ -x "$CARGO_HOME/bin/rustup" && -x "$CARGO_HOME/bin/cargo" ]] || fail "Could not install the isolated Rust toolchain."
export PATH="$CARGO_HOME/bin:$PATH"
ANDROID_API=29
RUST_ANDROID_LINKER="$OAGIN_NDK_BIN/aarch64-linux-android${ANDROID_API}-clang${OAGIN_NDK_EXE_SUFFIX}"
[[ -x "$RUST_ANDROID_LINKER" ]] || fail "Android ARM64 NDK linker is missing: $RUST_ANDROID_LINKER"
export CARGO_TARGET_AARCH64_LINUX_ANDROID_LINKER="$RUST_ANDROID_LINKER"
export CC_aarch64_linux_android="$RUST_ANDROID_LINKER"
export AR_aarch64_linux_android="$OAGIN_NDK_BIN/llvm-ar${OAGIN_NDK_EXE_SUFFIX}"
export CARGO_BUILD_JOBS="$JOBS"
rustup target add aarch64-linux-android
export CARGO_NET_GIT_FETCH_WITH_CLI=true

echo "Building Outlast Cranelift JIT static library for arm64-v8a."
cargo build --release --manifest-path "$CACHE_ROOT/jit/Cargo.toml" --target aarch64-linux-android --lib

# Relocate SDL's Java and JNI namespace so this engine cannot collide with OAgin's
# existing SDL-based engines. The helper also fails if any upstream namespace remains.
python3 "$ROOT/tools/relocate_sdl_java_package.py" \
  --java-root "$CACHE_ROOT/android/app/src/main/java" \
  --native-root "$SDL_ROOT/src" \
  --from-package org.libsdl.app \
  --to-package com.oagin.outlast.sdl

sed -i \
  's/Java_ch_plum_outlast_OutlastActivity_/Java_com_oagin_app_engine_outlast_OutlastActivity_/g' \
  "$CACHE_ROOT/android/native/android_main.c"
if grep -q 'Java_ch_plum_outlast_OutlastActivity_' "$CACHE_ROOT/android/native/android_main.c"; then
  fail "OutlastActivity JNI symbols were not fully relocated."
fi

# Give CMake a unique engine entry library name; SDL is separately namespaced below.
if ! grep -q 'set_target_properties(main PROPERTIES OUTPUT_NAME outlast)' "$CACHE_ROOT/android/native/CMakeLists.txt"; then
  printf '\n# OAgin: unique entry-point SONAME; avoid collisions with other libmain.so files.\nset_target_properties(main PROPERTIES OUTPUT_NAME outlast)\n' >> "$CACHE_ROOT/android/native/CMakeLists.txt"
fi

rm -rf "$BUILD_ROOT"
mkdir -p "$BUILD_ROOT"
cmake -S "$CACHE_ROOT/android/native" -B "$BUILD_ROOT" -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a \
  -DANDROID_PLATFORM=android-29 \
  -DANDROID_STL=c++_static \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_MAKE_PROGRAM="$(command -v ninja)" \
  -DCMAKE_SHARED_LINKER_FLAGS="-Wl,-z,max-page-size=16384" \
  -DCMAKE_MODULE_LINKER_FLAGS="-Wl,-z,max-page-size=16384" \
  -DOL_JIT_LIB="$CACHE_ROOT/jit/target/aarch64-linux-android/release/liboljit.a"
cmake --build "$BUILD_ROOT" --target main SDL2 --parallel "$JOBS"

test -s "$BUILD_ROOT/liboutlast.so"
SDL_LIBRARY="$(find "$BUILD_ROOT" -type f -name libSDL2.so -print -quit)"
test -n "$SDL_LIBRARY" && test -s "$SDL_LIBRARY"

NATIVE_DIR="$OUTPUT_ROOT/native-libs/arm64-v8a"
rm -rf "$NATIVE_DIR"
mkdir -p "$NATIVE_DIR"
cp "$SDL_LIBRARY" "$NATIVE_DIR/libSDL2.so"
cp "$BUILD_ROOT/liboutlast.so" "$NATIVE_DIR/liboutlast.so"

# OAgin's checked ELF editor uses an equal-length SONAME alias to avoid touching offsets.
python3 "$ROOT/tools/namespace_sdl_elf.py" "$NATIVE_DIR" --alias libOLSL.so
test -s "$NATIVE_DIR/libOLSL.so"
test ! -e "$NATIVE_DIR/libSDL2.so"

"$OAGIN_NDK_BIN/llvm-strip" --strip-unneeded "$NATIVE_DIR/libOLSL.so"
"$OAGIN_NDK_BIN/llvm-strip" --strip-unneeded "$NATIVE_DIR/liboutlast.so"

mkdir -p "$OUTPUT_ROOT/licenses"
cp "$ROOT/licenses/OUTLAST-ANDROID-MIT-LICENSE.txt" "$OUTPUT_ROOT/licenses/"
cp "$SDL_ROOT/LICENSE.txt" "$OUTPUT_ROOT/licenses/SDL2-ZLIB-LICENSE.txt"

python3 "$ROOT/scripts/write_outlast_runtime_manifest.py" \
  --native-dir "$NATIVE_DIR" \
  --manifest "$OUTPUT_ROOT/oagin-outlast-runtime.json" \
  --upstream-commit "$UPSTREAM_COMMIT" \
  --sdl-commit "$SDL_COMMIT" \
  --ndk-version "$ACTUAL_NDK" \
  --readelf "$OAGIN_NDK_READELF"

echo "PASS: isolated Outlast ARM64 native Core built and verified."
echo "Game data was not used, copied, or included. Expected user files:"
echo "  OAgin/Games/Outlast/Binaries/Linux/OLGame.x86_64"
echo "  OAgin/Games/Outlast/Engine/"
echo "  OAgin/Games/Outlast/OLGame/"
