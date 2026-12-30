#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE="$ROOT/openjk-runtime/src/main/jni/OpenJK"
JK2MV_SOURCE="$ROOT/openjk-runtime/src/main/jni/JK2MV"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/oagin-openjk-cmake.XXXXXX")"
cleanup() { rm -rf "$TMP"; }
trap cleanup EXIT

command -v cmake >/dev/null || { echo "ERROR: cmake is required for the OpenJK CMake source check." >&2; exit 2; }
python3 "$ROOT/tools/patch_openjk_android.py" --source "$SOURCE"
bash "$ROOT/scripts/bootstrap_jk2mv_android_dependencies.sh"
grep -Fq "OAGIN_ANDROID_NATIVE_PORT_OUTPUT_ROOT" "$JK2MV_SOURCE/CMakeLists.txt" || { echo "ERROR: JK2MV shared output path patch is missing." >&2; exit 2; }
grep -Fq "OAGIN_ANDROID_NATIVE_PORT_MVSDK_SETUP_INCLUDE" "$JK2MV_SOURCE/src/CMakeLists.txt" || { echo "ERROR: JK2MV menu target is missing the generated MVSDK setup-header include path." >&2; exit 2; }
grep -Fq "OAGIN_ANDROID_NATIVE_PORT_MINIZIP_INCLUDE" "$JK2MV_SOURCE/libs/minizip/CMakeLists.txt" || { echo "ERROR: JK2MV bundled minizip include export was not rebased to its own source directory." >&2; exit 2; }
grep -Fq "OAGIN_ANDROID_NATIVE_PORT_MONGOOSE_INCLUDE" "$JK2MV_SOURCE/libs/mongoose/CMakeLists.txt" || { echo "ERROR: JK2MV bundled mongoose include export was not rebased to its own source directory." >&2; exit 2; }
grep -Fq "OAGIN_ANDROID_NATIVE_PORT_JPEG_INCLUDE" "$JK2MV_SOURCE/libs/jpeg-9a/CMakeLists.txt" || { echo "ERROR: JK2MV JPEG include export was not rebased to its own source directory." >&2; exit 2; }
grep -Fq "OAGIN_ANDROID_NATIVE_PORT_PNG_INCLUDE" "$JK2MV_SOURCE/libs/libpng/CMakeLists.txt" || { echo "ERROR: JK2MV libpng include export was not rebased to its own source directory." >&2; exit 2; }
grep -Fq "OAGIN_ANDROID_NATIVE_PORT_ZLIB_INCLUDE" "$JK2MV_SOURCE/libs/zlib/CMakeLists.txt" || { echo "ERROR: JK2MV zlib include export was not rebased to its own source directory." >&2; exit 2; }
grep -Fq "OAGIN_ANDROID_NATIVE_PORT_OUTPUT_ROOT" "$JK2MV_SOURCE/src/mvsdk/CMakeLists.txt" || { echo "ERROR: MVSDK shared output path patch is missing." >&2; exit 2; }

mkdir -p "$TMP/sdl2" "$TMP/gl4es"
printf '%s\n' 'void oagin_stub_sdl(void) {}' > "$TMP/stub.c"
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
  -DOAGIN_JK2MV_SOURCE_DIR="$JK2MV_SOURCE" \
  -DCMAKE_SYSTEM_PROCESSOR=aarch64 \
  -DSystemProcessor=arm64 \
  -DANDROID_ABI=arm64-v8a \
  -DGBM=OFF \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON

