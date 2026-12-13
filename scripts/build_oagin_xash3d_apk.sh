#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APK="$ROOT/app/build/outputs/apk/debug/app-debug.apk"
PROVENANCE="$ROOT/xash3d-runtime/src/main/assets/xash/oagin-xash3d-runtime.json"
LIBDIR="$ROOT/xash3d-runtime/src/main/jniLibs/arm64-v8a"

[[ -s "$PROVENANCE" ]] || { echo "Xash3D provenance is missing; build/import the native runtime first." >&2; exit 2; }
[[ -d "$LIBDIR" ]] || { echo "Xash3D ARM64 native library directory is missing." >&2; exit 2; }
"$ROOT/scripts/verify_xash3d_native.sh" "$LIBDIR"

# Never leave an older APK at the canonical output path if the new build fails.
rm -f "$APK"
pushd "$ROOT" >/dev/null
if ! bash ./gradlew --no-daemon --max-workers=2 :app:testDebugUnitTest :app:assembleDebug; then
  rm -f "$APK"
  popd >/dev/null
  echo "OAgin build/test failed; no APK is retained at the canonical output path." >&2
  exit 1
fi
popd >/dev/null

if ! "$ROOT/scripts/verify_xash3d_apk.sh" "$APK"; then
  rm -f "$APK"
  echo "OAgin APK verification failed; the APK was removed." >&2
  exit 1
fi

echo "Verified OAgin Xash3D Android ARM64 APK: $APK"
