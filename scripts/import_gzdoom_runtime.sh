#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE="${OAGIN_GZDOOM_SOURCE:-$ROOT/third_party/GZDoom-Android-2026}"
REPOSITORY="https://github.com/manuelsiuro/GZDoom-Android-2026.git"
REQUESTED_COMMIT="${OAGIN_GZDOOM_COMMIT:-}"

if [[ -n "$REQUESTED_COMMIT" && ! "$REQUESTED_COMMIT" =~ ^[0-9a-fA-F]{40}$ ]]; then
  echo "ERROR: OAGIN_GZDOOM_COMMIT must be a full 40-character Git commit hash." >&2
  exit 2
fi
if [[ ! -d "$SOURCE/.git" ]]; then
  if [[ -e "$SOURCE" ]]; then
    echo "ERROR: $SOURCE exists but is not a Git checkout." >&2
    exit 2
  fi
  mkdir -p "$(dirname "$SOURCE")"
  echo "Cloning the Android UZDoom/GZDoom port source…"
  if [[ -n "$REQUESTED_COMMIT" ]]; then
    git clone --no-checkout "$REPOSITORY" "$SOURCE"
  else
    git clone --depth 1 "$REPOSITORY" "$SOURCE"
  fi
fi
if [[ -n "$REQUESTED_COMMIT" ]]; then
  git -C "$SOURCE" fetch --depth 1 origin "$REQUESTED_COMMIT"
  git -C "$SOURCE" checkout --detach FETCH_HEAD
fi
git -C "$SOURCE" submodule update --init --recursive

DOOM_MAIN="$SOURCE/doom/src/main"
JNI_SOURCE="$DOOM_MAIN/jni"
JAVA_SOURCE="$DOOM_MAIN/java"
ASSET_SOURCE="$DOOM_MAIN/assets"
TOUCH_SOURCE="$SOURCE/touchcontrols/src/main"

for required in "$JNI_SOURCE" "$JAVA_SOURCE/org/libsdl/app/NativeLib.java" \
  "$JAVA_SOURCE/org/libsdl/app/SDLOpenTouch.java" "$JAVA_SOURCE/org/libsdl/app2012/SDLActivity.java" \
  "$JAVA_SOURCE/com/msa/freedoom/Game.kt" "$JAVA_SOURCE/com/msa/freedoom/AppSettings.kt" \
  "$JAVA_SOURCE/com/msa/freedoom/Utils.kt" "$JAVA_SOURCE/com/msa/freedoom/SingleMediaScanner.kt" \
  "$JAVA_SOURCE/org/libsdl/app/NativeConsoleBox.java" "$TOUCH_SOURCE/java" "$ASSET_SOURCE" "$JNI_SOURCE/Application.mk" \
  "$SOURCE/build_native.sh"; do
  if [[ ! -e "$required" ]]; then
    echo "ERROR: Upstream source layout changed; required path missing: $required" >&2
    exit 3
  fi
done

RUNTIME="$ROOT/gzdoom-runtime/src/main"
# Once the source layout is accepted, invalidate any previous successful package before
# replacing its classes/assets/native libraries. A failed re-import must never leave a ready flag.
EXISTING_MANIFEST="$RUNTIME/assets/oagin-gzdoom-runtime.json"
if [[ -s "$EXISTING_MANIFEST" ]]; then
  python3 - "$EXISTING_MANIFEST" <<'PYINVALIDATE'
import json, pathlib, sys
p = pathlib.Path(sys.argv[1])
data = json.loads(p.read_text())
data["nativeBuildCompleted"] = False
data["native16kAligned"] = False
data["nativeBuildAbi"] = ""
data["nativeLibrariesPackaged"] = []
data["androidApi29Verified"] = False
p.write_text(json.dumps(data, indent=2) + "\n")
PYINVALIDATE
fi
TOUCH="$ROOT/gzdoom-touchcontrols/src/main"

copy_tree() {
  local source="$1" destination="$2"
  [[ -d "$source" ]] || { echo "ERROR: missing source directory: $source" >&2; exit 4; }
  rm -rf "$destination"
  mkdir -p "$destination"
  cp -a "$source/." "$destination/"
}

