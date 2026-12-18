#!/usr/bin/env bash
# Build exactly the pinned Q2REPRO Android ARM64 runtime. No other engine is touched.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UPSTREAM="https://github.com/Paril/q2repro.git"
UPSTREAM_COMMIT="d9b759715e798cdba37200998607152480231850"
RERELEASE_GAME_COMMIT="e4e233a5f38bd0a7c2c143916723386051241091"
Q2PROTO_COMMIT="17cdce41baa1032dee9e79cfe2f110a90f7b13e8"
SDL3_VERSION="3.4.14"
SDL3_SHA256="30d4aa2b3037718142b32dffd4e72f917ebb6cc5227150e7bb9c45efb2153aeb"
NDK_VERSION="28.2.13676358"
API="29"
ABI="arm64-v8a"
JOBS="${OAGIN_BUILD_JOBS:-4}"
RUN_KEY="${GITHUB_RUN_ID:-local}-${GITHUB_RUN_ATTEMPT:-1}"
CACHE="$ROOT/.cache/q2repro-$UPSTREAM_COMMIT"
WORK="$ROOT/.build/q2repro-android-arm64-$RUN_KEY"
SOURCE="$CACHE"
BUILD="$WORK/build"
STAGE="$WORK/native-stage"

fail() { echo "ERROR: $*" >&2; exit 2; }
for tool in git python3 curl tar sha256sum patchelf cmake ninja pkg-config; do
  command -v "$tool" >/dev/null 2>&1 || fail "Required host tool missing: $tool"
done

SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
[[ -n "$SDK" && -d "$SDK" ]] || fail "ANDROID_SDK_ROOT or ANDROID_HOME must point to an Android SDK."
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-$SDK/ndk/$NDK_VERSION}}"
[[ -f "$NDK/source.properties" ]] || fail "Pinned Android NDK $NDK_VERSION is missing."
ACTUAL_NDK="$(sed -n 's/^Pkg.Revision[[:space:]]*=[[:space:]]*//p' "$NDK/source.properties" | head -n1)"
[[ "$ACTUAL_NDK" == "$NDK_VERSION" ]] || fail "Expected NDK $NDK_VERSION, found $ACTUAL_NDK."
[[ -f "$SDK/platforms/android-$API/android.jar" ]] || fail "Android SDK Platform $API is not installed."

# Q2REPRO's reviewed source requires Meson 1.10.0 or newer. Use the
# upstream source archive directly so this build does not depend on host pip.
MESON_VERSION="1.10.0"
MESON_SHA256="8071860c1f46a75ea34801490fd1c445c9d75147a65508cd3a10366a7006cc1c"
MESON_ROOT="$ROOT/.cache/tools/meson-$MESON_VERSION"
MESON_ARCHIVE="$ROOT/.cache/tools/meson-$MESON_VERSION.tar.gz"
if [[ ! -f "$MESON_ROOT/meson.py" ]]; then
  mkdir -p "$(dirname "$MESON_ROOT")"
  curl --fail --location --retry 4 \
    "https://github.com/mesonbuild/meson/releases/download/$MESON_VERSION/meson-$MESON_VERSION.tar.gz" \
    --output "$MESON_ARCHIVE"
  printf '%s  %s\n' "$MESON_SHA256" "$MESON_ARCHIVE" | sha256sum --check --strict
  rm -rf "$MESON_ROOT"
  mkdir -p "$MESON_ROOT"
  tar -xzf "$MESON_ARCHIVE" --strip-components=1 -C "$MESON_ROOT"
fi
MESON=(python3 "$MESON_ROOT/meson.py")
"${MESON[@]}" --version

