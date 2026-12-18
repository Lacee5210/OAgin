#!/usr/bin/env bash
# Build only the PC NFS Most Wanted ARM64 runtime. Never builds the original-Xbox port.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "$BASH_SOURCE")/.." && pwd)"
RUNNER_ROOT="$(printenv RUNNER_WORKSPACE || true)"; [[ -n "$RUNNER_ROOT" ]] || RUNNER_ROOT="$HOME"
CACHE_ROOT="$(printenv OAGIN_PRIVATE_ENGINE_CACHE_ROOT || true)"; [[ -n "$CACHE_ROOT" ]] || CACHE_ROOT="$RUNNER_ROOT/oagin-private-engine-cache"
INPUT_ROOT="$(printenv OAGIN_NFSMW_PC_INPUT_DIR || true)"; [[ -n "$INPUT_ROOT" ]] || INPUT_ROOT="$RUNNER_ROOT/oagin-private-game-data/nfsmw-pc"
D3DX_INPUT="$(printenv OAGIN_NFSMW_PC_D3DX_DLL || true)"; [[ -n "$D3DX_INPUT" ]] || D3DX_INPUT="$INPUT_ROOT/d3dx9_26.dll"
PC_COMMIT="df00a1abce60b791db8209984b44007905cd6d2a"
NFSU2_COMMIT="71d6c7f8ce08b7797ad09ab1071a3b6073756bc6"
PCRECOMP_BASE="35548b8d0fd8aa853da67edcf7cd6134f6b9cdc7"
DXVK_COMMIT="c8dc91fabd00cac11d697ccf07426e798393cd40"
PC_EXE_SHA256="80774c2e5d619b4f120b48d4462896fd504c263399d203a238769cffde1d253c"
NDK_VERSION="28.2.13676358"
SDK="$(printenv ANDROID_SDK_ROOT || true)"; [[ -n "$SDK" ]] || SDK="$(printenv ANDROID_HOME || true)"
NDK="$(printenv ANDROID_NDK_HOME || true)"; [[ -n "$NDK" ]] || NDK="$(printenv ANDROID_NDK_ROOT || true)"
[[ -n "$NDK" ]] || NDK="$SDK/ndk/$NDK_VERSION"

CACHE="$CACHE_ROOT/nfsmw-pc"
PC_SOURCE="$CACHE/nfsmwpc-recompiled"
PCRECOMP="$CACHE/pcrecomp"
NFSU2="$CACHE/nfsu2-recompiled"
DXVK_SOURCE="$CACHE/dxvk-native"
DXVK_PREPARED="$NFSU2/build/dxvk-source"
WORK="$CACHE/work"
BUILD="$CACHE/cmake-build-arm64"
LIBS="$CACHE/native-libs/arm64-v8a"
MANIFEST="$CACHE/oagin-nfsmw-pc-runtime.json"
PACKAGE_ROOT="$CACHE/core-package"
PRIVATE_ARCHIVE="$CACHE/OAgin-ARM64-nfsmw-pc-private.tar.gz"
PRIVATE_CHECKSUM="$PRIVATE_ARCHIVE.sha256"
VENV="$CACHE/venv"
PATCH_MARKER="$PCRECOMP/.oagin-pcrecomp-patches-0001-0014"

fail() { echo "ERROR: $*" >&2; exit 2; }
[[ -d "$SDK" ]] || fail "Android SDK is missing. Set ANDROID_SDK_ROOT."
[[ -f "$NDK/source.properties" ]] || fail "Android NDK r28c is missing: $NDK"
source "$ROOT/scripts/android_ndk_host.sh"
oagin_ndk_init "$NDK" || fail "Could not initialize the selected NDK host tools."
READELF="$OAGIN_NDK_READELF"
for tool in git cmake ninja java python3 sha256sum; do
  command -v "$tool" >/dev/null 2>&1 || fail "Required tool is missing: $tool"
done
for tool in glslangValidator spirv-val; do
  command -v "$tool" >/dev/null 2>&1 || fail "PC DXVK build requires $tool (glslang-tools and spirv-tools)."
done

