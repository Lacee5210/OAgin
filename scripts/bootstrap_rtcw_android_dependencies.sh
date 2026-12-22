#!/usr/bin/env bash
# Fetch and prepare only the pinned Return to Castle Wolfenstein single-player runtime.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE_ROOT="${OAGIN_RTCW_SOURCE_ROOT:-$ROOT/.cache/rtcw/3drtcw}"
RTCW_COMMIT="a96888bbd3c1ac42e7300d2526c4f71194371ed2"
IORTCW_COMMIT="438e7d413b5f7277187c35b032eb0ef9093ae778"
SDL_COMMIT="0aef2c3612294b8ed4fb9626b8426f4c9c835c6d"
GL4ES_COMMIT="a025615bc79ac43ec911dced8fe5b8eb45a0b72d"
fail() { echo "ERROR: $*" >&2; exit 2; }

command -v git >/dev/null 2>&1 || fail "git is required to fetch the pinned RTCW Android port."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required to prepare the RTCW sources."

mkdir -p "$(dirname "$SOURCE_ROOT")"
if [[ ! -d "$SOURCE_ROOT/.git" ]]; then
  rm -rf "$SOURCE_ROOT"
  git clone --filter=blob:none --no-checkout https://github.com/Noneawe/3DsbsRTCW.git "$SOURCE_ROOT"
fi
git -C "$SOURCE_ROOT" fetch --depth 1 origin "$RTCW_COMMIT"
git -C "$SOURCE_ROOT" checkout --force --detach "$RTCW_COMMIT"
ACTUAL_COMMIT="$(git -C "$SOURCE_ROOT" rev-parse HEAD)"
[[ "$ACTUAL_COMMIT" == "$RTCW_COMMIT" ]] || fail "3DRTCW source revision mismatch: $ACTUAL_COMMIT"

test -s "$SOURCE_ROOT/scripts/setup.sh" || fail "Pinned 3DRTCW setup script is missing."
test -s "$SOURCE_ROOT/app/app/jni/CMakeLists.txt" || fail "Pinned RTCW Android CMake source is missing."

# Fetch iortcw, SDL2 and GL4ES at the full commit IDs pinned by the reviewed upstream setup script.
# Never replay the upstream patch series wholesale onto a tree with OAgin edits.
# Apply each untouched upstream patch once, accept an exactly-applied patch, and let
# prepare_rtcw_android.py reconcile the intentionally overlapping 0002 Android hunk.
rtcw_dependencies_are_pinned() {
  local engine="$SOURCE_ROOT/engine/iortcw"
  local sdl="$SOURCE_ROOT/engine/SDL"
  local gl4es="$SOURCE_ROOT/engine/gl4es"
  [[ -d "$engine/.git" && -d "$sdl/.git" && -d "$gl4es/.git" ]] || return 1
  [[ "$(git -C "$engine" rev-parse HEAD 2>/dev/null || true)" == "$IORTCW_COMMIT" ]] || return 1
  [[ "$(git -C "$sdl" rev-parse HEAD 2>/dev/null || true)" == "$SDL_COMMIT" ]] || return 1
  [[ "$(git -C "$gl4es" rev-parse HEAD 2>/dev/null || true)" == "$GL4ES_COMMIT" ]] || return 1
}

apply_patch_idempotently() {
  local repository="$1"
  local patch_file="$2"
  if git -C "$repository" apply --check "$patch_file" 2>/dev/null; then
    git -C "$repository" apply "$patch_file"
    echo "applied $(basename "$patch_file")"
  elif git -C "$repository" apply -R --check "$patch_file" 2>/dev/null; then
    echo "already applied $(basename "$patch_file")"
  else
    fail "Pinned RTCW patch conflicts with an unexpected source edit: $(basename "$patch_file") in $repository"
  fi
}

reset_pinned_checkout() {
  local repository="$1"
  local pinned_commit="$2"
  local before
  local after

  before="$(git -C "$repository" rev-parse HEAD 2>/dev/null || true)"
  [[ "$before" == "$pinned_commit" ]] \
    || fail "Refusing to reset an unpinned RTCW dependency: $repository ($before)"
  # Reset tracked files only. Do not run git clean: the 0006 cl_touch.c new file
  # is deliberately retained and validated by apply_patch_file_idempotently().
  git -C "$repository" reset --hard "$pinned_commit"
  after="$(git -C "$repository" rev-parse HEAD)"
  [[ "$after" == "$pinned_commit" ]] \
    || fail "RTCW dependency reset did not reach its pinned revision: $repository"
  echo "restored tracked files in $(basename "$repository") to $pinned_commit"
}