# A re-import must not retain Java/resources/native binaries from a previous upstream commit.
# JNI/C++ source is vendored for auditability, but is not built until the explicit NDK step.
copy_tree "$JNI_SOURCE" "$RUNTIME/jni"
copy_tree "$JAVA_SOURCE/org" "$RUNTIME/java/org"
# Keep the game surface full-size and connect SDL menu/gameplay mouse mode to the
# shared OAgin HUD. This source is re-imported from upstream on each clean build.
python3 - "$RUNTIME/java/org/libsdl/app2012/SDLActivity.java" <<'PYSDLHUD'
from pathlib import Path
import sys
p = Path(sys.argv[1])
if not p.is_file():
    raise SystemExit(f"ERROR: imported SDL2_OpenTouch activity is missing: {p}")
s = p.read_text(encoding="utf-8")
old_surface = "mLayout.addView(mSurface);"
new_surface = """mLayout.addView(mSurface, new RelativeLayout.LayoutParams(
                    RelativeLayout.LayoutParams.MATCH_PARENT,
                    RelativeLayout.LayoutParams.MATCH_PARENT));"""
if s.count(old_surface) != 1:
    raise SystemExit("ERROR: unexpected SDL2_OpenTouch surface layout; refusing a partial patch")
s = s.replace(old_surface, new_surface)
old_mode = """if(OPENTOUCH_SDL_EXTRA) { // I handle relative mouse mode
            return true;"""
new_mode = """if(OPENTOUCH_SDL_EXTRA) { // I handle relative mouse mode
            com.oagin.touchcontrols.OaginTouchControlsView.setGameplayModeForActiveView(enabled);
            return true;"""
if s.count(old_mode) != 1:
    raise SystemExit("ERROR: unexpected SDL2_OpenTouch relative-mouse callback; refusing a partial patch")
s = s.replace(old_mode, new_mode)
p.write_text(s, encoding="utf-8")
print("PASS: GZDoom SDL surface fills the screen and its relative-mouse mode drives OAgin HUD visibility.")
PYSDLHUD
# The SDL Java side must load the engine-specific SONAME, not a shared libSDL2.so.
python3 - "$RUNTIME/java" <<'PYSDLNAME'
from pathlib import Path
import sys
root = Path(sys.argv[1])
changed = []
for path in sorted([*root.rglob('*.java'), *root.rglob('*.kt')]):
    text = path.read_text(encoding='utf-8')
    updated = text.replace('System.loadLibrary("SDL2")', 'System.loadLibrary("GZDM")')
    updated = updated.replace('loadLibrary("SDL2")', 'loadLibrary("GZDM")')
    updated = updated.replace('"SDL2",', '"GZDM",')
    if updated != text:
        path.write_text(updated, encoding='utf-8')
        changed.append(path.name)
# If this upstream port relies on SDLActivity.getLibraries(), the SDL2 token
# must not remain in the imported Java sources.
for path in [*root.rglob('*.java'), *root.rglob('*.kt')]:
    text = path.read_text(encoding='utf-8')
    if 'loadLibrary("SDL2")' in text or '"SDL2",' in text:
        raise SystemExit(f'Unpatched SDL2 Java loader reference in {path}')
print('GZDoom SDL Java loader namespace:', ', '.join(changed) if changed else 'upstream loader is native-Activity-only; native ELF SONAME will still be checked')
PYSDLNAME
copy_tree "$TOUCH_SOURCE/java" "$TOUCH/java"
# Strip legacy MOGA SDK sources that are not shipped; retain standard Android input paths.
python3 "$ROOT/scripts/patch_gzdoom_legacy_moga.py" "$TOUCH/java"
rm -rf "$RUNTIME/java/com/msa/freedoom" "$RUNTIME/java/com/opentouchgaming/saffal"
rm -rf "$RUNTIME/res" "$TOUCH/res" "$RUNTIME/jniLibs"
[[ ! -d "$TOUCH_SOURCE/res" ]] || copy_tree "$TOUCH_SOURCE/res" "$TOUCH/res"
[[ ! -d "$DOOM_MAIN/res" ]] || copy_tree "$DOOM_MAIN/res" "$RUNTIME/res"

