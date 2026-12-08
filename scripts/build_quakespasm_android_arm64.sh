#!/usr/bin/env bash
# Build QuakeSpasm + SDL2 + statically linked GL4ES for Android arm64-v8a.
# This intentionally requires a caller-pinned GL4ES Git checkout.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"
GL4ES_SOURCE="${GL4ES_SOURCE_DIR:-}"
GL4ES_COMMIT="${GL4ES_EXPECTED_COMMIT:-}"
EXPECTED_NDK="28.2.13676358"
SDL_ARCHIVE="$ROOT/third_party/sources/SDL2-2.32.10.tar.gz"
QUAKE_ARCHIVE="$ROOT/third_party/sources/quakespasm-master.zip"
RUNTIME="$ROOT/quakespasm-runtime"
WORK="$ROOT/.build/quakespasm-arm64"

fail() { echo "ERROR: $*" >&2; exit 2; }
[[ -n "$SDK" && -d "$SDK" ]] || fail "Set ANDROID_SDK_ROOT to an installed Android SDK."
[[ -f "$SDK/platforms/android-36/android.jar" ]] || fail "Install Android SDK Platform 36."
[[ -n "$NDK" && -f "$NDK/source.properties" ]] || fail "Set ANDROID_NDK_HOME to the installed Android NDK."
grep -Fq "Pkg.Revision = $EXPECTED_NDK" "$NDK/source.properties" || fail "QuakeSpasm requires NDK $EXPECTED_NDK."
[[ -n "$GL4ES_SOURCE" && -d "$GL4ES_SOURCE/.git" ]] || fail "Set GL4ES_SOURCE_DIR to a complete Git checkout of ptitSeb/gl4es."
[[ "$GL4ES_COMMIT" =~ ^[0-9a-fA-F]{40}$ ]] || fail "Set GL4ES_EXPECTED_COMMIT to the reviewed full 40-character commit SHA."
actual_commit="$(git -C "$GL4ES_SOURCE" rev-parse HEAD)"
[[ "$actual_commit" == "${GL4ES_COMMIT,,}" ]] || fail "GL4ES checkout HEAD $actual_commit does not match GL4ES_EXPECTED_COMMIT."
[[ -z "$(git -C "$GL4ES_SOURCE" status --porcelain --untracked-files=no)" ]] || fail "GL4ES checkout has tracked local modifications; use a clean pinned tree."
[[ -f "$GL4ES_SOURCE/LICENSE" || -f "$GL4ES_SOURCE/COPYING" ]] || fail "GL4ES license file is missing."
[[ -f "$GL4ES_SOURCE/include/gl4esinit.h" && -f "$GL4ES_SOURCE/src/CMakeLists.txt" ]] || fail "GL4ES checkout is incomplete."
[[ -f "$SDL_ARCHIVE" && "$(sha256sum "$SDL_ARCHIVE" | cut -d' ' -f1)" == "5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165" ]] || fail "SDL2 source archive hash does not match the reviewed 2.32.10 source."
[[ -f "$QUAKE_ARCHIVE" && "$(sha256sum "$QUAKE_ARCHIVE" | cut -d' ' -f1)" == "17f52bc708d4c5cf4c7caabb2a53e3711b2ef74fdd0cdfa0eed1daa73844c4a4" ]] || fail "QuakeSpasm source archive hash does not match the reviewed source."
[[ -f "$RUNTIME/src/main/cpp/vendor/quakespasm-master/Quake/gl_vidsdl.c" ]] || fail "QuakeSpasm source tree is incomplete."

command -v cmake >/dev/null || fail "CMake is required."
command -v ninja >/dev/null || fail "Ninja is required."
command -v python3 >/dev/null || fail "Python 3 is required."
TOOLCHAIN="$NDK/build/cmake/android.toolchain.cmake"
source "$ROOT/scripts/android_ndk_host.sh"
oagin_ndk_init "$NDK" || fail "NDK host tools are missing."
READELF="$OAGIN_NDK_READELF"
[[ -f "$TOOLCHAIN" ]] || fail "NDK CMake toolchain is missing."

rm -rf "$WORK"
mkdir -p "$WORK/source" "$WORK/deps" "$WORK/out"
cp -a "$RUNTIME/src/main/cpp/." "$WORK/source/"
tar -xzf "$SDL_ARCHIVE" -C "$WORK/deps"
SDL_SOURCE="$WORK/deps/SDL2-2.32.10"
[[ -f "$SDL_SOURCE/CMakeLists.txt" ]] || fail "SDL2 source extraction did not produce the expected tree."
# SDL 2 has hard-coded JNI prefixes in its native source. Relocate both the
# Java package and the JNI symbols to the isolated OAgin namespace before build.
python3 "$ROOT/tools/relocate_sdl_java_package.py" \
  --java-root "$SDL_SOURCE/android-project/app/src/main/java" \
  --native-root "$SDL_SOURCE/src" \
  --from-package org.libsdl.app \
  --to-package com.oagin.quakespasm.sdl
grep -Fq 'com_oagin_quakespasm_sdl' "$SDL_SOURCE/src/core/android/SDL_android.c" || fail "SDL JNI package relocation did not update SDL_android.c."

cmake -S "$WORK/source" -B "$WORK/build" -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$TOOLCHAIN" \
  -DANDROID_NDK="$NDK" \
  -DANDROID_ABI=arm64-v8a \
  -DANDROID_PLATFORM=android-29 \
  -DANDROID_STL=c++_static \
  -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON \
  -DSDL_SOURCE_DIR="$SDL_SOURCE" \
  -DGL4ES_SOURCE_DIR="$GL4ES_SOURCE" \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_LIBRARY_OUTPUT_DIRECTORY="$WORK/out" \
  -DCMAKE_RUNTIME_OUTPUT_DIRECTORY="$WORK/out"
cmake --build "$WORK/build" --target SDL2 quakespasm --parallel "${JOBS:-2}"

for name in libQS2S.so libquakespasm.so; do
  [[ -f "$WORK/out/$name" ]] || fail "Native build did not produce $name."
done
mkdir -p "$RUNTIME/src/main/jniLibs/arm64-v8a"
cp "$WORK/out/libQS2S.so" "$WORK/out/libquakespasm.so" "$RUNTIME/src/main/jniLibs/arm64-v8a/"
python3 "$ROOT/scripts/verify_quakespasm_native.py" \
  --directory "$RUNTIME/src/main/jniLibs/arm64-v8a" --readelf "$READELF"

LICENSE_SOURCE="$GL4ES_SOURCE/LICENSE"
[[ -f "$LICENSE_SOURCE" ]] || LICENSE_SOURCE="$GL4ES_SOURCE/COPYING"
cp "$LICENSE_SOURCE" "$ROOT/third_party/licenses/GL4ES-LICENSE.txt"
python3 "$ROOT/scripts/write_quakespasm_provenance.py" \
  --gl4es-commit "$actual_commit" --ndk-version "$EXPECTED_NDK" --readelf "$READELF"
echo "PASS: QuakeSpasm arm64-v8a native libraries were built, ELF-verified and attested."
echo "PENDING: physical Android device smoke testing is still required."
