#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LIBDIR="${1:-$ROOT/xash3d-runtime/src/main/jniLibs/arm64-v8a}"
python3 - "$LIBDIR" <<'PY'
import json, os, re, struct, sys
from pathlib import Path

root = Path(sys.argv[1])
required = {"libXSH2.so", "libxash.so"}
system_libraries = {
    "libandroid.so", "libc.so", "libdl.so", "libm.so", "liblog.so", "libz.so",
    "libEGL.so", "libGLESv1_CM.so", "libGLESv2.so", "libOpenSLES.so", "libvulkan.so",
    "libjnigraphics.so", "libaaudio.so", "libnativewindow.so", "libmediandk.so",
    "libcamera2ndk.so", "libsync.so", "libatomic.so", "libunwind.so",
    # Android system STL stub: basic C++ ABI new/delete, not GNU libstdc++.
    "libstdc++.so",
}
if not root.is_dir():
    raise SystemExit(f"Native library directory does not exist: {root}")
files = sorted(p for p in root.iterdir() if p.name.endswith('.so'))
if len(files) > 64:
    raise SystemExit("Unreasonable native library count (>64); review the extracted APK contents.")
names = {p.name for p in files}
missing = required - names
if missing:
    raise SystemExit("Missing Xash3D Android native libraries: " + ", ".join(sorted(missing)))
if len(names) != len(files):
    raise SystemExit("Duplicate native library basenames are not allowed.")
if any(not re.fullmatch(r"lib[A-Za-z0-9_+-]+\.so", name) for name in names):
    raise SystemExit("Unsafe native library filename found.")


