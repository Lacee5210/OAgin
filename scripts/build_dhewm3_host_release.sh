#!/usr/bin/env bash
# Reproducible host Release smoke build for the pinned dhewm3/SDL/OpenAL source set.
# This validates upstream source preparation and the desktop build graph only; it is
# never used to attest or package the Android ARM64 runtime.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="${DHEWM3_WORK_DIR:-$ROOT/.build/dhewm3}"
BUILD="$WORK/build-host"
OUT="$WORK/out/host"
command -v cmake >/dev/null || { echo "ERROR: CMake is required." >&2; exit 2; }
command -v ninja >/dev/null || { echo "ERROR: Ninja is required." >&2; exit 2; }
command -v c++ >/dev/null || { echo "ERROR: a host C++ compiler is required." >&2; exit 2; }
command -v python3 >/dev/null || { echo "ERROR: Python 3 is required." >&2; exit 2; }

cd "$ROOT"
python3 scripts/prepare_dhewm3_source.py --work-dir "$WORK"
SOURCE="$WORK/source/dhewm3-master/neo"
SDL="$WORK/deps/sdl/SDL2-2.32.10"
OPENAL="$WORK/deps/openal/openal-soft-1.25.2"
mkdir -p "$OUT"
cmake -S "$SOURCE" -B "$BUILD" -G Ninja \
  -DCMAKE_PROJECT_dhewm3_INCLUDE="$ROOT/dhewm3-runtime/src/main/cpp/oagin_android_dependencies.cmake" \
  -DOAGIN_SDL_SOURCE_DIR="$SDL" \
  -DOAGIN_OPENAL_SOURCE_DIR="$OPENAL" \
  -DOAGIN_NATIVE_OUTPUT_DIR="$OUT" \
  -DCORE=ON -DDEDICATED=OFF -DTOOLS=OFF -DTRACY=OFF -DIMGUI=OFF \
  -DSDL2=ON -DSDL3=OFF -DHARDLINK_GAME=ON \
  -DCMAKE_DISABLE_FIND_PACKAGE_CURL=ON -DLIBTYPE=SHARED \
  -DSDL_X11=OFF -DSDL_WAYLAND=OFF -DSDL_ALSA=OFF -DSDL_PULSEAUDIO=OFF \
  -DSDL_JACK=OFF -DSDL_PIPEWIRE=OFF -DSDL_KMSDRM=OFF -DSDL_RPI=OFF \
  -DSDL_VIVANTE=OFF -DSDL_SNDIO=OFF \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_STANDARD=11
cmake --build "$BUILD" --target dhewm3 --parallel "${JOBS:-2}"
[[ -s "$BUILD/dhewm3" ]] || { echo "ERROR: host Release executable was not generated." >&2; exit 1; }
file "$BUILD/dhewm3"
echo "PASS: dhewm3 host Release executable built. This is not an Android ARM64 runtime."
