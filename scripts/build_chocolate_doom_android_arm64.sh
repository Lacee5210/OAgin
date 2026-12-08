#!/usr/bin/env bash
# Build the four Chocolate Doom SDL_main entrypoints and their unique SDL2 library for Android ARM64.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MOD="$ROOT/chocolate-doom-runtime"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"
[[ -n "$NDK" && -f "$NDK/build/cmake/android.toolchain.cmake" ]] || {
    echo "ERROR: set ANDROID_NDK_HOME to an installed Android NDK (r27+)." >&2; exit 2;
}
CMAKE_BIN="${CMAKE:-cmake}"
command -v "$CMAKE_BIN" >/dev/null 2>&1 || { echo "ERROR: CMake 3.22.1+ is required." >&2; exit 2; }
command -v ninja >/dev/null 2>&1 || { echo "ERROR: Ninja is required." >&2; exit 2; }
source "$ROOT/scripts/android_ndk_host.sh"
oagin_ndk_init "$NDK" || exit $?
READ_ELF="$OAGIN_NDK_READELF"
[[ -x "$READ_ELF" ]] || { echo "ERROR: NDK llvm-readelf not found: $READ_ELF" >&2; exit 2; }
# SDL 2.32.10's Android CMake glue still compiles the NDK's legacy cpufeatures source.
# Keep the dependency explicit and fail early with an actionable toolchain message.
[[ -s "$NDK/sources/android/cpufeatures/cpu-features.c" ]] || {
    echo "ERROR: this pinned SDL 2.32.10 source requires the NDK cpufeatures compatibility source; install a supported NDK that still provides sources/android/cpufeatures/cpu-features.c." >&2
    exit 2
}

bash "$ROOT/scripts/import_chocolate_doom_runtime.sh"
BUILD="$MOD/build/oagin-arm64"
OUT="$BUILD/lib"
DEST="$MOD/src/main/jniLibs/arm64-v8a"
rm -rf "$BUILD"
mkdir -p "$OUT" "$DEST"
"$CMAKE_BIN" -S "$MOD/src/main/cpp" -B "$BUILD" -G Ninja \
    -DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" \
    -DANDROID_NDK="$NDK" -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-29 \
    -DANDROID_STL=c++_shared -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_LIBRARY_OUTPUT_DIRECTORY="$OUT" \
    -DCMAKE_ARCHIVE_OUTPUT_DIRECTORY="$OUT" \
    -DSDL_SHARED=ON -DSDL_STATIC=OFF -DSDL_TEST=OFF
"$CMAKE_BIN" --build "$BUILD" --parallel "${OAGIN_BUILD_JOBS:-2}" \
    --target chocolate-doom chocolate-heretic chocolate-hexen chocolate-strife
for name in libCDSL.so libcdoom.so libcheretic.so libchexen.so libcstrife.so; do
    [[ -s "$OUT/$name" ]] || { echo "ERROR: native build did not produce $name" >&2; exit 1; }
    cp "$OUT/$name" "$DEST/$name"
done
python3 "$ROOT/scripts/verify_chocolate_doom_runtime.py" --directory "$DEST" --readelf "$READ_ELF" --attest

echo "PASS: Chocolate Doom 3.1.1 / SDL 2.32.10 ARM64 libraries built and verified."
echo "PENDING: physical Android device testing (graphics, sound, controls, suspend/resume)."
