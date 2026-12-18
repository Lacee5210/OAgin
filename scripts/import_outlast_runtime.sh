#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMMIT="${OAGIN_OUTLAST_COMMIT:-92f2795cac9b265b83dd58441b2623380ec7436d}"
REPOSITORY="https://github.com/zwaetschge/outlast-android.git"
SOURCE="${OAGIN_OUTLAST_SOURCE:-$ROOT/.cache/outlast-upstream}"
CACHE="${OAGIN_OUTLAST_DOWNLOAD_CACHE:-$ROOT/.cache/outlast-downloads}"
SDL_URL="https://github.com/libsdl-org/SDL/releases/download/release-2.32.10/SDL2-2.32.10.tar.gz"
SDL_SHA256="5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165"
SDL_ARCHIVE="$CACHE/SDL2-2.32.10.tar.gz"
SDL_DEST="$SOURCE/third_party/SDL2-2.32.10-src"

fail() { echo "ERROR: $*" >&2; exit 2; }
[[ "$COMMIT" == "92f2795cac9b265b83dd58441b2623380ec7436d" ]] || fail "Outlast commit is locked; update the source lock and review before changing it."
command -v git >/dev/null 2>&1 || fail "git is required."
command -v curl >/dev/null 2>&1 || fail "curl is required."
command -v sha256sum >/dev/null 2>&1 || fail "sha256sum is required."
command -v tar >/dev/null 2>&1 || fail "tar is required."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."

mkdir -p "$(dirname "$SOURCE")" "$CACHE"
if [[ ! -d "$SOURCE/.git" ]]; then
  # mktemp creates an empty, run-unique directory. Remove only that empty
  # placeholder so git clone can create the checkout at the reserved path.
  if [[ -d "$SOURCE" && -z "$(find "$SOURCE" -mindepth 1 -maxdepth 1 -print -quit)" ]]; then
    rmdir "$SOURCE"
  fi
  [[ ! -e "$SOURCE" ]] || fail "Outlast source path exists but is not a Git checkout: $SOURCE"
  git clone --filter=blob:none --no-checkout "$REPOSITORY" "$SOURCE"
fi
git -C "$SOURCE" fetch --depth 1 origin "$COMMIT"
git -C "$SOURCE" checkout --detach FETCH_HEAD
git -C "$SOURCE" reset --hard "$COMMIT"
ACTUAL="$(git -C "$SOURCE" rev-parse HEAD)"
[[ "$ACTUAL" == "$COMMIT" ]] || fail "Pinned Outlast checkout mismatch: $ACTUAL"

if [[ -f "$SDL_ARCHIVE" ]]; then
  if ! echo "$SDL_SHA256  $SDL_ARCHIVE" | sha256sum -c - >/dev/null 2>&1; then rm -f "$SDL_ARCHIVE"; fi
fi
if [[ ! -f "$SDL_ARCHIVE" ]]; then
  curl --fail --location --retry 3 --retry-all-errors "$SDL_URL" --output "$SDL_ARCHIVE"
fi
echo "$SDL_SHA256  $SDL_ARCHIVE" | sha256sum -c -

EXTRACT="$(mktemp -d "$CACHE/sdl-extract.XXXXXX")"
cleanup() { rm -rf "$EXTRACT"; }
trap cleanup EXIT
tar -xzf "$SDL_ARCHIVE" -C "$EXTRACT"
SDL_ROOT=""
while IFS= read -r candidate; do
  if [[ -f "$candidate/CMakeLists.txt" && -f "$candidate/include/SDL.h" && -f "$candidate/LICENSE.txt" ]]; then
    SDL_ROOT="$candidate"
    break
  fi
done < <(find "$EXTRACT" -mindepth 1 -maxdepth 3 -type d -print | sort)
[[ -n "$SDL_ROOT" ]] || fail "Verified SDL archive layout changed; expected CMakeLists.txt, include/SDL.h and LICENSE.txt."
mkdir -p "$SOURCE/third_party"
case "$(realpath -m "$SDL_DEST")" in
  "$SOURCE"/third_party/SDL2-2.32.10-src) ;;
  *) fail "Refusing to replace an SDL path outside the pinned Outlast checkout." ;;
