#!/usr/bin/env bash
# Package only the verified RTCW runtime and the exact GPL corresponding source.
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARCHIVE="${1:?usage: package_rtcw_source_bundle.sh <archive> <native-dir> <manifest>}"
NATIVE_DIR="${2:?native directory is required}"
ENGINE_MANIFEST="${3:?runtime manifest is required}"
SOURCE_ROOT="$ROOT/.cache/rtcw/3drtcw"
LICENSES="$ROOT/rtcw-runtime/src/main/assets/rtcw/licenses"
fail() { echo "ERROR: $*" >&2; exit 2; }
for name in libRTCWSL.so libRTCWGL.so libRTCWMain.so libRTCWCG.so libRTCWQG.so libRTCWUI.so libc++_shared.so; do
  test -s "$NATIVE_DIR/$name" || fail "RTCW native library is missing: $name"
done
test -s "$ENGINE_MANIFEST" || fail "RTCW provenance manifest is missing."
for notice in 3DRTCW-GPL-3.0.txt 3DRTCW-NOTICE.txt iortcw-COPYING.txt SDL-LICENSE.txt GL4ES-LICENSE.txt; do
  test -s "$LICENSES/$notice" || fail "RTCW license notice is missing: $notice"
done
for path in engine/iortcw engine/SDL engine/gl4es engine/patches app/app/jni app/app/src/main/java app/app/src/main/res; do
  test -d "$SOURCE_ROOT/$path" || fail "RTCW corresponding source directory is missing: $path"
done
mkdir -p "$(dirname "$ARCHIVE")"
tar --sort=name --owner=0 --group=0 --numeric-owner --exclude='*/.git' --exclude='*/release' \
  -czf "$ARCHIVE" \
  "$NATIVE_DIR" "$ENGINE_MANIFEST" "$LICENSES" \
  "$SOURCE_ROOT/engine/iortcw" "$SOURCE_ROOT/engine/SDL" "$SOURCE_ROOT/engine/gl4es" \
  "$SOURCE_ROOT/engine/patches" "$SOURCE_ROOT/app/app/jni" \
  "$SOURCE_ROOT/app/app/src/main/java" "$SOURCE_ROOT/app/app/src/main/res" \
  "$SOURCE_ROOT/scripts/setup.sh" "$SOURCE_ROOT/LICENSE" "$SOURCE_ROOT/NOTICE" \
  "$ROOT/scripts/build_rtcw_android_arm64.sh" "$ROOT/scripts/bootstrap_rtcw_android_dependencies.sh" \
  "$ROOT/tools/prepare_rtcw_android.py" "$ROOT/tools/verify_rtcw_native.py" \
  "$ROOT/tools/relocate_sdl_java_package.py" "$ROOT/rtcw-runtime/src/main/jni/CMakeLists.txt" \
  "$ROOT/rtcw-runtime/build.gradle"
sha256sum "$ARCHIVE" > "$ARCHIVE.sha256"
echo "PASS: RTCW native libraries, manifest, notices and GPL corresponding source packaged."