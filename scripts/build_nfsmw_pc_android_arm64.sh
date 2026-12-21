#!/usr/bin/env bash
# Build only the PC NFS Most Wanted ARM64 runtime. Never builds the original-Xbox port.
# All private-input gates run before SDK/NDK setup, source cloning or native compilation.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "$BASH_SOURCE[0]")/.." && pwd)"
RUNNER_ROOT="$(printenv RUNNER_WORKSPACE || true)"; [[ -n "$RUNNER_ROOT" ]] || RUNNER_ROOT="$HOME"
CACHE_ROOT="$(printenv OAGIN_PRIVATE_ENGINE_CACHE_ROOT || true)"; [[ -n "$CACHE_ROOT" ]] || CACHE_ROOT="$RUNNER_ROOT/oagin-private-engine-cache"
INPUT_ROOT="$(printenv OAGIN_NFSMW_PC_INPUT_DIR || true)"; [[ -n "$INPUT_ROOT" ]] || INPUT_ROOT="$RUNNER_ROOT/oagin-private-game-data/nfsmw-pc-reverse-repo"
D3D9_GIT_BLOB="048bf53b756968ce0fda8352fdb304b133fc326b"
D3D9_SIZE=86016
DINPUT8_GIT_BLOB="484d558f7be31ae0bbac91c61e8ee533487d6752"
DINPUT8_SIZE=2208256
D3D9_INPUT="$(printenv OAGIN_NFSMW_PC_D3D9_DLL || true)"; [[ -n "$D3D9_INPUT" ]] || D3D9_INPUT="$INPUT_ROOT/d3d9.dll"
DINPUT8_INPUT="$(printenv OAGIN_NFSMW_PC_DINPUT8_DLL || true)"; [[ -n "$DINPUT8_INPUT" ]] || DINPUT8_INPUT="$INPUT_ROOT/dinput8.dll"
D3DX_INPUT="$(printenv OAGIN_NFSMW_PC_D3DX_DLL || true)"; [[ -n "$D3DX_INPUT" ]] || D3DX_INPUT="$INPUT_ROOT/d3dx9_26.dll"
PC_COMMIT="df00a1abce60b791db8209984b44007905cd6d2a"
NFSU2_COMMIT="71d6c7f8ce08b7797ad09ab1071a3b6073756bc6"
PCRECOMP_BASE="35548b8d0fd8aa853da67edcf7cd6134f6b9cdc7"
DXVK_COMMIT="c8dc91fabd00cac11d697ccf07426e798393cd40"
PC_EXE_SHA256="80774c2e5d619b4f120b48d4462896fd504c263399d203a238769cffde1d253c"
PRIVATE_INPUT_MARKER="$INPUT_ROOT/.oagin-private-inputs.json"
NDK_VERSION="28.2.13676358"
GHIDRA_REPORT_SHA256="$(printenv OAGIN_NFSMW_GHIDRA_REPORT_SHA256 || true)"

CACHE="$CACHE_ROOT/nfsmw-pc"
PC_SOURCE="$CACHE/nfsmwpc-recompiled"
PCRECOMP="$CACHE/pcrecomp"
NFSU2="$CACHE/nfsu2-recompiled"
DXVK_SOURCE="$CACHE/dxvk-native"
DXVK_PREPARED="$NFSU2/build/dxvk-source"
WORK="$CACHE/work"
BUILD="$CACHE/cmake-build-arm64"
LIBS="$CACHE/native-libs/arm64-v8a"
MANIFEST="$CACHE/oagin-nfsmw-pc-arm64.json"
VENV="$CACHE/venv"
PATCH_MARKER="$PCRECOMP/.oagin-pcrecomp-patches-0001-0014"

fail() { echo "ERROR: $*" >&2; exit 2; }
blocked() { echo "BLOCKED: $*" >&2; exit 2; }

find_case_insensitive() {
  local base="$1" wanted="$2"
  find "$base" -maxdepth 5 -type f -iname "$wanted" -print -quit 2>/dev/null || true
}