find_case_insensitive() {
  local base="$1" wanted="$2"
  find "$base" -maxdepth 3 -type f -iname "$wanted" -print -quit 2>/dev/null || true
}
SPEED_EXE="$(printenv OAGIN_NFSMW_PC_SPEED_EXE || true)"; [[ -n "$SPEED_EXE" ]] || SPEED_EXE="$(find_case_insensitive "$INPUT_ROOT" speed.exe)"
SERVER_DLL="$(printenv OAGIN_NFSMW_PC_SERVER_DLL || true)"; [[ -n "$SERVER_DLL" ]] || SERVER_DLL="$(find_case_insensitive "$INPUT_ROOT" server.dll)"
[[ -n "$SPEED_EXE" && -f "$SPEED_EXE" ]] || fail "PC Speed.exe is missing under $INPUT_ROOT."
[[ -n "$SERVER_DLL" && -f "$SERVER_DLL" ]] || fail "PC server.dll is missing under $INPUT_ROOT."
[[ -f "$D3DX_INPUT" ]] || D3DX_INPUT="$(find_case_insensitive "$INPUT_ROOT" d3dx9_26.dll)"
[[ -n "$D3DX_INPUT" && -f "$D3DX_INPUT" ]] || fail "d3dx9_26.dll is missing; place it in the game input folder or set OAGIN_NFSMW_PC_D3DX_DLL."
ACTUAL_EXE_SHA="$(sha256sum "$SPEED_EXE" | awk '{print tolower($1)}')"
[[ "$ACTUAL_EXE_SHA" == "$PC_EXE_SHA256" ]] || fail "Unsupported Speed.exe build. Expected SHA-256 $PC_EXE_SHA256; found $ACTUAL_EXE_SHA."
SOUND_DIR="$(find "$INPUT_ROOT" -maxdepth 2 -type d -iname SOUND -print -quit)"
[[ -n "$SOUND_DIR" ]] || fail "The PC game SOUND folder is missing under $INPUT_ROOT."
ABK_COUNT="$(find "$SOUND_DIR" -type f -iname '*.abk' | wc -l)"
[[ "$ABK_COUNT" -gt 0 ]] || fail "No EA AEMS .abk sound banks found under $SOUND_DIR."
ABK_TREE_SHA="$(find "$SOUND_DIR" -type f -iname '*.abk' -print0 | sort -z | xargs -0 sha256sum | sha256sum | awk '{print $1}')"

mkdir -p "$CACHE_ROOT" "$WORK"
CORE_BUILD_NUMBER="$(printenv OAGIN_NFSMW_PC_BUILD_NUMBER || true)"
[[ -n "$CORE_BUILD_NUMBER" ]] || CORE_BUILD_NUMBER="$(printenv GITHUB_RUN_ID || true)"
[[ -n "$CORE_BUILD_NUMBER" ]] || CORE_BUILD_NUMBER="$(date -u +%s)"
python3 - "$CORE_BUILD_NUMBER" <<'PY'
import sys
try:
    value = int(sys.argv[1])
except ValueError:
    raise SystemExit("PC Core build number must be a positive integer.")
if value <= 0 or value >= 2**63:
    raise SystemExit("PC Core build number is outside the supported positive 64-bit range.")
PY
JOBS="$(printenv OAGIN_BUILD_JOBS || true)"; [[ -n "$JOBS" ]] || JOBS=2
clone_pin() {
  local url="$1" dir="$2" commit="$3"
  if [[ ! -d "$dir/.git" ]]; then
    rm -rf "$dir"
    git clone --filter=blob:none --no-checkout "$url" "$dir"
  fi
  git -C "$dir" fetch --depth 1 origin "$commit"
  git -C "$dir" checkout --detach "$commit"
  [[ "$(git -C "$dir" rev-parse HEAD)" == "$commit" ]] || fail "Source pin mismatch for $dir."
}
clone_pin https://github.com/codepdbh/nfsmwpc-recompiled.git "$PC_SOURCE" "$PC_COMMIT"
clone_pin https://github.com/codepdbh/nfsu2-recompiled.git "$NFSU2" "$NFSU2_COMMIT"
git -C "$NFSU2" submodule update --init --recursive

if [[ ! -d "$PCRECOMP/.git" ]]; then
  rm -rf "$PCRECOMP"
  git clone --filter=blob:none --no-checkout https://github.com/sp00nznet/pcrecomp.git "$PCRECOMP"
