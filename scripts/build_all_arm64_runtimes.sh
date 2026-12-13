#!/usr/bin/env bash
# Reproducibly build and verify every integrated OAgin Android ARM64 runtime.
# This deliberately stops before APK assembly if cross-engine SONAME collisions exist.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$ROOT/scripts/android_ndk_host.sh"
_oagin_detect_ndk_host || exit $?
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
NDK_R27="${ANDROID_NDK_R27:-${SDK:+$SDK/ndk/27.2.12479018}}"
NDK_OPENJK="${ANDROID_NDK_OPENJK:-${SDK:+$SDK/ndk/28.2.13676358}}"
NDK_XASH="${ANDROID_NDK_XASH:-${SDK:+$SDK/ndk/29.0.14206865}}"
NDK_OPENQ4="${ANDROID_NDK_OPENQ4:-${SDK:+$SDK/ndk/30.0.16248370}}"
XASH_SOURCE="${XASH3D_SOURCE_DIR:-}"
GL4ES_SOURCE="${GL4ES_SOURCE_DIR:-}"
GL4ES_COMMIT="${GL4ES_EXPECTED_COMMIT:-}"

fail() { echo "ERROR: $*" >&2; exit 2; }
[[ -n "$SDK" && -d "$SDK" ]] || fail "Set ANDROID_SDK_ROOT to the installed Android SDK."
[[ -f "$SDK/platforms/android-35/android.jar" ]] || fail "Install Android SDK Platform 35 (Xash3D)."
[[ -f "$SDK/platforms/android-36/android.jar" ]] || fail "Install Android SDK Platform 36."
[[ -x "$SDK/build-tools/36.0.0/aapt2$OAGIN_NDK_EXE_SUFFIX" ]] || fail "Install Android Build Tools 36.0.0."
[[ -d "$NDK_R27" && -f "$NDK_R27/source.properties" ]] || fail "Install NDK r27.2.12479018 or set ANDROID_NDK_R27."
[[ -d "$NDK_OPENJK" && -f "$NDK_OPENJK/source.properties" ]] || fail "Install NDK 28.2.13676358 or set ANDROID_NDK_OPENJK."
[[ -d "$NDK_XASH" && -f "$NDK_XASH/source.properties" ]] || fail "Install NDK 29.0.14206865 or set ANDROID_NDK_XASH."
[[ -d "$NDK_OPENQ4" && -f "$NDK_OPENQ4/source.properties" ]] || fail "Install NDK 30.0.16248370 or set ANDROID_NDK_OPENQ4."
[[ -n "${OAGIN_GZDOOM_COMMIT:-}" && "${OAGIN_GZDOOM_COMMIT:-}" =~ ^[0-9a-fA-F]{40}$ ]] || fail "Set OAGIN_GZDOOM_COMMIT to a reviewed 40-character upstream commit."
[[ -n "$XASH_SOURCE" && -d "$XASH_SOURCE/.git" ]] || fail "Set XASH3D_SOURCE_DIR to a full recursive Xash3D FWGS Git checkout (not a ZIP extraction)."
[[ -n "$GL4ES_SOURCE" && -d "$GL4ES_SOURCE/.git" ]] || fail "Set GL4ES_SOURCE_DIR to a full GL4ES Git checkout."
[[ "$GL4ES_COMMIT" =~ ^[0-9a-fA-F]{40}$ ]] || fail "Set GL4ES_EXPECTED_COMMIT to a reviewed full 40-character SHA."

cd "$ROOT"
export ANDROID_SDK_ROOT="$SDK"
export ANDROID_HOME="$SDK"

printf '\n[1/12] FTEQW ARM64 build (NDK r27+)\n'
export ANDROID_NDK_HOME="$NDK_R27"
export ANDROID_NDK_ROOT="$NDK_R27"
bash scripts/import_fteqw_runtime.sh
bash scripts/build_fteqw_native.sh

