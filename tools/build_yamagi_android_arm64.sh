#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
NDK_VERSION="28.2.13676358"
API="29"
ABI="arm64-v8a"
BUILD_DIR="$ROOT/.build/yamagi-android-arm64"
SDL_DIR="$BUILD_DIR/SDL2-2.32.10"
STAGE_DIR="$BUILD_DIR/native-stage"

fail() { echo "ERROR: $*" >&2; exit 2; }

[[ -n "$SDK" && -d "$SDK" ]] || fail "ANDROID_SDK_ROOT (or ANDROID_HOME) must point to an installed Android SDK."
NDK="$SDK/ndk/$NDK_VERSION"
[[ -f "$NDK/build/cmake/android.toolchain.cmake" ]] || fail "Pinned Android NDK $NDK_VERSION is missing at $NDK."
[[ -f "$SDK/platforms/android-$API/android.jar" ]] || fail "Android SDK Platform $API is not installed."

CMAKE="$(command -v cmake || true)"
NINJA="$(command -v ninja || true)"
PYTHON="$(command -v python3 || true)"
[[ -n "$CMAKE" && -n "$NINJA" && -n "$PYTHON" ]] || fail "cmake, ninja and python3 are required."
CMAKE_VERSION="$($CMAKE --version | sed -n '1s/.*version \([0-9.]*\).*/\1/p')"
[[ -n "$CMAKE_VERSION" ]] || fail "Could not determine CMake version."
if [[ "$(printf '%s\n' 3.31 "$CMAKE_VERSION" | sort -V | head -n1)" != "3.31" ]]; then
  fail "Yamagi's reviewed CMake configuration requires CMake 3.31 or newer (found $CMAKE_VERSION)."
fi
source "$ROOT/scripts/android_ndk_host.sh"
oagin_ndk_init "$NDK" || fail "Pinned NDK host tools are unavailable for this host."
LLVM_READelf="$OAGIN_NDK_READELF"
LLVM_NM="$OAGIN_NDK_NM"

mkdir -p "$BUILD_DIR"
"$PYTHON" "$ROOT/tools/prepare_yamagi_android.py" --sdl-extract-dir "$SDL_DIR"

# Remove only the ephemeral output directories, never the pinned source tree.
rm -rf "$BUILD_DIR/cmake" "$STAGE_DIR"
mkdir -p "$STAGE_DIR"

"$CMAKE" -S "$ROOT/yamagi-runtime/src/main/cpp/vendor/quake2-8.70" -B "$BUILD_DIR/cmake" \
  -G Ninja \
  -DCMAKE_MAKE_PROGRAM="$NINJA" \
  -DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI="$ABI" \
  -DANDROID_PLATFORM="android-$API" \
  -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
  -DCMAKE_SHARED_LINKER_FLAGS="-Wl,-z,max-page-size=16384 -Wl,-z,common-page-size=16384" \
  -DOAGIN_SDL2_SOURCE_DIR="$SDL_DIR" \
  -DSDL3_SUPPORT=OFF -DCURL_SUPPORT=OFF -DOPENAL_SUPPORT=OFF \
  -DSYSTEMWIDE_SUPPORT=OFF -DXDG_SUPPORT=OFF \
  -DGL1_RENDERER=OFF -DGL3_RENDERER=OFF -DGLES1_RENDERER=OFF \
  -DGLES3_RENDERER=ON -DSOFT_RENDERER=OFF \
  -DSDL_SHARED=ON -DSDL_STATIC=OFF -DSDL_TEST=OFF -DSDL_TESTS=OFF \
  -DSDL_INSTALL=OFF

"$CMAKE" --build "$BUILD_DIR/cmake" --target SDL2 yquake2 game ref_gles3 --parallel

copy_one() {
  local name="$1"; shift
  local candidate=""
  for path in "$@"; do
    if [[ -f "$path" ]]; then candidate="$path"; break; fi
  done
  [[ -n "$candidate" ]] || fail "Build target did not produce $name."
  cp -f "$candidate" "$STAGE_DIR/$name"
}

copy_one libyquake2.so "$BUILD_DIR/cmake/release/libyquake2.so"
copy_one libgame.so "$BUILD_DIR/cmake/release/libgame.so"
copy_one libref_gles3.so "$BUILD_DIR/cmake/release/libref_gles3.so"
SDL_LIB="$(find "$BUILD_DIR/cmake" -type f -name 'libYQ2S.so' -print -quit)"
[[ -n "$SDL_LIB" ]] || fail "SDL2 target did not produce the unique libYQ2S.so SONAME."
cp -f "$SDL_LIB" "$STAGE_DIR/libYQ2S.so"

"$PYTHON" "$ROOT/tools/verify_yamagi_native.py" --library-dir "$STAGE_DIR" --nm "$LLVM_NM" --report "$BUILD_DIR/native-verification.json"

DEST="$ROOT/yamagi-runtime/src/main/jniLibs/$ABI"
mkdir -p "$DEST"
for name in libYQ2S.so libyquake2.so libref_gles3.so libgame.so; do cp -f "$STAGE_DIR/$name" "$DEST/$name"; done

"$PYTHON" - "$ROOT/yamagi-runtime/src/main/assets/yamagi/oagin-yamagi-runtime.json" "$DEST" "$BUILD_DIR/native-verification.json" <<'PY'
import hashlib, json, sys
from pathlib import Path
manifest_path, native_dir, report_path = map(Path, sys.argv[1:])
manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
report = json.loads(report_path.read_text(encoding='utf-8'))
if not report.get('passed'):
    raise SystemExit('Native verifier did not pass; refusing to attest runtime.')
names = ['libYQ2S.so', 'libyquake2.so', 'libref_gles3.so', 'libgame.so']
hashes = {}
for name in names:
    data = (native_dir / name).read_bytes()
    hashes[name] = hashlib.sha256(data).hexdigest()
manifest.update({
    'sdlJavaJniNamespaceRelocated': True,
    'sourceCmakePatched': True,
    'androidGles3RendererConfigured': True,
    'renderer': 'GLES3',
    'engineId': 'yamagi',
    'engineDisplayName': 'Yamagi Quake II',
    'nativeBuildAbi': 'arm64-v8a',
    'nativeBuildNdkVersion': '28.2.13676358',
    'nativeBuildCompleted': True,
    'nativeSonameInventoryVerified': True,
    'native16kAligned': True,
    'androidApi29BuildVerified': True,
    'nativeLibrariesPackagedVerified': True,
    'nativeLibrariesPackaged': names,
    'nativeLibrarySha256': hashes,
    'commercialGameDataBundled': False,
    'externalModsEnabled': False,
    'androidDeviceSmokeTested': False,
    'buildNotes': 'Built with the pinned Android NDK 28.2.13676358 for API 29 / arm64-v8a. All four libraries passed ELF64/AArch64, SONAME, dynamic-symbol, DT_NEEDED and 16 KB PT_LOAD alignment verification. Physical device smoke test remains outstanding.'
})
manifest_path.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
PY

echo "PASS: Yamagi native libraries verified and packaged in $DEST."