fi
git -C "$PCRECOMP" fetch --depth 1 origin "$PCRECOMP_BASE"
if [[ ! -f "$PATCH_MARKER" ]]; then
  if [[ -d "$PCRECOMP/.git/rebase-apply" ]]; then git -C "$PCRECOMP" am --abort || true; fi
  git -C "$PCRECOMP" checkout --detach "$PCRECOMP_BASE"
  git -C "$PCRECOMP" reset --hard "$PCRECOMP_BASE"
  git -C "$PCRECOMP" am "$NFSU2/patches/pcrecomp/"*.patch
  printf '%s\n' "base=$PCRECOMP_BASE" "patches=0001-0014" > "$PATCH_MARKER"
fi

if [[ ! -d "$DXVK_SOURCE/.git" ]]; then
  rm -rf "$DXVK_SOURCE"
  git clone --filter=blob:none --no-checkout https://github.com/Joshua-Ashton/dxvk-native.git "$DXVK_SOURCE"
fi
git -C "$DXVK_SOURCE" fetch --depth 1 origin "$DXVK_COMMIT"
git -C "$DXVK_SOURCE" checkout --detach "$DXVK_COMMIT"
[[ "$(git -C "$DXVK_SOURCE" rev-parse HEAD)" == "$DXVK_COMMIT" ]] || fail "DXVK source pin mismatch."
python3 "$NFSU2/ports/dxvk_android/prepare.py" "$DXVK_SOURCE" "$DXVK_PREPARED"
python3 "$NFSU2/ports/dxvk_android/shaders.py" "$DXVK_PREPARED"

if [[ ! -x "$VENV/bin/python" ]]; then
  python3 -m venv "$VENV"
  "$VENV/bin/python" -m pip install --upgrade pip
  "$VENV/bin/python" -m pip install capstone pefile unicorn keystone-engine
fi
PY="$VENV/bin/python"
"$PY" - "$SERVER_DLL" "$D3DX_INPUT" <<'PY'
import pefile
import sys
for path in sys.argv[1:]:
    image = pefile.PE(path, fast_load=True)
    if image.FILE_HEADER.Machine != 0x14c or image.OPTIONAL_HEADER.Magic != 0x10b:
        raise SystemExit(path + " must be x86 PE32.")
print("PASS: server.dll and d3dx9_26.dll are valid x86 PE32 modules.")
PY
rm -rf "$WORK/game/SOUND"
mkdir -p "$WORK/game/SOUND"
cp "$SPEED_EXE" "$WORK/game/speed.exe"
cp "$SERVER_DLL" "$WORK/game/server.dll"
cp "$D3DX_INPUT" "$WORK/d3dx9_26.dll"
find "$SOUND_DIR" -type f -iname '*.abk' -print0 | while IFS= read -r -d '' item; do
  rel="$(realpath --relative-to="$SOUND_DIR" "$item")"
  mkdir -p "$WORK/game/SOUND/$(dirname "$rel")"
  cp -n "$item" "$WORK/game/SOUND/$rel"
done

CODEGEN_STAMP="$WORK/codegen-inputs.json"
python3 - "$CODEGEN_STAMP" "$ACTUAL_EXE_SHA" "$SERVER_DLL" "$D3DX_INPUT" "$ABK_TREE_SHA" "$PCRECOMP_BASE" "$PC_COMMIT" "$NFSU2_COMMIT" <<'PY'
import hashlib, json, pathlib, sys
target = pathlib.Path(sys.argv[1])
def digest(path):
    h = hashlib.sha256()
    with pathlib.Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()
