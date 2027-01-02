#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LIBDIR="${1:-$ROOT/openjk-runtime/src/main/jniLibs/arm64-v8a}"
MANIFEST="$ROOT/openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json"
SOURCE="${OPENJK_SOURCE_DIR:-$ROOT/openjk-runtime/src/main/jni/OpenJK}"
JK2MV_SOURCE="${JK2MV_SOURCE_DIR:-$ROOT/openjk-runtime/src/main/jni/JK2MV}"
JK2MV_ASSET="${JK2MV_ASSET_PATH:-$ROOT/openjk-runtime/src/main/assets/jk2mv/base/oagin-jk2mv-assetsmv-7d6014-4c7c46.pk3}"

# Any failed verification must clear a previous successful native-build record.
python3 - "$MANIFEST" <<'PYINVALIDATE'
import json, pathlib, sys
p = pathlib.Path(sys.argv[1])
d = json.loads(p.read_text(encoding='utf-8'))
d['nativeBuildCompleted'] = False
d['native16kAligned'] = False
d['nativeBuildAbi'] = ''
d['nativeLibrariesPackaged'] = []
d['nativeLibrarySha256'] = {}
d['jk2mvAssetsBuilt'] = False
d['jk2mvAssetsFileName'] = ''
d['jk2mvAssetsStagedFileName'] = ''
d['jk2mvAssetsSha256'] = ''
d['jk2mvAssetsSize'] = 0
d['jk2mvAssetsStagedFileName'] = ''
p.write_text(json.dumps(d, indent=2) + '\n', encoding='utf-8')
PYINVALIDATE

[[ -d "$SOURCE" && -f "$SOURCE/CMakeLists.txt" ]] || {
  echo "ERROR: OpenJK source tree is missing: $SOURCE" >&2; exit 2;
}
[[ -d "$JK2MV_SOURCE" && -f "$JK2MV_SOURCE/CMakeLists.txt" ]] || {
  echo "ERROR: JK2MV source tree is missing: $JK2MV_SOURCE" >&2; exit 2;
}
[[ -s "$JK2MV_ASSET" ]] || {
  echo "ERROR: generated JK2MV base/assetsmv.pk3 is missing: $JK2MV_ASSET" >&2; exit 2;
}
[[ -d "$LIBDIR" ]] || { echo "ERROR: ARM64 native library directory is missing: $LIBDIR" >&2; exit 3; }

# The JK2MV Android loader uses System.loadLibrary() and dlsym(); verify the
# required exports in the real dynamic symbol tables before attesting success.
READELF="${OAGIN_OPENJK_READELF:-}"
if [[ -z "$READELF" && -n "${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}" ]]; then
  # shellcheck source=scripts/android_ndk_host.sh
  source "$ROOT/scripts/android_ndk_host.sh"
  oagin_ndk_init "${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT}}" || {
    echo "ERROR: could not resolve the Android NDK llvm-readelf." >&2; exit 3;
  }
  READELF="$OAGIN_NDK_READELF"
fi
[[ -n "$READELF" && -x "$READELF" ]] || {
  echo "ERROR: Android NDK llvm-readelf is required for JK2MV dynamic-export verification." >&2; exit 3;
}
for module in libjk2mpgame_arm64.so libcgame_arm64.so libui_arm64.so libjk2mvmenu_arm64.so; do
  table="$("$READELF" --dyn-syms --wide "$LIBDIR/$module")"
  for symbol in vmMain dllEntry; do
    if ! printf '%s\n' "$table" | awk -v sym="$symbol" '$5 == "GLOBAL" && $6 == "DEFAULT" && $8 == sym { found = 1 } END { exit !found }'; then
      echo "ERROR: $module does not export GLOBAL DEFAULT $symbol for JK2MV Sys_LoadModuleLibrary()." >&2
      exit 3
    fi
  done
  echo "PASS: GLOBAL DEFAULT vmMain and dllEntry exports verified for $module."
done
CLIENT_SYMBOLS="$("$READELF" --dyn-syms --wide "$LIBDIR/libjk2mvmp.so")"
if ! printf '%s\n' "$CLIENT_SYMBOLS" | awk '$5 == "GLOBAL" && $6 == "DEFAULT" && $8 == "SDL_main" { found = 1 } END { exit !found }'; then
  echo "ERROR: libjk2mvmp.so does not export GLOBAL DEFAULT SDL_main for the SDL Android host." >&2
  exit 3
fi
echo "PASS: GLOBAL DEFAULT SDL_main entry point verified."

python3 - "$SOURCE" "$LIBDIR" "$MANIFEST" "$JK2MV_SOURCE" "$JK2MV_ASSET" <<'PYVERIFY'
import hashlib, json, os, re, struct, sys, zipfile, subprocess
from pathlib import Path