printf '\n[2/12] UZDoom/GZDoom Android ARM64 build (pinned upstream commit, NDK r27)\n'
export ANDROID_NDK_HOME="$NDK_R27"
export ANDROID_NDK_ROOT="$NDK_R27"
bash scripts/import_gzdoom_runtime.sh
bash scripts/build_gzdoom_native.sh

printf '\n[3/12] Xash3D FWGS ARM64 build (upstream-declared NDK, recursive checkout)\n'
export XASH3D_SOURCE_DIR="$XASH_SOURCE"
export ANDROID_NDK_HOME="$NDK_XASH"
export ANDROID_NDK_ROOT="$NDK_XASH"
bash scripts/build_xash3d_upstream_android.sh

printf '\n[4/12] OpenJK ARM64 build (pinned NDK 28.2.13676358)\n'
export ANDROID_NDK_HOME="$NDK_OPENJK"
export ANDROID_NDK_ROOT="$NDK_OPENJK"
# OpenJK has the largest C++ translation units in this matrix. Limit its
# Gradle/CMake fan-out to two workers to reduce peak compiler memory use.
export CMAKE_BUILD_PARALLEL_LEVEL=2
export MAKEFLAGS=-j2
export JOBS=2
export OAGIN_BUILD_JOBS=2
export OAGIN_GRADLE_MAX_WORKERS=2
OAGIN_SKIP_APK_BUILD=1 bash scripts/build_openjk_android.sh
# Restore the normal four-worker setting for the remaining engine builds.
export CMAKE_BUILD_PARALLEL_LEVEL=4
export MAKEFLAGS=-j4
export JOBS=4
export OAGIN_BUILD_JOBS=4
export OAGIN_GRADLE_MAX_WORKERS=4

printf '\n[5/12] Chocolate Doom / Heretic / Hexen / Strife ARM64 build (SDL2 SONAME libCDSL.so)\n'
export ANDROID_NDK_HOME="$NDK_R27"
export ANDROID_NDK_ROOT="$NDK_R27"
bash scripts/build_chocolate_doom_android_arm64.sh

printf '\n[6/12] Hammer of Thyrion / uHexen2 ARM64 build (SDL2 SONAME libH2SL.so; pinned NDK 28.2)\n'
export ANDROID_NDK_HOME="$NDK_OPENJK"
export ANDROID_NDK_ROOT="$NDK_OPENJK"
bash scripts/build_uhexen2_android_arm64.sh

printf '\n[7/12] Serious Sam Classic: The Second Encounter ARM64 LP64 port (NDK 28.2; GLES2/NativeWindow)\n'
export ANDROID_NDK_HOME="$NDK_OPENJK"
export ANDROID_NDK_ROOT="$NDK_OPENJK"
bash scripts/build_serioussam_android_arm64.sh

printf '\n[8/12] QuakeSpasm ARM64 build (SDL2 unique SONAME; GL4ES static GLES2 compatibility)\n'
export ANDROID_NDK_HOME="$NDK_OPENJK"
export ANDROID_NDK_ROOT="$NDK_OPENJK"
export GL4ES_SOURCE_DIR="$GL4ES_SOURCE"
export GL4ES_EXPECTED_COMMIT="$GL4ES_COMMIT"
bash scripts/build_quakespasm_android_arm64.sh

printf '\n[9/12] ioquake3 / Quake III / Team Arena / OpenArena ARM64 build (SDL2 SONAME libQ3SL.so; GLES2)\n'
export ANDROID_NDK_HOME="$NDK_OPENJK"
export ANDROID_NDK_ROOT="$NDK_OPENJK"
bash scripts/build_ioquake3_android_arm64.sh

printf '\n[10/12] dhewm3 / DOOM 3 / Resurrection of Evil ARM64 build (SDL2 libD3SL.so; static GL4ES/OpenAL; offline only)\n'
export ANDROID_NDK_HOME="$NDK_OPENJK"
export ANDROID_NDK_ROOT="$NDK_OPENJK"
export GL4ES_SOURCE_DIR="$GL4ES_SOURCE"
bash scripts/build_dhewm3_android_arm64.sh