SPEED_EXE="$(printenv OAGIN_NFSMW_PC_SPEED_EXE || true)"
[[ -n "$SPEED_EXE" ]] || SPEED_EXE="$(find_case_insensitive "$INPUT_ROOT" speed.exe)"
[[ -n "$SPEED_EXE" && -f "$SPEED_EXE" ]] || blocked "the current Reverse_enginering upload does not provide the tracked PC speed.exe input."
ACTUAL_EXE_SHA="$(sha256sum "$SPEED_EXE" | awk '{print tolower($1)}')"
[[ "$ACTUAL_EXE_SHA" == "$PC_EXE_SHA256" ]] || fail "Unsupported Speed.exe build. Expected SHA-256 $PC_EXE_SHA256; found $ACTUAL_EXE_SHA."

[[ -s "$D3D9_INPUT" ]] || D3D9_INPUT="$(find_case_insensitive "$INPUT_ROOT" d3d9.dll)"
[[ -n "$D3D9_INPUT" && -f "$D3D9_INPUT" ]] || blocked "the tracked NFSMW d3d9.dll Mod Loader proxy was not restored."
[[ -s "$PRIVATE_INPUT_MARKER" ]] || fail "Private restore provenance marker is missing: $PRIVATE_INPUT_MARKER"
python3 - "$PRIVATE_INPUT_MARKER" "$D3D9_INPUT" "$D3D9_GIT_BLOB" "$D3D9_SIZE" <<'PY'
import hashlib
import json
import pathlib
import struct
import sys
marker = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
path = pathlib.Path(sys.argv[2])
data = path.read_bytes()
digest = hashlib.sha256(data).hexdigest()
if marker.get("d3d9DllPath") != "d3d9.dll":
    raise SystemExit("Private marker does not identify the tracked NFSMW d3d9.dll.")
if marker.get("d3d9DllSizeBytes") != len(data) or marker.get("d3d9DllSha256") != digest:
    raise SystemExit("Tracked NFSMW d3d9.dll size/SHA-256 differs from the private restore marker.")
if marker.get("d3d9DllGitBlobSha") != sys.argv[3] or len(data) != int(sys.argv[4]):
    raise SystemExit("Tracked NFSMW d3d9.dll does not match the reviewed PC game build.")
if marker.get("d3d9DllArchitecture") != "PE32/I386":
    raise SystemExit("Tracked NFSMW d3d9.dll is not marked as x86 PE32.")
if len(data) < 0x40 or data[:2] != b"MZ":
    raise SystemExit("d3d9.dll does not have a DOS/PE header.")
offset = struct.unpack_from("<I", data, 0x3c)[0]
if offset + 26 > len(data) or data[offset:offset+4] != b"PE\0\0":
    raise SystemExit("d3d9.dll PE header is truncated.")
machine = struct.unpack_from("<H", data, offset + 4)[0]
characteristics = struct.unpack_from("<H", data, offset + 22)[0]
magic = struct.unpack_from("<H", data, offset + 24)[0]
if (machine, magic) != (0x014c, 0x010b) or not (characteristics & 0x2000):
    raise SystemExit("Tracked d3d9.dll must be an x86 PE32 DLL.")
print("PASS: tracked NFSMW D3D9 Mod Loader proxy verified: " + digest)
PY
ACTUAL_D3D9_SHA="$(sha256sum "$D3D9_INPUT" | awk '{print tolower($1)}')"

[[ -s "$DINPUT8_INPUT" ]] || DINPUT8_INPUT="$(find_case_insensitive "$INPUT_ROOT" dinput8.dll)"
[[ -n "$DINPUT8_INPUT" && -f "$DINPUT8_INPUT" ]] || blocked "the tracked NFSMW dinput8.dll game dependency was not restored."
python3 - "$PRIVATE_INPUT_MARKER" "$DINPUT8_INPUT" "$DINPUT8_GIT_BLOB" "$DINPUT8_SIZE" <<'PY'
import hashlib
import json
import pathlib
import struct
import sys
marker = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
path = pathlib.Path(sys.argv[2])
data = path.read_bytes()
digest = hashlib.sha256(data).hexdigest()
if marker.get("dinput8DllPath") != "dinput8.dll":
    raise SystemExit("Private marker does not identify the tracked NFSMW dinput8.dll.")
if marker.get("dinput8DllSizeBytes") != len(data) or marker.get("dinput8DllSha256") != digest:
    raise SystemExit("Tracked NFSMW dinput8.dll size/SHA-256 differs from the private restore marker.")