source, root, manifest_path, jk2mv_source, jk2mv_asset = map(Path, sys.argv[1:])
manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
source_markers = {
    jk2mv_source / 'CMakeLists.txt': [
        'OAGIN_ANDROID_NATIVE_PORT_ROOT', 'OAGIN_ANDROID_NATIVE_PORT_BUNDLED_DEPS',
        'OAGIN_ANDROID_NATIVE_PORT_OUTPUT_ROOT',
    ],
    jk2mv_source / 'src/CMakeLists.txt': [
        'OAGIN_ANDROID_NATIVE_PORT_GRAPHICS_AUDIO', 'OAGIN_ANDROID_NATIVE_PORT_LINK',
        'OAGIN_ANDROID_NATIVE_PORT_SHARED_CLIENT',
        'OAGIN_ANDROID_NATIVE_PORT_NO_QVM_ASSET_DEPENDENCY',
        'OAGIN_ANDROID_NATIVE_PORT_MODULE_PREFIX',
    ],
    jk2mv_source / 'src/mvsdk/code/game/CMakeLists.txt': [
        'OAGIN_ANDROID_NATIVE_PORT_GAME_PREFIX',
    ],
    jk2mv_source / 'src/mvsdk/code/cgame/CMakeLists.txt': [
        'OAGIN_ANDROID_NATIVE_PORT_CGAME_PREFIX',
    ],
    jk2mv_source / 'src/mvsdk/code/ui/CMakeLists.txt': [
        'OAGIN_ANDROID_NATIVE_PORT_UI_PREFIX',
    ],
    jk2mv_source / 'src/mvsdk/CMakeLists.txt': [
        'OAGIN_ANDROID_NATIVE_PORT_DISABLE_CROSS_QVM',
        'OAGIN_ANDROID_NATIVE_PORT_OUTPUT_ROOT',
    ],
    jk2mv_source / 'src/sys/sys_unix.cpp': [
        'OAGIN_ANDROID_NATIVE_PORT_MODULE_SONAME',
        'OAGIN_ANDROID_NATIVE_PORT_MODULE_PRIVATE_PATH',
        'OAGIN_ANDROID_MODULE_LOAD_FAILURE_DEFERRED',
        'OAGIN_ANDROID_NATIVE_SIGNAL_BRIDGE_DECLARATIONS',
        'OAGIN_ANDROID_NATIVE_LOG_INIT',
        'OAGIN_ANDROID_NATIVE_SIGNAL_CONTEXT_GUARD',
        'OAGIN_ANDROID_NATIVE_SIGNAL_TRACE_GUARD',
        'OAGIN_ANDROID_NATIVE_SIGNAL_DIAGNOSTICS_BEGIN',
        'OAGIN_ANDROID_NATIVE_SIGNAL_DIAGNOSTICS_END',
    ],
    jk2mv_source / 'src/sys/sys_main.cpp': [
        '#include <SDL_main.h>',
        'OAGIN_ANDROID_NATIVE_STARTUP_LOGGING_INCLUDE',
        'OAGIN_ANDROID_NATIVE_LOG_HELPERS',
        'OAGIN_ANDROID_NATIVE_CONSOLE_LOG',
        'OAGIN_ANDROID_NATIVE_LOG_PHASE_CONSOLE',
        'OAGIN_ANDROID_NATIVE_LOG_PHASE_COMMON',
    ],
    jk2mv_source / 'src/sdl/sdl_window.cpp': [
        'OAGIN_ANDROID_NATIVE_PORT_GLES_CONTEXT',
        'OAGIN_ANDROID_NATIVE_PORT_GL4ES_DLSYM_INCLUDE',
        'OAGIN_ANDROID_NATIVE_PORT_GL4ES_PROC_RESOLVER',
        'OAGIN_ANDROID_GL4ES_PRIVATE_LIBRARY_FIRST',
        'OAGIN_ANDROID_GL4ES_EXTENSION_PROC_ADDRESS',
    ],
    jk2mv_source / 'src/renderer/tr_init.cpp': [
        'OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK',
    ],
    jk2mv_source / 'src/renderer/tr_shader.cpp': [
        'OAGIN_ANDROID_GLOW_CAPABILITY_GATE_DECL',
        'OAGIN_JK2MV_GLOW_SHADER_SKIP_LOG',
        'OAGIN_ANDROID_GLOW_CAPABILITY_GATE_VERTEX',
        'OAGIN_JK2MV_GLOW_VERTEX_PROGRAM_FAILSAFE',
        'OAGIN_ANDROID_GLOW_CAPABILITY_GATE_COMBINER',
        'OAGIN_ANDROID_GLOW_CAPABILITY_GATE_FRAGMENT',
        'OAGIN_JK2MV_GLOW_FRAGMENT_PROGRAM_FAILSAFE',
        'OAGIN_JK2MV_SHADER_INIT_PHASES',
        'OAGIN_JK2MV_SHADER_INTERNAL_COMPLETE',
        'OAGIN_JK2MV_SHADER_FILES_COMPLETE',
        'OAGIN_JK2MV_SHADER_INIT_COMPLETE',
    ],
    jk2mv_source / 'src/client/snd_local.h': [
        'OAGIN_ANDROID_NATIVE_PORT_SDL_AUDIO',
    ],
    jk2mv_source / 'src/mvsdk/code/game/g_main.c': [
        'LIBEXPORT intptr_t vmMain',
    ],
    jk2mv_source / 'src/mvsdk/code/game/g_syscalls.c': [
        'LIBEXPORT void dllEntry',
    ],
    jk2mv_source / 'src/mvsdk/code/cgame/cg_main.c': [
        'LIBEXPORT intptr_t vmMain',
    ],
    jk2mv_source / 'src/mvsdk/code/cgame/cg_syscalls.c': [
        'LIBEXPORT void dllEntry',
    ],
    jk2mv_source / 'src/mvsdk/code/ui/ui_main.c': [
        'LIBEXPORT intptr_t vmMain',
    ],
    jk2mv_source / 'src/mvsdk/code/ui/ui_syscalls.c': [
        'LIBEXPORT void dllEntry',
    ],
    source / 'CMakeLists.txt': [
        'OAGIN_ANDROID_NATIVE_PORT_ROOT', 'OAGIN_ANDROID_NATIVE_PORT_OPTIONS',
        'OAGIN_ANDROID_NATIVE_PORT_DEPS', 'OAGIN_ANDROID_NATIVE_PORT_SDL_SONAME', 'openjk_sp', 'openjo_sp',
        'set(BuildMPEngine ON CACHE BOOL "" FORCE)', 'set(MPEngine "openjk_mp")',
    ],
    source / 'code/CMakeLists.txt': [
        'add_library(${ProjectName} SHARED ${SPEngineFiles})',
        'OAGIN_ANDROID_NATIVE_PORT_ENGINE_LINK',
    ],
    source / 'codemp/CMakeLists.txt': [
        'add_library(${MPEngine} SHARED ${MPEngineFiles})',
        'OAGIN_ANDROID_NATIVE_PORT_MP_ENGINE_LINK',
    ],
    source / 'codemp/rd-vanilla/CMakeLists.txt': [
        '${OAGIN_GL4ES_SOURCE_DIR}/include', 'NOT ANDROID',
    ],
    source / 'codemp/client/cl_main.cpp': [
        'OAGIN_ANDROID_NATIVE_PORT_MP_RENDERER_LOAD',
    ],
    source / 'shared/sdl/sdl_window.cpp': [
        'OAGIN_ANDROID_NATIVE_PORT_GL4ES_PROC_RESOLVER',
        'OAGIN_ANDROID_GL4ES_PRIVATE_LIBRARY_FIRST',
        'OAGIN_ANDROID_GL4ES_EXTENSION_PROC_ADDRESS',
    ],
    source / 'code/rd-vanilla/tr_init.cpp': [
        'OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK',
    ],
    source / 'codemp/rd-vanilla/tr_init.cpp': [
        'OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK',
    ],
    source / 'shared/sys/sys_main.cpp': [
        '#include <SDL_main.h>', 'Sys_LoadAndroidNativeLibrary',
        'if (!library) library = Sys_LoadLibrary(libraryName);',
        'OAGIN_ANDROID_NATIVE_PORT_GAME_DLL_SONAME_FALLBACK',
        'if (!libHandle) libHandle = Sys_LoadAndroidNativeLibrary(filename);',
    ],
}
for path, markers in source_markers.items():
    text = path.read_text(encoding='utf-8', errors='replace')
    for marker in markers:
        if marker not in text:
            relative = path.relative_to(source) if path.is_relative_to(source) else path
            raise SystemExit(f'ERROR: Android source patch is incomplete: {relative}: {marker}')

