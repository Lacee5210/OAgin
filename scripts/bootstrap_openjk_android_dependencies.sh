#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
JNI="$ROOT/openjk-runtime/src/main/jni"
SDL_DIR="$JNI/SDL2"
GL4ES_DIR="$JNI/gl4es"
CACHE="$ROOT/.cache/openjk"
PROVENANCE="$ROOT/openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json"
DEPS_LOCK="$ROOT/openjk-runtime/src/main/assets/openjk/native-dependencies.json"
mkdir -p "$CACHE" "$JNI"

[[ -s "$DEPS_LOCK" ]] || { echo "ERROR: native-dependencies.json is missing; refusing an unpinned GL4ES checkout." >&2; exit 3; }

# Python version check and selection
PYTHON=""
# We check common names and the 'py' launcher (Windows).
# We also verify it's not the Windows Store stub by running a simple check.
for cmd in python3 python py; do
  if command -v "$cmd" >/dev/null 2>&1; then
    if [[ "$cmd" == "py" ]]; then
       if py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 6) else 1)" >/dev/null 2>&1; then
         PYTHON="py -3"
         break
       fi
    elif "$cmd" -c "import sys; sys.exit(0 if sys.version_info >= (3, 6) else 1)" >/dev/null 2>&1; then
      PYTHON="$cmd"
      break
    fi
  fi
done

if [[ -z "$PYTHON" ]]; then
  echo "ERROR: A functional Python 3.6+ installation is required to bootstrap OpenJK dependencies." >&2
  echo "It appears 'python' or 'python3' is not in your PATH, or it is pointing to the Windows Store stub." >&2
  echo "Please install Python from https://www.python.org/ and ensure it is added to your PATH." >&2
  echo "On Windows, you may need to disable 'App execution aliases' for Python in Windows Settings." >&2
  exit 2
fi

SDL_VERSION="2.32.10"
SDL_ARCHIVE="$CACHE/SDL2-${SDL_VERSION}.tar.gz"
SDL_URL="https://www.libsdl.org/release/SDL2-${SDL_VERSION}.tar.gz"
SDL_SHA256="5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165"

LOCKED_GL4ES_COMMIT=""
LOCKED_GL4ES_TAG="v1.1.6"
LOCKED_GL4ES_COMMIT="$($PYTHON - "$DEPS_LOCK" "$SDL_VERSION" "$SDL_SHA256" "$LOCKED_GL4ES_TAG" <<'PYLOCK'
import json, pathlib, re, sys
p, sdl_version, sdl_hash, gl4es_tag = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
try:
    data = json.loads(p.read_text(encoding='utf-8'))
    sdl = data.get('sdl2', {})
    gl4es = data.get('gl4es', {})
    commit = gl4es.get('commit', '')
    valid = (
        data.get('schemaVersion') == 1
        and sdl.get('version') == sdl_version
        and sdl.get('archiveSha256') == sdl_hash
        and gl4es.get('repository') == 'https://github.com/ptitSeb/gl4es'
        and gl4es.get('tag') == gl4es_tag
        and gl4es.get('license') == 'MIT'
        and isinstance(commit, str)
        and re.fullmatch(r'[0-9a-f]{40}', commit) is not None
    )
except (OSError, ValueError, TypeError):
    valid = False
    commit = ''
if not valid:
    raise SystemExit('ERROR: native-dependencies.json is invalid or incomplete; refusing an unpinned dependency bootstrap.')
print(commit)
PYLOCK
)"

if [[ ! -f "$SDL_DIR/CMakeLists.txt" || ! -f "$SDL_DIR/android-project/app/src/main/java/org/libsdl/app/SDLActivity.java" ]]; then
  echo "[OpenJK] Downloading SDL2 ${SDL_VERSION}..."
  command -v curl >/dev/null || { echo "ERROR: curl is required." >&2; exit 2; }
  curl --fail --location --retry 3 "$SDL_URL" --output "$SDL_ARCHIVE"
  if command -v sha256sum >/dev/null 2>&1; then
    echo "$SDL_SHA256  $SDL_ARCHIVE" | sha256sum --check --status || {
      rm -f "$SDL_ARCHIVE"
      echo "ERROR: SDL2 archive SHA-256 mismatch; refusing unverified source." >&2
      exit 3
    }
  fi
  rm -rf "$SDL_DIR"
  mkdir -p "$SDL_DIR"
  tar -xzf "$SDL_ARCHIVE" --strip-components=1 -C "$SDL_DIR"
