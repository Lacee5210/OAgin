#!/usr/bin/env bash
# Build and verify only Return to Castle Wolfenstein single-player for Android ARM64.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"
JOBS="${OAGIN_BUILD_JOBS:-2}"
SOURCE_ROOT="$ROOT/.cache/rtcw/3drtcw"
OUTPUT="$ROOT/.cache/rtcw/native-output/arm64-v8a"
BUILD_DIR="$ROOT/.cache/rtcw/build/arm64-v8a"
MANIFEST="$OUTPUT/oagin-rtcw-runtime.json"
BASE_MANIFEST="$ROOT/rtcw-runtime/src/main/assets/rtcw/oagin-rtcw-runtime.json"
EXPECTED_NDK="28.2.13676358"
LIBRARIES=(libRTCWSL.so libRTCWGL.so libRTCWMain.so libRTCWCG.so libRTCWQG.so libRTCWUI.so)

fail() { echo "ERROR: $*" >&2; exit 2; }
[[ -n "$SDK" && -d "$SDK" ]] || fail "ANDROID_SDK_ROOT must point to the installed Android SDK."
[[ -f "$SDK/platforms/android-36/android.jar" ]] || fail "Install Android SDK Platform 36."
[[ -n "$NDK" && -f "$NDK/source.properties" ]] || fail "ANDROID_NDK_HOME must point to an installed Android NDK."
ACTUAL_NDK="$(sed -n 's/^Pkg.Revision[[:space:]]*=[[:space:]]*//p' "$NDK/source.properties" | head -n1)"
[[ "$ACTUAL_NDK" == "$EXPECTED_NDK" ]] || fail "RTCW requires NDK $EXPECTED_NDK; found ${ACTUAL_NDK:-unknown}."
[[ -f "$NDK/build/cmake/android.toolchain.cmake" ]] || fail "NDK CMake toolchain is missing."
command -v cmake >/dev/null 2>&1 || fail "CMake is required."
command -v ninja >/dev/null 2>&1 || fail "Ninja is required."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."

source "$ROOT/scripts/android_ndk_host.sh"
oagin_ndk_init "$NDK" || fail "Could not initialize NDK host tools."
export ANDROID_SDK_ROOT="$SDK" ANDROID_HOME="$SDK"
export ANDROID_NDK_HOME="$NDK" ANDROID_NDK_ROOT="$NDK"
export OAGIN_BUILD_JOBS="$JOBS" JOBS
export CMAKE_BUILD_PARALLEL_LEVEL="$JOBS" MAKEFLAGS="-j$JOBS"

echo "[RTCW] Prepare pinned single-player Android source and isolated SDL/JNI namespace."
bash "$ROOT/scripts/bootstrap_rtcw_android_dependencies.sh"