# Verify that JK2MV can actually reopen SDL-preloaded modules from the extracted
# Android nativeLibraryDir; a bare SONAME fallback alone is insufficient on
# devices whose linker namespace does not search that directory.
jk2mv_loader = (jk2mv_source / 'src/sys/sys_unix.cpp').read_text(encoding='utf-8')
loader_start = jk2mv_loader.index("void *Sys_LoadModuleLibrary(")
loader_end = jk2mv_loader.find("\n}\n", loader_start)
if loader_end < 0:
    raise SystemExit("ERROR: JK2MV Sys_LoadModuleLibrary() body is incomplete.")
module_loader = jk2mv_loader[loader_start:loader_end + 2]
loader_fragments = (
    'getenv("OAGIN_OPENJK_NATIVE_LIB_DIR")',
    'Com_sprintf(nativePath, sizeof(nativePath), "%s/%s", nativeDir, soname)',
    'dlopen(nativePath, RTLD_NOW | RTLD_LOCAL)',
    'dlopen(soname, RTLD_NOW | RTLD_LOCAL)',
    'OAGIN_JK2MV_MODULE_LOAD',
)
for fragment in loader_fragments:
    if fragment not in module_loader:
        raise SystemExit(f'ERROR: JK2MV Android module loader contract is incomplete: {fragment}')
if module_loader.index('dlopen(nativePath, RTLD_NOW | RTLD_LOCAL)') > module_loader.index('dlopen(soname, RTLD_NOW | RTLD_LOCAL)'):
    raise SystemExit('ERROR: JK2MV must resolve the absolute nativeLibraryDir path before trying a bare SONAME.')

# VM_Create("jk2mvmenu", ..., mvOverride=true) uses the second path below.
# Both original path-failure returns must be desktop-only; otherwise mvOverride
# exits before the Android nativeLibraryDir fallback can run.
failure_marker = 'OAGIN_ANDROID_MODULE_LOAD_FAILURE_DEFERRED'
fallback_pos = module_loader.find('char soname[MAX_QPATH];')
if fallback_pos < 0:
    raise SystemExit('ERROR: JK2MV Android nativeLibraryDir fallback anchor is missing.')
