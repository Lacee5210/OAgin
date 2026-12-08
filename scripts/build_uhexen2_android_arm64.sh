#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODULE="$ROOT/uhexen2-runtime"
SOURCE="$MODULE/src/main/cpp/vendor/uhexen2-master"
SOURCE_ARCHIVE="$ROOT/third_party/sources/uhexen2-master.zip"
SDL_ARCHIVE="$ROOT/third_party/sources/SDL2-2.32.10.tar.gz"
NDK="${ANDROID_NDK_HOME:-}"
if [[ -z "$NDK" ]]; then
  SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
  if [[ -n "$SDK" && -d "$SDK/ndk/28.2.13676358" ]]; then
    NDK="$SDK/ndk/28.2.13676358"
  fi
fi
if [[ -z "$NDK" || ! -f "$NDK/source.properties" ]]; then
  echo "ERROR: Android NDK is missing. Set ANDROID_NDK_HOME to NDK 28.2.13676358." >&2
  exit 3
fi
NDK_REVISION="$(sed -n 's/^Pkg.Revision[[:space:]]*=[[:space:]]*//p' "$NDK/source.properties" | head -n 1)"
if [[ "$NDK_REVISION" != "28.2.13676358" ]]; then
  echo "ERROR: uHexen2 build requires the reviewed NDK 28.2.13676358; found '${NDK_REVISION:-unknown}'." >&2
  exit 4
fi
source "$ROOT/scripts/android_ndk_host.sh"
oagin_ndk_init "$NDK" || exit $?
if [[ ! -x "$OAGIN_NDK_CLANG" ]]; then
  echo "ERROR: NDK does not provide the host Clang executable for $OAGIN_NDK_HOST_TAG." >&2
  exit 5
fi
if [[ ! -s "$SOURCE_ARCHIVE" || ! -s "$SDL_ARCHIVE" || ! -d "$SOURCE" ]]; then
  echo "ERROR: pinned uHexen2/SDL2 source inputs are incomplete." >&2
  exit 6
fi
python3 "$ROOT/scripts/prepare_uhexen2_source.py" --root "$SOURCE" --archive "$SOURCE_ARCHIVE"

WORK="$(mktemp -d "${TMPDIR:-/tmp}/oagin-uhexen2-arm64.XXXXXX")"
cleanup() { rm -rf "$WORK"; }
trap cleanup EXIT

SDL_SRC="$WORK/SDL2-2.32.10"
tar -xzf "$SDL_ARCHIVE" -C "$WORK"
if [[ ! -d "$SDL_SRC" ]]; then echo "ERROR: SDL2 extraction did not produce SDL2-2.32.10." >&2; exit 7; fi

# Re-run SDL package relocation against an isolated source-tree copy so JNI C symbols
# match the Java Activity package in this runtime without mutating the Chocolate port.
mkdir -p "$WORK/java/com/oagin"
cp -a "$ROOT/chocolate-doom-runtime/src/main/java/com/oagin/chocdoom" "$WORK/java/com/oagin/"
python3 "$ROOT/tools/relocate_sdl_java_package.py" \
  --java-root "$WORK/java" --native-root "$SDL_SRC" \
  --from-package com.oagin.chocdoom.sdl --to-package com.oagin.uhexen2.sdl

TOOLCHAIN="$NDK/build/cmake/android.toolchain.cmake"
cmake -S "$SDL_SRC" -B "$WORK/sdl-build" \
  -DCMAKE_TOOLCHAIN_FILE="$TOOLCHAIN" \
  -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-29 \
  -DCMAKE_BUILD_TYPE=Release \
  -DSDL_SHARED=ON -DSDL_STATIC=OFF -DSDL_TEST=OFF \
  -DSDL_TESTS=OFF -DSDL_INSTALL=OFF \
  -DSDL_JOYSTICK=ON -DSDL_HIDAPI=OFF \
  -DSDL_AUDIO=ON -DSDL_VIDEO=ON -DSDL_RENDER=ON \
  -DSDL_OPENGL=OFF -DSDL_OPENGLES=ON -DSDL_VULKAN=OFF \
  -DCMAKE_SHARED_LINKER_FLAGS="-Wl,-z,max-page-size=16384" \
  -DCMAKE_BUILD_TYPE=Release
