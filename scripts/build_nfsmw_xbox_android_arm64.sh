#!/usr/bin/env bash
# Build only the original-Xbox NFS Most Wanted ARM64 runtime. Never builds the PC port.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "$BASH_SOURCE")/.." && pwd)"
RUNNER_ROOT="$(printenv RUNNER_WORKSPACE || true)"; [[ -n "$RUNNER_ROOT" ]] || RUNNER_ROOT="$HOME"
CACHE_ROOT="$(printenv OAGIN_PRIVATE_ENGINE_CACHE_ROOT || true)"; [[ -n "$CACHE_ROOT" ]] || CACHE_ROOT="$RUNNER_ROOT/oagin-private-engine-cache"
INPUT_ROOT="$(printenv OAGIN_NFSMW_XBOX_INPUT_DIR || true)"; [[ -n "$INPUT_ROOT" ]] || INPUT_ROOT="$RUNNER_ROOT/oagin-private-game-data/nfsmw-xbox"
XBE="$(printenv OAGIN_NFSMW_XBOX_DEFAULT_XBE || true)"; [[ -n "$XBE" ]] || XBE="$INPUT_ROOT/default.xbe"
SOURCE_COMMIT="783bedc1347ccf1f78525d5dba17644ad4ab123c"
SDK_COMMIT="15a0c2b06ee0493737f2604bafb0c1b152c5aa92"
EXPECTED_XBE_SHA1="f636a16af04171089f879a4bed646e185c734233"
NDK_VERSION="28.2.13676358"
SDK="$(printenv ANDROID_SDK_ROOT || true)"; [[ -n "$SDK" ]] || SDK="$(printenv ANDROID_HOME || true)"
NDK="$(printenv ANDROID_NDK_HOME || true)"; [[ -n "$NDK" ]] || NDK="$SDK/ndk/$NDK_VERSION"
CACHE="$CACHE_ROOT/nfsmw-xbox"
SOURCE="$CACHE/source"
LIBS="$CACHE/native-libs/arm64-v8a"
MANIFEST="$CACHE/oagin-nfsmw-xbox-arm64.json"


fail() { echo "ERROR: $*" >&2; exit 2; }
[[ -f "$XBE" ]] || fail "Original Xbox Black Edition default.xbe is missing: $XBE"
[[ -d "$SDK" ]] || fail "Android SDK is missing. Set ANDROID_SDK_ROOT."
[[ -f "$NDK/source.properties" ]] || fail "Android NDK r28c is missing: $NDK"
source "$ROOT/scripts/android_ndk_host.sh"
oagin_ndk_init "$NDK" || fail "Could not initialize the selected NDK host tools."
READELF="$OAGIN_NDK_READELF"
for tool in git cmake ninja clang clang++ java python3 sha1sum sha256sum; do
  command -v "$tool" >/dev/null 2>&1 || fail "Required tool is missing: $tool"
done
ACTUAL_SHA1="$(sha1sum "$XBE" | awk '{print tolower($1)}')"
[[ "$ACTUAL_SHA1" == "$EXPECTED_XBE_SHA1" ]] || fail "Unsupported XBE. Expected NTSC-U Black Edition SHA-1 $EXPECTED_XBE_SHA1; found $ACTUAL_SHA1."

mkdir -p "$CACHE_ROOT"
if [[ ! -d "$SOURCE/.git" ]]; then
  rm -rf "$SOURCE"
  git clone --filter=blob:none --no-checkout https://github.com/aribrilliantsyah/NFSMW-Recompiled-Mobile.git "$SOURCE"
fi
git -C "$SOURCE" fetch --depth 1 origin "$SOURCE_COMMIT"
git -C "$SOURCE" checkout --detach "$SOURCE_COMMIT"
[[ "$(git -C "$SOURCE" rev-parse HEAD)" == "$SOURCE_COMMIT" ]] || fail "Xbox upstream source pin mismatch."

if [[ ! -d "$SOURCE/sdk/.git" ]]; then
  rm -rf "$SOURCE/sdk"
  git clone --filter=blob:none --no-checkout https://github.com/TGP482/XboxXBERecomp.git "$SOURCE/sdk"
fi
git -C "$SOURCE/sdk" fetch --depth 1 origin "$SDK_COMMIT"
git -C "$SOURCE/sdk" checkout --detach "$SDK_COMMIT"
[[ "$(git -C "$SOURCE/sdk" rev-parse HEAD)" == "$SDK_COMMIT" ]] || fail "Xbox XBE SDK pin mismatch."

# Modify only this cache copy: SDL3 also gets the Android 15 16 KB page contract.
python3 - "$SOURCE/scripts/build.sh" <<'PY'
from pathlib import Path
import sys
path = Path(sys.argv[1])
source = path.read_text(encoding="utf-8")
old = '-DANDROID_PLATFORM=android-30 -DANDROID_STL=c++_shared -DXBE_IMAGE="$ROOT/assets/default.xbe"'
new = '-DANDROID_PLATFORM=android-30 -DANDROID_STL=c++_shared \\\n    -DCMAKE_SHARED_LINKER_FLAGS=-Wl,-z,max-page-size=16384 -DXBE_IMAGE="$ROOT/assets/default.xbe"'
if old not in source:
    if new not in source:
        raise SystemExit("Could not apply the 16 KB SDL3 linker alignment adjustment.")
else:
    path.write_text(source.replace(old, new), encoding="utf-8")
PY

export ANDROID_HOME="$SDK" ANDROID_SDK_ROOT="$SDK"
export ANDROID_NDK_HOME="$NDK" ANDROID_NDK_ROOT="$NDK"
JOBS="$(printenv OAGIN_BUILD_JOBS || true)"; [[ -n "$JOBS" ]] || JOBS=2
export JOBS
mkdir -p "$SOURCE/assets"
BUILD_ARGS=(--xbe "$XBE" --skip-apk)
if [[ -s "$SOURCE/generated/game/x86_func_mapping.cpp" ]]; then
  BUILD_ARGS+=(--reuse-generated)
fi
bash "$SOURCE/scripts/build.sh" "${BUILD_ARGS[@]}"

SOURCE_LIBS="$SOURCE/out/build/android-libs/arm64-v8a"
for library in libmain.so libSDL3.so libc++_shared.so; do
  [[ -s "$SOURCE_LIBS/$library" ]] || fail "Xbox native output missing: $SOURCE_LIBS/$library"
done
rm -rf "$LIBS"
mkdir -p "$LIBS"
cp "$SOURCE_LIBS"/libmain.so "$SOURCE_LIBS"/libSDL3.so "$SOURCE_LIBS"/libc++_shared.so "$LIBS/"
python3 "$ROOT/scripts/verify_nfsmw_arm64_bundle.py" \
  --engine xbox --native-dir "$LIBS" --manifest "$MANIFEST" \
  --ndk-version "$NDK_VERSION" --source-commit "$SOURCE_COMMIT" \
  --input "default.xbe.sha1=$ACTUAL_SHA1" \
  --input "xbe-sdk.commit=$SDK_COMMIT" --readelf "$READELF"

echo "PASS: original-Xbox NFS Most Wanted ARM64 native libraries built separately."
echo "PRIVATE_OUTPUT_DIR=$LIBS"
echo "PRIVATE_MANIFEST=$MANIFEST"
sha256sum "$LIBS"/*.so