source "$ROOT/scripts/android_ndk_host.sh"
oagin_ndk_init "$NDK" || fail "Pinned NDK host tools are unavailable."
BIN="$OAGIN_NDK_BIN"
CC="$BIN/aarch64-linux-android${API}-clang$OAGIN_NDK_EXE_SUFFIX"
CXX="$BIN/aarch64-linux-android${API}-clang++$OAGIN_NDK_EXE_SUFFIX"
AR="$BIN/llvm-ar$OAGIN_NDK_EXE_SUFFIX"
STRIP="$BIN/llvm-strip$OAGIN_NDK_EXE_SUFFIX"
NM="$BIN/llvm-nm$OAGIN_NDK_EXE_SUFFIX"
READELF="$BIN/llvm-readelf$OAGIN_NDK_EXE_SUFFIX"
CXX_RUNTIME="$OAGIN_NDK_CXX_RUNTIME"
for path in "$CC" "$CXX" "$AR" "$STRIP" "$NM" "$READELF" "$CXX_RUNTIME"; do
  [[ -e "$path" ]] || fail "Required NDK tool/runtime is missing: $path"
done

mkdir -p "$(dirname "$CACHE")" "$WORK" "$STAGE"
if [[ ! -d "$SOURCE/.git" ]]; then
  git clone --filter=blob:none --recurse-submodules "$UPSTREAM" "$SOURCE"
fi
git -C "$SOURCE" fetch origin "$UPSTREAM_COMMIT"
git -C "$SOURCE" checkout --force --detach "$UPSTREAM_COMMIT"
git -C "$SOURCE" submodule sync --recursive
git -C "$SOURCE" submodule update --init --recursive
[[ "$(git -C "$SOURCE" rev-parse HEAD)" == "$UPSTREAM_COMMIT" ]] || fail "Q2REPRO commit pin mismatch."
[[ "$(git -C "$SOURCE" rev-parse HEAD:subprojects/rerelease-game)" == "$RERELEASE_GAME_COMMIT" ]] || fail "Rerelease game submodule pin mismatch."
[[ "$(git -C "$SOURCE" rev-parse HEAD:q2proto)" == "$Q2PROTO_COMMIT" ]] || fail "q2proto submodule pin mismatch."
git -C "$SOURCE" submodule status --recursive

# SDL3 3.4.14's WrapDB Meson backend does not implement Android. Build the
# exact upstream SDL3 source with its Android-aware CMake project and expose the
# installed sdl3.pc to Q2REPRO's Meson dependency resolver.
SDL_ARCHIVE="$ROOT/.cache/tools/SDL3-$SDL3_VERSION.tar.gz"
SDL_SOURCE="$ROOT/.cache/tools/SDL3-$SDL3_VERSION"
SDL_SOURCE_STAMP="$SDL_SOURCE/.oagin-source-archive.sha256"
SDL_BUILD="$WORK/sdl3-build"
SDL_PREFIX="$WORK/sdl3-install"
mkdir -p "$(dirname "$SDL_ARCHIVE")"
if [[ ! -s "$SDL_ARCHIVE" ]] || ! printf '%s  %s\n' "$SDL3_SHA256" "$SDL_ARCHIVE" | sha256sum --check --status; then
  curl --fail --location --retry 4 \
    "https://github.com/libsdl-org/SDL/releases/download/release-$SDL3_VERSION/SDL3-$SDL3_VERSION.tar.gz" \
    --output "$SDL_ARCHIVE"
fi
printf '%s  %s\n' "$SDL3_SHA256" "$SDL_ARCHIVE" | sha256sum --check --strict
if [[ ! -f "$SDL_SOURCE/CMakeLists.txt" || ! -f "$SDL_SOURCE_STAMP" \
      || "$(cat "$SDL_SOURCE_STAMP" 2>/dev/null || true)" != "$SDL3_SHA256" ]]; then
  rm -rf "$SDL_SOURCE"
  mkdir -p "$SDL_SOURCE"
  tar -xzf "$SDL_ARCHIVE" --strip-components=1 -C "$SDL_SOURCE"
  printf '%s\n' "$SDL3_SHA256" > "$SDL_SOURCE_STAMP"
