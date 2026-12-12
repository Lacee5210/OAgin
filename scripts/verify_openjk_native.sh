#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LIBDIR="${1:-$ROOT/openjk-runtime/src/main/jniLibs/arm64-v8a}"
MANIFEST="$ROOT/openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json"
SOURCE="${OPENJK_SOURCE_DIR:-$ROOT/openjk-runtime/src/main/jni/OpenJK}"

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
p.write_text(json.dumps(d, indent=2) + '\n', encoding='utf-8')
PYINVALIDATE

[[ -d "$SOURCE" && -f "$SOURCE/CMakeLists.txt" ]] || {
  echo "ERROR: OpenJK source tree is missing: $SOURCE" >&2; exit 2;
}
[[ -d "$LIBDIR" ]] || { echo "ERROR: ARM64 native library directory is missing: $LIBDIR" >&2; exit 3; }

python3 - "$SOURCE" "$LIBDIR" "$MANIFEST" <<'PYVERIFY'
import hashlib, json, os, re, struct, sys
from pathlib import Path

source, root, manifest_path = map(Path, sys.argv[1:])
manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
source_markers = {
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
            raise SystemExit(f'ERROR: OpenJK Android source patch is incomplete: {path.relative_to(source)}: {marker}')

expected = {
    'libOJK2.so', 'libGL.so', 'libjagame.so', 'librdsp-vanilla.so', 'libopenjk_sp.so',
    'libjospgame.so', 'librdjosp-vanilla.so', 'libopenjo_sp.so',
    'libjampgame.so', 'libcgame.so', 'libui.so', 'librd-vanilla.so', 'libopenjk_mp.so', 'libc++_shared.so',
}
files = sorted(p for p in root.iterdir() if p.name.endswith('.so'))
names = {p.name for p in files}
if names != expected or len(files) != len(expected):
    missing, extra = sorted(expected - names), sorted(names - expected)
    raise SystemExit(f'ERROR: native library inventory mismatch; missing={missing}, extra={extra}')

# The HIDAPI JNI callbacks must target the relocated Java package used by
# com.oagin.openjk.sdl.HIDDeviceManager, otherwise SDL crashes during Activity creation.
openjk_sdl = (root / 'libOJK2.so').read_bytes()
required_hid_callbacks = (
    b'Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceRegisterCallback',
    b'Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceReleaseCallback',
    b'Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceConnected',
    b'Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceOpenPending',
    b'Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceOpenResult',
    b'Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceDisconnected',
    b'Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceInputReport',
    b'Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceFeatureReport',
)
missing_hid = [name.decode('ascii') for name in required_hid_callbacks if name not in openjk_sdl]
if missing_hid:
    raise SystemExit(f'ERROR: OpenJK SDL HIDAPI JNI callbacks are not registered for OAgin Java package: {missing_hid}')
if b'Java_org_libsdl_app_HIDDeviceManager_' in openjk_sdl:
    raise SystemExit('ERROR: OpenJK SDL still exports HIDAPI JNI callbacks for the old org.libsdl.app package.')
print('PASS: OpenJK SDL HIDAPI JNI callbacks match com.oagin.openjk.sdl.HIDDeviceManager.')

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
if manifest.get('commercialGameDataBundled') is not False:
    raise SystemExit('ERROR: commercial Jedi data must never be included in this package.')

hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
manifest['nativeBuildCompleted'] = True
manifest['native16kAligned'] = True
manifest['nativeBuildAbi'] = 'arm64-v8a'
manifest['nativeLibrariesExpected'] = sorted(expected)
manifest['nativeLibrariesPackaged'] = sorted(expected)
manifest['nativeLibrarySha256'] = hashes
manifest_path.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
print('PASS: native runtime inventory and provenance recorded.')
print('NOTE: androidSdlHostVerified remains a separate device-smoke-test gate.')
PYVERIFY