mkdir -p "$OUTPUT"
rm -f "$OUTPUT"/*.so "$MANIFEST"
cp "$BASE_MANIFEST" "$MANIFEST"
# Remove any output from the earlier APK-bundled prototype. The AAR must remain host-only.
rm -rf "$ROOT/rtcw-runtime/src/main/jniLibs"

echo "[RTCW] Configure and build only RTCW ARM64 native targets with NDK $ACTUAL_NDK."
cmake -S "$ROOT/rtcw-runtime/src/main/jni" -B "$BUILD_DIR" -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a \
  -DANDROID_PLATFORM=android-29 \
  -DANDROID_STL=c++_shared \
  -DCMAKE_BUILD_TYPE=Release \
  -DOAGIN_RTCW_SOURCE_ROOT="$SOURCE_ROOT" \
  -DOAGIN_RTCW_NATIVE_OUTPUT_DIRECTORY="$OUTPUT"
cmake --build "$BUILD_DIR" --parallel "$JOBS"

for library in "${LIBRARIES[@]}"; do
  [[ -s "$OUTPUT/$library" ]] || fail "RTCW CMake output is missing $library in $OUTPUT."
done

LIBCXX="$OAGIN_NDK_CXX_RUNTIME"
[[ -s "$LIBCXX" ]] || fail "Pinned NDK libc++_shared.so is missing: $LIBCXX"
cp --preserve=mode,timestamps "$LIBCXX" "$OUTPUT/libc++_shared.so"

echo "[RTCW] Verify exact ARM64 ELF inventory, DT_SONAME, DT_NEEDED closure, SHA-256 and 16 KB PT_LOAD alignment."
python3 "$ROOT/tools/verify_rtcw_native.py" \
  --directory "$OUTPUT" \
  --manifest "$MANIFEST" \
  --ndk "$NDK" \
  --readelf "$OAGIN_NDK_READELF" \
  --generated-java "$ROOT/rtcw-runtime/build/generated/rtcw-sdl-java" \
  --native-sdl-source "$SOURCE_ROOT/engine/SDL/src"

echo "[RTCW] Assemble only the host AAR; native libraries stay in the separately versioned Core."
echo "[RTCW] Run targeted RTCW PK3 validator tests and compile the Android host."
bash ./gradlew --no-daemon --max-workers=2 :rtcw-runtime:testReleaseUnitTest :rtcw-runtime:assembleRelease
AAR="$ROOT/rtcw-runtime/build/outputs/aar/rtcw-runtime-release.aar"
[[ -s "$AAR" ]] || fail "RTCW runtime AAR was not produced."
unzip -Z1 "$AAR" | grep -Fxq classes.jar || fail "RTCW AAR is missing classes.jar."
if unzip -Z1 "$AAR" | grep -Eq '^jni/arm64-v8a/.*\.so
  fail "RTCW host AAR must not embed native Engine Core libraries."
fi
TEMP_CLASSES="$ROOT/.cache/rtcw/aar-classes.jar"
mkdir -p "$(dirname "$TEMP_CLASSES")"
unzip -p "$AAR" classes.jar > "$TEMP_CLASSES"
unzip -Z1 "$TEMP_CLASSES" | grep -Fxq "com/oagin/rtcw/sdl/SDLActivity.class" || fail "RTCW AAR is missing relocated SDLActivity."
unzip -Z1 "$TEMP_CLASSES" | grep -Fxq "com/oagin/rtcw/RtcwSdlActivity.class" || fail "RTCW AAR is missing the OAgin SDL host Activity."
unzip -Z1 "$TEMP_CLASSES" | grep -Fxq "com/oagin/rtcw/RtcwLaunchActivity.class" || fail "RTCW AAR is missing the fail-closed launch gate."
unzip -Z1 "$TEMP_CLASSES" | grep -Fxq "com/oagin/rtcw/RtcwCoreLoader.class" || fail "RTCW AAR is missing its app-private Core loader."
rm -f "$TEMP_CLASSES"

# These flags are written only after Gradle compiled the host module and the AAR
# was inspected for the exact SDL/RTCW host classes and absence of native payloads.
python3 - "$MANIFEST" <<'PY'
import json
import pathlib
import sys

manifest_path = pathlib.Path(sys.argv[1])
manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
manifest["androidActivityImported"] = True
manifest["androidSdlHostVerified"] = True
manifest["androidSdlJavaPackageVerified"] = "com.oagin.rtcw.sdl"
manifest["androidApi29BuildVerified"] = True
manifest["nativeLibrariesPackagedVerified"] = False
manifest["nativeCorePackage"] = False
manifest["commercialGameDataBundled"] = False
manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
PY

echo "PASS: RTCW only — native ARM64 payload verified; host AAR contains Java/resources only."
echo "PENDING: Core archive publication and physical-device launch/graphics/audio/input/lifecycle smoke tests."; then
  fail "RTCW host AAR must not embed native Engine Core libraries."
fi
TEMP_CLASSES="$ROOT/.cache/rtcw/aar-classes.jar"
mkdir -p "$(dirname "$TEMP_CLASSES")"
unzip -p "$AAR" classes.jar > "$TEMP_CLASSES"
unzip -Z1 "$TEMP_CLASSES" | grep -Fxq "com/oagin/rtcw/sdl/SDLActivity.class" || fail "RTCW AAR is missing relocated SDLActivity."
unzip -Z1 "$TEMP_CLASSES" | grep -Fxq "com/oagin/rtcw/RtcwSdlActivity.class" || fail "RTCW AAR is missing the OAgin SDL host Activity."
unzip -Z1 "$TEMP_CLASSES" | grep -Fxq "com/oagin/rtcw/RtcwLaunchActivity.class" || fail "RTCW AAR is missing the fail-closed launch gate."
unzip -Z1 "$TEMP_CLASSES" | grep -Fxq "com/oagin/rtcw/RtcwCoreLoader.class" || fail "RTCW AAR is missing its app-private Core loader."
rm -f "$TEMP_CLASSES"

echo "PASS: RTCW only — native ARM64 payload verified; host AAR contains Java/resources only."
echo "PENDING: Core archive publication and physical-device launch/graphics/audio/input/lifecycle smoke tests."