fi

python3 "$ROOT/tools/prepare_q2repro_android.py" \
  --source-dir "$SOURCE" \
  --sdl-source-dir "$SDL_SOURCE" \
  --java-destination "$ROOT/q2repro-runtime/src/main/java/com/oagin/q2repro/sdl"

rm -rf "$SDL_BUILD" "$SDL_PREFIX"
cmake -S "$SDL_SOURCE" -B "$SDL_BUILD" \
  -DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI="$ABI" \
  -DANDROID_PLATFORM="android-$API" \
  -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX="$SDL_PREFIX" \
  -DCMAKE_INSTALL_LIBDIR=lib \
  -DCMAKE_INSTALL_INCLUDEDIR=include \
  -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
  -DSDL_SHARED=ON -DSDL_STATIC=OFF \
  -DSDL_INSTALL=ON -DSDL_ANDROID_JAR=OFF \
  -DSDL_TESTS=OFF -DSDL_TEST_LIBRARY=OFF -DSDL_EXAMPLES=OFF \
  -DSDL_OPENGL=OFF -DSDL_OPENGLES=ON -DSDL_VULKAN=OFF \
  -DSDL_VIDEO=ON -DSDL_AUDIO=ON \
  -DSDL_HIDAPI=OFF
cmake --build "$SDL_BUILD" --parallel "$JOBS"
cmake --install "$SDL_BUILD"
[[ -s "$SDL_PREFIX/lib/pkgconfig/sdl3.pc" ]] || fail "SDL3 CMake install did not produce sdl3.pc."
[[ -s "$SDL_PREFIX/lib/libSDL3.so" ]] || fail "SDL3 CMake install did not produce libSDL3.so."
PKG_CONFIG="$(command -v pkg-config)"
export PKG_CONFIG_PATH="$SDL_PREFIX/lib/pkgconfig"
export PKG_CONFIG_LIBDIR="$SDL_PREFIX/lib/pkgconfig"
export PKG_CONFIG="$PKG_CONFIG"
test "$(pkg-config --modversion sdl3)" = "$SDL3_VERSION" || fail "Q2REPRO pkg-config resolver did not select SDL3 $SDL3_VERSION."

# Android cross file: NDK clang targets API 29; all shared objects use 16 KB ELF segments.
CROSS="$WORK/android-arm64.ini"
cat > "$CROSS" <<EOF
[binaries]
c = '$CC'
cpp = '$CXX'
ar = '$AR'
strip = '$STRIP'
nm = '$NM'
pkg-config = '$PKG_CONFIG'
[host_machine]
system = 'android'
subsystem = 'android'
kernel = 'linux'
cpu_family = 'aarch64'
cpu = 'armv8-a'
endian = 'little'
[properties]
needs_exe_wrapper = true
[built-in options]
c_link_args = ['-Wl,-z,max-page-size=16384', '-Wl,-z,common-page-size=16384']
cpp_link_args = ['-Wl,-z,max-page-size=16384', '-Wl,-z,common-page-size=16384']
EOF

rm -rf "$BUILD" "$STAGE"
mkdir -p "$STAGE"
"${MESON[@]}" setup "$BUILD" "$SOURCE" \
  --cross-file "$CROSS" \
  --buildtype=release \
  --wrap-mode=default \
  -Ddefault_library=static \
  -Dsdl3=enabled \
  -Dzlib=enabled \
  -Dlibpng=enabled \
  -Dlibjpeg=enabled \
  -Dlibcurl=disabled \
  -Davcodec=disabled \
  -Dopenal=disabled \
  -Dsoftware-sound=enabled \
  -Dopengl-es1=true \
  -Dx11=disabled \
  -Dwayland=disabled \
  -Dsystem-console=false \
  -Dsystem-wide=false \
  -Dclient-ui=true \
  -Dclient-gtv=false \
  -Danticheat-server=false \
  -Dmvd-client=false \
  -Dmvd-server=false \
  -Dmd3=true \
  -Dmd5=true \
  -Dsave-games=true \
  -Dtests=false \
  -Ddebug=false \
  -Dzlib-ng:force-sse2=false

