#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
: "${XASH3D_SOURCE_DIR:?Set XASH3D_SOURCE_DIR to a full recursive Xash3D FWGS Git checkout}"
SOURCE="$(cd "$XASH3D_SOURCE_DIR" && pwd)"
SDL_JAVA="$SOURCE/3rdparty/SDL/android-project/app/src/main/java/org/libsdl/app"
DEST="$ROOT/xash3d-runtime/src/main/java/org/libsdl/app"

[[ -d "$SDL_JAVA" ]] || {
  echo "SDL Android Java sources are missing: $SDL_JAVA" >&2
  echo "Run scripts/build_xash3d_upstream_android.sh first; upstream configure-ninja.py fetches SDL 2.32.8." >&2
  exit 2
}
[[ -f "$SDL_JAVA/SDLActivity.java" ]] || { echo "SDLActivity.java is missing from the SDL checkout." >&2; exit 1; }
[[ -d "$SOURCE/3rdparty/SDL/.git" || -f "$SOURCE/3rdparty/SDL/.git" ]] || {
  echo "SDL checkout has no Git metadata; refusing to create unverifiable provenance." >&2
  exit 1
}
SDL_COMMIT="$(git -C "$SOURCE/3rdparty/SDL" rev-parse HEAD)"
git -C "$SOURCE/3rdparty/SDL" diff --quiet HEAD -- || { echo "SDL checkout contains tracked modifications." >&2; exit 1; }
git -C "$SOURCE/3rdparty/SDL" diff --cached --quiet || { echo "SDL checkout contains staged modifications." >&2; exit 1; }
SDL_TAGS="$(git -C "$SOURCE/3rdparty/SDL" tag --points-at HEAD)"
if ! grep -Fxq "release-2.32.8" <<<"$SDL_TAGS"; then
  echo "SDL checkout is not pinned to upstream release-2.32.8 (HEAD=$SDL_COMMIT)." >&2
  exit 1
fi

LICENSE=""
for candidate in "$SOURCE/3rdparty/SDL/LICENSE.txt" "$SOURCE/3rdparty/SDL/LICENSE" "$SOURCE/3rdparty/SDL/COPYING"; do
  if [[ -s "$candidate" ]]; then LICENSE="$candidate"; break; fi
done
[[ -n "$LICENSE" ]] || { echo "SDL license text was not found; refusing to import SDL Java sources without its notice." >&2; exit 1; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
cp -a "$SDL_JAVA"/. "$TMP"/
COUNT="$(find "$TMP" -type f -name '*.java' | wc -l | tr -d ' ')"
[[ "$COUNT" -ge 8 ]] || { echo "Unexpectedly small SDL Java source set ($COUNT files)." >&2; exit 1; }

rm -rf "$DEST"
mkdir -p "$DEST"
cp -a "$TMP"/. "$DEST"/
# XashActivity loads the per-engine SDL SONAME; make SDLActivity's fallback match it too.
python3 - "$DEST" <<'PYSDLNAME'
from pathlib import Path
import sys
root = Path(sys.argv[1])
for path in root.rglob('*.java'):
    text = path.read_text(encoding='utf-8')
    text = text.replace('"SDL2"', '"XSH2"')
    if path.name == 'SDLActivity.java':
        old_surface = 'mLayout.addView(mSurface);'
        new_surface = ('mLayout.addView(mSurface, new RelativeLayout.LayoutParams(\n'
                       '                RelativeLayout.LayoutParams.MATCH_PARENT,\n'
                       '                RelativeLayout.LayoutParams.MATCH_PARENT));')
        if text.count(old_surface) != 1:
            raise SystemExit(f'Unexpected SDLActivity surface layout in {path}')
        text = text.replace(old_surface, new_surface)
        old_mouse = 'return SDLActivity.getMotionListener().setRelativeMouseEnabled(enabled);'
        new_mouse = ('boolean changed = SDLActivity.getMotionListener().setRelativeMouseEnabled(enabled);\n'
                     '        if (changed) {\n'
                     '            com.oagin.touchcontrols.OaginTouchControlsView.setRelativeMouseModeForActiveView(enabled);\n'
                     '        }\n'
                     '        return changed;')
        if text.count(old_mouse) != 1:
            raise SystemExit(f'Unexpected SDLActivity relative-mouse callback in {path}')
        text = text.replace(old_mouse, new_mouse)
    path.write_text(text, encoding='utf-8')
for path in root.rglob('*.java'):
    text = path.read_text(encoding='utf-8')
    if '"SDL2"' in text:
        raise SystemExit(f'Unpatched SDL2 load token remains in {path}')
print('PASS: imported Xash3D SDL Java sources use fullscreen surface bounds, menu-aware OAgin HUD and the XSH2 loader name.')
PYSDLNAME
# Install the shared cursor-visibility signal after importing the pinned SDL source.
python3 "$ROOT/tools/patch_sdl_android_activity.py" --activity "$DEST/SDLActivity.java"
mkdir -p "$ROOT/third_party/licenses/SDL"
cp "$LICENSE" "$ROOT/third_party/licenses/SDL/LICENSE.txt"
printf 'SDL source: release-2.32.8\nSDL commit: %s\nSDL Java files imported: %s\n' "$SDL_COMMIT" "$COUNT" \
  > "$ROOT/third_party/licenses/SDL/IMPORT_INFO.txt"

[[ -f "$DEST/SDLActivity.java" ]] || { echo "SDLActivity import did not complete." >&2; exit 1; }
echo "Imported $COUNT SDL Android Java sources and preserved the SDL license notice."