mkdir -p "$RUNTIME/java/com/msa/freedoom" "$RUNTIME/java/com/opentouchgaming"
for file in Game.kt AppSettings.kt Utils.kt SingleMediaScanner.kt; do
  if [[ -f "$JAVA_SOURCE/com/msa/freedoom/$file" ]]; then
    cp -f "$JAVA_SOURCE/com/msa/freedoom/$file" "$RUNTIME/java/com/msa/freedoom/$file"
  else
    echo "ERROR: required Android runtime source missing: com/msa/freedoom/$file" >&2
    exit 5
  fi
done

# Replace the upstream GZDoom touch layer with OAgin's shared COD-style FPS HUD.
# Keep the patch here (rather than only editing the generated file) so every clean
# runtime import receives the same controls and per-engine key profile.
GAME_KT="$RUNTIME/java/com/msa/freedoom/Game.kt"
python3 - "$GAME_KT" <<'PYTOUCHHUD'
from pathlib import Path
import sys
p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
s = s.replace(
    "import android.os.Bundle\n",
    "import android.os.Bundle\nimport android.view.KeyEvent\nimport android.view.ViewGroup\n"
    "import com.oagin.touchcontrols.OaginTouchControlsView\n"
)
old_create = """    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
    }"""
new_create = """    private var oaginTouchControls: OaginTouchControlsView? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val config = OaginTouchControlsView.Config()
        config.profileId = "gzdoom"
        config.forwardKey = KeyEvent.KEYCODE_W
        config.backwardKey = KeyEvent.KEYCODE_S
        config.leftKey = KeyEvent.KEYCODE_A
        config.rightKey = KeyEvent.KEYCODE_D
        config.jumpKey = 0
        config.useKey = KeyEvent.KEYCODE_SPACE
        config.crouchKey = KeyEvent.KEYCODE_C
        config.reloadKey = KeyEvent.KEYCODE_R
        config.sprintKey = KeyEvent.KEYCODE_SHIFT_LEFT
        config.menuKey = KeyEvent.KEYCODE_ESCAPE
        config.fireMouseMask = 1
        config.aimMouseMask = 2
        config.sensitivity = 1.2f

        val controls = OaginTouchControlsView(this, config,
            object : OaginTouchControlsView.InputSink {
                override fun keyDown(keyCode: Int) { SDLActivity.onNativeKeyDown(keyCode) }
                override fun keyUp(keyCode: Int) { SDLActivity.onNativeKeyUp(keyCode) }
                override fun mouse(buttonState: Int, action: Int, x: Float, y: Float, relative: Boolean) {
                    SDLActivity.onNativeMouse(buttonState, action, x, y, relative)
                }
            })
        controls.setGameplayMode(false)
        oaginTouchControls = controls
        mLayout?.addView(controls, ViewGroup.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
    }

    override fun onPause() {
        oaginTouchControls?.releaseAll()
        super.onPause()
    }"""
if old_create not in s:
    raise SystemExit("ERROR: upstream Game.kt onCreate block changed; refusing a partial touch-control patch")
s = s.replace(old_create, new_create)
old_destroy = """    override fun onDestroy() {
        super.onDestroy()"""
new_destroy = """    override fun onDestroy() {
        oaginTouchControls?.releaseAll()
        oaginTouchControls = null
        super.onDestroy()"""
if old_destroy not in s:
    raise SystemExit("ERROR: upstream Game.kt onDestroy block changed; refusing a partial touch-control patch")
s = s.replace(old_destroy, new_destroy)
if "OaginTouchControlsView" not in s or "oaginTouchControls?.releaseAll()" not in s:
    raise SystemExit("ERROR: shared OAgin touch HUD patch did not apply")
p.write_text(s, encoding="utf-8")
print("PASS: GZDoom Android host patched to use the shared OAgin FPS touch HUD.")
PYTOUCHHUD

if [[ -d "$JAVA_SOURCE/com/opentouchgaming/saffal" ]]; then
  copy_tree "$JAVA_SOURCE/com/opentouchgaming/saffal" "$RUNTIME/java/com/opentouchgaming/saffal"
fi