cmake --build "$WORK/sdl-build" --config Release --parallel "${JOBS:-4}"
SDL_LIB="$(find "$WORK/sdl-build" -type f -name 'libSDL2.so' -print -quit)"
if [[ -z "$SDL_LIB" ]]; then
  echo "ERROR: Android SDL2 shared library libSDL2.so was not produced." >&2
  exit 8
fi

# GNU Makefile source is built as an SDL shared-object entrypoint. The Activity
# invokes SDL_main; the source patch only changes the Android host symbol.
BUILD_SOURCE="$WORK/uhexen2-master"
cp -a "$SOURCE" "$BUILD_SOURCE"
make -C "$BUILD_SOURCE/engine/hexen2" clean >/dev/null 2>&1 || true
INCLUDE_ROOT="$WORK/sdl-includes"
mkdir -p "$INCLUDE_ROOT"
cp -a "$SDL_SRC/include" "$INCLUDE_ROOT/SDL2"
CC="$OAGIN_NDK_CLANG --target=aarch64-linux-android29 --sysroot=$NDK/toolchains/llvm/prebuilt/$OAGIN_NDK_HOST_TAG/sysroot"
make -C "$BUILD_SOURCE/engine/hexen2" h2 \
  TARGET_OS=unix HOST_OS=windows MACH_TYPE=aarch64 SDL_API=2 \
  SW_BINARY=libuhexen2.so CC="$CC" LINKER="$CC" \
  CFLAGS="-O2 -fPIC -fno-strict-aliasing -D_GNU_SOURCE=1 -DNO_SDL_CONFIG -DOAGIN_SDL_ANDROID_ACTIVITY=1 -I$INCLUDE_ROOT -I$SDL_SRC/include" \
  LDFLAGS="-shared -Wl,--no-undefined -Wl,-soname,libuhexen2.so -Wl,-z,max-page-size=16384 -L$(dirname "$SDL_LIB") -lSDL2" \
  SYSLIBS="-lm -ldl" X11BASE= \
  USE_X86_ASM=no USE_ALSA=no USE_OSS=no USE_SUNAUDIO=no USE_CDAUDIO=no USE_SDLCD=no USE_MIDI=no \
  USE_CODEC_FLAC=no USE_CODEC_MP3=no USE_CODEC_VORBIS=no USE_CODEC_OPUS=no USE_CODEC_MIKMOD=no \
  USE_CODEC_XMP=no USE_CODEC_MODPLUG=no USE_CODEC_UMX=no USE_CODEC_TIMIDITY=no USE_CODEC_WILDMIDI=no \
  USE_SOUND=yes USE_SDLAUDIO=yes
ENGINE_LIB="$BUILD_SOURCE/engine/hexen2/libuhexen2.so"
if [[ ! -s "$ENGINE_LIB" ]]; then echo "ERROR: Hexen II engine shared object was not produced." >&2; exit 9; fi

OUT="$WORK/arm64-v8a"
mkdir -p "$OUT"
cp "$SDL_LIB" "$OUT/libSDL2.so"
cp "$ENGINE_LIB" "$OUT/libuhexen2.so"
python3 "$ROOT/tools/namespace_sdl_elf.py" "$OUT" --alias libH2SL.so

DEST="$MODULE/src/main/jniLibs/arm64-v8a"
mkdir -p "$DEST"
find "$DEST" -maxdepth 1 -type f -name '*.so' -delete
cp "$OUT/libH2SL.so" "$OUT/libuhexen2.so" "$DEST/"
python3 "$ROOT/scripts/verify_uhexen2_runtime.py" --directory "$DEST" --attest

echo "PASS: uHexen2 Android ARM64 native libraries built, namespaced and verified."
echo "NOTE: Android device smoke testing remains a separate verification step."
