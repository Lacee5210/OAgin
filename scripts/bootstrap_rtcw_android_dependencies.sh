#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CACHE="$ROOT/.cache/rtcw-android"
PORT="$CACHE/3DsbsRTCW"
PORT_COMMIT="a96888bbd3c1ac42e7300d2526c4f71194371ed2"
IORTCW_COMMIT="438e7d413b5f7277187c35b032eb0ef9093ae778"
GL4ES_COMMIT="a025615bc79ac43ec911dced8fe5b8eb45a0b72d"
SDL_COMMIT="0aef2c3612294b8ed4fb9626b8426f4c9c835c6d"
MODULE_JAVA="$ROOT/rtcw-runtime/src/main/java/com/oagin/rtcw/sdl"
MANIFEST="$ROOT/rtcw-runtime/src/main/assets/rtcw/oagin-rtcw-runtime.json"

command -v git >/dev/null 2>&1 || { echo "ERROR: git is required." >&2; exit 2; }
command -v python3 >/dev/null 2>&1 || { echo "ERROR: Python 3 is required." >&2; exit 2; }
mkdir -p "$CACHE"
if [[ ! -d "$PORT/.git" ]]; then
  rm -rf "$PORT"
  git clone --filter=blob:none --no-checkout https://github.com/Noneawe/3DsbsRTCW.git "$PORT"
fi
git -C "$PORT" fetch --depth 1 origin "$PORT_COMMIT"
git -C "$PORT" checkout --detach "$PORT_COMMIT"
[[ "$(git -C "$PORT" rev-parse HEAD)" == "$PORT_COMMIT" ]] || { echo "ERROR: Android port commit mismatch." >&2; exit 3; }

# The upstream Android port's setup script fetches each native dependency by immutable commit
# and applies its numbered Android patches. The resulting checkout remains under .cache/.
bash "$PORT/scripts/setup.sh"
for item in "iortcw:$IORTCW_COMMIT" "gl4es:$GL4ES_COMMIT" "SDL:$SDL_COMMIT"; do
  name="${item%%:*}"
  expected="${item#*:}"
  actual="$(git -C "$PORT/engine/$name" rev-parse HEAD)"
  [[ "$actual" == "$expected" ]] || { echo "ERROR: pinned $name commit mismatch: $actual" >&2; exit 4; }
done
[[ -s "$PORT/engine/iortcw/LICENCE.md" ]] || { echo "ERROR: pinned iortcw LICENCE.md is missing." >&2; exit 5; }
[[ -s "$PORT/engine/SDL/LICENSE.txt" ]] || { echo "ERROR: pinned SDL2 LICENSE.txt is missing." >&2; exit 5; }
[[ -s "$PORT/engine/gl4es/LICENSE" ]] || { echo "ERROR: GL4ES MIT license file is missing." >&2; exit 5; }
[[ -s "$PORT/LICENSE" && -s "$PORT/NOTICE" ]] || { echo "ERROR: 3DRTCW GPL license/NOTICE files are missing." >&2; exit 5; }
LICENSE_DIR="$ROOT/rtcw-runtime/src/main/assets/rtcw/licenses"
mkdir -p "$LICENSE_DIR"
install -m 0644 "$PORT/LICENSE" "$LICENSE_DIR/3DRTCW-GPL-3.0.txt"
install -m 0644 "$PORT/NOTICE" "$LICENSE_DIR/3DRTCW-NOTICE.txt"
install -m 0644 "$PORT/engine/iortcw/LICENCE.md" "$LICENSE_DIR/iortcw-LICENCE.md"
install -m 0644 "$PORT/engine/SDL/LICENSE.txt" "$LICENSE_DIR/SDL2-LICENSE.txt"
install -m 0644 "$PORT/engine/gl4es/LICENSE" "$LICENSE_DIR/GL4ES-MIT-LICENSE.txt"

python3 "$ROOT/tools/patch_rtcw_android.py" --source "$PORT/engine/iortcw"
python3 "$ROOT/tools/patch_rtcw_sdl_jni.py" \
  --java-package com.oagin.rtcw.sdl \
  --source "$PORT/engine/SDL/src/core/android/SDL_android.c" \
  --source "$PORT/engine/SDL/src/hidapi/android/hid.cpp"
python3 "$ROOT/tools/import_rtcw_sdl_java.py" \
  --source "$PORT/engine/SDL/android-project/app/src/main/java/org/libsdl/app" \
  --destination "$MODULE_JAVA" \
  --package com.oagin.rtcw.sdl

python3 - "$PORT" "$MANIFEST" <<'PY'
import json, pathlib, sys
port, manifest_path = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
data = json.loads(manifest_path.read_text(encoding='utf-8'))
data['androidActivityImported'] = True
data['androidPortCommit'] = 'a96888bbd3c1ac42e7300d2526c4f71194371ed2'
data['sourceCommit'] = '438e7d413b5f7277187c35b032eb0ef9093ae778'
data['sdlCommit'] = '0aef2c3612294b8ed4fb9626b8426f4c9c835c6d'
data['gl4esCommit'] = 'a025615bc79ac43ec911dced8fe5b8eb45a0b72d'
manifest_path.write_text(json.dumps(data, indent=2) + '\\n', encoding='utf-8')
PY

echo "PASS: RTCW Android port and all native source revisions are pinned and prepared."
