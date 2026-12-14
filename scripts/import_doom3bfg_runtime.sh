#!/usr/bin/env bash
# Fetch and prepare only the pinned DOOM 3 BFG Android source tree.
# This script does not invoke CMake, Ninja, Gradle or any build command.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPOSITORY="https://github.com/glKarin/com.n0n3m4.diii4a.git"
EXPECTED_COMMIT="413a7b318078286ce5c4f2c4c1923491586999c1"
SOURCE="${OAGIN_DOOM3BFG_SOURCE:-$ROOT/.cache/doom3bfg-upstream}"

fail() { echo "ERROR: $*" >&2; exit 2; }

command -v git >/dev/null 2>&1 || fail "Git is required."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."

if [[ ! -d "$SOURCE/.git" ]]; then
  [[ ! -e "$SOURCE" ]] || fail "$SOURCE exists but is not a Git checkout; move it aside rather than overwriting it."
  mkdir -p "$(dirname "$SOURCE")"
  echo "Cloning the reviewed idTech4A++ source commit..."
  git clone --filter=blob:none --no-checkout "$REPOSITORY" "$SOURCE"
fi

git -C "$SOURCE" fetch --filter=blob:none --depth 1 origin "$EXPECTED_COMMIT"
git -C "$SOURCE" sparse-checkout init --cone
git -C "$SOURCE" sparse-checkout set \
  Q3E/src/main/jni/doom3bfg \
  Q3E/src/main/jni/q3e \
  Q3E/src/main/jni/common \
  Q3E/src/main/jni/deplibs/SDL2 \
  Q3E/src/main/jni/deplibs/oboe \
  Q3E/src/main/jni/deplibs/libdwarf \
  Q3E/src/main/jni/depincs \
  doom3/neo/externlibs/openal-soft \
  doom3/neo/sys/android
git -C "$SOURCE" checkout --detach "$EXPECTED_COMMIT"

ACTUAL_COMMIT="$(git -C "$SOURCE" rev-parse HEAD)"
[[ "$ACTUAL_COMMIT" == "$EXPECTED_COMMIT" ]] || fail "Source commit mismatch: $ACTUAL_COMMIT"

# Preserve upstream licensing and provenance notices beside the runtime.
LICENSE_DIR="$ROOT/third_party/licenses/doom3bfg"
ASSET_LICENSE_DIR="$ROOT/doom3bfg-runtime/src/main/assets/doom3bfg/licenses"
BFG_SOURCE="$SOURCE/Q3E/src/main/jni/doom3bfg"
mkdir -p "$LICENSE_DIR" "$ASSET_LICENSE_DIR"
for notice in LICENSE.md LICENSE_EXCEPTIONS.md README.md; do
  [[ -s "$BFG_SOURCE/$notice" ]] || fail "Required BFG source notice is missing: $notice"
  cp -f "$BFG_SOURCE/$notice" "$LICENSE_DIR/$notice"
  cp -f "$BFG_SOURCE/$notice" "$ASSET_LICENSE_DIR/$notice"
done

python3 "$ROOT/scripts/prepare_doom3bfg_source.py" --source "$SOURCE"
python3 "$ROOT/scripts/verify_doom3bfg_source.py" --source "$SOURCE"

echo "PASS: DOOM 3 BFG Android source is pinned and prepared at $ACTUAL_COMMIT."
echo "No native engine build or APK build was started."
