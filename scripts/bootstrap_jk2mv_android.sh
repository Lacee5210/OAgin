#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE_DIR="$ROOT/openjk-runtime/src/main/jni/JK2MV"
JK2MV_COMMIT="7d601454c3db68492289d4d4e3dc30bff39e4246"
MVSDK_COMMIT="4c7c463638192aead1ff3de8a88cc5de266bf3a2"

command -v git >/dev/null || { echo "ERROR: git is required to fetch the pinned JK2MV source." >&2; exit 2; }
command -v python3 >/dev/null || { echo "ERROR: python3 is required to patch JK2MV for Android." >&2; exit 2; }

if [[ ! -d "$SOURCE_DIR/.git" ]]; then
  rm -rf "$SOURCE_DIR"
  mkdir -p "$(dirname "$SOURCE_DIR")"
  git clone --filter=blob:none --no-checkout https://github.com/mvdevs/jk2mv.git "$SOURCE_DIR"
fi

git -C "$SOURCE_DIR" fetch --no-tags origin "$JK2MV_COMMIT"
git -C "$SOURCE_DIR" checkout --detach "$JK2MV_COMMIT"
git -C "$SOURCE_DIR" submodule sync --recursive
git -C "$SOURCE_DIR" submodule update --init --recursive

ACTUAL_JK2MV="$(git -C "$SOURCE_DIR" rev-parse HEAD | tr '[:upper:]' '[:lower:]')"
ACTUAL_MVSDK="$(git -C "$SOURCE_DIR/src/mvsdk" rev-parse HEAD | tr '[:upper:]' '[:lower:]')"
[[ "$ACTUAL_JK2MV" == "$JK2MV_COMMIT" ]] || {
  echo "ERROR: JK2MV source pin mismatch ($ACTUAL_JK2MV)." >&2; exit 3;
}
[[ "$ACTUAL_MVSDK" == "$MVSDK_COMMIT" ]] || {
  echo "ERROR: MVSdk submodule pin mismatch ($ACTUAL_MVSDK)." >&2; exit 3;
}

python3 "$ROOT/tools/patch_jk2mv_android.py" --source "$SOURCE_DIR"
echo "PASS: Jedi Outcast Multiplayer source pinned to $JK2MV_COMMIT with MVSdk $MVSDK_COMMIT."