if marker.get("dinput8DllGitBlobSha") != sys.argv[3] or len(data) != int(sys.argv[4]):
    raise SystemExit("Tracked NFSMW dinput8.dll does not match the reviewed PC game build.")
if marker.get("dinput8DllArchitecture") != "PE32/I386":
    raise SystemExit("Tracked NFSMW dinput8.dll is not marked as x86 PE32.")
if len(data) < 0x40 or data[:2] != b"MZ":
    raise SystemExit("dinput8.dll does not have a DOS/PE header.")
offset = struct.unpack_from("<I", data, 0x3c)[0]
if offset + 26 > len(data) or data[offset:offset+4] != b"PE\0\0":
    raise SystemExit("dinput8.dll PE header is truncated.")
machine = struct.unpack_from("<H", data, offset + 4)[0]
characteristics = struct.unpack_from("<H", data, offset + 22)[0]
magic = struct.unpack_from("<H", data, offset + 24)[0]
if (machine, magic) != (0x014c, 0x010b) or not (characteristics & 0x2000):
    raise SystemExit("Tracked dinput8.dll must be an x86 PE32 DLL.")
print("PASS: tracked NFSMW DirectInput proxy DLL verified: " + digest)
PY
ACTUAL_DINPUT8_SHA="$(sha256sum "$DINPUT8_INPUT" | awk '{print tolower($1)}')"

[[ -f "$D3DX_INPUT" ]] || D3DX_INPUT="$(find_case_insensitive "$INPUT_ROOT" d3dx9_26.dll)"
[[ -n "$D3DX_INPUT" && -f "$D3DX_INPUT" ]] || blocked "d3dx9_26.dll is absent from the current upload. The pinned PC static-recomp generator requires a separate x86 PE32 D3DX9 DLL developer input; d3d9.dll is not a substitute. No native build or source clone has been started."

[[ -s "$PRIVATE_INPUT_MARKER" ]] || fail "Private restore provenance marker is missing: $PRIVATE_INPUT_MARKER"
SOUND_DIR="$(find "$INPUT_ROOT" -maxdepth 5 -type d -iname SOUND -print -quit)"
[[ -n "$SOUND_DIR" ]] || fail "The restored PC game SOUND folder is missing under $INPUT_ROOT."
ABK_COUNT="$(find "$SOUND_DIR" -type f -iname '*.abk' | wc -l)"
[[ "$ABK_COUNT" -gt 0 ]] || fail "No EA AEMS .abk sound banks found under $SOUND_DIR."
ABK_TREE_SHA="$(find "$SOUND_DIR" -type f -iname '*.abk' -print0 | sort -z | xargs -0 sha256sum | sha256sum | awk '{print $1}')"

python3 - "$PRIVATE_INPUT_MARKER" "$ACTUAL_EXE_SHA" "$D3D9_INPUT" "$DINPUT8_INPUT" "$D3DX_INPUT" "$ABK_COUNT" <<'PY'
import hashlib, json, pathlib, sys
marker_path = pathlib.Path(sys.argv[1])
data = json.loads(marker_path.read_text(encoding="utf-8"))
def digest(path):
    h = hashlib.sha256()
    with pathlib.Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()
expected = {
    "sourceRepository": "Lacee5210/Reverse_enginering",
    "sourceManifestFormat": "ReverseEngineeringChunkUpload v2",
    "speedExeSha256": sys.argv[2],
    "d3d9DllSha256": digest(sys.argv[3]),
    "dinput8DllSha256": digest(sys.argv[4]),
    "d3dx9_26DllSha256": digest(sys.argv[5]),
    "commercialGameDataBundledInBuild": False,
}
for key, value in expected.items():
    if data.get(key) != value:
        raise SystemExit("Private NFSMW input provenance mismatch for " + key)
if data.get("sourceManifestFileCount") != 10 or data.get("sourceManifestChunkCount") != 47:
    raise SystemExit("Private NFSMW manifest provenance does not match the reviewed 10-file/47-chunk upload.")
if not isinstance(data.get("sourceManifestGitBlobSha"), str) or len(data["sourceManifestGitBlobSha"]) != 40:
    raise SystemExit("Private NFSMW TXT v2 manifest Git blob identity is missing.")
