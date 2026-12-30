#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SDK_ROOT="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
NDK_ROOT="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"
NDK_VERSION_REQUIRED="28.2.13676358"
TEMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/oagin-openjk-verify.XXXXXX")"
cleanup() { rm -rf "$TEMP_DIR"; }
trap cleanup EXIT

fail() { echo "ERROR: $*" >&2; exit 2; }

[[ -n "$SDK_ROOT" && -d "$SDK_ROOT" ]] || fail "Set ANDROID_SDK_ROOT (or ANDROID_HOME) to an installed Android SDK."
[[ -s "$SDK_ROOT/platforms/android-36/android.jar" ]] || fail "Android SDK Platform 36 is missing (platforms;android-36)."
AAPT2="$SDK_ROOT/build-tools/36.0.0/aapt2"
[[ -x "$AAPT2" ]] || AAPT2="$AAPT2.exe"
[[ -x "$AAPT2" ]] || fail "Android SDK Build-Tools 36.0.0 (aapt2) are missing."
CMAKE_BIN="$SDK_ROOT/cmake/3.22.1/bin/cmake"
[[ -x "$CMAKE_BIN" ]] || CMAKE_BIN="$CMAKE_BIN.exe"
[[ -x "$CMAKE_BIN" ]] || fail "Android SDK CMake 3.22.1 is missing (install SDK package cmake;3.22.1)."
CMAKE_VERSION="$("$CMAKE_BIN" --version | head -n1)"
[[ "$CMAKE_VERSION" == *"3.22.1"* ]] || fail "Expected Android SDK CMake 3.22.1, found: $CMAKE_VERSION"
command -v java >/dev/null || fail "Java 17 or newer is required for Android Gradle Plugin 9.1.1."
JAVA_VERSION_LINE="$(java -version 2>&1 | head -n1)"
JAVA_VERSION="$(printf '%s' "$JAVA_VERSION_LINE" | sed -nE 's/.*version "([0-9]+)(\.[0-9]+)?.*/\1/p')"
[[ "$JAVA_VERSION" =~ ^[0-9]+$ ]] && (( JAVA_VERSION >= 17 )) || fail "Java 17 or newer is required (found: ${JAVA_VERSION_LINE:-unknown})."
NDK_ROOT_PINNED="$SDK_ROOT/ndk/$NDK_VERSION_REQUIRED"
[[ -f "$NDK_ROOT_PINNED/source.properties" ]] || fail "Pinned Android NDK $NDK_VERSION_REQUIRED was not found in the SDK. Install SDK package ndk;$NDK_VERSION_REQUIRED."
if [[ -n "$NDK_ROOT" ]]; then
  [[ -d "$NDK_ROOT" ]] || fail "ANDROID_NDK_HOME/ANDROID_NDK_ROOT does not point to an installed NDK: $NDK_ROOT"
  [[ "$(readlink -f "$NDK_ROOT")" == "$(readlink -f "$NDK_ROOT_PINNED")" ]] || fail "The NDK environment variable must point to the SDK-pinned directory $NDK_ROOT_PINNED so Gradle and the shell use the same toolchain."
fi
NDK_ROOT="$NDK_ROOT_PINNED"
NDK_VERSION="$(sed -n 's/^Pkg.Revision[[:space:]]*=[[:space:]]*//p' "$NDK_ROOT/source.properties" | head -n1)"
[[ "$NDK_VERSION" == "$NDK_VERSION_REQUIRED" ]] || fail "This project pins Android NDK $NDK_VERSION_REQUIRED for reproducibility (found ${NDK_VERSION:-unknown})."

export ANDROID_SDK_ROOT="$SDK_ROOT"
export ANDROID_NDK_HOME="$NDK_ROOT"
export ANDROID_NDK_ROOT="$NDK_ROOT"

cd "$ROOT"
echo "[OpenJK] Bootstrapping checksum/pin-verified SDL2 and GL4ES sources..."
bash scripts/bootstrap_openjk_android_dependencies.sh

GRADLE_WORKERS="${OAGIN_GRADLE_MAX_WORKERS:-2}"
[[ "$GRADLE_WORKERS" =~ ^[1-8]$ ]] || fail "OAGIN_GRADLE_MAX_WORKERS must be an integer from 1 to 8."

# Keep the complete native-build output: the OpenJK compiler stream can be
# very large, and a truncated Actions log hides the actual terminating error.
OPENJK_BUILD_LOG="${OAGIN_OPENJK_BUILD_LOG:-$ROOT/openjk-native-build.log}"
rm -f "$OPENJK_BUILD_LOG"
echo "[OpenJK] Checking the Android CMake graph (Jedi Academy MP + both SP variants)..."
PATH="$SDK_ROOT/cmake/3.22.1/bin:$PATH" bash scripts/verify_openjk_cmake_configure.sh

echo "[OpenJK] Building ARM64 OpenJK SP/MP and dedicated JK2MV multiplayer engine/module sets with $GRADLE_WORKERS Gradle workers..."
if bash ./gradlew --no-daemon --max-workers="$GRADLE_WORKERS" :openjk-runtime:externalNativeBuildDebug >"$OPENJK_BUILD_LOG" 2>&1; then
  echo "PASS: OpenJK Gradle/CMake native build completed."
  tail -n 35 "$OPENJK_BUILD_LOG"
