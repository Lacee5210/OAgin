#!/usr/bin/env bash
# Build only the isolated DOOM 3 BFG Android ARM64 native runtime.
# This script is invoked only by the manual per-engine workflow or build_one_android_arm64.sh.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# Keep the expensive source checkout and Ninja object tree outside the Actions
# workspace. actions/checkout runs git clean -ffdx and removes ignored in-tree
# caches between jobs; the HOME cache survives and enables BFG-only retries to
# reuse already compiled objects after a verifier or packaging-only failure.
CACHE_ROOT="${OAGIN_DOOM3BFG_CACHE_ROOT:-${HOME}/.cache/oagin/doom3bfg}"
SOURCE="${OAGIN_DOOM3BFG_SOURCE:-$CACHE_ROOT/upstream}"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"
JOBS="${OAGIN_BUILD_JOBS:-2}"
BUILD_DIR="${OAGIN_DOOM3BFG_BUILD_DIR:-$CACHE_ROOT/build/arm64-v8a}"
NATIVE_DIR="$ROOT/doom3bfg-runtime/src/main/jniLibs/arm64-v8a"
MANIFEST="$ROOT/doom3bfg-runtime/src/main/assets/doom3bfg/oagin-doom3bfg-runtime.json"
export OAGIN_DOOM3BFG_CACHE_ROOT="$CACHE_ROOT"
export OAGIN_DOOM3BFG_SOURCE="$SOURCE"

fail() { echo "ERROR: $*" >&2; exit 2; }

[[ -n "$NDK" && -f "$NDK/source.properties" ]] || fail "ANDROID_NDK_HOME must point to Android NDK r28c."
ACTUAL_NDK="$(sed -n 's/^Pkg.Revision[[:space:]]*=[[:space:]]*//p' "$NDK/source.properties" | head -n1)"
[[ "$ACTUAL_NDK" == "28.2.13676358" ]] || fail "DOOM 3 BFG requires NDK 28.2.13676358; found ${ACTUAL_NDK:-unknown}."
[[ -f "$NDK/build/cmake/android.toolchain.cmake" ]] || fail "NDK CMake toolchain is missing."
command -v cmake >/dev/null 2>&1 || fail "CMake is required."
command -v ninja >/dev/null 2>&1 || fail "Ninja is required."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."

# Source import/patching is separate from compilation and remains idempotent.
bash "$ROOT/scripts/import_doom3bfg_runtime.sh"
python3 "$ROOT/scripts/verify_doom3bfg_source.py" --source "$SOURCE"

# Invalidate only this engine's attestation before doing any work. Preserve
# the persistent BFG object tree when the source/NDK/ABI configuration matches.
python3 - "$MANIFEST" <<'PYINVALIDATE'
import json, pathlib, sys
p = pathlib.Path(sys.argv[1])
data = json.loads(p.read_text(encoding="utf-8"))
data.update({
    "nativeBuildCompleted": False,
    "nativeBuildNdkVersion": "",
    "nativeBuildAbi": "",
    "native16kAligned": False,
    "nativeSonameInventoryVerified": False,
    "nativeLibrariesPackaged": [],
    "nativeLibrarySha256": {},
})
p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
PYINVALIDATE

CONFIG_STAMP="$BUILD_DIR/.oagin-doom3bfg-config"
EXPECTED_CONFIG="$(printf 'source=%s\nsource_commit=%s\nndk=%s\nabi=arm64-v8a\napi=29\nstl=c++_shared\n' \
  "$SOURCE" "$EXPECTED_COMMIT" "$NDK")"
if [[ -d "$BUILD_DIR" && -f "$BUILD_DIR/CMakeCache.txt" ]]; then
  if [[ ! -f "$CONFIG_STAMP" || "$(cat "$CONFIG_STAMP")" != "$EXPECTED_CONFIG" ]]; then
    echo "BFG cache configuration changed; invalidating only $BUILD_DIR."
    rm -rf "$BUILD_DIR"
  else
    echo "Reusing persistent DOOM 3 BFG CMake/Ninja cache: $BUILD_DIR"
  fi
elif [[ -e "$BUILD_DIR" && ! -f "$BUILD_DIR/CMakeCache.txt" ]]; then
  echo "Incomplete BFG CMake cache; invalidating only $BUILD_DIR."
  rm -rf "$BUILD_DIR"
fi
mkdir -p "$BUILD_DIR" "$NATIVE_DIR"

