#!/usr/bin/env bash
# Build the pinned JK2MV Android ARM64 multiplayer client with OAgin SDL2/GL4ES.
set -Eeuo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SDK_ROOT="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-$HOME/Android/Sdk}}"
NDK_VERSION="28.2.13676358"
JK2MV_COMMIT="7d601454c3db68492289d4d4e3dc30bff39e4246"
MVSDK_COMMIT="4c7c463638192aead1ff3de8a88cc5de266bf3a2"
UPSTREAM="https://github.com/mvdevs/jk2mv.git"
BUILD_ROOT="${OAGIN_JK2MV_BUILD_DIR:-$ROOT/.build/jk2mv-arm64}"
SOURCE="$BUILD_ROOT/source"; CMAKE_BUILD="$BUILD_ROOT/cmake"
NDK_ROOT="${ANDROID_NDK_HOME:-$SDK_ROOT/ndk/$NDK_VERSION}"
SDL_SOURCE="$ROOT/openjk-runtime/src/main/jni/SDL2"; GL4ES_SOURCE="$ROOT/openjk-runtime/src/main/jni/gl4es"
SDL_LIBRARY="$ROOT/openjk-runtime/src/main/jniLibs/arm64-v8a/libOJK2.so"
GL_LIBRARY="$ROOT/openjk-runtime/src/main/jniLibs/arm64-v8a/libGL.so"
OUT_NATIVE="$ROOT/jk2mv-runtime/src/main/jniLibs/arm64-v8a"
OUT_ASSETS="$ROOT/jk2mv-runtime/src/main/assets/jk2mv"
OUT_MENU="$OUT_ASSETS/runtime/jk2mvmenu_arm64.so"; OUT_PK3="$OUT_ASSETS/base/assetsmv.pk3"
LOG_DIR="$ROOT/artifacts/jk2mv"
mkdir -p "$BUILD_ROOT" "$LOG_DIR"
fail() { echo "ERROR: $*" >&2; exit 2; }
for cmd in git python3 sha256sum find; do command -v "$cmd" >/dev/null 2>&1 || fail "Missing host command: $cmd"; done
[[ -d "$SDK_ROOT" ]] || fail "Android SDK not found at $SDK_ROOT (set ANDROID_SDK_ROOT)."
[[ -s "$NDK_ROOT/source.properties" ]] || fail "Pinned Android NDK $NDK_VERSION missing at $NDK_ROOT."
[[ -x "$SDK_ROOT/cmake/3.22.1/bin/cmake" ]] || fail "Android SDK CMake 3.22.1 missing."
command -v ninja >/dev/null 2>&1 || fail "Ninja is required on the WSL/Linux host."
if [[ ! -f "$SDL_SOURCE/include/SDL.h" || ! -f "$GL4ES_SOURCE/include/GL/gl.h" ]]; then
  bash "$ROOT/scripts/bootstrap_openjk_android_dependencies.sh"
fi
[[ -f "$SDL_SOURCE/include/SDL.h" ]] || fail "SDL2 headers missing after OpenJK bootstrap."
[[ -s "$SDL_LIBRARY" ]] || fail "OAgin SDL2 JNI library missing."
[[ -s "$GL_LIBRARY" ]] || fail "OAgin GL4ES JNI library missing."
[[ -d "$GL4ES_SOURCE/include" ]] || fail "GL4ES headers missing."
source "$ROOT/scripts/android_ndk_host.sh"
_oagin_detect_ndk_host || fail "Cannot identify Android NDK host tag."
HOST_TAG="$OAGIN_NDK_HOST_TAG"
[[ -x "$NDK_ROOT/toolchains/llvm/prebuilt/$HOST_TAG/bin/clang" ]] || fail "NDK compiler missing for $HOST_TAG."
CMAKE="$SDK_ROOT/cmake/3.22.1/bin/cmake"
if [[ ! -d "$SOURCE/.git" ]]; then rm -rf "$SOURCE"; git clone --filter=blob:none "$UPSTREAM" "$SOURCE"; fi
git -C "$SOURCE" fetch --no-tags origin "$JK2MV_COMMIT"
git -C "$SOURCE" checkout --detach "$JK2MV_COMMIT"
git -C "$SOURCE" submodule sync --recursive
git -C "$SOURCE" submodule update --init --recursive
actual_mvsdk="$(git -C "$SOURCE" ls-tree HEAD src/mvsdk | awk '{print $3}')"
[[ "$actual_mvsdk" == "$MVSDK_COMMIT" ]] || fail "Unexpected mvsdk revision: $actual_mvsdk (expected $MVSDK_COMMIT)."
[[ -f "$SOURCE/src/mvsdk/code/ui/CMakeLists.txt" ]] || fail "JK2MV SDK submodule incomplete."
python3 "$ROOT/scripts/patch_jk2mv_android.py" --source "$SOURCE" | tee "$LOG_DIR/patch.log"
rm -rf "$CMAKE_BUILD"; JOBS="${OAGIN_BUILD_JOBS:-$(nproc)}"
"$CMAKE" -S "$SOURCE" -B "$CMAKE_BUILD" -G Ninja \
 -DCMAKE_TOOLCHAIN_FILE="$NDK_ROOT/build/cmake/android.toolchain.cmake" \
 -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-29 -DANDROID_STL=c++_shared \
 -DCMAKE_SYSTEM_PROCESSOR=aarch64 -DCMAKE_BUILD_TYPE=Release \
 -DCMAKE_C_STANDARD=99 -DCMAKE_CXX_STANDARD=11 -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
 -DCMAKE_SHARED_LINKER_FLAGS="-Wl,-z,max-page-size=16384" -DCMAKE_EXE_LINKER_FLAGS="-Wl,-z,max-page-size=16384" \
 -DSystemProcessor=aarch64 -DBuildMVMP=ON -DBuildMVDED=OFF -DBuildMVSDK=OFF \
 -DBuildPortableVersion=ON -DUseInternalZLIB=ON -DUseInternalMiniZip=ON \
 -DUseInternalJPEG=ON -DUseInternalPNG=ON -DUseInternalSDL2=OFF -DUseInternalOpenAL=OFF \
 -DOAGIN_JK2MV_SDL2_INCLUDE_DIR="$SDL_SOURCE/include" -DOAGIN_JK2MV_SDL2_LIBRARY="$SDL_LIBRARY" \
 -DOAGIN_JK2MV_GL_INCLUDE_DIR="$GL4ES_SOURCE/include" -DOAGIN_JK2MV_GL_LIBRARY="$GL_LIBRARY" \
 2>&1 | tee "$LOG_DIR/cmake-configure.log"
