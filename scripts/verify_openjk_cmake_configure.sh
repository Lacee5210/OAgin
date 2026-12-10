#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE="$ROOT/openjk-runtime/src/main/jni/OpenJK"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/oagin-openjk-cmake.XXXXXX")"
cleanup() { rm -rf "$TMP"; }
trap cleanup EXIT

command -v cmake >/dev/null || { echo "ERROR: cmake is required for the OpenJK CMake source check." >&2; exit 2; }
python3 "$ROOT/tools/patch_openjk_android.py" --source "$SOURCE"
bash "$ROOT/scripts/bootstrap_jk2mv_android.sh"

mkdir -p "$TMP/sdl2" "$TMP/gl4es"
printf 'void oagin_stub_sdl(void) {}\\n' > "$TMP/stub.c"
cat > "$TMP/sdl2/CMakeLists.txt" <<'CMAKE'
cmake_minimum_required(VERSION 3.12)
project(SDL2SourceGate C)
add_library(SDL2 SHARED "${CMAKE_CURRENT_LIST_DIR}/../stub.c")
CMAKE
cat > "$TMP/gl4es/CMakeLists.txt" <<'CMAKE'
cmake_minimum_required(VERSION 3.12)
project(GL4ESSourceGate C)
# Mirrors GL4ES' upstream GBM option: ON enables the KMSDRM/pkg-config path.
option(GBM "Set to ON to not build GBM interface" OFF)
if((NOT GBM) OR PANDORA)
  set(NO_GBM ON)
else()
  set(NO_GBM OFF)
endif()
if(NOT NO_GBM)
  message(FATAL_ERROR "Android must not enable the GBM/KMSDRM pkg-config dependency path")
endif()
if(NOT ANDROID)
  message(FATAL_ERROR "GL4ES stub must configure in Android mode")
endif()
add_library(GL SHARED "${CMAKE_CURRENT_LIST_DIR}/../stub.c")
CMAKE

cmake -S "$SOURCE" -B "$TMP/build" \
  -DANDROID=ON \
  -DOAGIN_SDL2_SOURCE_DIR="$TMP/sdl2" \
  -DOAGIN_GL4ES_SOURCE_DIR="$TMP/gl4es" \
  -DOAGIN_OPENJK_SOURCE_REVISION=archive-f68fcd6815f4 \
  -DOAGIN_JK2MV_SOURCE_DIR="$ROOT/openjk-runtime/src/main/jni/JK2MV" \
  -DCMAKE_SYSTEM_PROCESSOR=aarch64 \
  -DSystemProcessor=arm64 \
  -DGBM=OFF \
  -DCMAKE_BUILD_TYPE=Release

TARGETS="$(cmake --build "$TMP/build" --target help)"
for target in openjk_sp openjo_sp jagame jospgame rdsp-vanilla rdjosp-vanilla openjk jampgame cgame ui rd-vanilla jk2mvmp jk2mvmenu jk2mpgame_arm64 cgame_arm64 ui_arm64; do
  grep -Fq "$target" <<<"$TARGETS" || { echo "ERROR: missing CMake target: $target" >&2; exit 3; }
done
for linkfile in \
  "$TMP/build/code/CMakeFiles/openjk_sp.dir/link.txt" \
  "$TMP/build/code/CMakeFiles/openjo_sp.dir/link.txt" \
  "$TMP/build/code/game/CMakeFiles/jagame.dir/link.txt" \
  "$TMP/build/codeJK2/game/CMakeFiles/jospgame.dir/link.txt" \
  "$TMP/build/code/rd-vanilla/CMakeFiles/rdsp-vanilla.dir/link.txt" \
  "$TMP/build/code/rd-vanilla/CMakeFiles/rdjosp-vanilla.dir/link.txt" \
  "$TMP/build/codemp/CMakeFiles/openjk.dir/link.txt" \
  "$TMP/build/codemp/rd-vanilla/CMakeFiles/rd-vanilla.dir/link.txt" \
  "$TMP/build/codemp/game/CMakeFiles/jampgame.dir/link.txt" \
  "$TMP/build/codemp/cgame/CMakeFiles/cgame.dir/link.txt" \
  "$TMP/build/codemp/ui/CMakeFiles/ui.dir/link.txt" \
  "$TMP/build/jk2mv-subproject/src/CMakeFiles/jk2mvmp.dir/link.txt" \
  "$TMP/build/jk2mv-subproject/src/CMakeFiles/jk2mvmenu.dir/link.txt" \
  "$TMP/build/jk2mv-subproject/src/mvsdk/code/game/CMakeFiles/jk2mpgame_arm64.dir/link.txt" \
  "$TMP/build/jk2mv-subproject/src/mvsdk/code/cgame/CMakeFiles/cgame_arm64.dir/link.txt" \
  "$TMP/build/jk2mv-subproject/src/mvsdk/code/ui/CMakeFiles/ui_arm64.dir/link.txt"; do
  [[ -s "$linkfile" ]] || { echo "ERROR: CMake did not generate target link metadata: $linkfile" >&2; exit 4; }
  grep -Fq -- '-Wl,-z,max-page-size=16384' "$linkfile" || { echo "ERROR: target lacks the 16 KB linker flag: $linkfile" >&2; exit 4; }
  grep -Fq 'oagin-native-libs' "$linkfile" || { echo "ERROR: target output is outside the OAgin native library directory: $linkfile" >&2; exit 4; }
done

SDL_LINKFILE="$TMP/build/oagin-sdl2/CMakeFiles/SDL2.dir/link.txt"
[[ -s "$SDL_LINKFILE" ]] || { echo "ERROR: CMake did not generate the SDL2 link metadata." >&2; exit 4; }
grep -Fq 'libOJK2.so' "$SDL_LINKFILE" || { echo "ERROR: SDL shared library does not use the OJK2 SONAME/output name." >&2; exit 4; }

VERSION_HEADER="$TMP/build/shared/qcommon/q_version.h"
[[ -s "$VERSION_HEADER" ]] || { echo "ERROR: OpenJK version header was not generated." >&2; exit 5; }
grep -Fq '#define GIT_TAG "archive-f68fcd6815f4"' "$VERSION_HEADER" || { echo "ERROR: archive source identity was not propagated into the engine version header." >&2; exit 5; }
echo "PASS: OpenJK Android CMake graph contains Jedi Outcast SP, Jedi Academy SP and Jedi Academy MP targets."
echo "PASS: JK2MV Android CMake graph contains the separate Jedi Outcast MP client, menu and native game modules."
echo "PASS: generated target link metadata uses the OAgin native output directory and 16 KB linker flag."
echo "PASS: SDL2 is emitted as the unique libOJK2.so SONAME."
echo "PASS: source archive identity is embedded when Git metadata is unavailable."
echo "PASS: GL4ES GBM/KMSDRM pkg-config path is disabled for Android."
echo "NOTE: this is a source configure/generate gate with stub SDL2/GL4ES targets; no native code was compiled."