data = {
    "speedExeSha256": sys.argv[2],
    "serverDllSha256": digest(sys.argv[3]),
    "d3dxSha256": digest(sys.argv[4]),
    "soundBankTreeSha256": sys.argv[5],
    "pcrecompBase": sys.argv[6],
    "pcSourceCommit": sys.argv[7],
    "nfsu2SourceCommit": sys.argv[8],
}
target.write_text(json.dumps(data, sort_keys=True) + "\n", encoding="utf-8")
PY
CODEGEN_KEY="$(sha256sum "$CODEGEN_STAMP" | awk '{print $1}')"
STAMP_FILE="$WORK/codegen-complete.sha256"
if [[ ! -s "$STAMP_FILE" || "$(cat "$STAMP_FILE")" != "$CODEGEN_KEY" || ! -s "$PC_SOURCE/src/recomp/gen/recomp_dispatch.c" || ! -s "$PC_SOURCE/src/recomp/gen_server/server_recomp_dispatch.c" || ! -s "$PC_SOURCE/src/recomp/gen_d3dx/d3dx_recomp_dispatch.c" || ! -s "$PC_SOURCE/src/recomp/gen_abk/abk_recomp_dispatch.c" || ! -s "$PC_SOURCE/src/recomp/gen_abk/abk_blocks.c" ]]; then
  rm -rf "$PC_SOURCE/src/recomp/gen" "$PC_SOURCE/src/recomp/gen_server" "$PC_SOURCE/src/recomp/gen_d3dx" "$PC_SOURCE/src/recomp/gen_abk"
  mkdir -p "$PC_SOURCE/src/recomp/gen" "$PC_SOURCE/src/recomp/gen_d3dx" "$PC_SOURCE/src/recomp/gen_abk"
  export PCRECOMP
  "$PY" "$PC_SOURCE/scripts/analyze_binary.py" "$WORK/game/speed.exe" "$WORK/speed"
  "$PY" "$PC_SOURCE/scripts/data_seeds.py" "$WORK/speed/speed.analysis.exe" "$WORK/speed/seeds.json" --merge "$PC_SOURCE/config/forced_seeds.json"
  "$PY" "$PC_SOURCE/scripts/run_lift.py" catalog "$WORK/speed/speed.analysis.exe" "$WORK/speed/seeds.json" "$WORK/speed/catalog.json"
  "$PY" "$PC_SOURCE/scripts/run_lift.py" lift "$WORK/speed/speed.analysis.exe" "$WORK/speed/catalog.json" "$PC_SOURCE/src/recomp/gen"
  "$PY" "$PC_SOURCE/scripts/prepare_server.py" "$WORK/game/server.dll"
  "$PY" "$PC_SOURCE/scripts/prepare_module.py" "$WORK/d3dx9_26.dll" 0x00b00000 "$WORK/d3dx.analysis.dll" "$WORK/d3dx.seeds.json"
  "$PY" "$PC_SOURCE/scripts/run_lift.py" catalog "$WORK/d3dx.analysis.dll" "$WORK/d3dx.seeds.json" "$WORK/d3dx.catalog.json" --seeds-only
  "$PY" "$PC_SOURCE/scripts/run_lift.py" lift "$WORK/d3dx.analysis.dll" "$WORK/d3dx.catalog.json" "$PC_SOURCE/src/recomp/gen_d3dx" --prefix d3dx_
  "$PY" "$PC_SOURCE/scripts/abk_module.py" "$WORK/game" "$WORK/abk.analysis.dll" "$WORK/abk.seeds.json" "$PC_SOURCE/src/recomp/gen_abk/abk_blocks.c"
  "$PY" "$PC_SOURCE/scripts/run_lift.py" catalog "$WORK/abk.analysis.dll" "$WORK/abk.seeds.json" "$WORK/abk.catalog.json" --seeds-only
  "$PY" "$PC_SOURCE/scripts/run_lift.py" lift "$WORK/abk.analysis.dll" "$WORK/abk.catalog.json" "$PC_SOURCE/src/recomp/gen_abk" --prefix abk_
  printf '%s\n' "$CODEGEN_KEY" > "$STAMP_FILE"
else
  echo "Reusing verified local PC code-generation cache; input checksums and compiler base match."
fi

python3 "$ROOT/scripts/patch_nfsmw_pc_oagin_core.py" \
  --cmake "$PC_SOURCE/android/app/src/main/cpp/CMakeLists.txt"

mkdir -p "$BUILD"
cmake -S "$PC_SOURCE/android/app/src/main/cpp" -B "$BUILD" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-29 -DANDROID_STL=c++_shared \
  -DANDROID_NDK="$NDK" -DNFSU2_ROOT="$NFSU2" -DDXVK_SOURCE="$DXVK_PREPARED" \
  -DOAGIN_CORE_SDK_INCLUDE="$ROOT/core-host-sdk/include" \
  -DOAGIN_CORE_PLUGIN_SOURCE="$ROOT/core-host-sdk/engines/nfsmw_pc/nfsmw_pc_oagin_plugin.cpp" \
  -DNFS_GUEST_LTO=ON
