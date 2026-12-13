#!/usr/bin/env bash
set -Eeuo pipefail

# Incremental OAgin source uploader.
# Pushes small, independent commits to avoid a single multi-hundred-MiB HTTP pack.
# Large source archives and individual files >30 MiB are stored in Git LFS.

REPO="${OAGIN_REPO:-Lacee5210/OAgin}"
REPO_URL="${OAGIN_REPO_URL:-https://github.com/${REPO}.git}"
BRANCH="${OAGIN_BRANCH:-main}"
BATCH_MIB="${OAGIN_SYNC_BATCH_MIB:-16}"
BATCH_BYTES=$((BATCH_MIB * 1024 * 1024))
MAX_PUSH_ATTEMPTS="${OAGIN_PUSH_ATTEMPTS:-3}"
COMMIT_PREFIX="Restore OAgin 0.5.27 sources"

export GIT_PAGER=cat PAGER=cat GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=never

fail() { printf '\n[ERROR] %s\n' "$*" >&2; exit 1; }
info() { printf '\n[OAgin source sync] %s\n' "$*"; }

PROJECT_ROOT="$PWD"
ROOT_SET=0
DRY_RUN=0
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --help|-h)
      cat <<EOF
Usage: $0 [FULL_OAGIN_SOURCE_ROOT] [--dry-run]

Default: synchronize automatically in small commits and push each batch to
${REPO}:${BRANCH}. No per-file or final confirmation is requested.

Environment overrides:
  OAGIN_SYNC_BATCH_MIB=16   Maximum ordinary Git batch payload (MiB)
  OAGIN_PUSH_ATTEMPTS=3     Push attempts per batch
  OAGIN_REPO=owner/repo     Target repository
  OAGIN_BRANCH=main         Target branch
EOF
      exit 0 ;;
    *)
      [[ "$ROOT_SET" -eq 0 ]] || fail "Unexpected extra argument: $arg"
      [[ "$arg" != -* ]] || fail "Unknown option: $arg"
      PROJECT_ROOT="$arg"; ROOT_SET=1 ;;
  esac
done

[[ "$BATCH_MIB" =~ ^[0-9]+$ ]] && (( BATCH_MIB >= 4 && BATCH_MIB <= 64 )) || fail "OAGIN_SYNC_BATCH_MIB must be between 4 and 64."
[[ "$MAX_PUSH_ATTEMPTS" =~ ^[0-9]+$ ]] && (( MAX_PUSH_ATTEMPTS >= 1 && MAX_PUSH_ATTEMPTS <= 8 )) || fail "OAGIN_PUSH_ATTEMPTS must be between 1 and 8."
[[ -d "$PROJECT_ROOT" ]] || fail "Source directory does not exist: $PROJECT_ROOT"
PROJECT_ROOT="$(cd "$PROJECT_ROOT" && pwd -P)"
[[ -f "$PROJECT_ROOT/settings.gradle" && -d "$PROJECT_ROOT/app" ]] || fail "Not an OAgin source root (settings.gradle and app/ are required)."

REQUIRED_DIRS=(
  app gzdoom-runtime gzdoom-touchcontrols fteqw-runtime xash3d-runtime
  openjk-runtime chocolate-doom-runtime uhexen2-runtime serioussam-runtime
  quakespasm-runtime ioquake3-runtime dhewm3-runtime yamagi-runtime third_party docs
)
for dir in "${REQUIRED_DIRS[@]}"; do
  [[ -d "$PROJECT_ROOT/$dir" ]] || fail "Required source directory is missing: $dir"
done
MANIFEST="$PROJECT_ROOT/third_party/SOURCE_ARCHIVE_MANIFEST.json"
[[ -s "$MANIFEST" ]] || fail "third_party/SOURCE_ARCHIVE_MANIFEST.json is missing."

info "Verifying all pinned third-party source archives..."
python3 - "$PROJECT_ROOT" <<'PY'
import hashlib, json, pathlib, sys
root = pathlib.Path(sys.argv[1])
manifest = json.loads((root / "third_party/SOURCE_ARCHIVE_MANIFEST.json").read_text(encoding="utf-8"))
archives = manifest.get("archives")
if not isinstance(archives, list) or not archives:
    raise SystemExit("Source archive manifest is empty or invalid.")
for item in archives:
    name = item["file"]
    p = root / "third_party" / "sources" / name
    if not p.is_file():
        raise SystemExit(f"Missing source archive: {name}")
    if p.stat().st_size != int(item["sizeBytes"]):
        raise SystemExit(f"Size mismatch: {name}")
    digest = hashlib.sha256(p.read_bytes()).hexdigest()
    if digest.lower() != item["sha256"].lower():
        raise SystemExit(f"SHA-256 mismatch: {name}")
    print(f"[OK] {name}")