[[ -s "$TMP/build/mvsdk_setup.h" ]] || { echo "ERROR: pinned MVSDK did not generate mvsdk_setup.h in the CMake binary root." >&2; exit 5; }
[[ -s "$TMP/build/compile_commands.json" ]] || { echo "ERROR: CMake compile_commands.json was not generated." >&2; exit 5; }
grep -Fq "$JK2MV_SOURCE/libs/minizip/include/minizip" "$TMP/build/compile_commands.json" || { echo "ERROR: JK2MV compile commands do not contain the pinned minizip include directory." >&2; exit 5; }
grep -Fq "$JK2MV_SOURCE/libs/mongoose/include" "$TMP/build/compile_commands.json" || { echo "ERROR: JK2MV compile commands do not contain the pinned mongoose include directory." >&2; exit 5; }
grep -Fq "$JK2MV_SOURCE/libs/jpeg-9a/include" "$TMP/build/compile_commands.json" || { echo "ERROR: JK2MV compile commands do not contain the pinned JPEG include directory." >&2; exit 5; }
grep -Fq "$JK2MV_SOURCE/libs/libpng/include" "$TMP/build/compile_commands.json" || { echo "ERROR: JK2MV compile commands do not contain the pinned libpng include directory." >&2; exit 5; }
grep -Fq "$JK2MV_SOURCE/libs/zlib/include" "$TMP/build/compile_commands.json" || { echo "ERROR: JK2MV compile commands do not contain the pinned zlib include directory." >&2; exit 5; }

TARGETS="$(cmake --build "$TMP/build" --target help)"
for target in openjk_mp jampgame cgame ui rd-vanilla openjk_sp openjo_sp jagame jospgame rdsp-vanilla rdjosp-vanilla jk2mvmp; do
  grep -Fq "$target" <<<"$TARGETS" || { echo "ERROR: missing CMake target: $target" >&2; exit 3; }
done
for prefix in jk2mvmenu_ jk2mpgame_ cgame_ ui_; do
  grep -Fq "$prefix" <<<"$TARGETS" || { echo "ERROR: missing JK2MV SDK target family: $prefix" >&2; exit 3; }
done
for forbidden in qvms assetsmv2 q3lcc q3asm; do
  if grep -Fq "$forbidden" <<<"$TARGETS"; then
    echo "ERROR: Android JK2MV must use native ARM64 modules, not QVM target $forbidden." >&2
    exit 3
  fi
done
for linkfile in \
  "$TMP/build/code/CMakeFiles/openjk_sp.dir/link.txt" \
  "$TMP/build/code/CMakeFiles/openjo_sp.dir/link.txt" \
  "$TMP/build/code/game/CMakeFiles/jagame.dir/link.txt" \
  "$TMP/build/codeJK2/game/CMakeFiles/jospgame.dir/link.txt" \
  "$TMP/build/code/rd-vanilla/CMakeFiles/rdsp-vanilla.dir/link.txt" \
  "$TMP/build/code/rd-vanilla/CMakeFiles/rdjosp-vanilla.dir/link.txt" \
  "$TMP/build/codemp/CMakeFiles/openjk_mp.dir/link.txt" \
  "$TMP/build/codemp/game/CMakeFiles/jampgame.dir/link.txt" \
  "$TMP/build/codemp/cgame/CMakeFiles/cgame.dir/link.txt" \
  "$TMP/build/codemp/ui/CMakeFiles/ui.dir/link.txt" \
  "$TMP/build/codemp/rd-vanilla/CMakeFiles/rd-vanilla.dir/link.txt"; do
  [[ -s "$linkfile" ]] || { echo "ERROR: CMake did not generate target link metadata: $linkfile" >&2; exit 4; }
  grep -Fq -- '-Wl,-z,max-page-size=16384' "$linkfile" || { echo "ERROR: target lacks the 16 KB linker flag: $linkfile" >&2; exit 4; }
  grep -Fq 'oagin-native-libs' "$linkfile" || { echo "ERROR: target output is outside the OAgin native library directory: $linkfile" >&2; exit 4; }
done

# Verify the separate JK2MV client, MV menu, and native JK2 game/cgame/UI modules.
for pattern in \
  "*/CMakeFiles/jk2mvmp.dir/link.txt" \
  "*/CMakeFiles/jk2mvmenu_*.dir/link.txt" \
  "*/CMakeFiles/jk2mpgame_*.dir/link.txt" \
  "*/CMakeFiles/cgame_*.dir/link.txt" \
  "*/CMakeFiles/ui_*.dir/link.txt"; do
  matches="$(find "$TMP/build/oagin-jk2mv" -path "$pattern" -type f -print 2>/dev/null)"
  [[ -n "$matches" ]] || { echo "ERROR: JK2MV CMake target has no link metadata: $pattern" >&2; exit 4; }
  while IFS= read -r linkfile; do
    grep -Fq -- '-Wl,-z,max-page-size=16384' "$linkfile" || { echo "ERROR: JK2MV target lacks the 16 KB linker flag: $linkfile" >&2; exit 4; }
    grep -Fq 'oagin-native-libs' "$linkfile" || { echo "ERROR: JK2MV target output is outside the shared OAgin native directory: $linkfile" >&2; exit 4; }
  done <<< "$matches"
