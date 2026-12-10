#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ASSET_DIR="$ROOT/gzdoom-runtime/src/main/assets"
REPOSITORY="https://github.com/manuelsiuro/GZDoom-Android-2026"
RAW_BASE="https://raw.githubusercontent.com/manuelsiuro/GZDoom-Android-2026"
COMMIT="d207c89484b8b8a1a801073c82a5121d1a42a6b5"
SOURCE_SUBDIR="doom/src/main/assets"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

# These are only engine support resources required by the Android port.
# No IWADs, WAD game data, user mods or commercial game content are downloaded.
declare -A EXPECTED_BLOB_SHA=(
  ["uzdoom.pk3"]="ff561dcb83abb1cdfd0777f17d8aaca6460a97d6"
  ["uzdoom_game_support.pk3"]="acfc3772994ab78c0da205cfbd1e5a658162b2d9"
  ["lights.pk3"]="47fad9b8e99f3e5e008f190152dfafea2ac7ab05"
  ["brightmaps.pk3"]="b0591a9d8e83a05300d6a5755b830752cf4dcc60"
  ["game_widescreen_gfx.pk3"]="c01036b04f350b9d94ad2cdb1248d980f6751c6b"
  ["gzdoom.sf2"]="702f7ffcdd6cdd65b4e4aad4e2dd0591d5344461"
)
declare -A EXPECTED_SIZE=(
  ["uzdoom.pk3"]="14865396"
  ["uzdoom_game_support.pk3"]="195868"
  ["lights.pk3"]="25425"
  ["brightmaps.pk3"]="246924"
  ["game_widescreen_gfx.pk3"]="5549961"
  ["gzdoom.sf2"]="3299098"
)

mkdir -p "$TMP_DIR"
for asset in uzdoom.pk3 uzdoom_game_support.pk3 lights.pk3 brightmaps.pk3 game_widescreen_gfx.pk3 gzdoom.sf2; do
  url="$RAW_BASE/$COMMIT/$SOURCE_SUBDIR/$asset"
  target="$TMP_DIR/$asset"
  echo "Downloading pinned GZDoom engine asset: $asset"
  curl --fail --location --silent --show-error \
    --retry 4 --retry-delay 2 --retry-connrefused \
    "$url" --output "$target"

  actual_size="$(stat -c '%s' "$target")"
  [[ "$actual_size" == "${EXPECTED_SIZE[$asset]}" ]] || {
    echo "ERROR: unexpected size for $asset: expected ${EXPECTED_SIZE[$asset]}, got $actual_size" >&2
    exit 10
  }

  actual_blob="$(git hash-object "$target")"
  [[ "$actual_blob" == "${EXPECTED_BLOB_SHA[$asset]}" ]] || {
    echo "ERROR: upstream Git blob SHA-1 mismatch for $asset: expected ${EXPECTED_BLOB_SHA[$asset]}, got $actual_blob" >&2
    exit 11
  }
  echo "PASS: $asset size and pinned Git blob identity verified."
done

mkdir -p "$ASSET_DIR"
for asset in uzdoom.pk3 uzdoom_game_support.pk3 lights.pk3 brightmaps.pk3 game_widescreen_gfx.pk3 gzdoom.sf2; do
  install -m 0644 "$TMP_DIR/$asset" "$ASSET_DIR/$asset"
done

python3 - "$ASSET_DIR/oagin-gzdoom-runtime.json" "$ASSET_DIR" "$REPOSITORY" "$COMMIT" <<'PY'
import hashlib
import json
import pathlib
import sys
import tempfile

manifest_path = pathlib.Path(sys.argv[1])
asset_dir = pathlib.Path(sys.argv[2])
repository = sys.argv[3]
commit = sys.argv[4]
assets = [
    "uzdoom.pk3",
    "uzdoom_game_support.pk3",
    "lights.pk3",
    "brightmaps.pk3",
    "game_widescreen_gfx.pk3",
    "gzdoom.sf2",
]
if not manifest_path.is_file():
    raise SystemExit(f"ERROR: missing native provenance manifest: {manifest_path}")

data = json.loads(manifest_path.read_text(encoding="utf-8"))
hashes = {}
for name in assets:
    path = asset_dir / name
    if not path.is_file() or path.stat().st_size <= 0:
        raise SystemExit(f"ERROR: imported GZDoom engine asset is missing or empty: {name}")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    hashes[name] = digest.hexdigest()

# Update only upstream asset provenance. Keep the separately verified native
# library list, hashes, ABI and 16 KB readiness markers intact.
data["upstreamRepository"] = repository + ".git"
data["upstreamCommit"] = commit
data["engineAssets"] = assets
data["engineAssetSha256"] = hashes
data["commercialGameDataBundled"] = False

manifest_path.parent.mkdir(parents=True, exist_ok=True)
with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=manifest_path.parent,
                                 prefix=manifest_path.name + ".", delete=False) as handle:
    json.dump(data, handle, indent=2)
    handle.write("\n")
    temporary = pathlib.Path(handle.name)
temporary.replace(manifest_path)

if data.get("nativeBuildCompleted") is not True or data.get("nativeBuildAbi") != "arm64-v8a":
    raise SystemExit("ERROR: asset import completed, but the native GZDoom runtime is not independently verified.")

print("PASS: six pinned GZDoom engine support assets imported and SHA-256 recorded.")
print("Upstream commit:", commit)
PY