else
  build_status=$?
  echo "ERROR: OpenJK Gradle/CMake native build failed with exit code $build_status." >&2
  echo "---- OpenJK compiler/linker diagnostics ----" >&2
  grep -nE '(^|[[:space:]])(fatal )?error:|FAILED:|undefined reference|ld\.lld:|CMake Error|ninja: build stopped|BUILD FAILED|FAILURE: Build failed' "$OPENJK_BUILD_LOG" | tail -n 80 >&2 || true
  echo "---- Last 160 OpenJK build-log lines ----" >&2
  tail -n 160 "$OPENJK_BUILD_LOG" >&2
  exit "$build_status"
fi

EXPECTED_ENGINE_LIBS=(
  libOJK2.so libGL.so libjagame.so librdsp-vanilla.so libopenjk_sp.so
  libjospgame.so librdjosp-vanilla.so libopenjo_sp.so
  libjampgame.so libcgame.so libui.so librd-vanilla.so libopenjk_mp.so
  libjk2mpgame_arm64.so libcgame_arm64.so libui_arm64.so
  libjk2mvmenu_arm64.so libjk2mvmp.so
)

CMAKE_OUT=""
while IFS= read -r candidate; do
  complete=true
  for name in "${EXPECTED_ENGINE_LIBS[@]}"; do
    [[ -s "$candidate/$name" ]] || { complete=false; break; }
  done
  if $complete; then
    [[ -z "$CMAKE_OUT" ]] || fail "More than one complete OpenJK native output folder found; clean stale CMake variants first."
    CMAKE_OUT="$candidate"
  fi
done < <(find "$ROOT/openjk-runtime/.cxx" "$ROOT/openjk-runtime/build" -type d -name oagin-native-libs -print 2>/dev/null | sort)
[[ -n "$CMAKE_OUT" ]] || fail "CMake did not produce the complete OpenJK + JK2MV ARM64 native library set. Inspect the Gradle/CMake error above."

LIBCXX="$(find "$NDK_ROOT/toolchains/llvm/prebuilt" -type f -path '*/sysroot/usr/lib/aarch64-linux-android/libc++_shared.so' -print -quit 2>/dev/null)"
[[ -s "$LIBCXX" ]] || fail "NDK libc++_shared.so for AArch64 was not found."

VERIFY_DIR="$TEMP_DIR/arm64-v8a"
mkdir -p "$VERIFY_DIR"
for name in "${EXPECTED_ENGINE_LIBS[@]}"; do cp -f "$CMAKE_OUT/$name" "$VERIFY_DIR/$name"; done
cp -f "$LIBCXX" "$VERIFY_DIR/libc++_shared.so"

# This verifier performs ELF64/AArch64/ET_DYN checks, 16 KB PT_LOAD checks,
# dependency-closure checks, exact library inventory checks and SHA-256 attestation.
echo "[OpenJK] Verifying native ELF output and recording provenance..."
JK2MV_ASSET_SOURCE="$(dirname "$CMAKE_OUT")/oagin-jk2mv/base/assetsmv.pk3"
[[ -s "$JK2MV_ASSET_SOURCE" ]] || fail "JK2MV did not generate its required base/assetsmv.pk3 compatibility/menu package."
OPENJK_SOURCE_DIR="$ROOT/openjk-runtime/src/main/jni/OpenJK" \
JK2MV_SOURCE_DIR="$ROOT/openjk-runtime/src/main/jni/JK2MV" \
JK2MV_ASSET_PATH="$JK2MV_ASSET_SOURCE" \
  bash scripts/verify_openjk_native.sh "$VERIFY_DIR"

# Install only after the complete native inventory, ABI, alignment and dependency closure pass.
JNI_DIR="$ROOT/openjk-runtime/src/main/jniLibs/arm64-v8a"
mkdir -p "$JNI_DIR"
for name in "${EXPECTED_ENGINE_LIBS[@]}" libc++_shared.so; do
  cp -f "$VERIFY_DIR/$name" "$JNI_DIR/$name"
done
# Add only the generated GPL JK2MV menu/compatibility PK3 to the Android asset source set.
GENERATED_JK2MV_ASSETS="$ROOT/openjk-runtime/build/generated/jk2mv-assets/jk2mv/base"
mkdir -p "$GENERATED_JK2MV_ASSETS"
cp -f "$JK2MV_ASSET_SOURCE" "$GENERATED_JK2MV_ASSETS/oagin-jk2mv-assetsmv-7d6014-4c7c46.pk3"

echo "[OpenJK] Updated the JNI payload with OpenJK SP/MP, JK2MV MP and the GPL menu asset package."

if [[ "${OAGIN_SKIP_APK_BUILD:-0}" == "1" ]]; then
  echo "PASS: OpenJK ARM64 native libraries built and verified; application packaging was intentionally deferred."
  exit 0
fi

echo "[OpenJK] Packaging the OAgin debug APK with the verified native provenance..."
bash ./gradlew --no-daemon -POAGIN_USE_VERIFIED_OPENJK_JNILIBS=true :app:assembleDebug
bash scripts/verify_openjk_apk.sh "$ROOT/app/build/outputs/apk/debug/app-debug.apk"

echo
echo "PASS: OAgin debug APK contains the provenance-verified OpenJK ARM64 runtime."
echo "PENDING: the native libraries have not been tested on a physical Android device."
echo "Install the APK and test Jedi Outcast SP, Jedi Outcast MP (server browser, LAN/Internet join, protocol versions), Jedi Academy SP/MP, touch input, audio and suspend/resume; then record the device smoke-test attestation."