def parse_elf(path: Path):
    with path.open('rb') as f:
        header = f.read(64)
        if len(header) != 64 or header[:4] != b'\x7fELF':
            raise SystemExit(f"Not an ELF64 library: {path.name}")
        if header[4] != 2 or header[5] != 1:
            raise SystemExit(f"Not little-endian ELF64: {path.name}")
        elf_type = struct.unpack_from('<H', header, 16)[0]
        if elf_type != 3:
            raise SystemExit(f"Not an ELF shared object (ET_DYN): {path.name}")
        machine = struct.unpack_from('<H', header, 18)[0]
        if machine != 183:
            raise SystemExit(f"Not AArch64 (e_machine={machine}): {path.name}")
        file_size = os.fstat(f.fileno()).st_size
        ehsize = struct.unpack_from('<H', header, 52)[0]
        phoff = struct.unpack_from('<Q', header, 32)[0]
        phentsize, phnum = struct.unpack_from('<HH', header, 54)
        if ehsize != 64 or phentsize < 56 or phnum == 0 or phnum > 4096:
            raise SystemExit(f"Invalid ELF64 header/program-header table: {path.name}")
        table_end = phoff + phentsize * phnum
        if phoff < ehsize or table_end > file_size:
            raise SystemExit(f"ELF program-header table is outside the file: {path.name}")
        f.seek(phoff)
        loads, dynamic_segments = [], []
        for _ in range(phnum):
            record = f.read(phentsize)
            if len(record) != phentsize:
                raise SystemExit(f"Truncated ELF program-header table: {path.name}")
            fields = struct.unpack_from('<IIQQQQQQ', record, 0)
            p_type, p_offset, p_vaddr = fields[0], fields[2], fields[3]
            p_filesz, p_memsz, p_align = fields[5], fields[6], fields[7]
            if p_type in (1, 2):
                if p_filesz > p_memsz or p_offset > file_size or p_filesz > file_size - p_offset:
                    raise SystemExit(f"Invalid ELF segment file bounds: {path.name}")
            if p_type == 1:
                loads.append((p_offset, p_vaddr, p_filesz, p_align))
            elif p_type == 2:
                dynamic_segments.append((p_offset, p_filesz))
        if not loads:
            raise SystemExit(f"No PT_LOAD segments found: {path.name}")
        for offset, vaddr, _, align in loads:
            if align < 0x4000 or (align & (align - 1)) != 0 or offset % 0x4000 != vaddr % 0x4000:
                raise SystemExit(f"PT_LOAD is not 16 KB aligned: {path.name} (off={offset:#x}, vaddr={vaddr:#x}, align={align:#x})")

        needed, soname_offsets, strtab_vaddr, strtab_size = [], [], None, None
        decoded_needed, decoded_sonames = [], []
        for dyn_offset, dyn_size in dynamic_segments:
            if dyn_size % 16 != 0 or dyn_size > 16 * 1024 * 1024:
                raise SystemExit(f"Invalid PT_DYNAMIC size: {path.name}")
            f.seek(dyn_offset)
            for _ in range(dyn_size // 16):
                pair = f.read(16)
                if len(pair) != 16:
                    raise SystemExit(f"Truncated PT_DYNAMIC: {path.name}")
                tag, value = struct.unpack('<qQ', pair)
                if tag == 0:
                    break
                if tag == 1:
                    needed.append(value)
                elif tag == 14:
                    soname_offsets.append(value)
                elif tag == 5:
                    strtab_vaddr = value
                elif tag == 10:
                    strtab_size = value
        if needed or soname_offsets:
            if strtab_vaddr is None or strtab_size is None or strtab_size > 16 * 1024 * 1024:
                raise SystemExit(f"DT_NEEDED exists without a safe DT_STRTAB: {path.name}")
            strtab_offset = None
            for offset, vaddr, filesz, _ in loads:
                if vaddr <= strtab_vaddr < vaddr + filesz:
                    strtab_offset = offset + (strtab_vaddr - vaddr)
                    break
            if strtab_offset is None or strtab_offset + strtab_size > file_size:
                raise SystemExit(f"DT_STRTAB points outside the file: {path.name}")
            f.seek(strtab_offset)
            strings = f.read(strtab_size)
            if len(strings) != strtab_size:
                raise SystemExit(f"Truncated dynamic string table: {path.name}")
            def decode_dynamic_names(offsets, label):
                decoded = []
                for index in offsets:
                    if index >= len(strings):
                        raise SystemExit(f"{label} string offset is outside DT_STRTAB: {path.name}")
                    end = strings.find(b'\0', index)
                    if end < 0:
                        raise SystemExit(f"Unterminated {label} string: {path.name}")
                    try:
                        value = strings[index:end].decode('ascii')
                    except UnicodeDecodeError:
                        raise SystemExit(f"Non-ASCII {label} name: {path.name}")
                    if not re.fullmatch(r"lib[A-Za-z0-9_+.-]+\.so", value):
                        raise SystemExit(f"Unsafe {label} library name in {path.name}: {value!r}")
                    decoded.append(value)
                return decoded
            decoded_needed = decode_dynamic_names(needed, "DT_NEEDED")
            decoded_sonames = decode_dynamic_names(soname_offsets, "DT_SONAME")
        return len(loads), decoded_needed, decoded_sonames

all_needed = {}
for path in files:
    if path.is_symlink() or not path.is_file():
        raise SystemExit(f"Native library is not a regular, non-symlink file: {path.name}")
    loads, needed, sonames = parse_elf(path)
    all_needed[path.name] = needed
    if sonames and sonames != [path.name]:
        raise SystemExit(f"DT_SONAME mismatch for {path.name}: found {sonames}")
    if path.name == "libXSH2.so" and sonames != ["libXSH2.so"]:
        raise SystemExit(f"SDL SONAME mismatch: expected libXSH2.so, found {sonames}")
    if "libSDL2.so" in needed or "libSDL2.so" in sonames:
        raise SystemExit(f"Legacy libSDL2.so reference remains in {path.name}")
    print(f"PASS {path.name}: ELF64/AArch64, {loads} PT_LOAD segment(s), 16 KB aligned")

if "libXSH2.so" not in all_needed.get("libxash.so", []):
    raise SystemExit("libxash.so does not declare DT_NEEDED on the unique libXSH2.so runtime.")

# libstdc++.so is Android's legacy system-STL stub (basic C++ ABI only),
# not GNU's full libstdc++.so and not an APK-bundled runtime. Only accept it
# when the selected NDK explicitly lists it as a platform system library that
# exists no later than OAgin's Android 10 / API 29 minimum.
if any("libstdc++.so" in dependencies for dependencies in all_needed.values()):
    ndk_root = Path(os.environ.get("ANDROID_NDK_ROOT") or os.environ.get("ANDROID_NDK_HOME") or "")
    system_libs_file = ndk_root / "meta" / "system_libs.json"
    if not system_libs_file.is_file():
        raise SystemExit("libstdc++.so is referenced but the selected NDK has no meta/system_libs.json; refusing an unverified system dependency.")
    try:
        system_libs = json.loads(system_libs_file.read_text(encoding="utf-8"))
        introduced_api = int(system_libs["libstdc++.so"])
    except (OSError, ValueError, TypeError, KeyError):
        raise SystemExit("Selected NDK does not attest libstdc++.so as an Android system library.")
    if introduced_api > 29:
        raise SystemExit(f"Android system libstdc++.so first appears at API {introduced_api}, above Xash3D minSdk 29.")
    print(f"PASS libstdc++.so: Android system-STL stub is provided from API {introduced_api}; no APK copy is required.")

for owner, dependencies in all_needed.items():
    unresolved = sorted({dep for dep in dependencies if dep not in names and dep not in system_libraries})
    if unresolved:
        raise SystemExit(f"Unresolved non-system DT_NEEDED dependencies for {owner}: {', '.join(unresolved)}")

print("PASS required libraries present:", ", ".join(sorted(required)))
print("PASS native DT_NEEDED dependencies resolve against the APK inventory or Android system libraries")
PY
