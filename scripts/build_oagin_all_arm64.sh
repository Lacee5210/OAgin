#!/usr/bin/env bash
# Run the complete, strict OAgin ARM64 native build + APK packaging pipeline.
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
[[ -n "$SDK" && -d "$SDK" ]] || { echo 'ERROR: set ANDROID_SDK_ROOT.' >&2; exit 2; }

export ANDROID_SDK_ROOT="$SDK"
export ANDROID_HOME="$SDK"
export ANDROID_NDK_R27="${ANDROID_NDK_R27:-$SDK/ndk/27.2.12479018}"
export ANDROID_NDK_OPENJK="${ANDROID_NDK_OPENJK:-$SDK/ndk/28.2.13676358}"
export ANDROID_NDK_XASH="${ANDROID_NDK_XASH:-$SDK/ndk/29.0.14206865}"
export GL4ES_SOURCE_DIR="${GL4ES_SOURCE_DIR:-}"
export XASH3D_SOURCE_DIR="${XASH3D_SOURCE_DIR:-}"

bash "$ROOT/scripts/verify_android_builder_env.sh"

fail() { echo "ERROR: $*" >&2; exit 2; }
[[ -n "${OAGIN_GZDOOM_COMMIT:-}" && "${OAGIN_GZDOOM_COMMIT}" =~ ^[0-9a-fA-F]{40}$ ]] || \
  fail 'Set OAGIN_GZDOOM_COMMIT to the reviewed 40-character GZDoom Android-port commit.'
[[ -n "$XASH3D_SOURCE_DIR" && -d "$XASH3D_SOURCE_DIR/.git" ]] || \
  fail 'XASH3D_SOURCE_DIR must point to a full recursive Xash3D FWGS Git checkout (a ZIP snapshot is insufficient).'

# Reuse OpenJK's audited, immutable GL4ES dependency lock. Bootstrap also
# downloads the pinned SDL2 source used by the OpenJK module.
bash "$ROOT/scripts/bootstrap_openjk_android_dependencies.sh"
GL4ES_SOURCE_DIR="$ROOT/openjk-runtime/src/main/jni/gl4es"
GL4ES_EXPECTED_COMMIT="$(python3 - "$ROOT/openjk-runtime/src/main/assets/openjk/native-dependencies.json" <<'PYLOCK'
import json, pathlib, re, sys
lock = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8'))
commit = lock.get('gl4es', {}).get('commit', '')
if not isinstance(commit, str) or re.fullmatch(r'[0-9a-f]{40}', commit) is None:
    raise SystemExit('Invalid GL4ES commit in OpenJK native dependency lock.')
print(commit)
PYLOCK
)"
actual_gl4es="$(git -C "$GL4ES_SOURCE_DIR" rev-parse HEAD)"
[[ "${actual_gl4es,,}" == "${GL4ES_EXPECTED_COMMIT,,}" ]] || \
  fail "GL4ES checkout is at $actual_gl4es, expected locked commit $GL4ES_EXPECTED_COMMIT."
export GL4ES_SOURCE_DIR GL4ES_EXPECTED_COMMIT

export ANDROID_NDK_HOME="$ANDROID_NDK_OPENJK"
export ANDROID_NDK_ROOT="$ANDROID_NDK_OPENJK"
export PATH="$SDK/platform-tools:$SDK/build-tools/36.0.0:$SDK/cmdline-tools/latest/bin:$PATH"

cd "$ROOT"
exec bash scripts/build_all_arm64_runtimes.sh