print(f"PASS: {len(archives)} source archives verified.")
PY

if (( DRY_RUN )); then
  info "Dry run completed. No GitHub operation was performed."
  exit 0
fi

for cmd in git gh rsync python3 find stat; do
  command -v "$cmd" >/dev/null 2>&1 || fail "Missing command: $cmd"
done
git lfs version >/dev/null 2>&1 || fail "Git LFS is unavailable. Install: sudo pacman -S git-lfs"
gh auth status >/dev/null 2>&1 || fail "GitHub CLI is not authenticated. Run: gh auth login"

info "Configuring GitHub authentication and Git LFS..."
gh auth setup-git
git lfs install --skip-repo >/dev/null

TMP_ROOT="$(mktemp -d -t oagin-batched-sync.XXXXXX)"
SUCCESS=0
cleanup() {
  if (( SUCCESS )); then
    rm -rf "$TMP_ROOT"
  else
    printf '\n[OAgin source sync] Failed/interrupted. Temporary clone retained at: %s\n' "$TMP_ROOT" >&2
    printf '[OAgin source sync] Successfully pushed earlier batches remain on GitHub. Re-running this script is safe.\n' >&2
  fi
}
trap cleanup EXIT
CLONE_DIR="$TMP_ROOT/OAgin"

info "Cloning ${REPO}:${BRANCH} (Git LFS smudge disabled to avoid re-downloading Gradle)..."
GIT_LFS_SKIP_SMUDGE=1 git -c http.version=HTTP/1.1 clone --branch "$BRANCH" --single-branch "$REPO_URL" "$CLONE_DIR"
git -C "$CLONE_DIR" lfs install --local >/dev/null
git -C "$CLONE_DIR" config core.quotePath false

# Keep GitHub-managed workflow/LFS configuration and the verified Gradle pointer.
EXCLUDES=(
  --exclude='/.git/' --exclude='/.github/' --exclude='/.gitattributes'
  --exclude='/gradle/distributions/' --exclude='/gradle/wrapper/gradle-wrapper.properties'
  --exclude='/gradle/wrapper/gradle-wrapper.jar' --exclude='/gradlew' --exclude='/gradlew.bat'
  --exclude='/docs/GRADLE_DISTRIBUTION.md'
  --exclude='/docs/ARM64_BUILD_AUDIT_2026-12-08.md'
  --exclude='/docs/RESTORE_FULL_SOURCES_AND_BUILD_ARM64.md'
  --exclude='/docs/ARM64_BUILD_AUDIT_2026-12-08.md'
  --exclude='/.gradle/' --exclude='**/.gradle/' --exclude='**/build/'
  --exclude='**/.cxx/' --exclude='**/.externalNativeBuild/'
  --exclude='/.idea/' --exclude='**/.idea/' --exclude='/local.properties' --exclude='**/local.properties'
  --exclude='*.jks' --exclude='*.keystore' --exclude='*.p12' --exclude='*.pfx'
  --exclude='**/secrets.properties' --exclude='**/keystore.properties'
  --exclude='**/.env' --exclude='**/.env.*' --exclude='**/id_rsa' --exclude='**/id_ed25519'
  --exclude='**/credentials.json' --exclude='/.cache/' --exclude='**/.cache/'
)
info "Synchronizing source files into the temporary clone..."
rsync -a --human-readable --info=stats2 "${EXCLUDES[@]}" "$PROJECT_ROOT/" "$CLONE_DIR/"

SCRIPT_PATH="$(readlink -f "${BASH_SOURCE[0]}")"
mkdir -p "$CLONE_DIR/scripts"
install -m 0755 "$SCRIPT_PATH" "$CLONE_DIR/scripts/sync_full_sources_to_github.sh"

for dir in "${REQUIRED_DIRS[@]}"; do
  [[ -d "$CLONE_DIR/$dir" ]] || fail "Synchronization did not produce $dir/"
done

info "Registering source archives and large binaries with Git LFS..."
while IFS= read -r -d '' file; do
  rel="${file#"$CLONE_DIR/"}"
  git -C "$CLONE_DIR" lfs track "$rel" >/dev/null
done < <(find "$CLONE_DIR/third_party/sources" -type f \( -name '*.zip' -o -name '*.7z' -o -name '*.tar.gz' -o -name '*.tar.xz' -o -name '*.tgz' \) -print0)
while IFS= read -r -d '' file; do
  rel="${file#"$CLONE_DIR/"}"
  git -C "$CLONE_DIR" lfs track "$rel" >/dev/null
done < <(find "$CLONE_DIR" -type f -not -path "$CLONE_DIR/.git/*" -size +30M -print0)

