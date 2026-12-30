#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
JNI="$ROOT/openjk-runtime/src/main/jni"
JK2MV_DIR="$JNI/JK2MV"
MVSDK_DIR="$JK2MV_DIR/src/mvsdk"
LOCK="$ROOT/openjk-runtime/src/main/assets/openjk/jk2mv-source-lock.json"

fail() { echo "ERROR: $*" >&2; exit 2; }
command -v git >/dev/null || fail "git is required to fetch the pinned JK2MV source."
command -v python3 >/dev/null || fail "Python 3 is required to read the JK2MV source lock."

readarray -t LOCKED < <(python3 - "$LOCK" <<'PY'
import json, pathlib, re, sys
d=json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
for key in ("jk2mv", "mvsdk"):
    item=d.get(key,{})
    repo=item.get("repository","")
    commit=item.get("commit","")
    if not repo.startswith("https://github.com/") or not re.fullmatch(r"[0-9a-f]{40}",commit):
        raise SystemExit("ERROR: invalid JK2MV/MVSDK source lock.")
    print(repo)
    print(commit)
PY
)
JK2MV_REPO="${LOCKED[0]}"
JK2MV_COMMIT="${LOCKED[1]}"
MVSDK_REPO="${LOCKED[2]}"
MVSDK_COMMIT="${LOCKED[3]}"

mkdir -p "$JNI"
if [[ ! -d "$JK2MV_DIR/.git" ]]; then
  rm -rf "$JK2MV_DIR"
  git clone --filter=blob:none --no-checkout "$JK2MV_REPO" "$JK2MV_DIR"
fi
git -C "$JK2MV_DIR" fetch --depth=1 origin "$JK2MV_COMMIT"
git -C "$JK2MV_DIR" checkout --detach "$JK2MV_COMMIT"
[[ "$(git -C "$JK2MV_DIR" rev-parse HEAD)" == "$JK2MV_COMMIT" ]] || fail "JK2MV checkout does not match the pinned commit."
# Failed earlier patcher attempts can leave tracked source edits on the persistent runner.
git -C "$JK2MV_DIR" reset --hard "$JK2MV_COMMIT"
# MVSDK is pinned and reset independently below; its gitlink may intentionally
# differ from JK2MV's upstream gitlink. Exclude only that one nested path here.
[[ -z "$(git -C "$JK2MV_DIR" status --porcelain --untracked-files=no -- . ':(exclude)src/mvsdk')" ]] || fail "JK2MV tracked source tree is not clean after reset."

# Fetch the MVSDK independently at the exact submodule revision.
if [[ ! -d "$MVSDK_DIR/.git" ]]; then
  rm -rf "$MVSDK_DIR"
  git clone --filter=blob:none --no-checkout "$MVSDK_REPO" "$MVSDK_DIR"
fi
git -C "$MVSDK_DIR" fetch --depth=1 origin "$MVSDK_COMMIT"
git -C "$MVSDK_DIR" checkout --detach "$MVSDK_COMMIT"
[[ "$(git -C "$MVSDK_DIR" rev-parse HEAD)" == "$MVSDK_COMMIT" ]] || fail "MVSDK checkout does not match the pinned commit."
git -C "$MVSDK_DIR" reset --hard "$MVSDK_COMMIT"
[[ -z "$(git -C "$MVSDK_DIR" status --porcelain --untracked-files=no)" ]] || fail "MVSDK tracked source tree is not clean after reset."

python3 "$ROOT/tools/patch_jk2mv_android.py" --source "$JK2MV_DIR"
# Run the patcher a second time without resetting the checkout to prove idempotency.
python3 "$ROOT/tools/patch_jk2mv_android.py" --source "$JK2MV_DIR"
echo "PASS: JK2MV and MVSDK source trees are pinned, patched and idempotency-checked for Android."