if data.get("soundBankCount") != int(sys.argv[6]):
    raise SystemExit("Restored AEMS .abk inventory differs from the private input marker.")
if data.get("serverDllRequiredForSinglePlayer") is not False:
    raise SystemExit("The initial single-player target must not require the original LAN server DLL.")
if "d3dx9_26.dll" in data.get("missingBuildInputs", []):
    raise SystemExit("The private input marker still records the required D3DX DLL as missing.")
print("PASS: NFSMW manifest, Speed.exe, d3d9.dll, dinput8.dll, D3DX and AEMS sound-bank provenance verified.")
PY

# Check D3DX PE architecture before Android toolchain validation or source checkout.
python3 - "$D3DX_INPUT" <<'PY'
import pathlib, struct, sys
data = pathlib.Path(sys.argv[1]).read_bytes()[:4096]
if len(data) < 0x40 or data[:2] != b"MZ":
    raise SystemExit("d3dx9_26.dll does not have a DOS/PE header.")
offset = struct.unpack_from("<I", data, 0x3c)[0]
if offset + 26 > len(data) or data[offset:offset+4] != b"PE\0\0":
    raise SystemExit("d3dx9_26.dll PE header is truncated.")
machine = struct.unpack_from("<H", data, offset + 4)[0]
characteristics = struct.unpack_from("<H", data, offset + 22)[0]
magic = struct.unpack_from("<H", data, offset + 24)[0]
if (machine, magic) != (0x014c, 0x010b) or not (characteristics & 0x2000):
    raise SystemExit("d3dx9_26.dll must be an x86 PE32 DLL. d3d9.dll is not a substitute.")
print("PASS: d3dx9_26.dll is a valid x86 PE32 developer reference.")
PY

[[ "$GHIDRA_REPORT_SHA256" =~ ^[0-9a-f]{64}$ ]] || fail "Ghidra analysis summary SHA-256 is missing; run scripts/analyze_nfsmw_pc_with_ghidra.sh before the PC native build."
SDK="$(printenv ANDROID_SDK_ROOT || true)"; [[ -n "$SDK" ]] || SDK="$(printenv ANDROID_HOME || true)"
[[ -n "$SDK" ]] || fail "Android SDK is missing. Set ANDROID_SDK_ROOT."
NDK="$(printenv ANDROID_NDK_HOME || true)"; [[ -n "$NDK" ]] || NDK="$(printenv ANDROID_NDK_ROOT || true)"
[[ -n "$NDK" ]] || NDK="$SDK/ndk/$NDK_VERSION"
[[ -f "$NDK/source.properties" ]] || fail "Android NDK r28c is missing: $NDK"
source "$ROOT/scripts/android_ndk_host.sh"
oagin_ndk_init "$NDK" || fail "Could not initialize the selected NDK host tools."
READELF="$OAGIN_NDK_READELF"
for tool in git cmake ninja java python3 sha256sum tar; do
  command -v "$tool" >/dev/null 2>&1 || fail "Required tool is missing: $tool"
done
for tool in glslangValidator spirv-val; do
  command -v "$tool" >/dev/null 2>&1 || fail "PC DXVK build requires $tool (glslang-tools and spirv-tools)."
done

mkdir -p "$CACHE_ROOT" "$WORK"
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
"$PY" - "$D3DX_INPUT" <<'PY'
import pefile
import sys
image = pefile.PE(sys.argv[1], fast_load=True)
if image.FILE_HEADER.Machine != 0x14c or image.OPTIONAL_HEADER.Magic != 0x10b or not image.is_dll():
    raise SystemExit(sys.argv[1] + " must be an x86 PE32 DLL.")
print("PASS: d3dx9_26.dll is a valid x86 PE32 developer reference.")
PY
rm -rf "$WORK/game/SOUND"
mkdir -p "$WORK/game/SOUND"
cp "$SPEED_EXE" "$WORK/game/speed.exe"
cp "$D3DX_INPUT" "$WORK/d3dx9_26.dll"
find "$SOUND_DIR" -type f -iname '*.abk' -print0 | while IFS= read -r -d '' item; do
  rel="$(realpath --relative-to="$SOUND_DIR" "$item")"
  mkdir -p "$WORK/game/SOUND/$(dirname "$rel")"
  cp -n "$item" "$WORK/game/SOUND/$rel"