esac
rm -rf "$SDL_DEST"
mv "$SDL_ROOT" "$SDL_DEST"

python3 "$ROOT/tools/prepare_outlast_source.py" --source-root "$SOURCE" --repo-root "$ROOT"

ASSETS="$ROOT/outlast-runtime/src/main/assets/outlast/licenses"
mkdir -p "$ASSETS"
install -m 0644 "$SOURCE/LICENSE" "$ASSETS/Outlast-MIT-LICENSE.txt"
install -m 0644 "$SDL_DEST/LICENSE.txt" "$ASSETS/SDL2-2.32.10-zlib-LICENSE.txt"
APK_LICENSES="$ROOT/outlast-runtime/src/main/assets/licenses"
mkdir -p "$APK_LICENSES"
install -m 0644 "$SDL_DEST/LICENSE.txt" "$APK_LICENSES/SDL2-2.32.10-zlib-LICENSE.txt"
install -m 0644 "$SOURCE/jit/Cargo.lock" "$ASSETS/outlast-jit-Cargo.lock"

# Copy only the pinned SDL Android Java host into the OAgin runtime module.
# The upstream Launcher.java and GameImporter.java are intentionally excluded;
# OAgin owns game-library UI, private staging and profile lifecycle.
SDL_JAVA_SOURCE="$SOURCE/android/app/src/main/java/com/oagin/outlast/sdl"
SDL_JAVA_DEST="$ROOT/outlast-runtime/src/main/java/com/oagin/outlast/sdl"
[[ -d "$SDL_JAVA_SOURCE" ]] || fail "Relocated SDL Java package is missing: $SDL_JAVA_SOURCE"
[[ -f "$SDL_JAVA_SOURCE/SDLActivity.java" && -f "$SDL_JAVA_SOURCE/SDL.java" ]] || fail "Relocated SDL Java host is incomplete."
rm -rf "$SDL_JAVA_DEST"
mkdir -p "$SDL_JAVA_DEST"
while IFS= read -r -d "" source_file; do
  relative="${source_file#"$SDL_JAVA_SOURCE/"}"
  destination="$SDL_JAVA_DEST/$relative"
  mkdir -p "$(dirname "$destination")"
  install -m 0644 "$source_file" "$destination"
done < <(find "$SDL_JAVA_SOURCE" -type f -name "*.java" -print0 | sort -z)
test -s "$SDL_JAVA_DEST/SDLActivity.java"
echo "PASS: imported only the relocated SDL Java host; the upstream launcher/importer are excluded."
python3 - "$ROOT/outlast-runtime/src/main/assets/outlast/oagin-outlast-runtime.json" "$SOURCE" "$SDL_ARCHIVE" <<'PY'
import hashlib, json, pathlib, subprocess, sys
manifest_path, source, sdl_archive = map(pathlib.Path, sys.argv[1:])
data = json.loads(manifest_path.read_text(encoding="utf-8"))
source_commit = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
data["sourceTreeImported"] = True
data["sourceImportedCommit"] = source_commit
data["offlineRuntimeSecurityReviewRequired"] = True
data["oaginNetworkPolicyCompiledOut"] = True
data["nativeBuildCompleted"] = False
data["native16kAligned"] = False
data["nativeLibrariesPackaged"] = []
data["nativeLibrarySha256"] = {}
data["upstreamSdlSource"]["sha256"] = hashlib.sha256(sdl_archive.read_bytes()).hexdigest()
manifest_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
print("PASS: Outlast source commit, SDL archive and offline JNI namespace preparation verified.")
PY

echo "Outlast source prepared at: $SOURCE"
echo "Source commit: $ACTUAL"
echo "SDL2 SHA-256: $SDL_SHA256"
