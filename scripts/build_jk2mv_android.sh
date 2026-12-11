#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CMAKE_OUT="${1:-}"
SOURCE="$ROOT/openjk-runtime/src/main/jni/JK2MV"
LIBDIR="$ROOT/openjk-runtime/src/main/jniLibs-jk2mv/arm64-v8a"
ASSETDIR="$ROOT/openjk-runtime/src/main/assets/openjk/jk2mv/base"
MANIFEST="$ROOT/openjk-runtime/src/main/assets/openjk/jk2mv/oagin-jk2mv-runtime.json"
SHARED_SDL="$ROOT/openjk-runtime/src/main/jniLibs/arm64-v8a/libOJK2.so"
SHARED_GL="$ROOT/openjk-runtime/src/main/jniLibs/arm64-v8a/libGL.so"
SHARED_CXX="$ROOT/openjk-runtime/src/main/jniLibs/arm64-v8a/libc++_shared.so"
[[ -n "$CMAKE_OUT" && -d "$CMAKE_OUT" ]] || { echo "ERROR: JK2MV native output folder is missing." >&2; exit 2; }
[[ -d "$SOURCE/.git" && -d "$SOURCE/src/mvsdk/.git" ]] || { echo "ERROR: pinned JK2MV/MVSdk sources are missing." >&2; exit 2; }

EXPECTED=(libjk2mvmp.so libjk2mvmenu.so)
for name in "${EXPECTED[@]}"; do
  [[ -s "$CMAKE_OUT/$name" ]] || { echo "ERROR: JK2MV native target missing: $name" >&2; exit 3; }
done
# This shared library is built and verified by the parent OpenJK runtime, then
# shared by both engines. Still include it in the JK2MV runtime provenance.
for shared in "$SHARED_SDL" "$SHARED_GL" "$SHARED_CXX"; do
  [[ -s "$shared" ]] || { echo "ERROR: verified shared OpenJK dependency is missing: $shared" >&2; exit 3; }
done

# JK2MV's shared libraries use oagin-native-libs, but CMake's runtime
# assets are emitted under the nested JK2MV project's out/<config>/base/.
# Search from the common OpenJK binary directory, not only the .so directory.
JK2MV_BUILD_ROOT="$(dirname "$CMAKE_OUT")"
ASSET_MV="$(find "$JK2MV_BUILD_ROOT" -type f -path '*/base/assetsmv.pk3' -print -quit)"
ASSET_MV2="$(find "$JK2MV_BUILD_ROOT" -type f -path '*/base/assetsmv2.pk3' -print -quit)"
[[ -s "$ASSET_MV" ]] || { echo "ERROR: JK2MV runtime UI asset assetsMv.pk3 was not generated." >&2; exit 3; }
[[ -s "$ASSET_MV2" ]] || { echo "ERROR: MVSdk compatibility asset assetsMv2.pk3 was not generated." >&2; exit 3; }

mkdir -p "$LIBDIR" "$ASSETDIR"
for name in "${EXPECTED[@]}"; do cp -f "$CMAKE_OUT/$name" "$LIBDIR/$name"; done
cp -f "$ASSET_MV" "$ASSETDIR/assetsmv.pk3"
cp -f "$ASSET_MV2" "$ASSETDIR/assetsmv2.pk3"

python3 - "$SOURCE" "$LIBDIR" "$ASSETDIR" "$MANIFEST" "$CMAKE_OUT" "$SHARED_SDL" "$SHARED_GL" "$SHARED_CXX" <<'PYVERIFY'
import hashlib, json, os, re, struct, subprocess, sys
from pathlib import Path

source, libdir, assetdir, manifest_path, outdir, shared_sdl, shared_gl, shared_cxx = map(Path, sys.argv[1:])
expected = {"libjk2mvmp.so", "libjk2mvmenu.so"}
shared_runtime = [shared_sdl, shared_gl, shared_cxx]
packaged_expected = expected | {path.name for path in shared_runtime}
files = sorted(p for p in libdir.iterdir() if p.name.endswith(".so"))
if {p.name for p in files} != expected or len(files) != 2:
    raise SystemExit("ERROR: JK2MV ARM64 JNI directory must contain exactly the client and menu libraries.")
assets = {p.name: p for p in assetdir.glob("*.pk3")}
if set(assets) != {"assetsmv.pk3", "assetsmv2.pk3"}:
    raise SystemExit("ERROR: JK2MV support asset inventory is incomplete.")

