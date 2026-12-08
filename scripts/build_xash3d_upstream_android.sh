#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
: "${XASH3D_SOURCE_DIR:?Set XASH3D_SOURCE_DIR to a full recursive Xash3D FWGS Git checkout}"
SOURCE="$(cd "$XASH3D_SOURCE_DIR" && pwd)"
bash "$ROOT/scripts/verify_xash3d_source.sh"
NDK_VERSION="$(sed -n 's/^[[:space:]]*ndkVersion[[:space:]]*=[[:space:]]*"\([^"]*\)".*/\1/p' "$SOURCE/android/app/build.gradle.kts" | head -n1)"
[[ -n "$NDK_VERSION" ]] || { echo "Could not read upstream ndkVersion." >&2; exit 1; }

if [[ -z "${ANDROID_SDK_ROOT:-}" && -z "${ANDROID_HOME:-}" ]]; then
  echo "Set ANDROID_SDK_ROOT to the installed Android SDK." >&2
  exit 2
fi
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
[[ -d "$SDK" ]] || { echo "Android SDK directory does not exist: $SDK" >&2; exit 2; }
[[ -d "$SDK/platforms/android-35" ]] || {
  echo "Upstream Xash3D requires Android SDK Platform 35 (install platforms;android-35)." >&2
  exit 2
}
for tool in java python3 cmake ninja git; do
  command -v "$tool" >/dev/null 2>&1 || { echo "Required Android build tool is missing: $tool" >&2; exit 2; }
done
[[ -d "$SDK/ndk/$NDK_VERSION" ]] || {
  echo "Required upstream NDK is missing: $SDK/ndk/$NDK_VERSION" >&2
  echo "Install with sdkmanager 'ndk;$NDK_VERSION'." >&2
  exit 2
}
INSTALLED_NDK_REVISION="$(sed -n 's/^Pkg.Revision *= *//p' "$SDK/ndk/$NDK_VERSION/source.properties" | head -n1)"
[[ "$INSTALLED_NDK_REVISION" == "$NDK_VERSION" ]] || {
  echo "NDK version mismatch: expected $NDK_VERSION, found ${INSTALLED_NDK_REVISION:-unknown}." >&2
  exit 2
}

# Invalidate any previous native-success attestation before changing runtime artifacts.
# This script only imports native libraries; it does not generate a trusted provenance manifest.
DEST="$ROOT/xash3d-runtime/src/main/jniLibs/arm64-v8a"
PROVENANCE="$ROOT/xash3d-runtime/src/main/assets/xash/oagin-xash3d-runtime.json"
mkdir -p "$DEST"
find "$DEST" -maxdepth 1 -type f -name '*.so' -delete
rm -f "$PROVENANCE"
rm -rf "$ROOT/xash3d-runtime/src/main/java/org/libsdl/app"

pushd "$SOURCE/android" >/dev/null
bash ./gradlew --no-daemon --max-workers=2 :app:assembleDebug
popd >/dev/null

APK="$(find "$SOURCE/android/app/build/outputs/apk" -type f -name '*.apk' -path '*/debug/*' -print -quit)"
[[ -n "$APK" && -f "$APK" ]] || { echo "Upstream debug APK not found." >&2; exit 1; }
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
python3 - "$APK" "$TMP" <<'PY'
import os, sys, zipfile
apk, out = sys.argv[1:]
with zipfile.ZipFile(apk) as z:
    names = [n for n in z.namelist() if n.startswith('lib/arm64-v8a/') and n.endswith('.so')]
    if not names:
        raise SystemExit('Upstream APK contains no arm64-v8a native libraries.')
    basenames = set()
    for name in names:
        base = os.path.basename(name)
        if not __import__('re').fullmatch(r'lib[A-Za-z0-9_+-]+\.so', base):
            raise SystemExit(f'Unsafe native library name in upstream APK: {name}')
        if base in basenames:
            raise SystemExit(f'Duplicate ARM64 native library basename in upstream APK: {base}')
        basenames.add(base)
        with z.open(name) as src, open(os.path.join(out, base), 'wb') as dst:
            while True:
                block = src.read(1024 * 1024)
                if not block: break
                dst.write(block)
print('Extracted', len(names), 'ARM64 native library files.')
PY
python3 "$ROOT/tools/namespace_sdl_elf.py" "$TMP" --alias libXSH2.so
bash "$ROOT/scripts/verify_xash3d_native.sh" "$TMP"
mkdir -p "$DEST"
find "$DEST" -maxdepth 1 -type f -name '*.so' -delete
cp "$TMP"/*.so "$DEST"/
bash "$ROOT/scripts/verify_xash3d_native.sh" "$DEST"

# SDL Java sources are compiled into OAgin's runtime module; the upstream app's
# launcher UI, resources and preferences are deliberately not copied.
bash "$ROOT/scripts/import_xash3d_sdl_java.sh"

python3 "$ROOT/scripts/write_xash3d_provenance.py" \
  --source "$SOURCE" \
  --libs "$DEST" \
  --output "$PROVENANCE" \
  --ndk-version "$NDK_VERSION" \
  --upstream-apk "$APK"

echo "Xash3D native libraries, SDL Activity sources and provenance were imported."
echo "Run scripts/verify_xash3d_apk.sh after building the OAgin app. Device runtime testing is still required."
