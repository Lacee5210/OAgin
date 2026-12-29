#!/usr/bin/env bash
# Build exactly the pinned openQ4 Android ARM64 engine. Existing OAgin engines are never touched.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
UPSTREAM_TAG="v0.15.0"
UPSTREAM_COMMIT="0fc858e6e7ea771859c122249a255a402f9c6363"
OPENAL_VERSION="1.25.2"
RMLUI_COMMIT="ba95ffe8bfb6370efb2cdcca927eaad4710c5413"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
JOBS="${OAGIN_BUILD_JOBS:-4}"
RUN_KEY="${GITHUB_RUN_ID:-local}-${GITHUB_RUN_ATTEMPT:-1}"

fail() { echo "ERROR: $*" >&2; exit 2; }
[[ -n "$NDK" && -f "$NDK/source.properties" ]] || fail "ANDROID_NDK_HOME must point to Android NDK r30."
[[ -n "$SDK" && -d "$SDK" ]] || fail "ANDROID_SDK_ROOT must point to the installed Android SDK."
ACTUAL_NDK="$(sed -n 's/^Pkg.Revision[[:space:]]*=[[:space:]]*//p' "$NDK/source.properties" | head -n1)"
[[ "$ACTUAL_NDK" == "30.0.16248370" ]] || fail "Quake 4 requires NDK 30.0.16248370; found $ACTUAL_NDK."
for tool in git curl sha256sum tar python3 patchelf flock; do command -v "$tool" >/dev/null 2>&1 || fail "Required host tool missing: $tool"; done
python3 -c 'import mesonbuild' >/dev/null 2>&1 || fail "Meson Python module is required."
command -v ninja >/dev/null 2>&1 || fail "Ninja is required."

source "$ROOT/scripts/android_ndk_host.sh"
oagin_ndk_init "$NDK" || exit $?
NDK_BIN="$OAGIN_NDK_BIN"
READELF="$OAGIN_NDK_READELF"
STRIP="$NDK_BIN/llvm-strip$OAGIN_NDK_EXE_SUFFIX"
[[ -x "$READELF" && -x "$STRIP" ]] || fail "NDK r30 host ELF tools are missing."

CACHE="$ROOT/.cache/openq4-v0.15.0"
BUILD_CACHE="$ROOT/.cache/quake4-android-arm64-$UPSTREAM_COMMIT"
mkdir -p "$BUILD_CACHE"
# This runner-local cache is shared across Quake 4 retries. Serialize access so
# no second run can mutate the pinned checkout or the incremental Ninja tree.
exec 9>"$BUILD_CACHE/build.lock"
flock -n 9 || fail "Another Quake 4 ARM64 build is using the persistent cache."

if [[ ! -d "$CACHE/.git" ]]; then
  mkdir -p "$(dirname "$CACHE")"
  # The upstream stable version generator uses full Git history for savegame build numbers.
  # Keep a partial-blob clone for bandwidth, but do not make the commit graph shallow.
  git clone --filter=blob:none \
    https://github.com/themuffinator/openQ4.git "$CACHE"
fi
FETCH_REFSPECS=(
  '+refs/heads/*:refs/remotes/origin/*'
  '+refs/tags/*:refs/tags/*'
)
if [[ "$(git -C "$CACHE" rev-parse --is-shallow-repository)" == "true" ]]; then
  echo "openQ4 checkout is shallow; fetching complete upstream history before stable version generation."
  git -C "$CACHE" fetch --unshallow origin "${FETCH_REFSPECS[@]}"
else
  git -C "$CACHE" fetch origin --tags "${FETCH_REFSPECS[@]}"
fi
git -C "$CACHE" cat-file -e "$UPSTREAM_COMMIT^{commit}" || fail "Pinned openQ4 commit is missing after full-history fetch."
git -C "$CACHE" checkout --force --detach "$UPSTREAM_COMMIT"
[[ "$(git -C "$CACHE" rev-parse HEAD)" == "$UPSTREAM_COMMIT" ]] || fail "openQ4 source commit does not match the reviewed pin."
[[ "$(git -C "$CACHE" rev-parse --is-shallow-repository)" == "false" ]] || fail "openQ4 stable builds require a complete, non-shallow Git history."
HISTORY_COUNT="$(git -C "$CACHE" rev-list --count HEAD)"
[[ "$HISTORY_COUNT" =~ ^[0-9]+$ && "$HISTORY_COUNT" -gt 1 ]] || fail "openQ4 Git history is incomplete at the pinned source commit."
echo "Verified complete openQ4 history: $HISTORY_COUNT commits at $UPSTREAM_COMMIT."

WORK="$ROOT/.tmp/quake4-openq4-$UPSTREAM_COMMIT-$RUN_KEY"
SOURCE="$BUILD_CACHE/openq4-source"
DEPS_ROOT="$BUILD_CACHE/android-deps"
OPENAL_CACHE="$BUILD_CACHE/openal-soft-$OPENAL_VERSION"
CROSS_FILE="$BUILD_CACHE/meson-cross-files/arm64.ini"
mkdir -p "$WORK/sources" "$WORK/output" "$BUILD_CACHE" "$DEPS_ROOT" "$(dirname "$CROSS_FILE")"

# A failed or timed-out attempt can leave large staging/output directories.
# Remove only this engine's run-ID-keyed temporary workspaces; never touch its
# commit-keyed Meson/Ninja, dependency or pristine provenance caches.
if [[ -L "$ROOT/.tmp" ]]; then fail "Quake 4 temporary-workspace root must not be a symlink."; fi
mkdir -p "$ROOT/.tmp"
while IFS= read -r old_worktree; do
  case "$old_worktree" in
    "$ROOT/.tmp/quake4-openq4-$UPSTREAM_COMMIT-"*/openq4-source)
      git -C "$CACHE" worktree remove --force "$old_worktree"
      ;;
  esac
done < <(git -C "$CACHE" worktree list --porcelain | sed -n 's/^worktree //p')
shopt -s nullglob
for stale_work in "$ROOT"/.tmp/quake4-openq4-"$UPSTREAM_COMMIT"-*; do
  [[ "$stale_work" == "$WORK" ]] && continue
  [[ -d "$stale_work" && ! -L "$stale_work" ]] || continue
  echo "Removing stale per-run Quake 4 workspace: $stale_work ($(du -sh "$stale_work" 2>/dev/null | cut -f1 || echo unknown))"
  rm -rf -- "$stale_work"
done
git -C "$CACHE" worktree prune --expire=now
shopt -u nullglob

