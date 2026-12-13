#!/usr/bin/env bash
# Install/import the exact Android SDK packages required by OAgin's ARM64 builders.
# The NDK revisions are intentionally pinned per engine; NDK r30 is not substituted.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SDK_ROOT="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-$HOME/Android/Sdk}}"
ARCHIVE_DIR="${OAGIN_ANDROID_SDK_ARCHIVES:-$ROOT/android-sdk-archives}"
DRY_RUN=0

usage() {
  cat <<USAGE
Usage: $0 [--sdk-root PATH] [--archives PATH] [--dry-run]

--sdk-root PATH  Android SDK destination (default: ANDROID_SDK_ROOT, ANDROID_HOME,
                 or ~/Android/Sdk)
--archives PATH  Directory containing the uploaded Google SDK ZIP files
                 (default: ./android-sdk-archives beside the OAgin source)
--dry-run        Print planned package installs without extracting or downloading

The script imports these uploaded archives when the matching SDK package is absent:
  commandlinetools-linux-15859902_latest.zip
  platform-tools-latest-linux.zip
  platform-36_r02.zip
  build-tools_r36_linux.zip
It then uses sdkmanager to install the remaining pinned packages.
USAGE
}

while (($#)); do
  case "$1" in
    --sdk-root) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; SDK_ROOT="$2"; shift 2 ;;
    --archives) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; ARCHIVE_DIR="$2"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

need_cmd() { command -v "$1" >/dev/null 2>&1 || { echo "ERROR: required host command is missing: $1" >&2; exit 2; }; }
for cmd in unzip java python3; do need_cmd "$cmd"; done

archive() { printf '%s/%s' "$ARCHIVE_DIR" "$1"; }
extract_zip() {
  local file="$1" destination="$2"
  [[ -s "$file" ]] || { echo "ERROR: required archive not found: $file" >&2; exit 2; }
  mkdir -p "$destination"
  unzip -q -o "$file" -d "$destination"
}

if (( DRY_RUN )); then
  cat <<PLAN
SDK root: $SDK_ROOT
Archive directory: $ARCHIVE_DIR
Uploaded archives to import if needed:
  commandlinetools-linux-15859902_latest.zip
  platform-tools-latest-linux.zip
  platform-36_r02.zip
  build-tools_r36_linux.zip
sdkmanager packages to install:
  platforms;android-35
  platforms;android-36
  build-tools;36.0.0
  platform-tools
  cmake;3.22.1
  ndk;27.2.12479018
  ndk;28.2.13676358
  ndk;29.0.14206865 (Xash3D upstream)
No files were changed (--dry-run).
PLAN
  exit 0
fi

mkdir -p "$SDK_ROOT/cmdline-tools/latest" "$SDK_ROOT/platforms" "$SDK_ROOT/build-tools"
SDKMANAGER="$SDK_ROOT/cmdline-tools/latest/bin/sdkmanager"

if [[ ! -x "$SDKMANAGER" ]]; then
  CMDLINE_ARCHIVE="$(archive commandlinetools-linux-15859902_latest.zip)"
  [[ -s "$CMDLINE_ARCHIVE" ]] || {
    echo "ERROR: sdkmanager is missing and the uploaded command-line-tools ZIP was not found." >&2
    echo "Place commandlinetools-linux-15859902_latest.zip in $ARCHIVE_DIR or install it manually." >&2
    exit 2
  }
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  extract_zip "$CMDLINE_ARCHIVE" "$TMP"
  [[ -d "$TMP/cmdline-tools" ]] || { echo "ERROR: unexpected command-line-tools ZIP layout." >&2; exit 2; }
  cp -a "$TMP/cmdline-tools/." "$SDK_ROOT/cmdline-tools/latest/"
  rm -rf "$TMP"
  trap - EXIT
fi

# Import the four user-provided archives without asking sdkmanager to fetch them again.
if [[ ! -x "$SDK_ROOT/platform-tools/adb" && -s "$(archive platform-tools-latest-linux.zip)" ]]; then
  extract_zip "$(archive platform-tools-latest-linux.zip)" "$SDK_ROOT"
fi
if [[ ! -s "$SDK_ROOT/platforms/android-36/android.jar" && -s "$(archive platform-36_r02.zip)" ]]; then
  extract_zip "$(archive platform-36_r02.zip)" "$SDK_ROOT/platforms"
fi
if [[ ! -x "$SDK_ROOT/build-tools/36.0.0/zipalign" && -s "$(archive build-tools_r36_linux.zip)" ]]; then
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  extract_zip "$(archive build-tools_r36_linux.zip)" "$TMP"
  [[ -d "$TMP/android-16" ]] || { echo "ERROR: unexpected Build-Tools ZIP layout (android-16 directory missing)." >&2; exit 2; }
  mkdir -p "$SDK_ROOT/build-tools/36.0.0"
  cp -a "$TMP/android-16/." "$SDK_ROOT/build-tools/36.0.0/"
  rm -rf "$TMP"
  trap - EXIT
fi

# sdkmanager in recent command-line tools may inherit empty proxy variables from
# containerized shells; remove only empty proxy variables while preserving real ones.
for var in HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy; do
  if [[ -v "$var" && -z "${!var}" ]]; then unset "$var"; fi
done

"$SDKMANAGER" --sdk_root="$SDK_ROOT" --licenses
"$SDKMANAGER" --sdk_root="$SDK_ROOT" --install \
  'platforms;android-35' \
  'platforms;android-36' \
  'build-tools;36.0.0' \
  'platform-tools' \
  'cmake;3.22.1' \
  'ndk;27.2.12479018' \
  'ndk;28.2.13676358' \
  'ndk;29.0.14206865' \
  'ndk;30.0.16248370'

ANDROID_SDK_ROOT="$SDK_ROOT" ANDROID_HOME="$SDK_ROOT" \
  bash "$ROOT/scripts/verify_android_builder_env.sh"

echo
echo "PASS: Android SDK packages are installed and verified at $SDK_ROOT."
echo "Next: source the environment file described in docs/ANDROID_BUILDER_LINUX.md."