"$CMAKE" --build "$CMAKE_BUILD" --target jk2mvmp jk2mvmenu_arm64 assetsmv --parallel "$JOBS" \
 2>&1 | tee "$LOG_DIR/cmake-build.log"
ENGINE_SO="$(find "$CMAKE_BUILD" -type f -name 'libjk2mvmp.so' -print -quit)"
MENU_SO="$(find "$CMAKE_BUILD" -type f -name 'jk2mvmenu_arm64.so' -print -quit)"
ASSETS_PK3="$(find "$CMAKE_BUILD" -type f -path '*/base/assetsmv.pk3' -print -quit)"
[[ -s "$ENGINE_SO" ]] || fail "No libjk2mvmp.so produced."
[[ -s "$MENU_SO" ]] || fail "No jk2mvmenu_arm64.so produced."
[[ -s "$ASSETS_PK3" ]] || fail "No base/assetsmv.pk3 produced."
mkdir -p "$OUT_NATIVE" "$(dirname "$OUT_MENU")" "$(dirname "$OUT_PK3")"
install -m 0644 "$ENGINE_SO" "$OUT_NATIVE/libjk2mvmp.so"
install -m 0644 "$MENU_SO" "$OUT_MENU"; install -m 0644 "$ASSETS_PK3" "$OUT_PK3"
python3 "$ROOT/scripts/verify_jk2mv_native.py" --engine "$OUT_NATIVE/libjk2mvmp.so" \
 --menu "$OUT_MENU" --assets "$OUT_PK3" --ndk "$NDK_ROOT" --host-tag "$HOST_TAG" \
 | tee "$LOG_DIR/native-verification.log"
python3 - "$OUT_NATIVE/libjk2mvmp.so" "$OUT_MENU" "$OUT_PK3" "$JK2MV_COMMIT" "$MVSDK_COMMIT" "$OUT_ASSETS/oagin-jk2mv-runtime.json" <<'PY'
import hashlib,json,pathlib,sys
engine,menu,assets,commit,sdk_commit,manifest=sys.argv[1:]
def sha(path):
 h=hashlib.sha256()
 with open(path,"rb") as f:
  for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
 return h.hexdigest()
data={"schemaVersion":1,"runtime":"JK2MV Android ARM64 multiplayer runtime",
 "upstreamRepository":"https://github.com/mvdevs/jk2mv","sourceCommit":commit,"mvsdkCommit":sdk_commit,
 "nativeBuildAbi":"arm64-v8a","nativeBuildCompleted":True,"native16kAligned":True,
 "androidSdlHost":"com.oagin.openjk.sdl.OpenJkSdlActivity",
 "nativeLibrariesExpected":["libjk2mvmp.so"],"nativeLibrariesPackaged":["libjk2mvmp.so"],
 "nativeLibrarySha256":{"libjk2mvmp.so":sha(engine)},"menuLibrary":"jk2mvmenu_arm64.so",
 "menuLibrarySha256":sha(menu),"assetsMvSha256":sha(assets),
 "engineAssets":["jk2mv/runtime/jk2mvmenu_arm64.so","jk2mv/base/assetsmv.pk3"],
 "engineAssetSha256":{"jk2mv/runtime/jk2mvmenu_arm64.so":sha(menu),"jk2mv/base/assetsmv.pk3":sha(assets)},
 "commercialGameDataBundled":False}
pathlib.Path(manifest).write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
print("Wrote provenance manifest:",manifest)
PY
printf '\nPASS: JK2MV ARM64 client, menu library and open-source assets compiled and verified.\n'