# Reclaim only obsolete, commit-keyed Quake 4 work caches. The current pinned
# cache (including its incremental Ninja objects and dependency prefix) is
# preserved. No other engine cache or the pristine openQ4 history clone is
# eligible for removal. A lock check protects an older cache if another
# self-hosted job is still using it.
shopt -s nullglob
for stale_q4_cache in "$ROOT"/.cache/quake4-android-arm64-*; do
  [[ "$stale_q4_cache" == "$BUILD_CACHE" ]] && continue
  [[ -d "$stale_q4_cache" && ! -L "$stale_q4_cache" ]] || continue
  stale_q4_real="$(realpath -m "$stale_q4_cache")"
  cache_root_real="$(realpath "$ROOT/.cache")"
  [[ "$(dirname "$stale_q4_real")" == "$cache_root_real" ]] || fail "Refusing to prune an out-of-cache Quake 4 directory: $stale_q4_cache"
  stale_lock="$stale_q4_cache/build.lock"
  if [[ -e "$stale_lock" ]] && ! flock -n "$stale_lock" -c true; then
    echo "Keeping an active older Quake 4 cache: $stale_q4_cache"
    continue
  fi
  stale_source="$stale_q4_cache/openq4-source"
  if git -C "$CACHE" worktree list --porcelain | grep -Fqx "worktree $stale_source"; then
    git -C "$CACHE" worktree remove --force "$stale_source"
  fi
  echo "Removing obsolete Quake 4 cache (not the active pinned build cache): $stale_q4_cache ($(du -sh "$stale_q4_cache" 2>/dev/null | cut -f1 || echo unknown))"
  rm -rf -- "$stale_q4_cache"
done
shopt -u nullglob

# Preserve one detached Android-patched worktree and its Meson/Ninja builddir
# between retries. The pristine cache remains a separate provenance anchor.
CACHE_STATUS="$(git -C "$CACHE" status --porcelain=v1 --untracked-files=all)"
[[ -z "$CACHE_STATUS" ]] || fail "Pinned openQ4 provenance cache is not clean before worktree reuse: $CACHE_STATUS"

# Remove a generated install-stage copy left by a previous interrupted Q4 run.
# Meson/Ninja's persistent builddir is separate and is deliberately retained.
for safe_path in "$SOURCE" "$SOURCE/.install" "$SOURCE/.install/android"; do
  [[ ! -L "$safe_path" ]] || fail "Refusing to follow a symlink in the Quake 4 install-stage path: $safe_path"
done
if [[ -e "$SOURCE/.install/android/arm64-v8a" || -L "$SOURCE/.install/android/arm64-v8a" ]]; then
  STALE_STAGE="$SOURCE/.install/android/arm64-v8a"
  [[ ! -L "$STALE_STAGE" && -d "$STALE_STAGE" ]] || fail "Quake 4 install stage is not a regular directory: $STALE_STAGE"
  echo "Removing interrupted Quake 4 install-stage duplicate: $(du -sh "$STALE_STAGE" 2>/dev/null | cut -f1 || echo unknown)"
  rm -rf -- "$STALE_STAGE"
fi

# Check space after reclaiming old scratch/install copies, before either repairing
# a partial source checkout or adding/reusing the persistent worktree.
AVAILABLE_BYTES="$(df -Pk "$ROOT" | awk 'NR==2 {print $4 * 1024}')"
AVAILABLE_INODES="$(df -Pi "$ROOT" | awk 'NR==2 {print $4}')"

# If obsolete Q4 caches were not enough, reclaim only known regenerable
# package/build download caches in this dedicated runner's home cache. These
# are not engine outputs or user model/project data. Do not touch Google,
# JetBrains, Hugging Face, yay/AUR, ccache or any engine-specific cache.
if [[ ! "$AVAILABLE_BYTES" =~ ^[0-9]+$ || "$AVAILABLE_BYTES" -lt 3221225472 ]]; then
  HOME_CACHE="$HOME/.cache"
  if [[ -d "$HOME_CACHE" && ! -L "$HOME_CACHE" ]]; then
    HOME_REAL="$(realpath "$HOME")"
    HOME_CACHE_REAL="$(realpath "$HOME_CACHE")"
    [[ "$HOME_CACHE_REAL" == "$HOME_REAL/.cache" ]] || fail "Refusing to clean a redirected home cache: $HOME_CACHE"
    for cache_name in yarn puppeteer electron electron-builder node-gyp pip go-build appstream thumbnails; do
      disposable_cache="$HOME_CACHE_REAL/$cache_name"
      [[ -e "$disposable_cache" ]] || continue
      if [[ -L "$disposable_cache" || ! -d "$disposable_cache" ]]; then
        echo "Skipping non-directory or symlinked regenerable cache: $disposable_cache"
        continue
      fi
      disposable_real="$(realpath "$disposable_cache")"
      [[ "$(dirname "$disposable_real")" == "$HOME_CACHE_REAL" ]] || fail "Refusing to clean a cache outside HOME/.cache: $disposable_cache"
      echo "Removing regenerable runner package/build cache: $disposable_cache ($(du -sh "$disposable_cache" 2>/dev/null | cut -f1 || echo unknown))"
      rm -rf -- "$disposable_real"
    done
  fi
fi

AVAILABLE_BYTES="$(df -Pk "$ROOT" | awk 'NR==2 {print $4 * 1024}')"
AVAILABLE_INODES="$(df -Pi "$ROOT" | awk 'NR==2 {print $4}')"
echo "Quake 4 free storage after safe cache cleanup: $((AVAILABLE_BYTES / 1024 / 1024)) MiB; free inodes: $AVAILABLE_INODES."
df -h "$ROOT"
df -i "$ROOT"
echo "Quake 4 cache/storage breakdown after safe cleanup:"
for report_root in "$ROOT/.cache" "$ROOT/.tmp" "$HOME/.cache"; do
  [[ -d "$report_root" && ! -L "$report_root" ]] || continue
  echo "--- $report_root ---"
  du -x -h --max-depth=1 "$report_root" 2>/dev/null | sort -h | tail -n 25 || true
done
[[ "$AVAILABLE_BYTES" =~ ^[0-9]+$ && "$AVAILABLE_BYTES" -ge 3221225472 ]] || fail "At least 3 GiB of free space is required for the Quake 4 source/build workspace; refusing to continue before a partial checkout."
[[ "$AVAILABLE_INODES" =~ ^[0-9]+$ && "$AVAILABLE_INODES" -ge 30000 ]] || fail "At least 30000 free inodes are required for the Quake 4 source/build workspace; refusing to continue before a partial checkout."

if [[ -e "$SOURCE" || -L "$SOURCE" ]]; then
  if [[ -L "$SOURCE" || ! -f "$SOURCE/.git" ]]; then
    if git -C "$CACHE" worktree list --porcelain | grep -Fqx "worktree $SOURCE"; then
      git -C "$CACHE" worktree remove --force "$SOURCE"
    else
      [[ ! -L "$SOURCE" ]] || fail "Refusing to remove a symlinked Quake 4 source cache: $SOURCE"
      rm -rf -- "$SOURCE"
    fi
  fi
fi
if [[ ! -e "$SOURCE" ]]; then
  git -C "$CACHE" worktree add --detach "$SOURCE" "$UPSTREAM_COMMIT"
else
  [[ "$(git -C "$SOURCE" rev-parse --show-toplevel)" == "$SOURCE" ]] || fail "Persistent Quake 4 worktree resolves to an unexpected root: $SOURCE"
  [[ "$(git -C "$SOURCE" rev-parse HEAD)" == "$UPSTREAM_COMMIT" ]] || fail "Persistent Quake 4 worktree is not at pinned commit $UPSTREAM_COMMIT."
  git -C "$CACHE" worktree list --porcelain | grep -Fqx "worktree $SOURCE" || fail "Persistent Quake 4 path is not registered with its pristine provenance cache."
  echo "Reusing persistent Quake 4 source and incremental Meson/Ninja build cache: $SOURCE"