def inspect(path):
    with path.open("rb") as f:
        header = f.read(64)
        if len(header) != 64 or header[:4] != b"\x7fELF" or header[4] != 2 or header[5] != 1:
            raise SystemExit(f"ERROR: {path.name} is not little-endian ELF64.")
        if struct.unpack_from("<H", header, 16)[0] != 3 or struct.unpack_from("<H", header, 18)[0] != 183:
            raise SystemExit(f"ERROR: {path.name} is not AArch64 ET_DYN.")
        size = os.fstat(f.fileno()).st_size
        phoff = struct.unpack_from("<Q", header, 32)[0]
        phentsize, phnum = struct.unpack_from("<HH", header, 54)
        if phentsize < 56 or not 1 <= phnum <= 4096 or phoff + phentsize * phnum > size:
            raise SystemExit(f"ERROR: malformed ELF program headers in {path.name}.")
        f.seek(phoff)
        loads, dynamics = [], []
        for _ in range(phnum):
            rec = f.read(phentsize)
            if len(rec) != phentsize:
                raise SystemExit(f"ERROR: truncated ELF headers in {path.name}.")
            ptype, _, poff, vaddr, _, filesz, memsz, align = struct.unpack_from("<IIQQQQQQ", rec)
            if ptype in (1, 2) and (filesz > memsz or poff > size or filesz > size - poff):
                raise SystemExit(f"ERROR: invalid segment bounds in {path.name}.")
            if ptype == 1: loads.append((poff, vaddr, filesz, align))
            if ptype == 2: dynamics.append((poff, filesz))
        if not loads:
            raise SystemExit(f"ERROR: {path.name} contains no PT_LOAD segment.")
        for off, vaddr, _, align in loads:
            if align < 0x4000 or align & (align - 1) or off % 0x4000 != vaddr % 0x4000:
                raise SystemExit(f"ERROR: {path.name} failed 16 KB PT_LOAD alignment.")
        needed, strtab, strsz = [], None, None
        for off, dsize in dynamics:
            if dsize % 16:
                raise SystemExit(f"ERROR: malformed PT_DYNAMIC in {path.name}.")
            f.seek(off)
            for _ in range(dsize // 16):
                pair = f.read(16)
                if len(pair) != 16: raise SystemExit(f"ERROR: truncated PT_DYNAMIC in {path.name}.")
                tag, val = struct.unpack("<qQ", pair)
                if tag == 0: break
                if tag == 1: needed.append(val)
                elif tag == 5: strtab = val
                elif tag == 10: strsz = val
        deps = []
        if needed:
            if strtab is None or strsz is None or strsz > 16 * 1024 * 1024:
                raise SystemExit(f"ERROR: missing bounded DT_STRTAB in {path.name}.")
            strtab_off = next((off + strtab - va for off, va, filesz, _ in loads if va <= strtab < va + filesz), None)
            if strtab_off is None or strtab_off + strsz > size:
                raise SystemExit(f"ERROR: DT_STRTAB outside {path.name}.")
            f.seek(strtab_off); strings = f.read(strsz)
            for offset in needed:
                if offset >= len(strings): raise SystemExit(f"ERROR: DT_NEEDED offset invalid in {path.name}.")
                end = strings.find(b"\0", offset)
                if end < 0: raise SystemExit(f"ERROR: invalid DT_NEEDED in {path.name}.")
                dep = strings[offset:end].decode("ascii")
                if not re.fullmatch(r"lib[A-Za-z0-9_+.-]+\.so", dep):
                    raise SystemExit(f"ERROR: invalid dependency name {dep} in {path.name}.")
                deps.append(dep)
        return deps

for path in shared_runtime:
    if not path.is_file() or path.is_symlink():
        raise SystemExit(f"ERROR: verified shared runtime dependency is missing or not a regular file: {path.name}")
available = {p.name for p in outdir.glob("*.so")}
available |= {p.name for p in libdir.glob("*.so")}
available |= {path.name for path in shared_runtime}
system = {
    "libandroid.so", "libc.so", "libdl.so", "libm.so", "liblog.so", "libz.so",
    "libEGL.so", "libGLESv1_CM.so", "libGLESv2.so", "libGLESv3.so",
    "libOpenSLES.so", "libaaudio.so", "libjnigraphics.so", "libnativewindow.so",
    "libsync.so", "libatomic.so", "libunwind.so", "libvulkan.so"
}
for path in files + shared_runtime:
    deps = inspect(path)
    missing = sorted(set(deps) - available - system)
    if missing:
        raise SystemExit(f"ERROR: unresolved JK2MV native dependencies for {path.name}: {missing}")
    print(f"PASS {path.name}: ELF64/AArch64, ET_DYN, 16 KB alignment, dependencies resolved.")

jk2mv_commit = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip().lower()
mvsdk_commit = subprocess.check_output(["git", "-C", str(source / "src/mvsdk"), "rev-parse", "HEAD"], text=True).strip().lower()
if not re.fullmatch(r"[0-9a-f]{40}", jk2mv_commit) or not re.fullmatch(r"[0-9a-f]{40}", mvsdk_commit):
    raise SystemExit("ERROR: JK2MV source provenance is not pinned to full Git commits.")

manifest = {
    "schemaVersion": 1,
    "runtime": "JK2MV Jedi Outcast Multiplayer Android native runtime",
    "upstreamRepository": "https://github.com/mvdevs/jk2mv",
    "sourceCommit": jk2mv_commit,
    "mvsdkRepository": "https://github.com/mvdevs/mvsdk",
    "mvsdkCommit": mvsdk_commit,
    "nativeBuildCompleted": True,
    "native16kAligned": True,
    "nativeBuildAbi": "arm64-v8a",
    "androidSdlHostVerified": False,
    "commercialGameDataBundled": False,
    "nativeLibrariesExpected": sorted(packaged_expected),
    "nativeLibrariesPackaged": sorted(packaged_expected),
    "nativeLibrarySha256": {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files + shared_runtime
    },
    "runtimeAssetsExpected": sorted(assets),
    "runtimeAssetSha256": {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in assets.items()},
    "engineAssets": [
        "openjk/jk2mv/base/assetsmv.pk3",
        "openjk/jk2mv/base/assetsmv2.pk3",
    ],
    "engineAssetSha256": {
        "openjk/jk2mv/base/" + name: hashlib.sha256(path.read_bytes()).hexdigest()
        for name, path in assets.items()
    },
    "sdlSoname": "libOJK2.so",
    "sdlLoadLibraryNames": ["OJK2", "GL", "jk2mvmenu", "jk2mvmp"],
}
manifest_path.parent.mkdir(parents=True, exist_ok=True)
manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
print("PASS: JK2MV source, ARM64 client/menu libraries, and runtime-only assets verified.")
PYVERIFY

echo "PASS: Jedi Outcast Multiplayer ARM64 native runtime and support assets staged separately from OpenJK."
