#!/usr/bin/env bash
# Build and verify only Return to Castle Wolfenstein single-player for Android ARM64.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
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
[[ -s "$BASE_MANIFEST" ]] || fail "Base RTCW runtime manifest is missing."
command -v cmake >/dev/null 2>&1 || fail "CMake is required."
command -v ninja >/dev/null 2>&1 || fail "Ninja is required."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."
command -v unzip >/dev/null 2>&1 || fail "unzip is required."

source "$ROOT/scripts/android_ndk_host.sh"
oagin_ndk_init "$NDK" || fail "Could not initialize NDK host tools."
export ANDROID_SDK_ROOT="$SDK" ANDROID_HOME="$SDK"
export ANDROID_NDK_HOME="$NDK" ANDROID_NDK_ROOT="$NDK"
export OAGIN_BUILD_JOBS="$JOBS" JOBS
export CMAKE_BUILD_PARALLEL_LEVEL="$JOBS" MAKEFLAGS="-j$JOBS"

echo "[RTCW] Prepare pinned single-player Android source and isolated SDL/JNI namespace."
bash "$ROOT/scripts/bootstrap_rtcw_android_dependencies.sh"

mkdir -p "$OUTPUT"
# Preserve this engine's own Ninja object/output cache between isolated RTCW retries.
# CMake/Ninja recompiles only changed source files; never clean another engine's cache.
rm -f "$MANIFEST"
cp "$BASE_MANIFEST" "$MANIFEST"
# The Android host must remain native-payload-free, including legacy prototype files.
rm -rf "$ROOT/rtcw-runtime/src/main/jniLibs"

echo "[RTCW] Configure and incrementally build only RTCW ARM64 native targets with NDK $ACTUAL_NDK."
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
bash ./gradlew --no-daemon --max-workers=2 :rtcw-runtime:testDebugUnitTest :rtcw-runtime:assembleRelease
AAR="$ROOT/rtcw-runtime/build/outputs/aar/rtcw-runtime-release.aar"
[[ -s "$AAR" ]] || fail "RTCW runtime AAR was not produced."
unzip -Z1 "$AAR" | grep -Fxq classes.jar || fail "RTCW AAR is missing classes.jar."
if unzip -Z1 "$AAR" | grep -Eq '^jni/arm64-v8a/.*\.so$'; then
  fail "RTCW host AAR must not embed native Engine Core libraries."
fi

TEMP_CLASSES="$ROOT/.cache/rtcw/aar-classes.jar"
mkdir -p "$(dirname "$TEMP_CLASSES")"
unzip -p "$AAR" classes.jar > "$TEMP_CLASSES"
for class_file in \
  com/oagin/rtcw/sdl/SDLActivity.class \
  com/oagin/rtcw/RtcwSdlActivity.class \
  com/oagin/rtcw/RtcwLaunchActivity.class \
  com/oagin/rtcw/RtcwCoreLoader.class; do
  unzip -Z1 "$TEMP_CLASSES" | grep -Fxq "$class_file" || fail "RTCW AAR is missing $class_file."
done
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

echo "[RTCW] Verify and unify the shared APK-side libc++ runtime without rebuilding engines."
python3 "$ROOT/tools/unify_android_cxx_runtime.py" --ndk "$NDK" --readelf "$OAGIN_NDK_READELF"

echo "[RTCW] Assemble the combined OAgin debug APK while reusing verified engine JNI payloads."
# The APK's only native build here is app/src/main/cpp/oagin_core_host_jni.cpp.
# OpenJK uses its already checked-in, hash-attested JNI set; do not run its CMake or bootstrap.
bash ./gradlew --no-daemon --max-workers=2 \
  -POAGIN_USE_VERIFIED_OPENJK_JNILIBS=true \
  -x :openjk-runtime:bootstrapOpenJkAndroidDependencies \
  -x :openjk-runtime:externalNativeBuildDebug \
  :app:assembleDebug

APK="$ROOT/app/build/outputs/apk/debug/app-debug.apk"
[[ -s "$APK" ]] || fail "Combined OAgin debug APK was not produced."
AAPT="$SDK/build-tools/36.0.0/aapt"
[[ -x "$AAPT" ]] || fail "Android aapt is missing: $AAPT"
MERGED_MANIFEST="$ROOT/.cache/rtcw/oagin-debug-merged-manifest.txt"
mkdir -p "$(dirname "$MERGED_MANIFEST")"
"$AAPT" dump xmltree "$APK" AndroidManifest.xml > "$MERGED_MANIFEST"
grep -Fq 'com.oagin.rtcw.RtcwLaunchActivity' "$MERGED_MANIFEST" || fail "RTCW launch Activity is missing from the merged APK manifest."
grep -Fq 'com.oagin.rtcw.RtcwSdlActivity' "$MERGED_MANIFEST" || fail "RTCW SDL Activity is missing from the merged APK manifest."
grep -Fq ':rtcw' "$MERGED_MANIFEST" || fail "RTCW isolated Android process is missing from the merged APK manifest."
unzip -Z1 "$APK" | grep -Fxq 'lib/arm64-v8a/liboagin_core_host.so' || fail "APK is missing the OAgin Core Host JNI library."
if unzip -Z1 "$APK" | grep -Eq '^lib/arm64-v8a/libRTCW(SL|GL|Main|CG|QG|UI)\.so$'; then
  fail "RTCW engine libraries must stay outside the base APK and inside the independent Engine Core."
fi
if unzip -Z1 "$APK" | grep -Eq '^assets/rtcw/'; then
  fail "RTCW Core provenance assets must stay outside the base APK."
fi
python3 "$ROOT/scripts/verify_oagin_arm64_apk.py" "$APK" --require-core-host

echo "PASS: RTCW-only — native Core, isolated AAR and combined OAgin APK are verified."
echo "PENDING: Core archive publication and physical-device launch/graphics/audio/input/lifecycle smoke tests."
