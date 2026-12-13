#!/usr/bin/env bash
# Verify source provenance and prepare the pinned, vendored Chocolate Doom / SDL tree.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MOD="$ROOT/chocolate-doom-runtime"
SRC="$MOD/src/main/cpp/vendor/chocolate-doom-master"
SDL="$MOD/src/main/cpp/vendor/SDL2-2.32.10"
CHOC_ARCHIVE="$ROOT/third_party/sources/chocolate-doom-master.zip"
SDL_ARCHIVE="$ROOT/third_party/sources/SDL2-2.32.10.tar.gz"
verify_hash() {
    local file="$1" expected="$2" name="$3"
    [[ -f "$file" ]] || { echo "ERROR: missing $name source archive: $file" >&2; exit 2; }
    local actual
    actual="$(sha256sum "$file" | awk '{print $1}')"
    [[ "$actual" == "$expected" ]] || { echo "ERROR: $name source checksum mismatch: $actual" >&2; exit 2; }
}
verify_hash "$CHOC_ARCHIVE" 28103163063ff1485a91321136cb57dd8ee4455c750f8e75eeb00566825bca96 "Chocolate Doom 3.1.1"
verify_hash "$SDL_ARCHIVE" 5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165 "SDL 2.32.10"
[[ -f "$SRC/CMakeLists.txt" && -f "$SDL/CMakeLists.txt" ]] || {
    echo "ERROR: vendored sources are incomplete. Restore the source tree from the checked-in archives." >&2
    exit 2
}
python3 "$ROOT/scripts/prepare_chocolate_doom_source.py" --source "$SRC"
# Never allow stale native binaries to survive a new source import/build attempt.
rm -f "$MOD"/src/main/jniLibs/arm64-v8a/*.so
python3 - "$MOD/src/main/assets/chocolate/oagin-chocolate-doom-runtime.json" <<'PY'
import json,sys,pathlib
p=pathlib.Path(sys.argv[1]); d=json.loads(p.read_text())
d.update(nativeBuildCompleted=False,nativeBuildMethod='',nativeBuildAbi='',native16kAligned=False,
         nativeLibrariesPackaged=[],nativeLibrarySha256={},androidApi29Verified=False,androidDeviceSmokeTested=False)
p.write_text(json.dumps(d,indent=2)+'\n')
PY
echo "PASS: Chocolate Doom 3.1.1 and SDL 2.32.10 source checksums verified; native runtime state reset to pending."