# GZDoom and Xash3D may both ship org.libsdl.app classes in the same APK.
# Relocate GZDoom's Java package and SDL JNI class names as one operation so
# there are no duplicate classes or FindClass/JNI symbol mismatches.
python3 "$ROOT/tools/relocate_sdl_java_package.py" \
  --java-root "$RUNTIME/java" \
  --extra-java-root "$TOUCH/java" \
  --native-root "$RUNTIME/jni" \
  --extra-native-root "$JNI_SOURCE" \
  --from-package org.libsdl.app \
  --to-package com.oagin.gzdoom.sdl

# Critical: build_gzdoom_native.sh invokes the upstream build_native.sh under
# $SOURCE/doom/src/main/jni, not the audit copy under $RUNTIME/jni. Verify that
# the exact SDL JNI registration compiled into libGZDM.so has the relocated name.
SDL_ANDROID_SOURCE="$JNI_SOURCE/SDL2_OpenTouch/SDL2-2.0.12/src/core/android/SDL_android.c"
if [[ ! -s "$SDL_ANDROID_SOURCE" ]]; then
  echo "ERROR: active GZDoom SDL JNI source is missing: $SDL_ANDROID_SOURCE" >&2
  exit 7
fi
if ! grep -Fq '"com/oagin/gzdoom/sdl2012/SDLActivity"' "$SDL_ANDROID_SOURCE"; then
  echo "ERROR: active GZDoom native build tree does not register the relocated SDLActivity." >&2
  exit 7
fi
if grep -Fq 'org/libsdl/app2012/SDLActivity' "$SDL_ANDROID_SOURCE"; then
  echo "ERROR: active GZDoom native build tree still references the legacy SDLActivity namespace." >&2
  exit 7
fi
echo "PASS: active upstream NDK source and OAgin audit copy both use the relocated SDL JNI namespace."

# The upstream Game Activity is compiled in a separate Android process. A stale
# superclass descriptor can pass a filename/Activity-presence check and then
# crash only when ART instantiates the Activity. Fail before Gradle packaging
# unless the source import and the relocated app2012 superclass agree exactly.
python3 - "$RUNTIME/java" <<'PYGZDOOMACTIVITY'
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
game_path = root / "com/msa/freedoom/Game.kt"
sdl_path = root / "com/oagin/gzdoom/sdl2012/SDLActivity.java"
if not game_path.is_file():
    raise SystemExit(f"ERROR: imported GZDoom Game.kt is missing: {game_path}")
if not sdl_path.is_file():
    raise SystemExit(f"ERROR: relocated GZDoom SDLActivity source is missing: {sdl_path}")

game = game_path.read_text(encoding="utf-8")
sdl = sdl_path.read_text(encoding="utf-8")
old_reference = "org.libsdl.app2012.SDLActivity"
new_reference = "com.oagin.gzdoom.sdl2012.SDLActivity"
expected_import = "import com.oagin.gzdoom.sdl2012.SDLActivity"
if old_reference in game:
    raise SystemExit("ERROR: GZDoom Game.kt still references the upstream org.libsdl.app2012.SDLActivity; refusing to build an APK.")
if expected_import not in game or f"import {new_reference}" not in game:
    raise SystemExit("ERROR: GZDoom Game.kt does not import the relocated SDLActivity; refusing to build an APK.")
if "class Game : SDLActivity()" not in game:
    raise SystemExit("ERROR: GZDoom Game.kt no longer extends the expected SDLActivity; refusing to build an APK.")
if "package com.oagin.gzdoom.sdl2012;" not in sdl:
    raise SystemExit("ERROR: relocated SDLActivity has the wrong Java package declaration; refusing to build an APK.")
if "public class SDLActivity" not in sdl:
    raise SystemExit("ERROR: relocated SDLActivity source does not declare the expected class.")
for source in (*root.rglob("*.java"), *root.rglob("*.kt")):
    text = source.read_text(encoding="utf-8")
    if "org.libsdl.app2012" in text or "org/libsdl/app2012" in text:
        raise SystemExit(f"ERROR: legacy GZDoom SDL namespace remains in {source}; refusing to build an APK.")
print("PASS: GZDoom Game.kt directly imports the relocated com.oagin.gzdoom.sdl2012.SDLActivity source.")
PYGZDOOMACTIVITY