cmake --build "$BUILD" --parallel "$JOBS" \
  --target nfsmw_pc_oagin_plugin nfsmw_diagnostics main_hook file_redirect_hook gsl_alloc_hook hook_impl

rm -rf "$LIBS"
mkdir -p "$LIBS"
for name in libnfsmw_pc_oagin_plugin.so libnfsmw_diagnostics.so libdxvk_android.so \
            libmain_hook.so libfile_redirect_hook.so libgsl_alloc_hook.so libhook_impl.so; do
  library="$(find "$BUILD" -type f -name "$name" -print -quit)"
  [[ -n "$library" && -s "$library" ]] || fail "Expected PC Core native library was not produced: $name"
  cp "$library" "$LIBS/$name"
done
CXX_RUNTIME="$OAGIN_NDK_CXX_RUNTIME"
[[ -s "$CXX_RUNTIME" ]] || fail "NDK libc++_shared runtime is missing: $CXX_RUNTIME"
cp "$CXX_RUNTIME" "$LIBS/libc++_shared.so"
python3 "$ROOT/scripts/verify_nfsmw_arm64_bundle.py" \
  --engine pc --native-dir "$LIBS" --manifest "$MANIFEST" \
  --ndk-version "$NDK_VERSION" --source-commit "$PC_COMMIT" \
  --build-number "$CORE_BUILD_NUMBER" \
  --input "speed.exe.sha256=$ACTUAL_EXE_SHA" \
  --input "server.dll.sha256=$(sha256sum "$SERVER_DLL" | awk '{print $1}')" \
  --input "d3dx9_26.dll.sha256=$(sha256sum "$D3DX_INPUT" | awk '{print $1}')" \
  --input "sound-bank-count.sha256=$(printf '%s' "$ABK_COUNT" | sha256sum | awk '{print $1}')" \
  --input "sound-bank-tree.sha256=$ABK_TREE_SHA" \
  --input "pcrecomp.base.commit=$PCRECOMP_BASE" \
  --input "nfsu2.source.commit=$NFSU2_COMMIT" \
  --input "dxvk.source.commit=$DXVK_COMMIT" \
  --input "oagin-plugin-source.sha256=$(sha256sum "$ROOT/core-host-sdk/engines/nfsmw_pc/nfsmw_pc_oagin_plugin.cpp" | awk '{print $1}')" \
  --input "oagin-cmake-patch.sha256=$(sha256sum "$ROOT/scripts/patch_nfsmw_pc_oagin_core.py" | awk '{print $1}')" \
  --readelf "$READELF"

echo "PASS: PC NFS Most Wanted ARM64 native libraries built separately."
echo "PRIVATE_OUTPUT_DIR=$LIBS"
echo "PRIVATE_MANIFEST=$MANIFEST"

# Package only the generated ARM64 libraries and runtime manifest for explicit local import.
# Commercial game files, DLLs, soundbanks, lifted sources and game-derived loose inputs stay out.
rm -rf "$PACKAGE_ROOT"
mkdir -p "$PACKAGE_ROOT/jniLibs/arm64-v8a"
cp "$LIBS"/*.so "$PACKAGE_ROOT/jniLibs/arm64-v8a/"
cp "$MANIFEST" "$PACKAGE_ROOT/$(basename "$MANIFEST")"
rm -f "$PRIVATE_ARCHIVE" "$PRIVATE_CHECKSUM"
tar --sort=name --mtime='UTC 1970-01-01' --owner=0 --group=0 --numeric-owner -I 'gzip -n' -czf "$PRIVATE_ARCHIVE" -C "$PACKAGE_ROOT" .
[[ -s "$PRIVATE_ARCHIVE" ]] || fail "Private PC Core archive was not created."
tar -tzf "$PRIVATE_ARCHIVE" >/dev/null || fail "Private PC Core archive failed the tar/gzip integrity check."
sha256sum "$PRIVATE_ARCHIVE" > "$PRIVATE_CHECKSUM"
sha256sum -c "$PRIVATE_CHECKSUM" || fail "Private PC Core archive checksum verification failed."
echo "PRIVATE_CORE_ARCHIVE=$PRIVATE_ARCHIVE"
echo "PRIVATE_CORE_CHECKSUM=$PRIVATE_CHECKSUM"
echo "PRIVATE_CORE_BUILD_NUMBER=$CORE_BUILD_NUMBER"
sha256sum "$LIBS"/*.so