done
# Android System.loadLibrary() requires the exact lib<name>.so SONAME.
for spec in \
  "jk2mvmp:libjk2mvmp.so" \
  "jk2mvmenu_arm64:libjk2mvmenu_arm64.so" \
  "jk2mpgame_arm64:libjk2mpgame_arm64.so" \
  "cgame_arm64:libcgame_arm64.so" \
  "ui_arm64:libui_arm64.so"; do
  target="${spec%%:*}"
  soname="${spec#*:}"
  matches="$(find "$TMP/build/oagin-jk2mv" -path "*/CMakeFiles/$target.dir/link.txt" -type f -print 2>/dev/null)"
  [[ -n "$matches" ]] || { echo "ERROR: JK2MV target link metadata is missing: $target" >&2; exit 4; }
  while IFS= read -r linkfile; do
    grep -Fq "$soname" "$linkfile" || {
      echo "ERROR: JK2MV Android target does not emit the expected SONAME $soname: $linkfile" >&2
      exit 4
    }
  done <<< "$matches"
done
SDL_LINKFILE="$TMP/build/oagin-sdl2/CMakeFiles/SDL2.dir/link.txt"
[[ -s "$SDL_LINKFILE" ]] || { echo "ERROR: CMake did not generate the SDL2 link metadata." >&2; exit 4; }
grep -Fq 'libOJK2.so' "$SDL_LINKFILE" || { echo "ERROR: SDL shared library does not use the OJK2 SONAME/output name." >&2; exit 4; }

# Build only the generated GPL JK2MV addon package; this does not compile another engine.
cmake --build "$TMP/build" --target assetsmv
JK2MV_ASSET="$TMP/build/oagin-jk2mv-runtime/base/assetsmv.pk3"
[[ -s "$JK2MV_ASSET" ]] || { echo "ERROR: JK2MV assets target did not produce base/assetsmv.pk3 in the shared runtime output." >&2; exit 4; }
python3 - "$JK2MV_ASSET" <<'PYASSET'
import pathlib, sys, zipfile
path = pathlib.Path(sys.argv[1])
with zipfile.ZipFile(path) as archive:
    bad = archive.testzip()
    if bad is not None or not archive.namelist():
        raise SystemExit(f"ERROR: generated JK2MV assets PK3 is corrupt or empty: {bad}")
print(f"PASS: generated JK2MV assets PK3 ({path.stat().st_size} bytes, valid ZIP).")
PYASSET
VERSION_HEADER="$TMP/build/shared/qcommon/q_version.h"
[[ -s "$VERSION_HEADER" ]] || { echo "ERROR: OpenJK version header was not generated." >&2; exit 5; }
if EXPECTED_GIT_TAG="$(git -C "$SOURCE" describe --tag 2>/dev/null)"; then
  :
else
  EXPECTED_GIT_TAG="archive-f68fcd6815f4"
fi
grep -Fq "#define GIT_TAG \"$EXPECTED_GIT_TAG\"" "$VERSION_HEADER" || {
  echo "ERROR: OpenJK version header does not match the pinned source identity ($EXPECTED_GIT_TAG)." >&2
  exit 5
}
echo "PASS: OpenJK Android CMake graph contains the Jedi Academy MP client, both SP variants, and the separate JK2MV multiplayer client plus native modules."
echo "PASS: OpenJK and JK2MV target link metadata use the shared OAgin native output directory, 16 KB linker flag and Android lib*.so SONAMEs."
echo "PASS: SDL2 is emitted as the unique libOJK2.so SONAME."
echo "PASS: source identity in the engine version header matches the Git tag or pinned archive fallback."
echo "PASS: GL4ES GBM/KMSDRM pkg-config path is disabled for Android."
echo "NOTE: this is a source configure/generate gate with stub SDL2/GL4ES targets; no native code was compiled."