apply_patch_file_idempotently() {
  local repository="$1"
  local patch_file="$2"
  local relative_path="$3"
  local target="$repository/$relative_path"

  # cl_touch.c is a new, untracked source file from upstream 0006-touch.patch.
  # A previous interrupted runner attempt can leave a stale or partial copy in
  # the persistent .cache tree. Trust only the exact pinned Git blob.
  if [[ "$relative_path" == "SP/code/client/cl_touch.c" && -e "$target" ]]; then
    if git -C "$repository" ls-files --error-unmatch -- "$relative_path" >/dev/null 2>&1; then
      fail "Pinned iortcw unexpectedly tracks the 3DRTCW touch source: $relative_path"
    fi
    if [[ -L "$target" || ! -f "$target" ]]; then
      fail "Pinned RTCW touch source cache is not a regular file: $target"
    fi
    local actual_blob
    actual_blob="$(git -C "$repository" hash-object "$target")"
    if [[ "$actual_blob" == fc4d70f* ]]; then
      echo "already applied $(basename "$patch_file"):$relative_path (exact pinned blob)"
      return 0
    fi
    if grep -Fq "Copyright (C) 2026 3DRTCW contributors" "$target" \
        && grep -Fq "Touch controls (Android port)" "$target"; then
      echo "WARN: replacing stale untracked RTCW touch source from an interrupted preparation."
      rm -f -- "$target"
    else
      fail "Refusing to replace unrecognized untracked RTCW touch source: $target"
    fi
  fi

  if git -C "$repository" apply --check --include="$relative_path" "$patch_file" 2>/dev/null; then
    git -C "$repository" apply --include="$relative_path" "$patch_file"
    echo "applied $(basename "$patch_file"):$relative_path"
  elif git -C "$repository" apply -R --check --include="$relative_path" "$patch_file" 2>/dev/null; then
    echo "already applied $(basename "$patch_file"):$relative_path"
  else
    fail "Pinned RTCW patch hunk conflicts: $(basename "$patch_file"):$relative_path in $repository"
  fi
}


if rtcw_dependencies_are_pinned; then
  # Rebuild the complete pinned patch series from pristine tracked source on every run.
  # Persistent runner caches can retain half-applied upstream hunks after a failed job.
  # This is scoped to RTCW's three pinned dependency repositories and never uses git clean.
  reset_pinned_checkout "$SOURCE_ROOT/engine/iortcw" "$IORTCW_COMMIT"
  reset_pinned_checkout "$SOURCE_ROOT/engine/SDL" "$SDL_COMMIT"
  reset_pinned_checkout "$SOURCE_ROOT/engine/gl4es" "$GL4ES_COMMIT"

  for patch_file in "$SOURCE_ROOT"/engine/patches/*.patch; do
    [[ -e "$patch_file" ]] || continue
    case "$(basename "$patch_file")" in
      0002-android-main.patch)
        # OAgin replaces the upstream external-storage hunk with private game paths.
        # The remaining Android logging and signal hunks are reconciled by the preparer.
        continue
        ;;
      0003-native-game-modules.patch)
        # OAgin replaces the generic lib<module>.so loader with a strict Core SONAME map.
        # The preparer inserts that full block when the upstream hunk is not present.
        continue
        ;;
      0005-pick-game-controller.patch)
        # Apply its Android game-controller selection and text-input hunks individually;
        # OAgin's preparer handles partially-applied files without replaying the patch.
        continue
        ;;
      0006-touch.patch)
        # Preserve the upstream touch renderer, button declarations and full touch engine.
        # The SDL input hunks overlap OAgin's gamepad/keyboard modifications and are applied
        # separately by patch_android_touch_input().
        for relative_path in SP/code/client/cl_scrn.c SP/code/client/cl_touch.c SP/code/client/client.h; do
          apply_patch_file_idempotently "$SOURCE_ROOT/engine/iortcw" "$patch_file" "$relative_path"
        done
        continue
        ;;
      0007-gamepad-menu.patch)
        # This patch shares sdl_input.c with OAgin's 0005/0006 adaptations. A previous
        # interrupted run may have left only some 0007 hunks in the persistent cache.
        # Reconstruct this one tracked file from the pinned iortcw commit, then replay
        # the required OAgin input changes followed by the complete upstream 0007 patch.
        IORTCW_DIR="$SOURCE_ROOT/engine/iortcw"
        IORTCW_INPUT="SP/code/sdl/sdl_input.c"
        git -C "$IORTCW_DIR" checkout "$IORTCW_COMMIT" -- "$IORTCW_INPUT"
        EXPECTED_INPUT_BLOB="$(git -C "$IORTCW_DIR" rev-parse "$IORTCW_COMMIT:$IORTCW_INPUT")"
        ACTUAL_INPUT_BLOB="$(git -C "$IORTCW_DIR" hash-object "$IORTCW_DIR/$IORTCW_INPUT")"
        [[ "$EXPECTED_INPUT_BLOB" == "$ACTUAL_INPUT_BLOB" ]] \
          || fail "Could not restore the pinned iortcw SDL input source before 0007."
        python3 "$ROOT/tools/prepare_rtcw_android.py" \
          --source-root "$SOURCE_ROOT" --apply-gamepad-input-only
        apply_patch_idempotently "$IORTCW_DIR" "$patch_file"
        continue
        ;;
    esac
    apply_patch_idempotently "$SOURCE_ROOT/engine/iortcw" "$patch_file"
  done
  for patch_file in "$SOURCE_ROOT"/engine/patches/gl4es/*.patch; do
    [[ -e "$patch_file" ]] || continue
    apply_patch_idempotently "$SOURCE_ROOT/engine/gl4es" "$patch_file"
  done
else
  bash "$SOURCE_ROOT/scripts/setup.sh"
fi

python3 "$ROOT/tools/prepare_rtcw_android.py" \
  --source-root "$SOURCE_ROOT" \
  --generated-java "$ROOT/rtcw-runtime/build/generated/rtcw-sdl-java" \
  --generated-res "$ROOT/rtcw-runtime/build/generated/rtcw-sdl-res"

echo "PASS: RTCW, iortcw, SDL2 and GL4ES pinned inputs prepared in the isolated .cache/rtcw tree."