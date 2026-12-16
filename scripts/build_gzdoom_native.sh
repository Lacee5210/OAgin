#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE="${OAGIN_GZDOOM_SOURCE:-$ROOT/third_party/GZDoom-Android-2026}"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"

if [[ ! -d "$SOURCE/.git" ]]; then
  echo "ERROR: Upstream source is not imported. Run scripts/import_gzdoom_runtime.sh first." >&2
  exit 2
fi
if [[ -z "$NDK" || ! -d "$NDK" ]]; then
  echo "ERROR: Set ANDROID_NDK_HOME to Android NDK r27 (or ANDROID_NDK_ROOT)." >&2
  exit 3
fi
if [[ ! -x "$SOURCE/build_native.sh" ]]; then
  echo "ERROR: Upstream build_native.sh is missing or not executable." >&2
  exit 4
fi
NDK_REVISION="$(awk -F= '/^Pkg.Revision[[:space:]]*=/ { gsub(/[[:space:]]/, "", $2); print $2; exit }' "$NDK/source.properties" 2>/dev/null || true)"
if [[ "$NDK_REVISION" != 27.* ]]; then
  echo "ERROR: This upstream build is pinned to NDK r27; detected '${NDK_REVISION:-unknown}' at $NDK." >&2
  exit 5
fi

MANIFEST="$ROOT/gzdoom-runtime/src/main/assets/oagin-gzdoom-runtime.json"
if [[ -s "$MANIFEST" ]]; then
  python3 - "$MANIFEST" <<'PYINVALIDATE'
import json, pathlib, sys
p = pathlib.Path(sys.argv[1]); data = json.loads(p.read_text())
data["nativeBuildCompleted"] = False
data["native16kAligned"] = False
data["nativeBuildAbi"] = ""
data["nativeLibrariesPackaged"] = []
data["androidApi29Verified"] = False
p.write_text(json.dumps(data, indent=2) + "\n")
PYINVALIDATE
fi

bash "$ROOT/scripts/prepare_gzdoom_native_build.sh"

# The importer relocates SDL Java/JNI classes into the OAgin namespace in
# gzdoom-runtime/src/main/jni. The upstream build_native.sh compiles from
# third_party/GZDoom-Android-2026/doom/src/main/jni instead. Previously those
# trees diverged: Java was relocated, but the compiled libGZDM.so still contained
# FindClass/JNI references to org.libsdl.app2012. Compile the exact relocated
# JNI tree that is packaged by OAgin, while preserving the original upstream
# checkout and the NDK r27 16 KB Application.mk setting.
UPSTREAM_JNI="$SOURCE/doom/src/main/jni"
RELOCATED_JNI="$ROOT/gzdoom-runtime/src/main/jni"
if [[ ! -d "$UPSTREAM_JNI" || ! -d "$RELOCATED_JNI" || ! -s "$UPSTREAM_JNI/Application.mk" ]]; then
  echo "ERROR: upstream or relocated GZDoom JNI source tree is missing." >&2
  exit 6
fi
JNI_SWAP="$(mktemp -d)"
ORIGINAL_JNI_MOVED=false
restore_upstream_jni() {
  if [[ "$ORIGINAL_JNI_MOVED" == "true" ]]; then
    rm -rf "$UPSTREAM_JNI"
    mv "$JNI_SWAP/original-jni" "$UPSTREAM_JNI"
  fi
  rm -rf "$JNI_SWAP"
}
trap restore_upstream_jni EXIT

# Keep the already-patched Application.mk from prepare_gzdoom_native_build.sh.
cp -p "$UPSTREAM_JNI/Application.mk" "$JNI_SWAP/Application.mk"
mkdir -p "$JNI_SWAP/relocated-jni"
cp -a "$RELOCATED_JNI/." "$JNI_SWAP/relocated-jni/"
cp -p "$JNI_SWAP/Application.mk" "$JNI_SWAP/relocated-jni/Application.mk"

python3 - "$JNI_SWAP/relocated-jni" <<'PYSDL_SOURCE'
from pathlib import Path
import sys

root = Path(sys.argv[1])
extensions = {
    ".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".hxx",
    ".m", ".mm", ".mk", ".cmake", ".txt",
}
legacy = (
    "org.libsdl.app",
    "org/libsdl/app",
    "Java_org_libsdl_app",
    "org_libsdl_app",
)
leftovers = []
for path in sorted(root.rglob("*")):
    if not path.is_file() or path.suffix.lower() not in extensions:
        continue
    text = path.read_text(encoding="utf-8", errors="replace")
    if any(token in text for token in legacy):
        leftovers.append(str(path.relative_to(root)))
if leftovers:
    raise SystemExit(
        "Unrelocated SDL Java/JNI namespace remains in the native build source: "
        + ", ".join(leftovers[:20])
    )
print("PASS: native GZDoom source uses only the relocated OAgin SDL namespace.")
PYSDL_SOURCE

mv "$UPSTREAM_JNI" "$JNI_SWAP/original-jni"
ORIGINAL_JNI_MOVED=true
mv "$JNI_SWAP/relocated-jni" "$UPSTREAM_JNI"

UPSTREAM_LIBS="$SOURCE/doom/src/main/libs"
DEST="$ROOT/gzdoom-runtime/src/main/jniLibs"
# Delete stale products before invoking upstream build so a failed or incomplete build
# cannot accidentally pass verification using libraries from an older commit/build.
rm -rf "$UPSTREAM_LIBS/arm64-v8a" "$DEST"
export ANDROID_NDK_HOME="$NDK"
export ANDROID_NDK_ROOT="$NDK"
echo "Building GZDoom from OAgin-relocated SDL/JNI sources."
( cd "$SOURCE" && ./build_native.sh )

if [[ ! -d "$UPSTREAM_LIBS/arm64-v8a" ]]; then
  echo "ERROR: Native build did not produce doom/src/main/libs/arm64-v8a." >&2
  exit 5
fi
rm -rf "$DEST"
mkdir -p "$DEST/arm64-v8a"
cp -a "$UPSTREAM_LIBS/arm64-v8a/." "$DEST/arm64-v8a/"
python3 "$ROOT/tools/namespace_sdl_elf.py" "$DEST/arm64-v8a" --alias libGZDM.so
bash "$ROOT/scripts/verify_gzdoom_runtime.sh"

MANIFEST="$ROOT/gzdoom-runtime/src/main/assets/oagin-gzdoom-runtime.json"
if [[ -f "$MANIFEST" ]]; then
  python3 - "$MANIFEST" <<'PY'
import json, pathlib, sys
p = pathlib.Path(sys.argv[1])
data = json.loads(p.read_text())
data["nativeBuildCompleted"] = True
data["nativeBuildAbi"] = "arm64-v8a"
data["nativeBuildMethod"] = "oagin-ndk-r27"
p.write_text(json.dumps(data, indent=2) + "\n")
PY
fi

echo "GZDoom Android native libraries copied and structurally verified. The original upstream JNI checkout was restored. APK/device testing is still required."
