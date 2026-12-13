#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE="${XASH3D_SOURCE_DIR:-}"
if [[ -z "$SOURCE" ]]; then
  echo "Set XASH3D_SOURCE_DIR to a full recursive Xash3D FWGS Git checkout." >&2
  exit 2
fi
SOURCE="$(cd "$SOURCE" && pwd)"
fail() { echo "Xash3D source check failed: $*" >&2; exit 1; }

[[ -d "$SOURCE/.git" || -f "$SOURCE/.git" ]] || fail "not a Git working tree; the supplied ZIP snapshot is not sufficient"
git -C "$SOURCE" rev-parse --is-inside-work-tree >/dev/null 2>&1 || fail "Git metadata unavailable"
COMMIT="$(git -C "$SOURCE" rev-parse HEAD)"
[[ "$COMMIT" =~ ^[0-9a-f]{40}$ ]] || fail "could not resolve a full 40-character commit"
# Tracked edits would make the recorded commit differ from the source actually built.
# Untracked configure/build outputs are allowed; tracked and staged modifications are not.
git -C "$SOURCE" diff --quiet HEAD -- || fail "upstream working tree contains tracked modifications"
git -C "$SOURCE" diff --cached --quiet || fail "upstream index contains staged modifications"
git -C "$SOURCE" submodule foreach --quiet --recursive \
  'git diff --quiet HEAD -- && git diff --cached --quiet' \
  || fail "one or more recursive submodules contain tracked modifications"

for path in \
  android/app/build.gradle.kts \
  android/app/src/main/AndroidManifest.xml \
  android/app/src/main/java/su/xash/engine/XashActivity.java \
  android/gradlew \
  android/gradle/libs.versions.toml \
  scripts/configure-ninja.py \
  wscript \
  .gitmodules; do
  [[ -f "$SOURCE/$path" ]] || fail "required upstream file is missing: $path"
done

SUBMODULE_STATUS="$(git -C "$SOURCE" submodule status --recursive 2>&1)" || fail "git submodule status failed"
# '+' or 'U' indicates a submodule at an unexpected revision or a merge conflict.
# Some upstream optional submodules deliberately use update=none; do not reject those
# merely for being absent. The Android-required submodule paths below are checked strictly.
if printf '%s\n' "$SUBMODULE_STATUS" | grep -Eq '^[+U]'; then
  printf '%s\n' "$SUBMODULE_STATUS" >&2
  fail "one or more recursive submodules are modified or conflicted; restore the recorded gitlink revisions"
fi

for path in \
  3rdparty/mainui \
  3rdparty/extras/xash-extras \
  3rdparty/nanogl \
  3rdparty/gl4es/gl4es; do
  REQUIRED_STATUS="$(git -C "$SOURCE" submodule status --recursive -- "$path" 2>&1)" || fail "could not inspect required submodule: $path"
  [[ -n "$REQUIRED_STATUS" ]] || fail "required submodule is not declared: $path"
  if printf '%s\n' "$REQUIRED_STATUS" | grep -Eq '^[-+U]'; then
    printf '%s\n' "$REQUIRED_STATUS" >&2
    fail "required submodule is not initialized at its recorded revision: $path"
  fi
  [[ -d "$SOURCE/$path" ]] || fail "required submodule directory is missing: $path"
  [[ -n "$(find "$SOURCE/$path" -mindepth 1 -maxdepth 1 -print -quit)" ]] || fail "required submodule is empty: $path"
done

NDK_VERSION="$(sed -n 's/^[[:space:]]*ndkVersion[[:space:]]*=[[:space:]]*"\([^"]*\)".*/\1/p' "$SOURCE/android/app/build.gradle.kts" | head -n1)"
[[ -n "$NDK_VERSION" ]] || fail "upstream Android app does not declare an NDK version"

printf 'Xash3D source verification passed.\n'
printf 'Repository: %s\nCommit: %s\nRequired NDK: %s\n' "$SOURCE" "$COMMIT" "$NDK_VERSION"
printf 'Required Android submodules: initialized at recorded gitlinks (mainui, extras, nanogl and gl4es)\n'