fi

if [[ ! -f "$GL4ES_DIR/CMakeLists.txt" || ! -f "$GL4ES_DIR/LICENSE" || ! -d "$GL4ES_DIR/.git" ]]; then
  echo "[OpenJK] Cloning GL4ES at the locked revision..."
  command -v git >/dev/null || { echo "ERROR: git is required." >&2; exit 2; }
  rm -rf "$GL4ES_DIR"
  git clone --filter=blob:none --no-checkout https://github.com/ptitSeb/gl4es.git "$GL4ES_DIR"
  git -C "$GL4ES_DIR" checkout --detach "$LOCKED_GL4ES_COMMIT"
fi

ACTUAL_GL4ES_COMMIT="$(git -C "$GL4ES_DIR" rev-parse HEAD | tr '[:upper:]' '[:lower:]')"
[[ "$ACTUAL_GL4ES_COMMIT" == "$LOCKED_GL4ES_COMMIT" ]] || {
  echo "ERROR: checked-out GL4ES commit differs from native-dependencies.json (expected $LOCKED_GL4ES_COMMIT, found $ACTUAL_GL4ES_COMMIT)." >&2
  exit 4
}

# SDL_JAVA_PREFIX com_oagin_openjk_sdl: keep SDL native JNI registration aligned with the private Java package.
$PYTHON "$ROOT/tools/patch_openjk_android.py" --source "$JNI/OpenJK"
$PYTHON "$ROOT/tools/patch_openjk_sdl_jni.py" \
  --source "$SDL_DIR/src/core/android/SDL_android.c" \
  --source "$SDL_DIR/src/hidapi/android/hid.cpp"

# Import SDL Java sources to the relocated com.oagin.openjk.sdl package.
SDL_JAVA_SRC="$SDL_DIR/android-project/app/src/main/java/org/libsdl/app"
SDL_RES="$SDL_DIR/android-project/app/src/main/res"
[[ -d "$SDL_RES" ]] || { echo "ERROR: SDL2 Android resources are not in the Android source set: $SDL_RES" >&2; exit 5; }
$PYTHON "$ROOT/tools/import_openjk_sdl_java.py" --source "$SDL_JAVA_SRC" --destination "$ROOT/openjk-runtime/src/main/java/com/oagin/openjk/sdl"
# The importer replaces SDLActivity.java from upstream on each clean package build.
# Reapply the OpenJK startup diagnostics after that replacement, before javac runs.
$PYTHON "$ROOT/tools/patch_openjk_sdl_diagnostics.py" --activity "$ROOT/openjk-runtime/src/main/java/com/oagin/openjk/sdl/SDLActivity.java"
# Reapply the shared 16:9 contain viewport after the pinned SDL import as well.
$PYTHON "$ROOT/tools/patch_sdl_aspect_viewport.py" --activity "$ROOT/openjk-runtime/src/main/java/com/oagin/openjk/sdl/SDLActivity.java"

$PYTHON - "$SDL_DIR" "$GL4ES_DIR" "$DEPS_LOCK" "$PROVENANCE" <<'PY'
import json, pathlib, subprocess, sys
sdl, gl4es, lock_path, provenance_path = map(pathlib.Path, sys.argv[1:])
lock = json.loads(lock_path.read_text(encoding='utf-8'))
commit = subprocess.check_output(['git', '-C', str(gl4es), 'rev-parse', 'HEAD'], text=True).strip().lower()
if commit != lock['gl4es']['commit']:
    raise SystemExit('ERROR: checked-out GL4ES commit differs from native-dependencies.json')
provenance = json.loads(provenance_path.read_text(encoding='utf-8'))
provenance['androidActivityImported'] = True
provenance_path.write_text(json.dumps(provenance, indent=2) + '\n', encoding='utf-8')
PY

bash "$ROOT/scripts/bootstrap_jk2mv_android_dependencies.sh"

echo "PASS: SDL2 + GL4ES + JK2MV Android source dependencies are ready."