done

CODEGEN_STAMP="$WORK/codegen-inputs.json"
python3 - "$CODEGEN_STAMP" "$ACTUAL_EXE_SHA" "$ACTUAL_D3D9_SHA" "$ACTUAL_DINPUT8_SHA" "$D3DX_INPUT" "$ABK_TREE_SHA" "$PCRECOMP_BASE" "$PC_COMMIT" "$NFSU2_COMMIT" "$GHIDRA_REPORT_SHA256" <<'PY'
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
    "d3d9Sha256": sys.argv[3],
    "dinput8Sha256": sys.argv[4],
    "d3dxSha256": digest(sys.argv[5]),
    "soundBankTreeSha256": sys.argv[6],
    "pcrecompBase": sys.argv[7],
    "pcSourceCommit": sys.argv[8],
    "nfsu2SourceCommit": sys.argv[9],
    "ghidraAnalysisSummarySha256": sys.argv[10],
}
target.write_text(json.dumps(data, sort_keys=True) + "\n", encoding="utf-8")
PY
CODEGEN_KEY="$(sha256sum "$CODEGEN_STAMP" | awk '{print $1}')"
STAMP_FILE="$WORK/codegen-complete.sha256"
if [[ ! -s "$STAMP_FILE" || "$(cat "$STAMP_FILE")" != "$CODEGEN_KEY" || ! -s "$PC_SOURCE/src/recomp/gen/recomp_dispatch.c" || ! -s "$PC_SOURCE/src/recomp/gen_d3dx/d3dx_recomp_dispatch.c" || ! -s "$PC_SOURCE/src/recomp/gen_abk/abk_recomp_dispatch.c" || ! -s "$PC_SOURCE/src/recomp/gen_abk/abk_blocks.c" ]]; then
  rm -rf "$PC_SOURCE/src/recomp/gen" "$PC_SOURCE/src/recomp/gen_d3dx" "$PC_SOURCE/src/recomp/gen_abk"
  mkdir -p "$PC_SOURCE/src/recomp/gen" "$PC_SOURCE/src/recomp/gen_d3dx" "$PC_SOURCE/src/recomp/gen_abk"
  export PCRECOMP
  "$PY" "$PC_SOURCE/scripts/analyze_binary.py" "$WORK/game/speed.exe" "$WORK/speed"
  "$PY" "$PC_SOURCE/scripts/data_seeds.py" "$WORK/speed/speed.analysis.exe" "$WORK/speed/seeds.json" --merge "$PC_SOURCE/config/forced_seeds.json"
  "$PY" "$PC_SOURCE/scripts/run_lift.py" catalog "$WORK/speed/speed.analysis.exe" "$WORK/speed/seeds.json" "$WORK/speed/catalog.json"
  "$PY" "$PC_SOURCE/scripts/run_lift.py" lift "$WORK/speed/speed.analysis.exe" "$WORK/speed/catalog.json" "$PC_SOURCE/src/recomp/gen"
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

# Generate private embedded PE metadata/data images, then switch the Android source runtime
# to load those images from the native Core. The original PE files remain build-only inputs.
python3 "$ROOT/scripts/embed_nfsmw_pc_images.py" \
  --speed-exe "$SPEED_EXE" --d3dx-dll "$D3DX_INPUT" \
  --output-dir "$PC_SOURCE/src/runtime"
python3 "$ROOT/scripts/prepare_nfsmw_self_contained_runtime.py" --source-root "$PC_SOURCE"
# Do not reuse stale LAN server C output from a previous runner build.
rm -rf "$PC_SOURCE/src/recomp/gen_server"

mkdir -p "$BUILD"
cmake -S "$PC_SOURCE/android/app/src/main/cpp" -B "$BUILD" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-29 -DANDROID_STL=c++_shared \
  -DANDROID_NDK="$NDK" -DNFSU2_ROOT="$NFSU2" -DDXVK_SOURCE="$DXVK_PREPARED" \
  -DNFS_GUEST_LTO=ON
cmake --build "$BUILD" --parallel "$JOBS" \
  --target nfsmw_android nfsmw_diagnostics main_hook file_redirect_hook gsl_alloc_hook hook_impl

