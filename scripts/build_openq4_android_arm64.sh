#!/usr/bin/env bash
# Build exactly the openQ4 engine; never rebuild another OAgin runtime.
set -Eeuo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="$ROOT/.tmp/openq4-arm64"
SOURCE="$WORK/source"
OPENAL_ARCHIVE="$WORK/openal-soft-1.25.2.tar.gz"
OPENAL_SOURCE="$WORK/openal-soft-1.25.2"
SDL_PATCHED="$WORK/SDL3-android-oagin"
DEPS="$WORK/deps"
BUILD="$SOURCE/builddir/android-arm64"
NDK_VERSION="30.0.16248370"
API="29"
COMMIT="0fc858e6e7ea771859c122249a255a402f9c6363"
OPENAL_URL="https://github.com/kcat/openal-soft/archive/refs/tags/1.25.2.tar.gz"
OPENAL_SHA="fb27e5839aa11f0e5b9d33756965291fad5d6909ab928ea1f796f4a1a6877894"
JOBS="${OAGIN_BUILD_JOBS:-2}"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"
die() { echo "[openq4] ERROR: $*" >&2; exit 1; }
for tool in git curl sha256sum tar cmake ninja python3; do command -v "$tool" >/dev/null 2>&1 || die "$tool is required"; done
[ -n "$NDK" ] && [ -f "$NDK/source.properties" ] || die "ANDROID_NDK_HOME is required."
grep -q "Pkg.Revision = $NDK_VERSION" "$NDK/source.properties" || die "Expected NDK $NDK_VERSION."
source "$ROOT/scripts/android_ndk_host.sh"
if [ -z "${OAGIN_NDK_PREBUILT:-}" ]; then
    oagin_ndk_init "$NDK" || die "Could not initialize NDK host tools."
fi
READELF="${OAGIN_NDK_READELF:?NDK llvm-readelf was not resolved}"
STRIP="$OAGIN_NDK_BIN/llvm-strip$OAGIN_NDK_EXE_SUFFIX"
[ -x "$READELF" ] && [ -x "$STRIP" ] || die "NDK LLVM tools missing."
mkdir -p "$WORK"
if [ ! -d "$SOURCE/.git" ]; then
    rm -rf "$SOURCE"
    git clone --filter=blob:none --no-checkout https://github.com/themuffinator/openQ4.git "$SOURCE"
fi
git -C "$SOURCE" fetch --no-tags --depth=1 origin "$COMMIT"
git -C "$SOURCE" checkout --detach "$COMMIT"
[ "$(git -C "$SOURCE" rev-parse HEAD)" = "$COMMIT" ] || die "openQ4 source revision mismatch."
if git -C "$SOURCE" lfs version >/dev/null 2>&1; then git -C "$SOURCE" lfs pull; fi
python3 -m venv "$WORK/venv"
PY="$WORK/venv/bin/python"
PATH="$WORK/venv/bin:$PATH"
"$PY" -m pip install --disable-pip-version-check "meson>=1.6,<2" "ninja>=1.12,<2"
"$PY" -m mesonbuild.mesonmain subprojects download sdl3
SDL_DIR="$(python3 - "$SOURCE/subprojects/sdl3.wrap" <<'PY'
import configparser, pathlib, sys
f = pathlib.Path(sys.argv[1])
c = configparser.ConfigParser()
c.read(f, encoding="utf-8")
name = c.get("wrap-file", "directory", fallback="")
if not name:
    raise SystemExit("SDL3 wrap directory is missing.")
print((f.parent / name).resolve())
PY
)"
[ -d "$SDL_DIR" ] || die "SDL3 source download failed."
if [ ! -s "$OPENAL_ARCHIVE" ]; then curl --fail --location --retry 4 "$OPENAL_URL" -o "$OPENAL_ARCHIVE"; fi
[ "$(sha256sum "$OPENAL_ARCHIVE" | awk '{print $1}')" = "$OPENAL_SHA" ] || die "OpenAL archive checksum mismatch."
rm -rf "$OPENAL_SOURCE" "$SDL_PATCHED"
mkdir -p "$OPENAL_SOURCE"
tar -xzf "$OPENAL_ARCHIVE" --strip-components=1 -C "$OPENAL_SOURCE"
cp -a "$SDL_DIR" "$SDL_PATCHED"
python3 - "$SDL_PATCHED" <<'PY'
from pathlib import Path
import sys
root = Path(sys.argv[1])
pairs = (("Java_org_libsdl_app_", "Java_com_oagin_openq4_sdl_"),
         ("org/libsdl/app", "com/oagin/openq4/sdl"),
         ("org.libsdl.app", "com.oagin.openq4.sdl"))
