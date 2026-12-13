#!/usr/bin/env bash
set -euo pipefail

DEST="${1:-$HOME/src/xash3d-fwgs}"
if [[ -e "$DEST" ]]; then
  echo "Destination already exists: $DEST" >&2
  echo "Choose an empty path; this script never overwrites an existing checkout." >&2
  exit 2
fi
command -v git >/dev/null 2>&1 || { echo "Git is required." >&2; exit 2; }
mkdir -p "$(dirname "$DEST")"
git clone --recursive https://github.com/FWGS/xash3d-fwgs.git "$DEST"
git -C "$DEST" submodule update --init --checkout 3rdparty/nanogl 3rdparty/gl4es/gl4es
printf 'XASH3D_SOURCE_DIR=%s\n' "$(cd "$DEST" && pwd)"