# The repository's Gradle LFS pattern must remain in .gitattributes.
grep -q 'gradle/distributions/gradle-\*-bin.zip' "$CLONE_DIR/.gitattributes" || \
  fail "The existing Gradle LFS rule disappeared from .gitattributes."

# Build a NUL-delimited list of changed/untracked/deleted paths. This safely
# supports spaces and non-ASCII names. Files are sorted with .gitattributes first.
mapfile -d '' -t PENDING < <(python3 - "$CLONE_DIR" <<'PY'
import pathlib, subprocess, sys
repo = pathlib.Path(sys.argv[1])
def paths(*args):
    raw = subprocess.check_output(["git", "-C", str(repo), *args])
    return {x.decode("utf-8", "surrogateescape") for x in raw.split(b"\0") if x}
items = paths("ls-files", "--others", "--exclude-standard", "-z")
items |= paths("diff", "--name-only", "-z")
items |= paths("diff", "--cached", "--name-only", "-z")
items |= paths("ls-files", "--deleted", "-z")
ordered = sorted(items, key=lambda x: (x != ".gitattributes", x))
for item in ordered:
    sys.stdout.buffer.write(item.encode("utf-8", "surrogateescape") + b"\0")
PY
)

if (( ${#PENDING[@]} == 0 )); then
  info "No source changes detected. Checking remote completeness..."
else
  info "${#PENDING[@]} paths changed. Uploading in batches of approximately ${BATCH_MIB} MiB."
  GH_LOGIN="$(gh api user --jq .login)"
  GH_ID="$(gh api user --jq .id)"
  git -C "$CLONE_DIR" config user.name "$GH_LOGIN"
  git -C "$CLONE_DIR" config user.email "${GH_ID}+${GH_LOGIN}@users.noreply.github.com"

  declare -a BATCH=()
  BATCH_WEIGHT=0
  BATCH_NUMBER=0

  push_batch() {
    (( ${#BATCH[@]} > 0 )) || return 0
    BATCH_NUMBER=$((BATCH_NUMBER + 1))
    info "Batch ${BATCH_NUMBER}: staging ${#BATCH[@]} paths (estimated payload $((BATCH_WEIGHT / 1024 / 1024)) MiB)..."
    git -C "$CLONE_DIR" add -A -- "${BATCH[@]}"
    if git -C "$CLONE_DIR" diff --cached --quiet; then
      info "Batch ${BATCH_NUMBER}: no staged changes; skipped."
      BATCH=(); BATCH_WEIGHT=0
      return 0
    fi
    git -C "$CLONE_DIR" commit -m "${COMMIT_PREFIX} (batch ${BATCH_NUMBER})" >/dev/null
    local attempt=1
    while :; do
      info "Pushing batch ${BATCH_NUMBER} (attempt ${attempt}/${MAX_PUSH_ATTEMPTS})..."
      if git -C "$CLONE_DIR" -c http.version=HTTP/1.1 \
          -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=600 \
          -c lfs.concurrenttransfers=1 -c lfs.activitytimeout=600 \
          -c lfs.tlstimeout=600 -c lfs.transfer.maxretries=8 \
          push --porcelain origin "HEAD:refs/heads/$BRANCH"; then
        info "Batch ${BATCH_NUMBER} uploaded successfully."
        BATCH=(); BATCH_WEIGHT=0
        return 0
      fi
      if (( attempt >= MAX_PUSH_ATTEMPTS )); then
        fail "Batch ${BATCH_NUMBER} could not be pushed after ${MAX_PUSH_ATTEMPTS} attempts. Earlier batches remain uploaded; rerunning is safe."
      fi
      sleep_seconds=$((attempt * 15))
      info "Push failed; retrying the same batch in ${sleep_seconds} seconds..."
      sleep "$sleep_seconds"
      attempt=$((attempt + 1))
    done
  }

  for rel in "${PENDING[@]}"; do
    if [[ -f "$CLONE_DIR/$rel" ]]; then
      weight="$(stat -c '%s' -- "$CLONE_DIR/$rel")"
    else
      weight=0
    fi
    if (( ${#BATCH[@]} > 0 && BATCH_WEIGHT + weight > BATCH_BYTES )); then
      push_batch
    fi
    BATCH+=("$rel")
    BATCH_WEIGHT=$((BATCH_WEIGHT + weight))
  done
  push_batch
fi

info "Fetching remote branch and verifying the final commit..."
git -C "$CLONE_DIR" fetch --no-tags origin "$BRANCH"
LOCAL_HEAD="$(git -C "$CLONE_DIR" rev-parse HEAD)"
REMOTE_HEAD="$(git -C "$CLONE_DIR" rev-parse FETCH_HEAD)"
[[ "$LOCAL_HEAD" == "$REMOTE_HEAD" ]] || fail "Remote HEAD differs from local HEAD. Local=$LOCAL_HEAD Remote=$REMOTE_HEAD"
for dir in "${REQUIRED_DIRS[@]}"; do
  [[ -d "$CLONE_DIR/$dir" ]] || fail "Final check failed: $dir/"
done
[[ -f "$CLONE_DIR/.github/workflows/android-arm64-full-build.yml" ]] || fail "Full ARM64 build workflow is missing."
# Verify the actual committed Git LFS pointer and its .gitattributes rule.
# git lfs ls-files can be empty in a clone with smudge disabled, even when the
# committed GitHub LFS pointer is valid. Validate the remote pointer directly.
GRADLE_PATH="gradle/distributions/gradle-9.6.0-bin.zip"
GRADLE_SHA256="bbaeb2fef8710818cf0e261201dab964c572f92b942812df0c3620d62a529a01"
GRADLE_SIZE="140681093"
GRADLE_ATTR="$(git -C "$CLONE_DIR" check-attr filter -- "$GRADLE_PATH")"
[[ "$GRADLE_ATTR" == *": filter: lfs"* ]] || fail "Gradle distribution is not assigned to Git LFS by .gitattributes."
GRADLE_POINTER="$(git -C "$CLONE_DIR" show "FETCH_HEAD:$GRADLE_PATH" 2>/dev/null)" || fail "Gradle LFS pointer is missing from the fetched remote commit."
printf '%s\\n' "$GRADLE_POINTER" | grep -Fqx 'version https://git-lfs.github.com/spec/v1' || fail "Gradle LFS pointer header is invalid."
printf '%s\\n' "$GRADLE_POINTER" | grep -Fqx "oid sha256:$GRADLE_SHA256" || fail "Gradle LFS pointer SHA-256 does not match the official distribution."
printf '%s\\n' "$GRADLE_POINTER" | grep -Fqx "size $GRADLE_SIZE" || fail "Gradle LFS pointer size does not match the official distribution."

info "Verifying the remote tree paths..."
REMOTE_PATHS="$TMP_ROOT/remote-paths.txt"
git -C "$CLONE_DIR" ls-tree -r --name-only FETCH_HEAD > "$REMOTE_PATHS"
for dir in "${REQUIRED_DIRS[@]}"; do
  grep -qE "^${dir}/" "$REMOTE_PATHS" || fail "Remote tree does not contain ${dir}/"
done

# Trigger the full Android build only after all incremental source pushes have
# completed and the complete remote tree has been verified. Intermediate
# pushes deliberately do not trigger the expensive native workflow.
SOURCE_HEAD_BEFORE_MARKER="$(git -C "$CLONE_DIR" rev-parse FETCH_HEAD)"
printf 'verified_source_commit=%s\n' "$SOURCE_HEAD_BEFORE_MARKER" > "$CLONE_DIR/.oagin-source-sync-complete"
git -C "$CLONE_DIR" add -- .oagin-source-sync-complete
git -C "$CLONE_DIR" commit -m "Mark complete OAgin source synchronization"
info "Pushing final synchronization marker (this triggers the ARM64 build workflow)..."
attempt=1
while :; do
  if git -C "$CLONE_DIR" -c http.version=HTTP/1.1 \
      -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=600 \
      push --porcelain origin "HEAD:refs/heads/$BRANCH"; then
    break
  fi
  if (( attempt >= MAX_PUSH_ATTEMPTS )); then
    fail "Could not push the final source-completion marker. Source batches are already uploaded; rerun the script safely."
  fi
  sleep_seconds=$((attempt * 15))
  info "Marker push failed; retrying in ${sleep_seconds} seconds..."
  sleep "$sleep_seconds"
  attempt=$((attempt + 1))
done

git -C "$CLONE_DIR" fetch --no-tags origin "$BRANCH"
LOCAL_HEAD="$(git -C "$CLONE_DIR" rev-parse HEAD)"
REMOTE_HEAD="$(git -C "$CLONE_DIR" rev-parse FETCH_HEAD)"
[[ "$LOCAL_HEAD" == "$REMOTE_HEAD" ]] || fail "Final remote HEAD does not match the completion marker commit."
git -C "$CLONE_DIR" lfs ls-files > "$TMP_ROOT/lfs-files.txt"
info "SUCCESS: source tree synchronized in ${BATCH_NUMBER:-0} incremental batches."
printf 'Repository: https://github.com/%s\nBranch: %s\nFinal commit: %s\n' "$REPO" "$BRANCH" "$REMOTE_HEAD"
printf 'Runtime directories and third_party/: verified in remote tree.\n'
printf 'LFS object list: %s\n' "$TMP_ROOT/lfs-files.txt"
printf 'ARM64 build workflow will start from the final completion marker.\n'
SUCCESS=1