changed = 0
for p in root.rglob("*"):
    if not p.is_file() or p.suffix.lower() not in {".c", ".cpp", ".h", ".hpp", ".java", ".xml", ".gradle"}:
        continue
    try: original = p.read_text(encoding="utf-8")
    except UnicodeDecodeError: continue
    text = original
    for a, b in pairs: text = text.replace(a, b)
    if text != original: p.write_text(text, encoding="utf-8"); changed += 1
java = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in root.rglob("*.java"))
native = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in root.rglob("*") if p.is_file() and p.suffix.lower() in {".c", ".cpp"})
if changed == 0 or "org.libsdl.app" in java or "Java_org_libsdl_app_" in native or "Java_com_oagin_openq4_sdl_" not in native:
    raise SystemExit("SDL3 Java/JNI namespace relocation failed.")
print("PASS: SDL3 Java/JNI namespace relocated.")
PY
rm -rf "$DEPS" "$BUILD" "$SOURCE/.install/android/arm64-v8a"
mkdir -p "$WORK/cross"
"$PY" "$SOURCE/tools/build/prepare_android_deps.py" --ndk "$NDK" --sdl-source "$SDL_PATCHED" \
    --openal-source "$OPENAL_SOURCE" --prefix "$DEPS" --build-root "$WORK/dependency-builds" --api "$API" --jobs "$JOBS"
CROSS="$WORK/cross/arm64.ini"
"$PY" "$SOURCE/tools/build/android_cross.py" --ndk "$NDK" --api "$API" --out "$CROSS"
bash "$SOURCE/tools/build/meson_setup.sh" setup "$BUILD" --cross-file "$CROSS" --buildtype=release \
    -Db_ndebug=true --wrap-mode=forcefallback -Dandroid_deps_root="$DEPS" \
    -Dversion_track=stable -Dversion_base_override=0.15.0
bash "$SOURCE/tools/build/meson_setup.sh" compile -C "$BUILD" -j "$JOBS"
bash "$SOURCE/tools/build/meson_setup.sh" install -C "$BUILD" --no-rebuild --skip-subprojects
STAGE="$SOURCE/.install/android/arm64-v8a"
LIB="$STAGE/lib"
[ -d "$LIB" ] || die "openQ4 ARM64 install output missing."
for name in libSDL3.so libquake4.so librenderer-gles_arm64.so libgame-sp_arm64.so libgame-mp_arm64.so libopenal.so libc++_shared.so; do
    [ -s "$LIB/$name" ] || die "Missing built output: $name"
done
while IFS= read -r file; do "$STRIP" --strip-unneeded "$file"; done < <(find "$LIB" -maxdepth 1 -type f -name '*.so' | sort)
python3 "$ROOT/scripts/patch_openq4_cxx_identity.py" --directory "$LIB" --readelf "$READELF"
python3 - "$LIB" "$READELF" <<'PY'
from pathlib import Path
import re, subprocess, sys
directory, readelf = Path(sys.argv[1]), sys.argv[2]
expected = {
    "libSDL3.so", "libquake4.so", "librenderer-gles_arm64.so",
    "libgame-sp_arm64.so", "libgame-mp_arm64.so", "libopenal.so", "libc++_q4.so",
}
actual = {p.name for p in directory.glob("*.so")}
if actual != expected:
    raise SystemExit(f"Native inventory mismatch: missing={sorted(expected-actual)}, extra={sorted(actual-expected)}")
symbols = subprocess.run([readelf, "-Ws", str(directory / "libquake4.so")],
                         check=True, text=True, capture_output=True).stdout
defined = any(re.search(r"\bSDL_main$", line) and not re.search(r"\bUND\b", line)
              for line in symbols.splitlines())
if not defined:
    raise SystemExit("libquake4.so has no defined SDL_main Android entry point.")
print("PASS: seven required native libraries and the defined SDL_main entry point.")
PY
python3 "$SOURCE/tools/build/android_elf.py" --api "$API" "$LIB"/*.so
python3 "$ROOT/scripts/import_openq4_android_sources.py" --source-root "$SOURCE" --sdl-source "$SDL_PATCHED" \
    --stage-root "$STAGE" --module-root "$ROOT/openq4-runtime" --openal-archive "$OPENAL_ARCHIVE" \
    --deps-root "$DEPS" --ndk-version "$NDK_VERSION"
python3 "$ROOT/scripts/verify_openq4_android_runtime.py" --module-root "$ROOT/openq4-runtime" --readelf "$READELF" --api "$API"
echo "PASS: openQ4 ARM64 build complete. Android device gameplay validation remains pending."