# Resolve the exact Meson output paths (the game-copy custom target is under baseq2/).
python3 "$ROOT/tools/build_q2repro_targets.py" \
  --meson "$MESON_ROOT/meson.py" \
  --source-dir "$SOURCE" \
  --build-dir "$BUILD" \
  --jobs "$JOBS"

find_one() {
  local name="$1"; shift
  local candidate=""
  for root in "$@"; do
    candidate="$(find "$root" -type f -name "$name" -print -quit 2>/dev/null || true)"
    [[ -n "$candidate" ]] && break
  done
  [[ -n "$candidate" ]] || fail "Build did not produce required output: $name"
  printf '%s\n' "$candidate"
}

Q2REPRO_SO="$(find_one libq2repro.so "$BUILD")"
SDL3_SO="$(find_one 'libSDL3.so*' "$SDL_PREFIX/lib")"
GAME_SO="$(find_one game_arm64.so "$BUILD")"

cp -f "$Q2REPRO_SO" "$STAGE/libq2repro.so"
cp -f "$SDL3_SO" "$STAGE/libOQ2SDL3.so"
cp -f "$GAME_SO" "$STAGE/libOQ2Game.so"
cp -f "$CXX_RUNTIME" "$STAGE/libOQ2Cxx.so"

# Give the Core its own SDL/C++ SONAMEs. The app's other engines can keep their
# independently pinned runtimes without a process-wide SONAME collision.
patchelf --set-soname libOQ2SDL3.so "$STAGE/libOQ2SDL3.so"
patchelf --set-soname libOQ2Cxx.so "$STAGE/libOQ2Cxx.so"
patchelf --set-soname libq2repro.so "$STAGE/libq2repro.so"
patchelf --set-soname libOQ2Game.so "$STAGE/libOQ2Game.so"
for so in "$STAGE"/*.so; do
  while IFS= read -r needed; do
    case "$needed" in
      libSDL3.so|libSDL3.so.*)
        patchelf --replace-needed "$needed" libOQ2SDL3.so "$so"
        ;;
    esac
  done < <(patchelf --print-needed "$so")
  if patchelf --print-needed "$so" | grep -Fxq 'libc++_shared.so'; then
    patchelf --replace-needed libc++_shared.so libOQ2Cxx.so "$so"
  fi
  "$STRIP" --strip-unneeded "$so"
done

python3 "$ROOT/tools/verify_q2repro_native.py" \
  --library-dir "$STAGE" \
  --readelf "$READELF" \
  --nm "$NM" \
  --report "$WORK/native-verification.json"

BUILD_NUMBER="${GITHUB_RUN_ID:-$(date +%s)}"
[[ "$BUILD_NUMBER" =~ ^[0-9]{5,20}$ ]] || fail "Core build number must be a numeric Actions run ID."
OUTPUT="$WORK/core-release"
python3 "$ROOT/scripts/package_q2repro_core.py" \
  --native-dir "$STAGE" \
  --upstream-dir "$SOURCE" \
  --sdl-source-dir "$SDL_SOURCE" \
  --build-number "$BUILD_NUMBER" \
  --output-dir "$OUTPUT"

echo "PASS: Q2REPRO Android ARM64 native build completed in isolation."
echo "Core package: $OUTPUT/OAgin-ARM64-q2repro-$BUILD_NUMBER.tar.gz"
echo "Source: $UPSTREAM_COMMIT"
echo "SDL3: $SDL3_VERSION ($SDL3_SHA256)"
echo "NDK: $NDK_VERSION / API $API / $ABI"
echo "Verified native output: $STAGE"