python3 - "$RUNTIME/java" "$TOUCH/java" <<'PYFINALSDL'
from pathlib import Path
import sys
for root_name in sys.argv[1:]:
    root = Path(root_name)
    for path in [*root.rglob('*.java'), *root.rglob('*.kt')]:
        text = path.read_text(encoding='utf-8')
        text = text.replace('System.loadLibrary("SDL2")', 'System.loadLibrary("GZDM")')
        text = text.replace('loadLibrary("SDL2")', 'loadLibrary("GZDM")')
        text = text.replace('"SDL2",', '"GZDM",')
        path.write_text(text, encoding='utf-8')
        if 'loadLibrary("SDL2")' in text or '"SDL2",' in text:
            raise SystemExit(f'Unpatched GZDoom SDL loader token remains in {path}')
print('PASS: GZDoom Java/TouchControls use the GZDM loader name.')
PYFINALSDL

# Android Gradle generates R in the module namespace (com.msa.freedoom), not
# in the isolated SDL glue package (com.oagin.gzdoom.sdl). The upstream SDLOpenTouch.java
# refers to R.string without importing the generated class. Add an explicit
# namespace import to every imported Java/Kotlin source that uses unqualified R.
python3 - "$RUNTIME/java" <<'PYRIMPORT'
import pathlib, re, sys
root = pathlib.Path(sys.argv[1])
pattern = re.compile(r"(?<![A-Za-z0-9_$.])R\.(?:anim|animator|array|attr|bool|color|dimen|drawable|font|id|integer|interpolator|layout|menu|mipmap|navigation|plurals|raw|string|style|styleable|transition|xml)\b")
changed = []
for path in sorted([*root.rglob("*.java"), *root.rglob("*.kt")]):
    text = path.read_text(encoding="utf-8")
    if not pattern.search(text) or "import com.msa.freedoom.R" in text:
        continue
    match = re.search(r"^(package[ \t]+([A-Za-z0-9_.]+)[ \t]*;?[ \t]*\n)", text, re.MULTILINE)
    if not match:
        raise SystemExit(f"ERROR: cannot safely add generated R import to {path}")
    if match.group(2) == "com.msa.freedoom":
        continue
    separator = "" if match.end() < len(text) and text[match.end():].startswith("\n") else "\n"
    text = text[:match.end()] + separator + "import com.msa.freedoom.R;\n" + text[match.end():]
    path.write_text(text, encoding="utf-8")
    changed.append(str(path.relative_to(root)))
print("Patched generated resource imports:", ", ".join(changed) if changed else "none required")
PYRIMPORT

# Engine-only support assets are allowed. Never copy IWADs, user mods or commercial game data.
required_assets=(uzdoom.pk3 uzdoom_game_support.pk3 lights.pk3 brightmaps.pk3 game_widescreen_gfx.pk3 gzdoom.sf2)
for asset in "${required_assets[@]}"; do
  if [[ ! -s "$ASSET_SOURCE/$asset" ]]; then
    echo "ERROR: upstream engine support asset is missing or empty: $asset" >&2
    exit 6
  fi
done
# This directory is fully owned by the importer; clear stale resources from older commits.
rm -rf "$RUNTIME/assets"
mkdir -p "$RUNTIME/assets"
for asset in "${required_assets[@]}"; do
  cp -f "$ASSET_SOURCE/$asset" "$RUNTIME/assets/$asset"
done
find "$ASSET_SOURCE" -maxdepth 1 -type f -iname '*.png' -exec cp -f {} "$RUNTIME/assets/" \;

# The upstream repository may ship prebuilt ARM64 libraries. Import them as an
# optional shortcut; the runtime remains blocked until the ELF/dependency verifier passes.
PREBUILT_LIBDIR="$SOURCE/doom/src/main/libs/arm64-v8a"
PREBUILT_COUNT=0
if [[ -d "$PREBUILT_LIBDIR" ]]; then
  mkdir -p "$RUNTIME/jniLibs/arm64-v8a"
  while IFS= read -r -d '' library; do
    [[ -s "$library" ]] || { echo "ERROR: empty upstream native library: $library" >&2; exit 7; }
    cp -f "$library" "$RUNTIME/jniLibs/arm64-v8a/$(basename "$library")"
    PREBUILT_COUNT=$((PREBUILT_COUNT + 1))
  done < <(find "$PREBUILT_LIBDIR" -maxdepth 1 -type f -name '*.so' -print0 | sort -z)