echo "============================================================"
echo "OAgin isolated DOOM 3 BFG native build"
echo "Upstream commit: 413a7b318078286ce5c4f2c4c1923491586999c1"
echo "ABI: arm64-v8a"
echo "NDK: $ACTUAL_NDK"
echo "Renderer: OpenGL ES 3 (Vulkan disabled)"
echo "SDL2/OpenAL Soft/Oboe: static"
echo "============================================================"

cmake -S "$SOURCE/Q3E/src/main/jni" -B "$BUILD_DIR" -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a \
  -DANDROID_PLATFORM=android-29 \
  -DANDROID_STL=c++_shared \
  -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
  -DDIII4A_PRODUCT_FLAVOR=github \
  -DGAME_DOOM3=OFF \
  -DGAME_RTCW=OFF \
  -DGAME_QUAKE3=OFF \
  -DGAME_QUAKE2=OFF \
  -DGAME_QUAKE1=OFF \
  -DGAME_TDM=OFF \
  -DGAME_DOOM3BFG=ON \
  -DGAME_DOOM=OFF \
  -DGAME_ETW=OFF \
  -DGAME_REALRTCW=OFF \
  -DGAME_JK=OFF \
  -DGAME_FTEQW=OFF \
  -DGAME_URT=OFF \
  -DGAME_OPENMOHAA=OFF \
  -DGAME_WOLF3D=OFF \
  -DGAME_SKINDEEP=OFF \
  -DGAME_QC=OFF \
  -DGAME_ICARUS=OFF \
  -DGAME_SERIOUSSAM=OFF \
  -DGAME_XASH3D=OFF \
  -DGAME_SOURCE=OFF \
  -DGAME_Q3RALLY=OFF \
  -DGAME_QUAKES=OFF \
  -DGAME_DNF=OFF \
  -DLIBTYPE=STATIC \
  -DFFMPEG=OFF \
  -DBINKDEC=ON \
  -DSDL_SHARED=OFF \
  -DSDL_STATIC=ON \
  -DSDL_STATIC_PIC=ON

# CMake's cache is reusable only for this exact pinned source, NDK and ABI/API.
printf '%s' "$EXPECTED_CONFIG" > "$CONFIG_STAMP"

# Build only the BFG engine and its dedicated Q3E JNI loader. SDL2, OpenAL Soft,
# Oboe and libdwarf are built only as dependencies of these targets.
cmake --build "$BUILD_DIR" --target q3eloader RBDoom3BFG --parallel "$JOBS"

copy_required_library() {
  local name="$1"
  local found
  found="$(find "$BUILD_DIR" -type f -name "$name" -print -quit)"
  [[ -n "$found" && -s "$found" ]] || fail "Expected BFG native library was not produced: $name"
  install -m 0644 "$found" "$NATIVE_DIR/$name"
}

copy_required_library "libRBDoom3BFG.so"
copy_required_library "libq3eloader.so"

CXX_RUNTIME="$(find "$NDK/toolchains/llvm/prebuilt" -type f -path '*/sysroot/usr/lib/aarch64-linux-android/libc++_shared.so' -print -quit)"
[[ -n "$CXX_RUNTIME" && -s "$CXX_RUNTIME" ]] || fail "Pinned NDK libc++_shared.so was not found."
install -m 0644 "$CXX_RUNTIME" "$NATIVE_DIR/libc++_shared.so"

# NDK tool binaries may be symlinks. find -type f silently misses those,
# so probe every host-tag candidate with -x instead of requiring a regular file.
READELF=""
for candidate in "$NDK"/toolchains/llvm/prebuilt/*/bin/llvm-readelf; do
  if [[ -x "$candidate" ]]; then
    READELF="$candidate"
    break
  fi
done
if [[ -z "$READELF" ]] && command -v llvm-readelf >/dev/null 2>&1; then
  READELF="$(command -v llvm-readelf)"
fi
[[ -n "$READELF" && -x "$READELF" ]] || fail "NDK llvm-readelf is missing or not executable under $NDK/toolchains/llvm/prebuilt/*/bin."
python3 "$ROOT/scripts/verify_doom3bfg_native.py" \
  --directory "$NATIVE_DIR" \
  --readelf "$READELF" \
  --ndk-version "$ACTUAL_NDK"

echo "PASS: the isolated DOOM 3 BFG ARM64 native runtime was built and verified."
echo "NOTE: the Q3E Java/JNI host is not yet integrated into OAgin; this is not a playable APK."
