#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
ARCHIVE="$ROOT/third_party/sources/fteqw-master.zip"
SOURCE_DIR="${OAGIN_FTEQW_SOURCE_DIR:-$ROOT/third_party/fteqw-master}"
MODULE="$ROOT/fteqw-runtime"
BUILD_DIR="${OAGIN_FTEQW_BUILD_DIR:-$ROOT/build/fteqw-android-arm64}"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"

if [[ -z "$NDK" || ! -f "$NDK/source.properties" ]]; then
  echo "Set ANDROID_NDK_HOME to a valid Android NDK r27+ installation." >&2
  exit 2
fi
NDK_REVISION="$(sed -n 's/^Pkg.Revision *= *//p' "$NDK/source.properties" | head -n1)"
NDK_MAJOR="${NDK_REVISION%%.*}"
if [[ ! "$NDK_MAJOR" =~ ^[0-9]+$ ]] || (( NDK_MAJOR < 27 )); then
  echo "Android NDK r27 or newer is required; found ${NDK_REVISION:-unknown}." >&2
  exit 2
fi
[[ -f "$ARCHIVE" ]] || { echo "Retained FTEQW source archive missing: $ARCHIVE" >&2; exit 2; }

if [[ -n "${OAGIN_FTEQW_SOURCE_DIR:-}" ]]; then
  OAGIN_FTEQW_ARCHIVE="$ARCHIVE" OAGIN_FTEQW_SOURCE_DIR="$SOURCE_DIR" bash "$ROOT/scripts/import_fteqw_runtime.sh"
else
  bash "$ROOT/scripts/import_fteqw_runtime.sh"
fi
[[ -f "$SOURCE_DIR/CMakeLists.txt" ]] || { echo "FTEQW source tree not found: $SOURCE_DIR" >&2; exit 3; }

# Patch only the temporary extracted source tree; fail closed if upstream drifted.
python3 "$ROOT/tools/patch_fteqw_android_source.py" "$SOURCE_DIR"

# Every new native build starts unverified. No launch adapter may consume a stale .so/manifest state.
python3 - "$MODULE/src/main/assets/fte/oagin-fteqw-runtime.json" <<'PY'
import json, pathlib, sys
p = pathlib.Path(sys.argv[1])
d = json.loads(p.read_text())
d.update(nativeBuildCompleted=False, nativeBuildAbi='', nativeBuildMethod='', native16kAligned=False, nativeLibrariesPackaged=[], androidApi29Verified=False)
p.write_text(json.dumps(d, indent=2) + '\n')
PY
rm -f "$MODULE/src/main/jniLibs/arm64-v8a/libftedroid.so"
rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR" "$MODULE/src/main/jniLibs/arm64-v8a"

PREBUILT="$(find "$NDK/toolchains/llvm/prebuilt" -mindepth 1 -maxdepth 1 -type d -print -quit)"
[[ -n "$PREBUILT" ]] || { echo "Could not locate NDK LLVM toolchain." >&2; exit 3; }
TOOLCHAIN="$NDK/build/cmake/android.toolchain.cmake"
[[ -f "$TOOLCHAIN" ]] || { echo "Android CMake toolchain missing: $TOOLCHAIN" >&2; exit 3; }

cmake -S "$SOURCE_DIR" -B "$BUILD_DIR" \
  -DCMAKE_TOOLCHAIN_FILE="$TOOLCHAIN" \
  -DANDROID_ABI=arm64-v8a \
  -DANDROID_PLATFORM=android-29 \
  -DANDROID_STL=c++_static \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
  -DCMAKE_SHARED_LINKER_FLAGS='-Wl,-z,max-page-size=16384 -Wl,-z,common-page-size=16384' \
  -DCMAKE_MODULE_LINKER_FLAGS='-Wl,-z,max-page-size=16384 -Wl,-z,common-page-size=16384' \
  -DFTE_ENGINE_FTEDROID=ON \
  -DFTE_DEP_ZLIB=ON \
  -DFTE_DEP_BZIP2=OFF \
  -DFTE_DEP_JPEG=OFF \
  -DFTE_DEP_DBUS=OFF \
  -DFTE_DEP_PNG=OFF \
  -DFTE_DEP_FREETYPE=OFF \
  -DFTE_DEP_VORBISFILE=OFF \
  -DFTE_DEP_GNUTLS=OFF \
  -DFTE_DEP_SDL3=OFF \
  -DFTE_DEP_DRACO=OFF \
  -DFTE_PLUG_ODE=OFF \
  -DFTE_PLUG_FFMPEG=OFF \
  -DFTE_PLUG_MODELS=OFF

# Quake III PK3 support depends on zlib. Do not quietly produce an engine without it.
python3 - "$BUILD_DIR/CMakeCache.txt" <<'PY'
import pathlib, re, sys
text = pathlib.Path(sys.argv[1]).read_text(errors='replace')
libraries = re.findall(r'^ZLIB_LIBRARY(?:_RELEASE|_DEBUG)?:[^=]+=([^\n]+)$', text, re.M)
include_dirs = re.findall(r'^ZLIB_INCLUDE_DIR:PATH=([^\n]+)$', text, re.M)
usable_library = any(value and 'NOTFOUND' not in value and pathlib.Path(value).exists() for value in libraries)
usable_include = any(value and 'NOTFOUND' not in value and pathlib.Path(value).is_dir() for value in include_dirs)
if not usable_library or not usable_include:
    raise SystemExit("CMake did not find a usable NDK zlib library and include directory. FTEQW PK3 support would be incomplete.")
PY
python3 "$ROOT/tools/verify_fteqw_android_backend.py" "$BUILD_DIR/compile_commands.json"
cmake --build "$BUILD_DIR" --target ftedroid --config Release --parallel "${OAGIN_BUILD_JOBS:-2}"

BUILT_LIBRARY="$(find "$BUILD_DIR" -type f -name 'libftedroid.so' -print -quit)"
[[ -n "$BUILT_LIBRARY" ]] || { echo "CMake completed but libftedroid.so was not produced." >&2; exit 5; }
install -m 0644 "$BUILT_LIBRARY" "$MODULE/src/main/jniLibs/arm64-v8a/libftedroid.so"

ANDROID_NDK_HOME="$NDK" bash "$ROOT/scripts/verify_fteqw_runtime.sh"