fi

# Preserve third-party Java archives if the upstream checkout uses any.
mkdir -p "$ROOT/gzdoom-runtime/libs" "$ROOT/gzdoom-touchcontrols/libs"
find "$ROOT/gzdoom-runtime/libs" -maxdepth 1 -type f -name '*.jar' -delete
find "$ROOT/gzdoom-touchcontrols/libs" -maxdepth 1 -type f -name '*.jar' -delete
if [[ -d "$DOOM_MAIN/libs" ]]; then find "$DOOM_MAIN/libs" -maxdepth 1 -type f -name '*.jar' -exec cp -f {} "$ROOT/gzdoom-runtime/libs/" \;; fi
if [[ -d "$TOUCH_SOURCE/libs" ]]; then find "$TOUCH_SOURCE/libs" -maxdepth 1 -type f -name '*.jar' -exec cp -f {} "$ROOT/gzdoom-touchcontrols/libs/" \;; fi

mkdir -p "$ROOT/third_party/licenses/gzdoom"
for license in "$SOURCE/LICENSE" "$JNI_SOURCE/engine/gzdoom/LICENSE" "$SOURCE/touchcontrols/LICENSE"; do
  if [[ -f "$license" ]]; then
    cp -f "$license" "$ROOT/third_party/licenses/gzdoom/$(basename "$(dirname "$license")")-$(basename "$license")"
  fi
done
[[ ! -f "$SOURCE/README.md" ]] || cp -f "$SOURCE/README.md" "$ROOT/third_party/licenses/gzdoom/UPSTREAM-README.md"

COMMIT="$(git -C "$SOURCE" rev-parse HEAD)"
python3 - "$RUNTIME/assets/oagin-gzdoom-runtime.json" "$REPOSITORY" "$COMMIT" "$PREBUILT_COUNT" <<'PYJSON'
import hashlib, json, pathlib, sys
path = pathlib.Path(sys.argv[1])
asset_dir = path.parent
asset_names = ["uzdoom.pk3", "uzdoom_game_support.pk3", "lights.pk3", "brightmaps.pk3", "game_widescreen_gfx.pk3", "gzdoom.sf2"]
def sha256_file(source):
    digest = hashlib.sha256()
    with source.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
asset_hashes = {name: sha256_file(asset_dir / name) for name in asset_names}
prebuilt_count = int(sys.argv[4])
data = {
    "schemaVersion": 1,
    "runtime": "UZDoom Android port (GZDoom-derived)",
    "upstreamRepository": sys.argv[2],
    "upstreamCommit": sys.argv[3],
    "oaginModuleMinSdk": 29,
    "nativeLibrariesExpected": ["libhidapi.so", "libsaffal.so", "libopenal.so", "libzmusic_uz.so", "libtouchcontrols.so", "libGZDM.so", "libuzdoom.so", "libc++_shared.so"],
    "sdlSoname": "libGZDM.so",
    "sdlLoadLibraryName": "GZDM",
    "sdlJavaPackage": "com.oagin.gzdoom.sdl",
    "nativeLibrariesPackaged": [],
    "nativeBuildMethod": "upstream-prebuilt-imported" if prebuilt_count else "ndk-build-pending",
    "engineAssets": asset_names,
    "engineAssetSha256": asset_hashes,
    "commercialGameDataBundled": False,
    "oaginBuildPatches": [],
    "nativeBuildCompleted": False,
    "androidApi29Verified": False,
    "native16kAligned": False
}
path.write_text(json.dumps(data, indent=2) + "\n")
PYJSON

echo "Imported upstream Java/JNI sources and engine support assets from commit $COMMIT."
if (( PREBUILT_COUNT > 0 )); then
  echo "Imported $PREBUILT_COUNT upstream ARM64 prebuilts as source/build inputs."
  echo "Final verification is deferred until scripts/build_gzdoom_native.sh rebuilds the native libraries and applies the engine-specific libGZDM.so SONAME."
else
  echo "No prebuilt ARM64 libraries were present. Run scripts/build_gzdoom_native.sh with Android NDK r27."
fi