rm -rf "$LIBS"
mkdir -p "$LIBS"
while IFS= read -r -d '' library; do
  cp "$library" "$LIBS/$(basename "$library")"
done < <(find "$BUILD" -type f -name '*.so' -print0)
CXX_RUNTIME="$OAGIN_NDK_CXX_RUNTIME"
[[ -s "$CXX_RUNTIME" ]] || fail "NDK libc++_shared runtime is missing: $CXX_RUNTIME"
cp "$CXX_RUNTIME" "$LIBS/libc++_shared.so"
python3 "$ROOT/scripts/verify_nfsmw_arm64_bundle.py" \
  --engine pc --native-dir "$LIBS" --manifest "$MANIFEST" \
  --ndk-version "$NDK_VERSION" --source-commit "$PC_COMMIT" \
  --input "speed.exe.sha256=$ACTUAL_EXE_SHA" \
  --input "d3d9.dll.sha256=$ACTUAL_D3D9_SHA" \
  --input "d3d9.dll.gitblob=$D3D9_GIT_BLOB" \
  --input "dinput8.dll.sha256=$ACTUAL_DINPUT8_SHA" \
  --input "dinput8.dll.gitblob=$DINPUT8_GIT_BLOB" \
  --input "d3dx9_26.dll.sha256=$(sha256sum "$D3DX_INPUT" | awk '{print $1}')" \
  --input "sound-bank-count.sha256=$(printf '%s' "$ABK_COUNT" | sha256sum | awk '{print $1}')" \
  --input "sound-bank-tree.sha256=$ABK_TREE_SHA" \
  --input "pcrecomp.base.commit=$PCRECOMP_BASE" \
  --input "nfsu2.source.commit=$NFSU2_COMMIT" \
  --input "dxvk.source.commit=$DXVK_COMMIT" \
  --input "ghidra.analysis.summary.sha256=$GHIDRA_REPORT_SHA256" \
  --readelf "$READELF"

# Keep the game-derived ARM64 bundle private to the self-hosted runner.
# It is not uploaded to Actions artifacts or published to the public Core Store.
PRIVATE_BUNDLE_ROOT="$CACHE/private-bundle"
PRIVATE_ARCHIVE="$CACHE/OAgin-ARM64-nfsmw-pc-private.tar.gz"
rm -rf "$PRIVATE_BUNDLE_ROOT"
mkdir -p "$PRIVATE_BUNDLE_ROOT/payload"
cp "$LIBS"/*.so "$PRIVATE_BUNDLE_ROOT/payload/"
cp "$MANIFEST" "$PRIVATE_BUNDLE_ROOT/oagin-nfsmw-pc-arm64.json"
cat > "$PRIVATE_BUNDLE_ROOT/README.txt" <<'EOF'
OAgin private Need for Speed: Most Wanted (2005) PC ARM64 native bundle.
Derived from owner-supplied game executables and private AEMS sound banks.
Do not upload to public GitHub Releases, Actions artifacts, or commit to source control.
This is a native build result only; it is not yet a playable OAgin Core.
An OAgin Android NativeActivity/JNI, game-data staging and input host is still required.
EOF
tar --sort=name --owner=0 --group=0 --numeric-owner \
  -czf "$PRIVATE_ARCHIVE" -C "$PRIVATE_BUNDLE_ROOT" .
PRIVATE_ARCHIVE_SHA256="$(sha256sum "$PRIVATE_ARCHIVE" | awk '{print $1}')"
printf '%s  %s\n' "$PRIVATE_ARCHIVE_SHA256" "$(basename "$PRIVATE_ARCHIVE")" > "$PRIVATE_ARCHIVE.sha256"
python3 "$ROOT/scripts/verify_nfsmw_private_arm64_archive.py" --archive "$PRIVATE_ARCHIVE"

echo "PASS: PC NFS Most Wanted ARM64 native libraries built and verified privately."
echo "PRIVATE_OUTPUT_DIR=$LIBS"
echo "PRIVATE_MANIFEST=$MANIFEST"
echo "PRIVATE_BUNDLE=$PRIVATE_ARCHIVE"
echo "PRIVATE_BUNDLE_SHA256=$PRIVATE_ARCHIVE_SHA256"
sha256sum "$LIBS"/*.so
