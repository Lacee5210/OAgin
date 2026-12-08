#!/usr/bin/env sh
set -eu
VERSION="9.6.0"
EXPECTED_SHA256="bbaeb2fef8710818cf0e261201dab964c572f92b942812df0c3620d62a529a01"
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
BASE="${GRADLE_USER_HOME:-$HOME/.gradle}/oagin-gradle-${VERSION}"
DIST="$BASE/gradle-${VERSION}"
BIN="$DIST/bin/gradle"
REPO_ARCHIVE="$SCRIPT_DIR/gradle/distributions/gradle-${VERSION}-bin.zip"
if [ ! -x "$BIN" ]; then
  mkdir -p "$BASE"
  ARCHIVE="$BASE/gradle-${VERSION}-bin.zip"
  if [ -f "$REPO_ARCHIVE" ]; then
    echo "OAgin: using the repository Gradle ${VERSION} distribution..."
    if head -n 1 "$REPO_ARCHIVE" 2>/dev/null | grep -q '^version https://git-lfs.github.com/spec/v1$'; then
      if ! command -v git >/dev/null 2>&1 || ! git -C "$SCRIPT_DIR" lfs version >/dev/null 2>&1; then
        echo "The Gradle archive is a Git LFS pointer. Install git-lfs and authenticate to GitHub, then run: git lfs pull" >&2
        exit 1
      fi
      git -C "$SCRIPT_DIR" lfs pull --include="gradle/distributions/gradle-${VERSION}-bin.zip" --exclude=""
    fi
    cp "$REPO_ARCHIVE" "$ARCHIVE"
  else
    URL="https://github.com/gradle/gradle-distributions/releases/download/v${VERSION}/gradle-${VERSION}-bin.zip"
    echo "OAgin: bundled Gradle not present; downloading the official GitHub release..."
    if command -v curl >/dev/null 2>&1; then
      curl --fail --location --retry 3 "$URL" -o "$ARCHIVE"
    elif command -v wget >/dev/null 2>&1; then
      wget -O "$ARCHIVE" "$URL"
    else
      echo "curl or wget is required to download Gradle." >&2
      exit 1
    fi
  fi
  if command -v sha256sum >/dev/null 2>&1; then
    ACTUAL_SHA256=$(sha256sum "$ARCHIVE" | awk '{print $1}')
  elif command -v shasum >/dev/null 2>&1; then
    ACTUAL_SHA256=$(shasum -a 256 "$ARCHIVE" | awk '{print $1}')
  else
    echo "sha256sum or shasum is required to verify the Gradle distribution." >&2
    exit 1
  fi
  if [ "$ACTUAL_SHA256" != "$EXPECTED_SHA256" ]; then
    echo "Gradle distribution checksum mismatch; refusing to execute it." >&2
    rm -f "$ARCHIVE"
    exit 1
  fi
  if ! command -v unzip >/dev/null 2>&1; then
    echo "unzip is required to extract Gradle." >&2
    exit 1
  fi
  unzip -q -o "$ARCHIVE" -d "$BASE"
  rm -f "$ARCHIVE"
fi
exec "$BIN" "$@"
