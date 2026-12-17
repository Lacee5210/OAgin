#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CARGO_HOME="${CARGO_HOME:-$HOME/.cargo}"
export PATH="$CARGO_HOME/bin:$PATH"
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}"
JOBS="${OAGIN_BUILD_JOBS:-2}"
if [[ -n "${OAGIN_OUTLAST_SOURCE:-}" ]]; then
  SOURCE="$OAGIN_OUTLAST_SOURCE"
else
  SOURCE_BASE="${RUNNER_TEMP:-$ROOT/.cache}"
  mkdir -p "$SOURCE_BASE"
  SOURCE="$(mktemp -d "$SOURCE_BASE/outlast-upstream.XXXXXX")"
fi
LIBDIR="$ROOT/outlast-runtime/src/main/jniLibs/arm64-v8a"
MANIFEST="$ROOT/outlast-runtime/src/main/assets/outlast/oagin-outlast-runtime.json"
EXPECTED_NDK="27.3.13750724"

fail() { echo "ERROR: $*" >&2; exit 2; }
[[ -n "$SDK" && -d "$SDK" ]] || fail "ANDROID_SDK_ROOT must point to the installed Android SDK."
[[ -n "$NDK" && -f "$NDK/source.properties" ]] || fail "ANDROID_NDK_HOME must point to the installed Android NDK."
ACTUAL_NDK="$(sed -n 's/^Pkg.Revision[[:space:]]*=[[:space:]]*//p' "$NDK/source.properties" | head -n1)"
[[ "$ACTUAL_NDK" == "$EXPECTED_NDK" ]] || fail "Outlast requires NDK $EXPECTED_NDK; found ${ACTUAL_NDK:-unknown}."
command -v cargo >/dev/null 2>&1 || fail "Rust cargo is required."
command -v rustup >/dev/null 2>&1 || fail "rustup is required."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."
command -v git >/dev/null 2>&1 || fail "Git is required."
CMAKE="$SDK/cmake/3.31.6/bin/cmake"
NINJA="$SDK/cmake/3.31.6/bin/ninja"
[[ -x "$CMAKE" && -x "$NINJA" ]] || fail "Android SDK CMake 3.31.6 and Ninja are required."

source "$ROOT/scripts/android_ndk_host.sh"
oagin_ndk_init "$NDK" || fail "Could not initialize NDK host tools."
export ANDROID_HOME="$SDK" ANDROID_SDK_ROOT="$SDK" ANDROID_NDK_HOME="$NDK" ANDROID_NDK_ROOT="$NDK"
export ANDROID_SDK="$SDK" OAGIN_BUILD_JOBS="$JOBS" JOBS="$JOBS"
export CMAKE="$CMAKE" NINJA="$NINJA"

RUST_LINKER="$OAGIN_NDK_BIN/aarch64-linux-android29-clang$OAGIN_NDK_EXE_SUFFIX"
RUST_AR="$OAGIN_NDK_BIN/llvm-ar$OAGIN_NDK_EXE_SUFFIX"
[[ -x "$RUST_LINKER" && -x "$RUST_AR" ]] || fail "Android ARM64 NDK linker/archiver is missing from $OAGIN_NDK_BIN."
export CARGO_TARGET_AARCH64_LINUX_ANDROID_LINKER="$RUST_LINKER"
export CC_aarch64_linux_android="$RUST_LINKER"
export AR_aarch64_linux_android="$RUST_AR"

# Invalidate only Outlast outputs before a new build. Other engine artifacts are untouched.
python3 - "$MANIFEST" <<'PY'
import json, pathlib, sys
p = pathlib.Path(sys.argv[1])
m = json.loads(p.read_text(encoding="utf-8"))
m["runtimeState"] = "source-prepared"
m["nativeBuildCompleted"] = False
m["nativeBuildAbi"] = ""
m["nativeBuildNdkVersion"] = ""
m["native16kAligned"] = False
m["nativeLibrariesPackaged"] = []
m["nativeLibrarySha256"] = {}
p.write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
PY
rm -rf "$LIBDIR"
mkdir -p "$LIBDIR"

echo "==> [1/4] Import pinned Outlast source and checksum-verified SDL2 2.32.10"
OAGIN_OUTLAST_SOURCE="$SOURCE" bash "$ROOT/scripts/import_outlast_runtime.sh"
# The import must clone into an empty reserved directory. Create build outputs only after checkout.
rm -rf "$SOURCE/android/app/src/main/jniLibs/arm64-v8a"
mkdir -p "$SOURCE/android/app/src/main/jniLibs/arm64-v8a"
rustup target add aarch64-linux-android

echo "==> [2/4] Build only the Outlast Cranelift ARM64 static JIT"
( cd "$SOURCE/jit" && cargo build --locked --release --target aarch64-linux-android --lib )
[[ -s "$SOURCE/jit/target/aarch64-linux-android/release/liboljit.a" ]] || fail "Cranelift did not produce liboljit.a."

echo "==> [3/4] Build only Outlast libmain.so + libSDL2.so"
OAGIN_OUTLAST_SOURCE="$SOURCE" ANDROID_SDK="$SDK" ANDROID_NDK_HOME="$NDK" \
  OAGIN_NDK_BIN="$OAGIN_NDK_BIN" OAGIN_NDK_EXE_SUFFIX="$OAGIN_NDK_EXE_SUFFIX" JOBS="$JOBS" \
  bash "$SOURCE/tools/build_android_so.sh"
UPSTREAM_LIBS="$SOURCE/android/app/src/main/jniLibs/arm64-v8a"
[[ -s "$UPSTREAM_LIBS/libmain.so" && -s "$UPSTREAM_LIBS/libSDL2.so" ]] || fail "Outlast ARM64 shared-library outputs are incomplete."
install -m 0644 "$UPSTREAM_LIBS/libmain.so" "$LIBDIR/libmain.so"
install -m 0644 "$UPSTREAM_LIBS/libSDL2.so" "$LIBDIR/libSDL2.so"

echo "==> [4/4] Verify Outlast ARM64 inventory, JNI namespace, offline policy and 16 KB ELF alignment"
python3 "$ROOT/scripts/verify_outlast_native.py" --directory "$LIBDIR" --readelf "$OAGIN_NDK_READELF" --manifest "$MANIFEST"

echo "PASS: isolated Outlast ARM64 native bundle built without invoking any other engine compiler."
sha256sum "$LIBDIR"/*.so
ls -lh "$LIBDIR"