fi

# A previous git worktree checkout may have filled the disk part-way through.
# Restore only missing tracked paths after checking that no unreviewed edits
# exist. The eight reviewed Android patch files are reapplied below.
SOURCE_STATUS="$(git -C "$SOURCE" status --porcelain=v1 --untracked-files=all)"
needs_checkout_repair=false
while IFS= read -r status_line; do
  [[ -n "$status_line" ]] || continue
  status_code="${status_line:0:2}"
  changed_path="${status_line:3}"
  if [[ "$status_code" == " D" || "$status_code" == "D " ]]; then
    needs_checkout_repair=true
    continue
  fi
  if [[ "$status_code" == " M" && "$changed_path" == content/baseoq4/* ]]; then
    # Git may leave zero-byte/partial files when the previous checkout ran
    # out of blocks or inodes. These are upstream generated support assets,
    # never user-authored engine source changes; restore them from the pin.
    needs_checkout_repair=true
    continue
  fi
  [[ "$status_code" == " M" ]] || fail "Persistent Quake 4 worktree has a staged, added or untracked change: $status_line"
  case "$changed_path" in
    src/sys/sdl3/sdl3_backend.cpp|src/ui/RetainedUI.cpp|src/framework/EventLoop.cpp|src/framework/Session_menu.cpp|src/framework/Session.h|src/framework/Session_local.h|subprojects/rmlui.wrap|tools/tests/sdl3_strict_window.py|tools/tests/sdl3_multidisplay_windowing.py|content/baseoq4/pak0/guis/menu/settings/system.gui|content/baseoq4/pak0/strings/brazilian_openq4.lang|content/baseoq4/pak0/strings/czech_openq4.lang|content/baseoq4/pak0/strings/english_openq4.lang|content/baseoq4/pak0/strings/french_openq4.lang|content/baseoq4/pak0/strings/german_openq4.lang|content/baseoq4/pak0/strings/hungarian_openq4.lang|content/baseoq4/pak0/strings/italian_openq4.lang|content/baseoq4/pak0/strings/polish_openq4.lang|content/baseoq4/pak0/strings/russian_openq4.lang|content/baseoq4/pak0/strings/spanish_openq4.lang|content/baseoq4/pak0/strings/turkish_openq4.lang|content/baseoq4/pak0/strings/ukrainian_openq4.lang) ;;
    *) fail "Persistent Quake 4 worktree contains an unreviewed change: $status_line" ;;
  esac
done <<< "$SOURCE_STATUS"
if [[ "$needs_checkout_repair" == "true" ]]; then
  echo "Repairing incomplete Quake 4 source checkout left by a previous interrupted worktree materialization."
  git -C "$SOURCE" reset --hard "$UPSTREAM_COMMIT"
  REPAIRED_STATUS="$(git -C "$SOURCE" status --porcelain=v1 --untracked-files=all)"
  [[ -z "$REPAIRED_STATUS" ]] || fail "Quake 4 source worktree is still incomplete after reset: $REPAIRED_STATUS"
fi

# Restore the known Android-patched files to the exact pinned upstream tree before
# applying the current patchers. This also removes incompatible edits left by an
# older patcher version while retaining Meson/Ninja objects and dependency caches.
PATCHED_SOURCE_FILES=(
  src/sys/sdl3/sdl3_backend.cpp
  src/ui/RetainedUI.cpp
  src/framework/EventLoop.cpp
  src/framework/Session_menu.cpp
  src/framework/Session.h
  src/framework/Session_local.h
  subprojects/rmlui.wrap
  tools/tests/sdl3_strict_window.py
  tools/tests/sdl3_multidisplay_windowing.py
  content/baseoq4/pak0/guis/menu/settings/system.gui
  content/baseoq4/pak0/strings/brazilian_openq4.lang
  content/baseoq4/pak0/strings/czech_openq4.lang
  content/baseoq4/pak0/strings/english_openq4.lang
  content/baseoq4/pak0/strings/french_openq4.lang
  content/baseoq4/pak0/strings/german_openq4.lang
  content/baseoq4/pak0/strings/hungarian_openq4.lang
  content/baseoq4/pak0/strings/italian_openq4.lang
  content/baseoq4/pak0/strings/polish_openq4.lang
  content/baseoq4/pak0/strings/russian_openq4.lang
  content/baseoq4/pak0/strings/spanish_openq4.lang
  content/baseoq4/pak0/strings/turkish_openq4.lang
  content/baseoq4/pak0/strings/ukrainian_openq4.lang
)
git -C "$SOURCE" restore --source="$UPSTREAM_COMMIT" --worktree -- "${PATCHED_SOURCE_FILES[@]}"
RESTORED_STATUS="$(git -C "$SOURCE" status --porcelain=v1 --untracked-files=all)"
[[ -z "$RESTORED_STATUS" ]] || fail "Quake 4 source is not pristine after restoring the reviewed patch files: $RESTORED_STATUS"
echo "Restored the twenty-two reviewed Quake 4 patch targets to pinned upstream before applying current Android patches."

cleanup_run_workspace() {
  local exit_code=$?
  rm -rf -- "$WORK"
  if [[ "$exit_code" -eq 0 ]]; then
    echo "Removed temporary Quake 4 output workspace; persistent Ninja and dependency caches remain."
  else
    echo "Removed per-run Quake 4 scratch output after failure; engine.log and commit-keyed caches are retained." >&2
  fi
}
trap cleanup_run_workspace EXIT
[[ "$(git -C "$SOURCE" rev-parse HEAD)" == "$UPSTREAM_COMMIT" ]] || fail "Android Quake 4 worktree does not match the pinned openQ4 commit."
cd "$SOURCE"

# Keep the Meson wrap tied to the official RmlUi 6.3 release commit. The
# upstream archive checksum currently fails on GitHub codeload; never replace
# the expected hash with an unverified download digest.
python3 "$ROOT/tools/patch_quake4_rmlui_wrap.py" --wrap "$SOURCE/subprojects/rmlui.wrap"

# The SDL3 Android driver leaves window positioning/sizing to the Activity.
# Patch only this detached Quake 4 worktree and compile its platform contract
# tests before Meson builds Quake 4. The clean provenance cache stays untouched.
python3 "$ROOT/tools/patch_quake4_android_window_placement.py" --source "$SOURCE"
python3 "$ROOT/tools/patch_quake4_android_touch_menu_route.py" --source "$SOURCE"
python3 "$ROOT/tools/patch_quake4_android_display_settings.py" \
  --session "$SOURCE/src/framework/Session_menu.cpp" \
  --gui "$SOURCE/content/baseoq4/pak0/guis/menu/settings/system.gui" \
  --strings-dir "$SOURCE/content/baseoq4/pak0/strings"
python3 "$ROOT/tests/test_quake4_android_display_settings.py"
python3 tools/tests/renderer_supersampling_safety.py
python3 tools/tests/sdl3_strict_window.py
python3 tools/tests/sdl3_multidisplay_windowing.py

# Meson downloads this dependency from its immutable Git commit, not the
# mismatching mutable codeload archive. Retain the established source directory
# so the persistent Quake 4 build tree can reconfigure without unrelated resets.
RMLUI_SOURCE="$SOURCE/subprojects/RmlUi-6.3"
RMLUI_PACKAGECACHE="$SOURCE/subprojects/packagecache"
RMLUI_ARCHIVE_CACHE="$RMLUI_PACKAGECACHE/RmlUi-6.3.tar.gz"
if [[ -L "$SOURCE/subprojects" || -L "$RMLUI_PACKAGECACHE" ]]; then fail "Quake 4 subprojects/packagecache directories must not be symlinks."; fi
if [[ -e "$RMLUI_SOURCE" || -L "$RMLUI_SOURCE" ]]; then
  [[ ! -L "$RMLUI_SOURCE" && -d "$RMLUI_SOURCE" ]] || fail "RmlUi source cache is not a regular directory."
  RMLUI_CACHED_COMMIT="$(git -C "$RMLUI_SOURCE" rev-parse HEAD 2>/dev/null || true)"
  if [[ "$RMLUI_CACHED_COMMIT" != "$RMLUI_COMMIT" ]]; then
    echo "Removing only the stale extracted RmlUi 6.3 dependency source; pinned Git commit will be restored."
    rm -rf -- "$RMLUI_SOURCE"
  fi
fi
if [[ -e "$RMLUI_ARCHIVE_CACHE" || -L "$RMLUI_ARCHIVE_CACHE" ]]; then
  [[ ! -L "$RMLUI_ARCHIVE_CACHE" && -f "$RMLUI_ARCHIVE_CACHE" ]] || fail "RmlUi archive cache is not a regular file."
  echo "Removing the obsolete hash-mismatched RmlUi 6.3 codeload archive only."
  rm -f -- "$RMLUI_ARCHIVE_CACHE"
fi
python3 -m mesonbuild.mesonmain subprojects download rmlui
[[ -d "$RMLUI_SOURCE" && -s "$RMLUI_SOURCE/CMakeLists.txt" ]] || fail "Pinned RmlUi 6.3 Git source is missing."
RMLUI_ACTUAL_COMMIT="$(git -C "$RMLUI_SOURCE" rev-parse HEAD)"
[[ "$RMLUI_ACTUAL_COMMIT" == "$RMLUI_COMMIT" ]] || fail "RmlUi source commit mismatch: expected $RMLUI_COMMIT, found $RMLUI_ACTUAL_COMMIT."
echo "PASS: RmlUi 6.3 resolved to verified commit $RMLUI_ACTUAL_COMMIT; openQ4 packagefiles/rmlui overlay retained."
python3 -m mesonbuild.mesonmain subprojects download sdl3
SDL_DIR="$(python3 -c 'import configparser; c=configparser.ConfigParser(); c.read("subprojects/sdl3.wrap"); print(c["wrap-file"]["directory"])')"
SDL_SOURCE="$SOURCE/subprojects/$SDL_DIR"
[[ -f "$SDL_SOURCE/include/SDL3/SDL.h" ]] || fail "Pinned SDL3 source tree is missing."


# Isolate SDL3's JNI and Java namespace from the SDL2 engine packages already in OAgin.
python3 - "$SDL_SOURCE" <<'PY'
import pathlib, sys
source = pathlib.Path(sys.argv[1]).resolve()
native_exts = {".c", ".h", ".cc", ".cpp", ".cxx", ".m", ".mm"}
native_files = sorted(p for p in source.rglob("*")
                      if p.is_file() and p.suffix.lower() in native_exts)
native_reference_count = 0
relocated_reference_count = 0
for path in native_files:
    value = path.read_text(encoding="utf-8")
    original = value
    value = value.replace("org_libsdl_app", "com_oagin_quake4_sdl")
    value = value.replace("org/libsdl/app", "com/oagin/quake4/sdl")
    value = value.replace("org.libsdl.app", "com.oagin.quake4.sdl")
    native_reference_count += (original != value)
    if "com_oagin_quake4_sdl" in value or "com/oagin/quake4/sdl" in value or "com.oagin.quake4.sdl" in value:
        relocated_reference_count += 1
    if value != original:
        path.write_text(value, encoding="utf-8")
if native_reference_count == 0 and relocated_reference_count == 0:
    raise SystemExit("SDL3 JNI sources contain neither the pinned org.libsdl.app prefix nor the expected relocated OAgin prefix")
java_root = source / "android-project/app/src/main/java/org/libsdl/app"
java_files = sorted(java_root.rglob("*.java"))
if not java_files:
    raise SystemExit("SDL3 Android Java source tree is empty")
for file in java_files:
    value = file.read_text(encoding="utf-8")
    value = value.replace("org.libsdl.app", "com.oagin.quake4.sdl")
    value = value.replace("org/libsdl/app", "com/oagin/quake4/sdl")
    file.write_text(value, encoding="utf-8")
activity = java_root / "SDLActivity.java"
if "package com.oagin.quake4.sdl;" not in activity.read_text(encoding="utf-8"):
    raise SystemExit("SDL3 SDLActivity was not relocated into the OAgin Quake 4 package")
if any("org.libsdl.app" in file.read_text(encoding="utf-8") for file in java_files):
    raise SystemExit("Stale org.libsdl.app Java references remain")
print(f"SDL3 JNI namespace verified: newly relocated {native_reference_count} native sources; {relocated_reference_count} native sources use the OAgin prefix; {len(java_files)} Java files use the Quake 4 package.")
PY

SDL_JAVA="$SDL_SOURCE/android-project/app/src/main/java/org/libsdl/app"
[[ -d "$SDL_JAVA" ]] || fail "SDL3 Android Java Activity sources are missing."

# Constrain the actual native SurfaceView, not only its enclosing RelativeLayout.
python3 "$ROOT/tools/patch_quake4_sdl_surface_layout.py" --activity "$SDL_JAVA/SDLActivity.java"

# Keep Quake 4's gameplay drawable at the conventional centered 16:9 aspect.
# openQ4 calculates its camera FOV from the drawable; feeding a 2.21:1 handset
# surface widened the horizontal projection and exaggerated edge perspective.
# The Android Activity remains full-screen; only the game SurfaceView is contained.
python3 "$ROOT/tools/patch_sdl_aspect_viewport.py" --activity "$SDL_JAVA/SDLActivity.java"
# Gate SDL's native resize on valid landscape dimensions and exact agreement
# between the SurfaceHolder buffer, measured View and full native-aspect viewport.
# The patcher also upgrades an older cached v1 contract on persistent retries.
python3 "$ROOT/tools/patch_quake4_sdl_surface_contract.py" \
  --surface "$SDL_JAVA/SDLSurface.java"
# Do not intercept menu fingers in a Java overlay. Route them through SDL3's
# native SDL_EVENT_FINGER_* path using SurfaceView-local coordinates, exactly
# as SDL3 expects; the outer Activity offset is diagnostic only.
python3 "$ROOT/tools/patch_quake4_sdl_surface_touch_coords.py" --surface "$SDL_JAVA/SDLSurface.java"

# SDL3-jar is compiled by CMake before the Quake 4 runtime Gradle module exists.
# Add the shared viewport sources to that isolated Java-jar compile only; keep
# SDL_JAVA_SOURCES and the final copied SDL host free of duplicate touch classes.
python3 "$ROOT/tools/patch_quake4_sdl_viewport_java_build.py" \
  --sdl-source "$SDL_SOURCE" \
  --touchcontrols-source "$ROOT/oagin-touchcontrols/src/main/java/com/oagin/touchcontrols" \
  --diagnostics-source "$ROOT/quake4-runtime/src/main/java/com/oagin/quake4/Quake4ProcessDiagnostics.java" \
  --touch-coordinates-source "$ROOT/quake4-runtime/src/main/java/com/oagin/quake4/Quake4TouchCoordinates.java"

OPENAL_SHA256="fb27e5839aa11f0e5b9d33756965291fad5d6909ab928ea1f796f4a1a6877894"
mkdir -p "$BUILD_CACHE/downloads" "$BUILD_CACHE/sources"
OPENAL_ARCHIVE="$BUILD_CACHE/downloads/openal-soft-$OPENAL_VERSION.tar.gz"
if [[ ! -s "$OPENAL_ARCHIVE" ]] || ! printf '%s  %s\n' "$OPENAL_SHA256" "$OPENAL_ARCHIVE" | sha256sum --check --status; then
  curl --fail --location --retry 4 "https://github.com/kcat/openal-soft/archive/refs/tags/$OPENAL_VERSION.tar.gz" -o "$OPENAL_ARCHIVE"
fi
printf '%s  %s\n' "$OPENAL_SHA256" "$OPENAL_ARCHIVE" | sha256sum --check --strict
OPENAL_SOURCE="$OPENAL_CACHE"
if [[ ! -f "$OPENAL_SOURCE/CMakeLists.txt" ]]; then
  rm -rf "$OPENAL_SOURCE"
  mkdir -p "$OPENAL_SOURCE"
  tar -xzf "$OPENAL_ARCHIVE" --strip-components=1 -C "$OPENAL_SOURCE"
fi

python3 "$ROOT/tools/patch_quake4_openal_android_backend.py" --source "$OPENAL_SOURCE"

echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] Preparing/reusing pinned SDL3 and OpenAL Android dependency caches."
python3 tools/build/prepare_android_deps.py --ndk "$NDK" \
  --sdl-source "$SDL_SOURCE" --openal-source "$OPENAL_SOURCE" \
  --prefix "$DEPS_ROOT/prefix" --build-root "$DEPS_ROOT/build" --api 24 --jobs "$JOBS"
BUILD_DIR="$SOURCE/builddir/android-arm64-oagin"
python3 tools/build/android_cross.py --ndk "$NDK" --api 24 --out "$CROSS_FILE"

MESON_ARGS=(
  --cross-file "$CROSS_FILE" --buildtype=release -Db_ndebug=true
  --wrap-mode=forcefallback "-Dandroid_deps_root=$DEPS_ROOT/prefix"
  -Dversion_track=stable -Dversion_base_override=0.15.0
)
if [[ -s "$BUILD_DIR/build.ninja" ]]; then
  python3 "$ROOT/tools/repair_quake4_meson_crossfiles.py" \
    --build-dir "$BUILD_DIR" --root "$ROOT" --commit "$UPSTREAM_COMMIT" --cross-file "$CROSS_FILE"
  echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] Reconfiguring the persistent Quake 4 Meson build directory."
  bash tools/build/meson_setup.sh setup --reconfigure "$BUILD_DIR" "${MESON_ARGS[@]}"
else
  echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] Creating the Quake 4 Meson build directory for the first native compile."
  bash tools/build/meson_setup.sh setup "$BUILD_DIR" "${MESON_ARGS[@]}"
fi

# Meson 1.13 emits an empty "-Wl,-rpath," before its static-library group.
# NDK LLD consumes the following --start-group as the empty RPATH value and
# later reports a stray --end-group. Quake 4 resolves these DSOs via APK
# nativeLibraryDir, so remove only that empty token from libquake4.so's link edge.
python3 "$ROOT/tools/patch_quake4_android_empty_rpath.py" "$BUILD_DIR/build.ninja"

echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] Starting incremental Quake 4 Ninja build with -j$JOBS."
bash tools/build/meson_setup.sh compile -C "$BUILD_DIR" -j "$JOBS"
# Remove only this engine's own staged install tree before each retry/install.
rm -rf "$SOURCE/.install/android/arm64-v8a"
bash tools/build/meson_setup.sh install -C "$BUILD_DIR" --no-rebuild --skip-subprojects
python3 "$ROOT/scripts/verify_quake4_source_provenance.py" \
  --clean-source "$CACHE" --patched-source "$SOURCE" --build-dir "$BUILD_DIR" \
  --expected-project-commit "$UPSTREAM_COMMIT"

STAGE="$SOURCE/.install/android/arm64-v8a"
[[ -d "$STAGE/lib" && -d "$STAGE/baseoq4" && -d "$STAGE/licenses" ]] || fail "Meson install did not stage native libraries, openQ4 content and license notices."
OUT="$WORK/output/quake4-runtime"
rm -rf "$OUT"
mkdir -p "$OUT/jniLibs/arm64-v8a" "$OUT/assets" "$OUT/java/com/oagin/quake4/sdl"
cp -a "$STAGE/lib/." "$OUT/jniLibs/arm64-v8a/"
cp -a "$STAGE/baseoq4" "$OUT/assets/baseoq4"
mkdir -p "$OUT/assets/quake4/licenses"
cp -a "$STAGE/licenses/." "$OUT/assets/quake4/licenses/"
for file in LICENSE LICENSING.md CONTRIBUTORS.md; do
  [[ -s "$STAGE/$file" ]] || fail "Missing upstream license/attribution file: $file"
  cp -f "$STAGE/$file" "$OUT/assets/quake4/$file"
done

mkdir -p "$OUT/java/com/oagin/quake4/sdl"
cp -a "$SDL_JAVA/." "$OUT/java/com/oagin/quake4/sdl/"

# Android's single APK libc++_shared.so cannot be replaced with NDK r30 without
# changing the eleven already-attested runtimes. Quake 4 runs in :quake4 and
# gets a private SONAME; every Q4 DSO is rewritten to that exact dependency.
LIB="$OUT/jniLibs/arm64-v8a"
[[ -s "$LIB/libc++_shared.so" ]] || fail "The openQ4 stage did not include its NDK r30 C++ runtime."
mv "$LIB/libc++_shared.so" "$LIB/libOQ4Cxx.so"
patchelf --set-soname libOQ4Cxx.so "$LIB/libOQ4Cxx.so"
# GZDoom already ships its own libopenal.so in the APK. Give Quake 4's
# NDK-r30 OpenAL build a unique SONAME and rewrite every Q4 DT_NEEDED edge.
[[ -s "$LIB/libopenal.so" ]] || fail "The openQ4 stage did not include its OpenAL Soft runtime."
mv "$LIB/libopenal.so" "$LIB/libOQ4OpenAL.so"
patchelf --set-soname libOQ4OpenAL.so "$LIB/libOQ4OpenAL.so"
for so in "$LIB"/*.so; do
  name="$(basename "$so")"
  [[ "$name" == "libOQ4Cxx.so" ]] && continue
  if patchelf --print-needed "$so" | grep -Fxq 'libc++_shared.so'; then
    patchelf --replace-needed libc++_shared.so libOQ4Cxx.so "$so"
  fi
  if patchelf --print-needed "$so" | grep -Fxq 'libopenal.so'; then
    patchelf --replace-needed libopenal.so libOQ4OpenAL.so "$so"
  fi
  patchelf --set-soname "$name" "$so"
  "$STRIP" --strip-unneeded "$so"
done
"$STRIP" --strip-unneeded "$LIB/libOQ4Cxx.so"
python3 tools/build/android_elf.py --api 24 "$LIB"/*.so

# Match the upstream deterministic package-manifest format; retail Quake 4 PK4s
# are deliberately not copied to the APK.
python3 - "$OUT/assets/baseoq4" "$OUT/assets" <<'PY'
import hashlib, pathlib, re, sys
base = pathlib.Path(sys.argv[1]).resolve()
assets = pathlib.Path(sys.argv[2]).resolve()
rows = []
for path in sorted(base.rglob("*")):
    if path.is_symlink():
        raise SystemExit(f"Symlink is forbidden in openQ4 content: {path}")
    if not path.is_file():
        continue
    name = path.relative_to(base).as_posix()
    if (len(name) > 240 or not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", name)
            or len(name.split("/")) > 16 or any(part in (".", "..") for part in name.split("/"))):
        raise SystemExit(f"Invalid openQ4 content path: {name}")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    rows.append(f"{digest}\t{path.stat().st_size}\t{name}\n")
names = {line.rstrip("\n").split("\t")[2] for line in rows}
required = {"mod.json", "pak0.pk4", "pak1.pk4", "pak2.pk4"}
if not required.issubset(names) or not rows or len(rows) > 4096:
    raise SystemExit(f"openQ4 overlay is incomplete: missing {sorted(required - names)}")
manifest = ("openQ4-package-v1\n" + "".join(rows)).encode("ascii")
(assets / "openq4-package-manifest.txt").write_bytes(manifest)
(assets / "openq4-package-version.txt").write_text(hashlib.sha256(manifest).hexdigest(), encoding="ascii")
PY

python3 "$ROOT/scripts/verify_quake4_native.py" --directory "$LIB" --readelf "$READELF"
python3 - "$OUT" "$UPSTREAM_COMMIT" "$ACTUAL_NDK" "$SDL_SOURCE" "$SOURCE" "$ROOT/tools/patch_quake4_android_window_placement.py" "$ROOT/tools/patch_quake4_sdl_surface_contract.py" "$ROOT/oagin-touchcontrols/src/main/java/com/oagin/touchcontrols" "$ROOT/tools/patch_quake4_sdl_viewport_java_build.py" "$ROOT/tools/patch_quake4_android_empty_rpath.py" "$ROOT/tools/patch_quake4_android_touch_menu_route.py" "$ROOT/tools/patch_quake4_openal_android_backend.py" "$OPENAL_SOURCE" "$ROOT/quake4-runtime/src/main/java/com/oagin/quake4/Quake4TouchCoordinates.java" "$ROOT/tools/patch_quake4_android_display_settings.py" <<'PY'
import hashlib, json, pathlib, sys
root = pathlib.Path(sys.argv[1])
commit, ndk, sdl_source, openq4_source, patcher_path, surface_contract_patcher, viewport_source, viewport_build_patcher, empty_rpath_patcher, touch_menu_patcher, openal_backend_patcher, openal_source, touch_coordinates_source, display_settings_patcher = sys.argv[2:]
viewport_digest = hashlib.sha256()
for name in ("OaginGameViewport.java", "OaginViewportGeometry.java"):
    data = (pathlib.Path(viewport_source) / name).read_bytes()
    viewport_digest.update(len(name).to_bytes(4, "big"))
    viewport_digest.update(name.encode("ascii"))
    viewport_digest.update(len(data).to_bytes(8, "big"))
    viewport_digest.update(data)
libdir = root / "jniLibs/arm64-v8a"
names = sorted(p.name for p in libdir.glob("*.so"))
expected = sorted(["libOQ4Cxx.so", "libSDL3.so", "libquake4.so", "librenderer-gles_arm64.so", "libgame-sp_arm64.so", "libgame-mp_arm64.so", "libOQ4OpenAL.so"])
if names != expected: raise SystemExit(f"Unexpected openQ4 libraries: {names}")
hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(libdir.glob("*.so"))}
assets = root / "assets"
asset_files = sorted(p for p in assets.rglob("*") if p.is_file()
                     and p.relative_to(assets).as_posix() != "quake4/oagin-quake4-runtime.json")
asset_hashes = {p.relative_to(assets).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in asset_files}
manifest = {
    "schemaVersion": 1, "engine": "Quake 4 / openQ4", "upstreamVersion": "0.15.0", "sourceCommit": commit,
    "engineAssets": sorted(asset_hashes), "engineAssetSha256": asset_hashes,
    "rmluiVersion": "6.3", "rmluiSourceCommit": "ba95ffe8bfb6370efb2cdcca927eaad4710c5413",
    "rmluiWrapMode": "meson-wrap-git-pinned-commit",
    "rmluiPatchedWrapSha256": hashlib.sha256((pathlib.Path(openq4_source) / "subprojects/rmlui.wrap").read_bytes()).hexdigest(),
    "sdlVersion": "3.4.18", "sdlSourceArchiveSha256": "9c75cf16330322c217dedd2e0609f1124f1b54b8633e763467b4684d0f4334a3",
    "sdlJavaPackage": "com.oagin.quake4.sdl", "sdlNativeJniPrefix": "com_oagin_quake4_sdl",
    "sdlNativeSourceSha256": hashlib.sha256((pathlib.Path(sdl_source) / "src/core/android/SDL_android.c").read_bytes()).hexdigest(),
    "sdlJavaSourceSha256": (lambda files: hashlib.sha256(b"".join(p.relative_to(pathlib.Path(sdl_source) / "android-project/app/src/main/java/org/libsdl/app").as_posix().encode() + b"\0" + p.read_bytes() + b"\0" for p in files)).hexdigest())(sorted((pathlib.Path(sdl_source) / "android-project/app/src/main/java/org/libsdl/app").rglob("*.java"))),
    "openalVersion": "1.25.2", "openalSourceArchiveSha256": "fb27e5839aa11f0e5b9d33756965291fad5d6909ab928ea1f796f4a1a6877894",
    "ndkVersion": ndk, "nativeBuildAbi": "arm64-v8a", "androidApi": 24, "renderer": "GLES3",
    "nativeBuildMethod": "openq4-meson-ndk-r30", "privateCxxSoname": "libOQ4Cxx.so", "privateCxxIsolatedProcess": ":quake4",
    "androidWindowPlacementPatchId": "android-activity-owned-surface-v9",
    "androidWindowPlacementPatchSha256": hashlib.sha256(pathlib.Path(patcher_path).read_bytes()).hexdigest(),
    "androidSurfaceContractPatchId": "oagin-sdl3-native-aspect-surface-v2",
    "androidSurfaceContractPatchSha256": hashlib.sha256(pathlib.Path(surface_contract_patcher).read_bytes()).hexdigest(),
    "oaginViewportJavaSourceSha256": viewport_digest.hexdigest(),
    "oaginViewportJavaBuildPatchSha256": hashlib.sha256(pathlib.Path(viewport_build_patcher).read_bytes()).hexdigest(),
    "oaginTouchCoordinatesSourceSha256": hashlib.sha256(pathlib.Path(touch_coordinates_source).read_bytes()).hexdigest(),
    "androidEmptyRpathPatchSha256": hashlib.sha256(pathlib.Path(empty_rpath_patcher).read_bytes()).hexdigest(),
    "androidTouchMenuRoutePatchId": "android-touch-menu-event-consumer-v9",
    "androidTouchMenuRoutePatchSha256": hashlib.sha256(pathlib.Path(touch_menu_patcher).read_bytes()).hexdigest(),
    "androidDisplaySettingsPatchId": "android-activity-managed-display-settings-v3",
    "androidDisplaySettingsPatchSha256": hashlib.sha256(pathlib.Path(display_settings_patcher).read_bytes()).hexdigest(),
    "openalAndroidBackendPatchId": "android-opensl-required-v1",
    "openalAndroidBackendPatchSha256": hashlib.sha256(pathlib.Path(openal_backend_patcher).read_bytes()).hexdigest(),
    "patchedOpenALCMakeListsSha256": hashlib.sha256((pathlib.Path(openal_source) / "CMakeLists.txt").read_bytes()).hexdigest(),
    "patchedOpenQ4Sdl3BackendSha256": hashlib.sha256((pathlib.Path(openq4_source) / "src/sys/sdl3/sdl3_backend.cpp").read_bytes()).hexdigest(),
    "patchedOpenQ4RetainedUiSha256": hashlib.sha256((pathlib.Path(openq4_source) / "src/ui/RetainedUI.cpp").read_bytes()).hexdigest(),
    "patchedOpenQ4EventLoopSha256": hashlib.sha256((pathlib.Path(openq4_source) / "src/framework/EventLoop.cpp").read_bytes()).hexdigest(),
    "patchedOpenQ4SessionMenuSha256": hashlib.sha256((pathlib.Path(openq4_source) / "src/framework/Session_menu.cpp").read_bytes()).hexdigest(),
    "patchedOpenQ4SessionHeaderSha256": hashlib.sha256((pathlib.Path(openq4_source) / "src/framework/Session.h").read_bytes()).hexdigest(),
    "patchedOpenQ4SessionLocalHeaderSha256": hashlib.sha256((pathlib.Path(openq4_source) / "src/framework/Session_local.h").read_bytes()).hexdigest(),
    "androidPatchedSourceFiles": [
        "src/sys/sdl3/sdl3_backend.cpp",
        "src/ui/RetainedUI.cpp",
        "src/framework/EventLoop.cpp",
        "src/framework/Session_menu.cpp",
        "src/framework/Session.h",
        "src/framework/Session_local.h",
        "subprojects/rmlui.wrap",
        "tools/tests/sdl3_multidisplay_windowing.py",
        "tools/tests/sdl3_strict_window.py",
        "content/baseoq4/pak0/guis/menu/settings/system.gui",
        "content/baseoq4/pak0/strings/brazilian_openq4.lang",
        "content/baseoq4/pak0/strings/czech_openq4.lang",
        "content/baseoq4/pak0/strings/english_openq4.lang",
        "content/baseoq4/pak0/strings/french_openq4.lang",
        "content/baseoq4/pak0/strings/german_openq4.lang",
        "content/baseoq4/pak0/strings/hungarian_openq4.lang",
        "content/baseoq4/pak0/strings/italian_openq4.lang",
        "content/baseoq4/pak0/strings/polish_openq4.lang",
        "content/baseoq4/pak0/strings/russian_openq4.lang",
        "content/baseoq4/pak0/strings/spanish_openq4.lang",
        "content/baseoq4/pak0/strings/turkish_openq4.lang",
        "content/baseoq4/pak0/strings/ukrainian_openq4.lang"
    ],
    "androidPatchedSourceSha256": {
        name: hashlib.sha256((pathlib.Path(openq4_source) / name).read_bytes()).hexdigest()
        for name in [
        "src/sys/sdl3/sdl3_backend.cpp",
        "src/ui/RetainedUI.cpp",
        "src/framework/EventLoop.cpp",
        "src/framework/Session_menu.cpp",
        "src/framework/Session.h",
        "src/framework/Session_local.h",
        "subprojects/rmlui.wrap",
        "tools/tests/sdl3_multidisplay_windowing.py",
        "tools/tests/sdl3_strict_window.py",
        "content/baseoq4/pak0/guis/menu/settings/system.gui",
        "content/baseoq4/pak0/strings/brazilian_openq4.lang",
        "content/baseoq4/pak0/strings/czech_openq4.lang",
        "content/baseoq4/pak0/strings/english_openq4.lang",
        "content/baseoq4/pak0/strings/french_openq4.lang",
        "content/baseoq4/pak0/strings/german_openq4.lang",
        "content/baseoq4/pak0/strings/hungarian_openq4.lang",
        "content/baseoq4/pak0/strings/italian_openq4.lang",
        "content/baseoq4/pak0/strings/polish_openq4.lang",
        "content/baseoq4/pak0/strings/russian_openq4.lang",
        "content/baseoq4/pak0/strings/spanish_openq4.lang",
        "content/baseoq4/pak0/strings/turkish_openq4.lang",
        "content/baseoq4/pak0/strings/ukrainian_openq4.lang"
        ]
    },
    "nativeBuildCompleted": True, "native16kAligned": True, "nativeLibrariesPackagedVerified": True,
    "nativeLibrariesExpected": expected, "nativeLibrariesPackaged": expected, "nativeLibrarySha256": hashes,
    "commercialGameDataBundled": False, "singlePlayerAvailable": True, "multiplayerAvailable": True,
    "nativeTouchControlsAvailable": True, "externalModsEnabled": False, "androidDeviceSmokeTested": False,
    "overlayPackageVersion": (assets / "openq4-package-version.txt").read_text(encoding="ascii"),
    "buildCacheMode": "persistent-incremental-worktree",
    "buildCacheDirectory": f"quake4-android-arm64-{commit}",
    "buildNotes": "Built from pinned openQ4 with persistent commit-keyed caches. SDL menu pointer hit-testing uses the same idSession GUI target as MenuEvent (retained title home, retained multiplayer card, test GUI or legacy GUI), while Android menu fingers keep their dedicated touch route independent of in_mouse and the desktop SDL_WINDOW_HIDDEN gate. K_MOUSE1 queue ownership, EventLoop session delivery, retained-home handoff and legacy GUI dispatch are traced to openq4.log. SDL touch-to-mouse synthesis is disabled to prevent duplicate pointer events. OpenAL Soft 1.25.2 is built with OpenSL required and Oboe disabled, and the isolated Quake 4 process selects the opensl runtime driver with focus-based sound-world muting disabled; Android lifecycle suspension remains authoritative. Retail Quake 4 assets are not bundled."
}
(assets / "quake4").mkdir(parents=True, exist_ok=True)
(assets / "quake4/oagin-quake4-runtime.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
PY
python3 - "$OUT" "$UPSTREAM_COMMIT" <<'PY'
import json, pathlib, sys
root = pathlib.Path(sys.argv[1])
doc = json.loads((root / "assets/quake4/oagin-quake4-runtime.json").read_text())
assert doc["sourceCommit"] == sys.argv[2]
assert doc["rmluiVersion"] == "6.3"
assert doc["rmluiSourceCommit"] == "ba95ffe8bfb6370efb2cdcca927eaad4710c5413"
assert doc["rmluiWrapMode"] == "meson-wrap-git-pinned-commit"
assert len(doc["rmluiPatchedWrapSha256"]) == 64
assert doc["androidWindowPlacementPatchId"] == "android-activity-owned-surface-v9"
assert len(doc["androidWindowPlacementPatchSha256"]) == 64
assert doc["androidSurfaceContractPatchId"] == "oagin-sdl3-native-aspect-surface-v2"
assert len(doc["androidSurfaceContractPatchSha256"]) == 64
assert len(doc["oaginViewportJavaSourceSha256"]) == 64
assert len(doc["oaginViewportJavaBuildPatchSha256"]) == 64
assert len(doc["androidEmptyRpathPatchSha256"]) == 64
assert doc["androidTouchMenuRoutePatchId"] == "android-touch-menu-event-consumer-v9"
assert len(doc["androidTouchMenuRoutePatchSha256"]) == 64
assert doc["androidDisplaySettingsPatchId"] == "android-activity-managed-display-settings-v3"
assert len(doc["androidDisplaySettingsPatchSha256"]) == 64
assert len(doc["patchedOpenQ4SessionHeaderSha256"]) == 64
assert len(doc["patchedOpenQ4SessionLocalHeaderSha256"]) == 64
assert doc["openalAndroidBackendPatchId"] == "android-opensl-required-v1"
assert len(doc["openalAndroidBackendPatchSha256"]) == 64
assert len(doc["patchedOpenALCMakeListsSha256"]) == 64
assert doc["androidPatchedSourceFiles"] == [
    "src/sys/sdl3/sdl3_backend.cpp",
    "src/ui/RetainedUI.cpp",
    "src/framework/EventLoop.cpp",
    "src/framework/Session_menu.cpp",
    "src/framework/Session.h",
    "src/framework/Session_local.h",
    "subprojects/rmlui.wrap",
    "tools/tests/sdl3_multidisplay_windowing.py",
    "tools/tests/sdl3_strict_window.py",
    "content/baseoq4/pak0/guis/menu/settings/system.gui",
    "content/baseoq4/pak0/strings/brazilian_openq4.lang",
    "content/baseoq4/pak0/strings/czech_openq4.lang",
    "content/baseoq4/pak0/strings/english_openq4.lang",
    "content/baseoq4/pak0/strings/french_openq4.lang",
    "content/baseoq4/pak0/strings/german_openq4.lang",
    "content/baseoq4/pak0/strings/hungarian_openq4.lang",
    "content/baseoq4/pak0/strings/italian_openq4.lang",
    "content/baseoq4/pak0/strings/polish_openq4.lang",
    "content/baseoq4/pak0/strings/russian_openq4.lang",
    "content/baseoq4/pak0/strings/spanish_openq4.lang",
    "content/baseoq4/pak0/strings/turkish_openq4.lang",
    "content/baseoq4/pak0/strings/ukrainian_openq4.lang"
]
assert all(len(value) == 64 for value in doc["androidPatchedSourceSha256"].values())
assert len(doc["patchedOpenQ4Sdl3BackendSha256"]) == 64
assert len(doc["patchedOpenQ4RetainedUiSha256"]) == 64
assert len(doc["patchedOpenQ4EventLoopSha256"]) == 64
assert len(doc["patchedOpenQ4SessionMenuSha256"]) == 64
assert doc["buildCacheMode"] == "persistent-incremental-worktree"
assert doc["buildCacheDirectory"] == "quake4-android-arm64-" + sys.argv[2]
assert doc["nativeBuildCompleted"] and doc["native16kAligned"] and doc["nativeLibrariesPackagedVerified"]
assert doc["nativeLibrariesExpected"] == doc["nativeLibrariesPackaged"]
for rel in ["assets/baseoq4/mod.json","assets/baseoq4/pak0.pk4","assets/baseoq4/pak1.pk4","assets/baseoq4/pak2.pk4","assets/openq4-package-manifest.txt","assets/openq4-package-version.txt"]:
    assert (root / rel).is_file() and (root / rel).stat().st_size > 0, rel
java_root = root / "java/com/oagin/quake4/sdl"
java_files = sorted(java_root.rglob("*.java"))
assert java_files, "Relocated SDL3 Java classes are missing."
assert any("package com.oagin.quake4.sdl;" in p.read_text(encoding="utf-8") for p in java_files)
assert not any("org.libsdl.app" in p.read_text(encoding="utf-8") for p in java_files)
assets = root / "assets"
for relative, expected_hash in doc["engineAssetSha256"].items():
    file = assets / relative
    assert file.is_file(), f"Missing attested Quake 4 asset: {relative}"
    import hashlib
    assert hashlib.sha256(file.read_bytes()).hexdigest() == expected_hash, f"Quake 4 asset hash mismatch: {relative}"
assert doc["sdlJavaPackage"] == "com.oagin.quake4.sdl"
assert doc["sdlNativeJniPrefix"] == "com_oagin_quake4_sdl"
PY

# The output tree now contains a verified copy of every staged asset/library.
# Remove Meson's duplicate install tree before copying into the Android module;
# this avoids three simultaneous copies of the large redistributable baseoq4 overlay.
rm -rf -- "$STAGE"
# Publish into the Android module only after compiler, content and ELF checks pass.
mkdir -p "$ROOT/quake4-runtime/src/main/jniLibs" "$ROOT/quake4-runtime/src/main/assets"
rm -rf "$ROOT/quake4-runtime/src/main/jniLibs/arm64-v8a"
rm -rf "$ROOT/quake4-runtime/src/main/assets/baseoq4" "$ROOT/quake4-runtime/src/main/assets/licenses"
rm -rf "$ROOT/quake4-runtime/src/main/assets/quake4"
rm -f "$ROOT/quake4-runtime/src/main/assets/openq4-package-manifest.txt" "$ROOT/quake4-runtime/src/main/assets/openq4-package-version.txt"
rm -rf "$ROOT/quake4-runtime/src/main/java/org/libsdl"
rm -rf "$ROOT/quake4-runtime/src/main/java/com/oagin/quake4/sdl"
mkdir -p "$ROOT/quake4-runtime/src/main/java/com/oagin/quake4"
cp -a "$LIB" "$ROOT/quake4-runtime/src/main/jniLibs/arm64-v8a"
cp -a "$OUT/assets/baseoq4" "$ROOT/quake4-runtime/src/main/assets/"
cp -a "$OUT/assets/quake4" "$ROOT/quake4-runtime/src/main/assets/"
cp -f "$OUT/assets/openq4-package-manifest.txt" "$ROOT/quake4-runtime/src/main/assets/"
cp -f "$OUT/assets/openq4-package-version.txt" "$ROOT/quake4-runtime/src/main/assets/"
cp -a "$OUT/java/com/oagin/quake4/sdl" "$ROOT/quake4-runtime/src/main/java/com/oagin/quake4/"

echo "PASS: Quake 4 openQ4 $UPSTREAM_TAG built and verified independently; other OAgin engines were not modified."