printf '\n[11/12] Yamagi Quake II 8.70 / The Reckoning / Ground Zero ARM64 build (SDL2 SONAME libYQ2S.so; GLES3)\n'
export ANDROID_NDK_HOME="$NDK_OPENJK"
export ANDROID_NDK_ROOT="$NDK_OPENJK"
bash tools/build_yamagi_android_arm64.sh

printf '\\n[12/12] openQ4 / Quake 4 Android ARM64 build (SDL3/GLES3, NDK r30)\\n'
export ANDROID_NDK_HOME="$NDK_OPENQ4"
export ANDROID_NDK_ROOT="$NDK_OPENQ4"
bash scripts/build_openq4_android_arm64.sh

printf '\n[post-build] Unify Android libc++_shared.so across all native runtime modules\n'
oagin_ndk_init "$NDK_XASH"
python3 tools/unify_android_cxx_runtime.py --ndk "$NDK_XASH" --readelf "$OAGIN_NDK_READELF"

printf '\n[pre-package] Verify all twelve runtime manifests, ARM64 ELF files, 16 KB segments and SONAME uniqueness\n'
python3 scripts/verify_arm64_runtime_matrix.py --require-all

if [[ "${OAGIN_NATIVE_ONLY:-0}" == "1" ]]; then
  echo "PASS: all twelve ARM64 native runtimes built and independently verified."
  echo "NOTE: APK assembly was skipped because OAGIN_NATIVE_ONLY=1."
  exit 0
fi

printf '\n[package] Assemble and verify combined ARM64 APK\n'
bash ./gradlew --no-daemon :app:assembleDebug
python3 scripts/verify_oagin_arm64_apk.py app/build/outputs/apk/debug/app-debug.apk
bash scripts/verify_apk_16k.sh app/build/outputs/apk/debug/app-debug.apk
bash scripts/verify_openjk_apk.sh app/build/outputs/apk/debug/app-debug.apk
bash scripts/verify_fteqw_apk.sh app/build/outputs/apk/debug/app-debug.apk
bash scripts/verify_xash3d_apk.sh app/build/outputs/apk/debug/app-debug.apk
bash scripts/verify_gzdoom_runtime.sh
oagin_ndk_init "$NDK_R27"
READELF_R27="$OAGIN_NDK_READELF"
oagin_ndk_init "$NDK_OPENJK"
READELF_OPENJK="$OAGIN_NDK_READELF"
python3 scripts/verify_chocolate_doom_runtime.py --directory chocolate-doom-runtime/src/main/jniLibs/arm64-v8a --readelf "$READELF_R27"
python3 scripts/verify_chocolate_doom_apk.py app/build/outputs/apk/debug/app-debug.apk
python3 scripts/verify_uhexen2_apk.py app/build/outputs/apk/debug/app-debug.apk
python3 scripts/verify_serioussam_apk.py app/build/outputs/apk/debug/app-debug.apk

python3 scripts/verify_quakespasm_native.py --directory quakespasm-runtime/src/main/jniLibs/arm64-v8a --readelf "$READELF_OPENJK"
python3 scripts/verify_quakespasm_apk.py app/build/outputs/apk/debug/app-debug.apk --readelf "$READELF_OPENJK"
python3 scripts/verify_ioquake3_apk.py app/build/outputs/apk/debug/app-debug.apk --readelf "$READELF_OPENJK"
python3 scripts/verify_dhewm3_native.py --directory dhewm3-runtime/src/main/jniLibs/arm64-v8a --readelf "$READELF_OPENJK"

echo "PASS: all eleven ARM64 runtimes built, independently verified, collision-free and packaged."
echo "PENDING: physical-device testing remains required for renderer, audio, controls and suspend/resume."