pre_fallback = module_loader[:fallback_pos]
early_returns = re.findall(r'(?m)^[ \t]*return NULL;[ \t]*(?:/\*.*?\*/)?
expected = {
    'libOJK2.so', 'libGL.so', 'libjagame.so', 'librdsp-vanilla.so', 'libopenjk_sp.so',
    'libjospgame.so', 'librdjosp-vanilla.so', 'libopenjo_sp.so',
    'libjampgame.so', 'libcgame.so', 'libui.so', 'librd-vanilla.so', 'libopenjk_mp.so',
    'libjk2mpgame_arm64.so', 'libcgame_arm64.so', 'libui_arm64.so',
    'libjk2mvmenu_arm64.so', 'libjk2mvmp.so', 'libc++_shared.so',
}
files = sorted(p for p in root.iterdir() if p.name.endswith('.so'))
names = {p.name for p in files}
if names != expected or len(files) != len(expected):
    missing, extra = sorted(expected - names), sorted(names - expected)
    raise SystemExit(f'ERROR: native library inventory mismatch; missing={missing}, extra={extra}')

system_libraries = {
    'libandroid.so', 'libc.so', 'libdl.so', 'libm.so', 'liblog.so', 'libz.so',
    'libEGL.so', 'libGLESv1_CM.so', 'libGLESv2.so', 'libGLESv3.so', 'libOpenSLES.so',
    'libaaudio.so', 'libvulkan.so', 'libjnigraphics.so', 'libmediandk.so',
    'libnativewindow.so', 'libsync.so', 'libatomic.so', 'libunwind.so', 'libcamera2ndk.so',
}

def inspect_elf(path: Path):
    if path.is_symlink() or not path.is_file():
        raise SystemExit(f'ERROR: non-regular native library: {path.name}')
    with path.open('rb') as f:
        header = f.read(64)
        if len(header) != 64 or header[:4] != b'\x7fELF' or header[4] != 2 or header[5] != 1:
            raise SystemExit(f'ERROR: {path.name} is not little-endian ELF64')
        if struct.unpack_from('<H', header, 16)[0] != 3:
            raise SystemExit(f'ERROR: {path.name} is not ET_DYN')
        machine = struct.unpack_from('<H', header, 18)[0]
        if machine != 183:
            raise SystemExit(f'ERROR: {path.name} is not AArch64 (e_machine={machine})')
        size = os.fstat(f.fileno()).st_size
        phoff = struct.unpack_from('<Q', header, 32)[0]
        ehsize = struct.unpack_from('<H', header, 52)[0]
        phentsize, phnum = struct.unpack_from('<HH', header, 54)
        if ehsize != 64 or phentsize < 56 or not 1 <= phnum <= 4096 or phoff + phentsize * phnum > size:
            raise SystemExit(f'ERROR: malformed program-header table in {path.name}')
        f.seek(phoff)
        loads, dynamics = [], []
        for _ in range(phnum):
            record = f.read(phentsize)
            if len(record) != phentsize:
                raise SystemExit(f'ERROR: truncated program-header table in {path.name}')
            fields = struct.unpack_from('<IIQQQQQQ', record, 0)
            ptype, poff, vaddr, filesz, memsz, align = fields[0], fields[2], fields[3], fields[5], fields[6], fields[7]
            if ptype in (1, 2) and (filesz > memsz or poff > size or filesz > size - poff):
                raise SystemExit(f'ERROR: invalid segment bounds in {path.name}')
            if ptype == 1: loads.append((poff, vaddr, filesz, align))
            elif ptype == 2: dynamics.append((poff, filesz))
        if not loads: raise SystemExit(f'ERROR: no PT_LOAD segments in {path.name}')
        for off, vaddr, _, align in loads:
            if align < 0x4000 or align & (align - 1) or off % 0x4000 != vaddr % 0x4000:
                raise SystemExit(f'ERROR: {path.name} is not 16 KB ELF page-aligned')
        needed, strtab_vaddr, strtab_size = [], None, None
        for off, dsize in dynamics:
            if dsize % 16 or dsize > 16 * 1024 * 1024:
                raise SystemExit(f'ERROR: invalid PT_DYNAMIC size in {path.name}')
            f.seek(off)
            for _ in range(dsize // 16):
                pair = f.read(16)
                if len(pair) != 16: raise SystemExit(f'ERROR: truncated PT_DYNAMIC in {path.name}')
                tag, val = struct.unpack('<qQ', pair)
                if tag == 0: break
                if tag == 1: needed.append(val)
                elif tag == 5: strtab_vaddr = val
                elif tag == 10: strtab_size = val
        deps = []
        if needed:
            if strtab_vaddr is None or strtab_size is None or strtab_size > 16 * 1024 * 1024:
                raise SystemExit(f'ERROR: no bounded DT_STRTAB in {path.name}')
            strtab_off = None
            for off, vaddr, filesz, _ in loads:
                if vaddr <= strtab_vaddr < vaddr + filesz:
                    strtab_off = off + strtab_vaddr - vaddr; break
            if strtab_off is None or strtab_off + strtab_size > size:
                raise SystemExit(f'ERROR: DT_STRTAB outside ELF in {path.name}')
            f.seek(strtab_off); strings = f.read(strtab_size)
            for index in needed:
                if index >= len(strings): raise SystemExit(f'ERROR: DT_NEEDED offset out of range in {path.name}')
                end = strings.find(b'\0', index)
                if end < 0: raise SystemExit(f'ERROR: malformed DT_NEEDED in {path.name}')
                try: dep = strings[index:end].decode('ascii')
                except UnicodeDecodeError: raise SystemExit(f'ERROR: non-ASCII DT_NEEDED in {path.name}')
                if not re.fullmatch(r'lib[A-Za-z0-9_+.-]+\.so', dep):
                    raise SystemExit(f'ERROR: unsafe DT_NEEDED name in {path.name}: {dep}')
                deps.append(dep)
        return deps

needed = {}
for path in files:
    needed[path.name] = inspect_elf(path)
    print(f'PASS {path.name}: ELF64/AArch64 ET_DYN, 16 KB PT_LOAD alignment')
for owner, dependencies in needed.items():
    unresolved = sorted({dep for dep in dependencies if dep not in names and dep not in system_libraries})
    if unresolved:
        raise SystemExit(f'ERROR: unresolved DT_NEEDED for {owner}: {unresolved}')
print('PASS: native DT_NEEDED closure is complete.')

# Every dynamically loaded JK2MV VM module must export the ABI entry points
# that Sys_LoadModuleLibrary resolves with dlsym().
NDK_ROOT = os.environ.get('ANDROID_NDK_HOME') or os.environ.get('ANDROID_NDK_ROOT')
readelf = os.environ.get('OAGIN_NDK_READELF', '')
if not readelf and NDK_ROOT:
    candidates = sorted((Path(NDK_ROOT) / 'toolchains/llvm/prebuilt').glob('*/bin/llvm-readelf'))
    if candidates:
        readelf = str(candidates[0])
if not readelf:
    import shutil
    readelf = shutil.which('llvm-readelf') or ''
if not readelf or not Path(readelf).is_file():
    raise SystemExit('ERROR: llvm-readelf is required to verify JK2MV module ABI exports.')

jk2mv_modules = (
    'libjk2mpgame_arm64.so',
    'libcgame_arm64.so',
    'libui_arm64.so',
    'libjk2mvmenu_arm64.so',
)
main_client_symbols = subprocess.check_output(
    [readelf, '--dyn-syms', '--wide', str(root / 'libjk2mvmp.so')], text=True
)
if not any(
    len(fields := line.split()) >= 8
    and fields[3] == 'FUNC'
    and fields[4] == 'GLOBAL'
    and fields[5] == 'DEFAULT'
    and fields[7].split('@', 1)[0] == 'SDL_main'
    for line in main_client_symbols.splitlines()
):
    raise SystemExit('ERROR: libjk2mvmp.so does not export GLOBAL DEFAULT SDL_main for the SDL Android host.')
print('PASS libjk2mvmp.so: GLOBAL DEFAULT SDL_main entry point')

for module in jk2mv_modules:
    output = subprocess.check_output([readelf, '--dyn-syms', '--wide', str(root / module)], text=True)
    for symbol in ('vmMain', 'dllEntry'):
        found = any(
            len(fields := line.split()) >= 8
            and fields[3] == 'FUNC'
            and fields[4] == 'GLOBAL'
            and fields[5] == 'DEFAULT'
            and fields[7].split('@', 1)[0] == symbol
            for line in output.splitlines()
        )
        if not found:
            raise SystemExit(f'ERROR: {module} does not export GLOBAL DEFAULT {symbol}.')
    print(f'PASS {module}: GLOBAL DEFAULT vmMain and dllEntry exports')

if manifest.get('schemaVersion') != 1 or manifest.get('upstreamRepository') != 'https://github.com/JACoders/OpenJK':
    raise SystemExit('ERROR: provenance schema or upstream repository mismatch.')
archive_sha = 'f68fcd6815f4938a3bbbdf3005a9a7c71276c3d695bf15b528c847adaaf59295'
if manifest.get('sourceArchiveSha256', '').lower() != archive_sha:
    raise SystemExit('ERROR: source archive SHA-256 does not match the reviewed OpenJK upload.')
commit = ''
if (source / '.git').is_dir():
    import subprocess
    commit = subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip().lower()
    if not re.fullmatch(r'[0-9a-f]{40}', commit): raise SystemExit('ERROR: invalid OpenJK Git commit.')
    manifest['sourceCommit'] = commit
else:
    expected_revision = 'archive-sha256:' + archive_sha
    if manifest.get('sourceRevision') != expected_revision:
        raise SystemExit('ERROR: source archive revision is not recorded correctly.')
if manifest.get('androidActivityImported') is not True:
    raise SystemExit('ERROR: SDL2 Android Activity source has not been imported and checked by bootstrap.')

# Both open-source dependencies are pinned independently; a moving submodule
# or a silently updated client must never enter a signed OAgin native package.
expected_jk2mv = manifest.get('jk2mvSourceCommit', '')
expected_mvsdk = manifest.get('mvsdkSourceCommit', '')
actual_jk2mv = subprocess.check_output(['git', '-C', str(jk2mv_source), 'rev-parse', 'HEAD'], text=True).strip().lower()
actual_mvsdk = subprocess.check_output(['git', '-C', str(jk2mv_source / 'src/mvsdk'), 'rev-parse', 'HEAD'], text=True).strip().lower()
if not re.fullmatch(r'[0-9a-f]{40}', expected_jk2mv) or actual_jk2mv != expected_jk2mv:
    raise SystemExit('ERROR: JK2MV source checkout differs from the provenance-pinned commit.')
if not re.fullmatch(r'[0-9a-f]{40}', expected_mvsdk) or actual_mvsdk != expected_mvsdk:
    raise SystemExit('ERROR: MVSDK source checkout differs from the provenance-pinned commit.')

# Validate the GPL menu/compatibility PK3 generated from the same pinned JK2MV tree.
if not jk2mv_asset.is_file() or jk2mv_asset.stat().st_size < 22:
    raise SystemExit('ERROR: generated JK2MV menu/compatibility PK3 is missing or too small.')
try:
    with zipfile.ZipFile(jk2mv_asset) as archive:
        if archive.testzip() is not None or not archive.namelist():
            raise SystemExit('ERROR: generated JK2MV menu/compatibility PK3 failed ZIP integrity checks.')
except zipfile.BadZipFile as exc:
    raise SystemExit('ERROR: generated JK2MV menu/compatibility PK3 is not a valid ZIP: ' + str(exc))
if manifest.get('commercialGameDataBundled') is not False:
    raise SystemExit('ERROR: commercial Jedi data must never be included in this package.')

hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
manifest['nativeBuildCompleted'] = True
manifest['native16kAligned'] = True
manifest['nativeBuildAbi'] = 'arm64-v8a'
manifest['nativeLibrariesExpected'] = sorted(expected)
manifest['nativeLibrariesPackaged'] = sorted(expected)
manifest['nativeLibrarySha256'] = hashes
manifest['jk2mvAssetsBuilt'] = True
manifest['jk2mvAssetsFileName'] = 'oagin-jk2mv-assetsmv-7d6014-4c7c46.pk3'
manifest['jk2mvAssetsStagedFileName'] = 'assetsmv.pk3'
manifest['jk2mvAssetsStagedFileName'] = 'assetsmv.pk3'
manifest['jk2mvAssetsSha256'] = hashlib.sha256(jk2mv_asset.read_bytes()).hexdigest()
manifest['jk2mvAssetsSize'] = jk2mv_asset.stat().st_size
manifest_path.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
print('PASS: native runtime inventory and provenance recorded.')
print('NOTE: androidSdlHostVerified remains a separate device-smoke-test gate.')
PYVERIFY
, pre_fallback)
guarded_returns = re.findall(
    r'#if !defined\(__ANDROID__\)\s*return NULL; '
    r'/\* OAGIN_ANDROID_MODULE_LOAD_FAILURE_DEFERRED \*/\s*#endif',
    pre_fallback,
)
if len(early_returns) != 2 or len(guarded_returns) != 2 or module_loader.count(failure_marker) != 2:
    raise SystemExit(
        'ERROR: both JK2MV module-load failure returns must be guarded for desktop only before Android fallback.'
    )
if pre_fallback.count(failure_marker) != 2:
    raise SystemExit('ERROR: a JK2MV module-load failure return remains after the Android fallback.')
print('PASS: both JK2MV path failures defer on Android, so mvOverride reaches nativeLibraryDir/SONAME loading.')
print('PASS: JK2MV Android VM modules resolve from the extracted nativeLibraryDir before the SONAME fallback.')

expected = {
    'libOJK2.so', 'libGL.so', 'libjagame.so', 'librdsp-vanilla.so', 'libopenjk_sp.so',
    'libjospgame.so', 'librdjosp-vanilla.so', 'libopenjo_sp.so',
    'libjampgame.so', 'libcgame.so', 'libui.so', 'librd-vanilla.so', 'libopenjk_mp.so',
    'libjk2mpgame_arm64.so', 'libcgame_arm64.so', 'libui_arm64.so',
    'libjk2mvmenu_arm64.so', 'libjk2mvmp.so', 'libc++_shared.so',
}
files = sorted(p for p in root.iterdir() if p.name.endswith('.so'))
names = {p.name for p in files}
if names != expected or len(files) != len(expected):
    missing, extra = sorted(expected - names), sorted(names - expected)
    raise SystemExit(f'ERROR: native library inventory mismatch; missing={missing}, extra={extra}')

system_libraries = {
    'libandroid.so', 'libc.so', 'libdl.so', 'libm.so', 'liblog.so', 'libz.so',
    'libEGL.so', 'libGLESv1_CM.so', 'libGLESv2.so', 'libGLESv3.so', 'libOpenSLES.so',
    'libaaudio.so', 'libvulkan.so', 'libjnigraphics.so', 'libmediandk.so',
    'libnativewindow.so', 'libsync.so', 'libatomic.so', 'libunwind.so', 'libcamera2ndk.so',
}

def inspect_elf(path: Path):
    if path.is_symlink() or not path.is_file():
        raise SystemExit(f'ERROR: non-regular native library: {path.name}')
    with path.open('rb') as f:
        header = f.read(64)
        if len(header) != 64 or header[:4] != b'\x7fELF' or header[4] != 2 or header[5] != 1:
            raise SystemExit(f'ERROR: {path.name} is not little-endian ELF64')
        if struct.unpack_from('<H', header, 16)[0] != 3:
            raise SystemExit(f'ERROR: {path.name} is not ET_DYN')
        machine = struct.unpack_from('<H', header, 18)[0]
        if machine != 183:
            raise SystemExit(f'ERROR: {path.name} is not AArch64 (e_machine={machine})')
        size = os.fstat(f.fileno()).st_size
        phoff = struct.unpack_from('<Q', header, 32)[0]
        ehsize = struct.unpack_from('<H', header, 52)[0]
        phentsize, phnum = struct.unpack_from('<HH', header, 54)
        if ehsize != 64 or phentsize < 56 or not 1 <= phnum <= 4096 or phoff + phentsize * phnum > size:
            raise SystemExit(f'ERROR: malformed program-header table in {path.name}')
        f.seek(phoff)
        loads, dynamics = [], []
        for _ in range(phnum):
            record = f.read(phentsize)
            if len(record) != phentsize:
                raise SystemExit(f'ERROR: truncated program-header table in {path.name}')
            fields = struct.unpack_from('<IIQQQQQQ', record, 0)
            ptype, poff, vaddr, filesz, memsz, align = fields[0], fields[2], fields[3], fields[5], fields[6], fields[7]
            if ptype in (1, 2) and (filesz > memsz or poff > size or filesz > size - poff):
                raise SystemExit(f'ERROR: invalid segment bounds in {path.name}')
            if ptype == 1: loads.append((poff, vaddr, filesz, align))
            elif ptype == 2: dynamics.append((poff, filesz))
        if not loads: raise SystemExit(f'ERROR: no PT_LOAD segments in {path.name}')
        for off, vaddr, _, align in loads:
            if align < 0x4000 or align & (align - 1) or off % 0x4000 != vaddr % 0x4000:
                raise SystemExit(f'ERROR: {path.name} is not 16 KB ELF page-aligned')
        needed, strtab_vaddr, strtab_size = [], None, None
        for off, dsize in dynamics:
            if dsize % 16 or dsize > 16 * 1024 * 1024:
                raise SystemExit(f'ERROR: invalid PT_DYNAMIC size in {path.name}')
            f.seek(off)
            for _ in range(dsize // 16):
                pair = f.read(16)
                if len(pair) != 16: raise SystemExit(f'ERROR: truncated PT_DYNAMIC in {path.name}')
                tag, val = struct.unpack('<qQ', pair)
                if tag == 0: break
                if tag == 1: needed.append(val)
                elif tag == 5: strtab_vaddr = val
                elif tag == 10: strtab_size = val
        deps = []
        if needed:
            if strtab_vaddr is None or strtab_size is None or strtab_size > 16 * 1024 * 1024:
                raise SystemExit(f'ERROR: no bounded DT_STRTAB in {path.name}')
            strtab_off = None
            for off, vaddr, filesz, _ in loads:
                if vaddr <= strtab_vaddr < vaddr + filesz:
                    strtab_off = off + strtab_vaddr - vaddr; break
            if strtab_off is None or strtab_off + strtab_size > size:
                raise SystemExit(f'ERROR: DT_STRTAB outside ELF in {path.name}')
            f.seek(strtab_off); strings = f.read(strtab_size)
            for index in needed:
                if index >= len(strings): raise SystemExit(f'ERROR: DT_NEEDED offset out of range in {path.name}')
                end = strings.find(b'\0', index)
                if end < 0: raise SystemExit(f'ERROR: malformed DT_NEEDED in {path.name}')
                try: dep = strings[index:end].decode('ascii')
                except UnicodeDecodeError: raise SystemExit(f'ERROR: non-ASCII DT_NEEDED in {path.name}')
                if not re.fullmatch(r'lib[A-Za-z0-9_+.-]+\.so', dep):
                    raise SystemExit(f'ERROR: unsafe DT_NEEDED name in {path.name}: {dep}')
                deps.append(dep)
        return deps

needed = {}
for path in files:
    needed[path.name] = inspect_elf(path)
    print(f'PASS {path.name}: ELF64/AArch64 ET_DYN, 16 KB PT_LOAD alignment')
for owner, dependencies in needed.items():
    unresolved = sorted({dep for dep in dependencies if dep not in names and dep not in system_libraries})
    if unresolved:
        raise SystemExit(f'ERROR: unresolved DT_NEEDED for {owner}: {unresolved}')
print('PASS: native DT_NEEDED closure is complete.')

# Every dynamically loaded JK2MV VM module must export the ABI entry points
# that Sys_LoadModuleLibrary resolves with dlsym().
NDK_ROOT = os.environ.get('ANDROID_NDK_HOME') or os.environ.get('ANDROID_NDK_ROOT')
readelf = os.environ.get('OAGIN_NDK_READELF', '')
if not readelf and NDK_ROOT:
    candidates = sorted((Path(NDK_ROOT) / 'toolchains/llvm/prebuilt').glob('*/bin/llvm-readelf'))
    if candidates:
        readelf = str(candidates[0])
if not readelf:
    import shutil
    readelf = shutil.which('llvm-readelf') or ''
if not readelf or not Path(readelf).is_file():
    raise SystemExit('ERROR: llvm-readelf is required to verify JK2MV module ABI exports.')

jk2mv_modules = (
    'libjk2mpgame_arm64.so',
    'libcgame_arm64.so',
    'libui_arm64.so',
    'libjk2mvmenu_arm64.so',
)
main_client_symbols = subprocess.check_output(
    [readelf, '--dyn-syms', '--wide', str(root / 'libjk2mvmp.so')], text=True
)
if not any(
    len(fields := line.split()) >= 8
    and fields[3] == 'FUNC'
    and fields[4] == 'GLOBAL'
    and fields[5] == 'DEFAULT'
    and fields[7].split('@', 1)[0] == 'SDL_main'
    for line in main_client_symbols.splitlines()
):
    raise SystemExit('ERROR: libjk2mvmp.so does not export GLOBAL DEFAULT SDL_main for the SDL Android host.')
print('PASS libjk2mvmp.so: GLOBAL DEFAULT SDL_main entry point')

for module in jk2mv_modules:
    output = subprocess.check_output([readelf, '--dyn-syms', '--wide', str(root / module)], text=True)
    for symbol in ('vmMain', 'dllEntry'):
        found = any(
            len(fields := line.split()) >= 8
            and fields[3] == 'FUNC'
            and fields[4] == 'GLOBAL'
            and fields[5] == 'DEFAULT'
            and fields[7].split('@', 1)[0] == symbol
            for line in output.splitlines()
        )
        if not found:
            raise SystemExit(f'ERROR: {module} does not export GLOBAL DEFAULT {symbol}.')
    print(f'PASS {module}: GLOBAL DEFAULT vmMain and dllEntry exports')

if manifest.get('schemaVersion') != 1 or manifest.get('upstreamRepository') != 'https://github.com/JACoders/OpenJK':
    raise SystemExit('ERROR: provenance schema or upstream repository mismatch.')
archive_sha = 'f68fcd6815f4938a3bbbdf3005a9a7c71276c3d695bf15b528c847adaaf59295'
if manifest.get('sourceArchiveSha256', '').lower() != archive_sha:
    raise SystemExit('ERROR: source archive SHA-256 does not match the reviewed OpenJK upload.')
commit = ''
if (source / '.git').is_dir():
    import subprocess
    commit = subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip().lower()
    if not re.fullmatch(r'[0-9a-f]{40}', commit): raise SystemExit('ERROR: invalid OpenJK Git commit.')
    manifest['sourceCommit'] = commit
else:
    expected_revision = 'archive-sha256:' + archive_sha
    if manifest.get('sourceRevision') != expected_revision:
        raise SystemExit('ERROR: source archive revision is not recorded correctly.')
if manifest.get('androidActivityImported') is not True:
    raise SystemExit('ERROR: SDL2 Android Activity source has not been imported and checked by bootstrap.')

# Both open-source dependencies are pinned independently; a moving submodule
# or a silently updated client must never enter a signed OAgin native package.
expected_jk2mv = manifest.get('jk2mvSourceCommit', '')
expected_mvsdk = manifest.get('mvsdkSourceCommit', '')
actual_jk2mv = subprocess.check_output(['git', '-C', str(jk2mv_source), 'rev-parse', 'HEAD'], text=True).strip().lower()
actual_mvsdk = subprocess.check_output(['git', '-C', str(jk2mv_source / 'src/mvsdk'), 'rev-parse', 'HEAD'], text=True).strip().lower()
if not re.fullmatch(r'[0-9a-f]{40}', expected_jk2mv) or actual_jk2mv != expected_jk2mv:
    raise SystemExit('ERROR: JK2MV source checkout differs from the provenance-pinned commit.')
if not re.fullmatch(r'[0-9a-f]{40}', expected_mvsdk) or actual_mvsdk != expected_mvsdk:
    raise SystemExit('ERROR: MVSDK source checkout differs from the provenance-pinned commit.')

# Validate the GPL menu/compatibility PK3 generated from the same pinned JK2MV tree.
if not jk2mv_asset.is_file() or jk2mv_asset.stat().st_size < 22:
    raise SystemExit('ERROR: generated JK2MV menu/compatibility PK3 is missing or too small.')
try:
    with zipfile.ZipFile(jk2mv_asset) as archive:
        if archive.testzip() is not None or not archive.namelist():
            raise SystemExit('ERROR: generated JK2MV menu/compatibility PK3 failed ZIP integrity checks.')
except zipfile.BadZipFile as exc:
    raise SystemExit('ERROR: generated JK2MV menu/compatibility PK3 is not a valid ZIP: ' + str(exc))
if manifest.get('commercialGameDataBundled') is not False:
    raise SystemExit('ERROR: commercial Jedi data must never be included in this package.')

hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
manifest['nativeBuildCompleted'] = True
manifest['native16kAligned'] = True
manifest['nativeBuildAbi'] = 'arm64-v8a'
manifest['nativeLibrariesExpected'] = sorted(expected)
manifest['nativeLibrariesPackaged'] = sorted(expected)
manifest['nativeLibrarySha256'] = hashes
manifest['jk2mvAssetsBuilt'] = True
manifest['jk2mvAssetsFileName'] = 'oagin-jk2mv-assetsmv-7d6014-4c7c46.pk3'
manifest['jk2mvAssetsStagedFileName'] = 'assetsmv.pk3'
manifest['jk2mvAssetsStagedFileName'] = 'assetsmv.pk3'
manifest['jk2mvAssetsSha256'] = hashlib.sha256(jk2mv_asset.read_bytes()).hexdigest()
manifest['jk2mvAssetsSize'] = jk2mv_asset.stat().st_size
manifest_path.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
print('PASS: native runtime inventory and provenance recorded.')
print('NOTE: androidSdlHostVerified remains a separate device-smoke-test gate.')
PYVERIFY
