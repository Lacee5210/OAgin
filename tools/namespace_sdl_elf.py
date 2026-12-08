#!/usr/bin/env python3
"""Give each OAgin engine its own SDL2 SONAME without changing ELF layout.

The alias is deliberately the same byte length as ``libSDL2.so``. This lets
us update only bounded DT_SONAME / DT_NEEDED entries in the ELF dynamic string
section without moving any section, program header, relocation, or load segment.
The tool refuses non-ELF64/AArch64 objects, unbounded dynamic tables, malformed
string offsets, aliases of a different length, and already-conflicting output.
"""
from __future__ import annotations

import argparse
import os
import re
import struct
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ELF_MAGIC = b"\x7fELF"
ET_DYN = 3
EM_AARCH64 = 183
PT_LOAD = 1
PT_DYNAMIC = 2
DT_NULL = 0
DT_NEEDED = 1
DT_STRTAB = 5
DT_STRSZ = 10
DT_SONAME = 14
MAX_PHNUM = 4096
MAX_DYNAMIC_SIZE = 16 * 1024 * 1024
OLD_NAME = "libSDL2.so"


@dataclass
class DynamicInfo:
    path: Path
    data: bytearray
    strtab_offset: int
    strtab_size: int
    needed_offsets: list[int]
    soname_offsets: list[int]


def parse_dynamic(path: Path) -> DynamicInfo:
    data = bytearray(path.read_bytes())
    if len(data) < 64 or data[:4] != ELF_MAGIC:
        raise ValueError(f"{path.name}: not an ELF file")
    if data[4] != 2 or data[5] != 1:
        raise ValueError(f"{path.name}: expected little-endian ELF64")
    if struct.unpack_from("<H", data, 16)[0] != ET_DYN:
        raise ValueError(f"{path.name}: expected ET_DYN shared object")
    if struct.unpack_from("<H", data, 18)[0] != EM_AARCH64:
        raise ValueError(f"{path.name}: expected AArch64 machine type")

    phoff = struct.unpack_from("<Q", data, 32)[0]
    ehsize = struct.unpack_from("<H", data, 52)[0]
    phentsize, phnum = struct.unpack_from("<HH", data, 54)
    if ehsize != 64 or phentsize < 56 or not 1 <= phnum <= MAX_PHNUM:
        raise ValueError(f"{path.name}: invalid ELF program-header dimensions")
    if phoff > len(data) or phentsize * phnum > len(data) - phoff:
        raise ValueError(f"{path.name}: program-header table is out of bounds")

    loads: list[tuple[int, int, int]] = []
    dynamic_segments: list[tuple[int, int]] = []
    for index in range(phnum):
        base = phoff + index * phentsize
        fields = struct.unpack_from("<IIQQQQQQ", data, base)
        p_type, p_offset, p_vaddr, p_filesz, p_memsz = (fields[0], fields[2], fields[3], fields[5], fields[6])
        if p_type in (PT_LOAD, PT_DYNAMIC):
            if p_filesz > p_memsz or p_offset > len(data) or p_filesz > len(data) - p_offset:
                raise ValueError(f"{path.name}: invalid segment bounds")
        if p_type == PT_LOAD:
            loads.append((p_offset, p_vaddr, p_filesz))
        elif p_type == PT_DYNAMIC:
            dynamic_segments.append((p_offset, p_filesz))

    if not loads or not dynamic_segments:
        raise ValueError(f"{path.name}: PT_LOAD or PT_DYNAMIC segment missing")

    strtab_vaddr = None
    strtab_size = None
    needed_offsets: list[int] = []
    soname_offsets: list[int] = []
    for dynamic_offset, dynamic_size in dynamic_segments:
        if dynamic_size == 0 or dynamic_size % 16 or dynamic_size > MAX_DYNAMIC_SIZE:
            raise ValueError(f"{path.name}: invalid PT_DYNAMIC size")
        for item in range(dynamic_size // 16):
            tag, value = struct.unpack_from("<qQ", data, dynamic_offset + item * 16)
            if tag == DT_NULL:
                break
            if tag == DT_NEEDED:
                needed_offsets.append(value)
            elif tag == DT_STRTAB:
                strtab_vaddr = value
            elif tag == DT_STRSZ:
                strtab_size = value
            elif tag == DT_SONAME:
                soname_offsets.append(value)

    if strtab_vaddr is None or strtab_size is None or strtab_size > MAX_DYNAMIC_SIZE:
        raise ValueError(f"{path.name}: bounded DT_STRTAB/DT_STRSZ not found")
    strtab_offset = None
    for load_offset, load_vaddr, load_size in loads:
        if load_vaddr <= strtab_vaddr < load_vaddr + load_size:
            strtab_offset = load_offset + (strtab_vaddr - load_vaddr)
            break
    if strtab_offset is None or strtab_offset > len(data) or strtab_size > len(data) - strtab_offset:
        raise ValueError(f"{path.name}: DT_STRTAB is outside the file")

    for string_index in [*needed_offsets, *soname_offsets]:
        if string_index >= strtab_size:
            raise ValueError(f"{path.name}: dynamic string index out of range")
        end = data.find(0, strtab_offset + string_index, strtab_offset + strtab_size)
        if end < 0:
            raise ValueError(f"{path.name}: unterminated dynamic string")
    return DynamicInfo(path, data, strtab_offset, strtab_size, needed_offsets, soname_offsets)


def read_string(info: DynamicInfo, index: int) -> tuple[str, int]:
    start = info.strtab_offset + index
    end = info.data.find(0, start, info.strtab_offset + info.strtab_size)
    return info.data[start:end].decode("ascii"), start


def dynamic_names(info: DynamicInfo) -> tuple[list[str], list[str]]:
    needed = [read_string(info, index)[0] for index in info.needed_offsets]
    sonames = [read_string(info, index)[0] for index in info.soname_offsets]
    return needed, sonames


def patch_info(info: DynamicInfo, alias: str) -> bool:
    modified = False
    for index in [*info.needed_offsets, *info.soname_offsets]:
        value, absolute_offset = read_string(info, index)
        if value != OLD_NAME:
            continue
        replacement = alias.encode("ascii")
        if len(replacement) != len(OLD_NAME):
            raise ValueError("SDL alias must have exactly the same byte length as libSDL2.so")
        info.data[absolute_offset:absolute_offset + len(replacement)] = replacement
        modified = True
    return modified


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library_dir", type=Path, help="directory containing one engine's ARM64 .so files")
    parser.add_argument("--alias", required=True, help="unique target SONAME, e.g. libXSH2.so")
    parser.add_argument("--check-only", action="store_true", help="verify a previously normalized directory")
    args = parser.parse_args()

    alias = args.alias
    if not re.fullmatch(r"lib[A-Za-z0-9_]{1,4}\.so", alias) or len(alias) != len(OLD_NAME):
        parser.error("--alias must be a unique 10-byte filename such as libXSH2.so")
    root = args.library_dir.resolve()
    if not root.is_dir():
        print(f"ERROR: library directory does not exist: {root}", file=sys.stderr)
        return 2

    libs = sorted(path for path in root.iterdir() if path.is_file() and path.name.endswith(".so"))
    if not libs:
        print(f"ERROR: no shared libraries found in {root}", file=sys.stderr)
        return 2
    source = root / OLD_NAME
    target = root / alias
    if source.exists() and target.exists() and source.resolve() != target.resolve():
        print(f"ERROR: both {OLD_NAME} and {alias} exist; refusing ambiguous patch", file=sys.stderr)
        return 3
    sdl_path = source if source.exists() else target
    if not sdl_path.is_file():
        print(f"ERROR: neither {OLD_NAME} nor {alias} is present", file=sys.stderr)
        return 3

    infos: list[DynamicInfo] = []
    try:
        for path in libs:
            infos.append(parse_dynamic(path))
        sdl_info = next(info for info in infos if info.path == sdl_path)
        sdl_needed, sdl_sonames = dynamic_names(sdl_info)
        if OLD_NAME in sdl_needed:
            raise ValueError(f"{sdl_path.name}: SDL runtime unexpectedly depends on itself")
        if len(sdl_sonames) != 1 or sdl_sonames[0] not in (OLD_NAME, alias):
            raise ValueError(f"{sdl_path.name}: expected exactly one SDL SONAME, found {sdl_sonames}")
        for info in infos:
            if info.path == sdl_path:
                continue
            _, other_sonames = dynamic_names(info)
            if OLD_NAME in other_sonames or alias in other_sonames:
                raise ValueError(f"{info.path.name}: another native library claims the SDL SONAME")
        if not args.check_only:
            if OLD_NAME in sdl_sonames:
                pass
            elif alias not in sdl_sonames:
                raise ValueError(f"{sdl_path.name}: missing DT_SONAME; cannot safely namespace SDL")

            changed = 0
            for info in infos:
                if patch_info(info, alias):
                    changed += 1
                    fd, tmp_name = tempfile.mkstemp(prefix=info.path.name + ".", suffix=".tmp", dir=root)
                    try:
                        with os.fdopen(fd, "wb") as stream:
                            stream.write(info.data)
                            stream.flush()
                            os.fsync(stream.fileno())
                        os.chmod(tmp_name, info.path.stat().st_mode)
                        os.replace(tmp_name, info.path)
                    finally:
                        if os.path.exists(tmp_name):
                            os.unlink(tmp_name)
            if sdl_path.name == OLD_NAME:
                os.replace(sdl_path, target)
            print(f"Patched {changed} ELF file(s); SDL runtime is now {alias}.")

        final_paths = sorted(path for path in root.iterdir() if path.is_file() and path.name.endswith(".so"))
        final_infos = [parse_dynamic(path) for path in final_paths]
        found_sdl = [info for info in final_infos if info.path.name == alias]
        if len(found_sdl) != 1:
            raise ValueError(f"expected exactly one {alias}, found {len(found_sdl)}")
        _, sdl_final_sonames = dynamic_names(found_sdl[0])
        if sdl_final_sonames != [alias]:
            raise ValueError(f"{alias}: expected exactly one matching DT_SONAME, found {sdl_final_sonames}")
        stale = []
        for info in final_infos:
            needed, sonames = dynamic_names(info)
            if OLD_NAME in needed or OLD_NAME in sonames:
                stale.append(info.path.name)
        if stale:
            raise ValueError("stale libSDL2.so ELF references remain in: " + ", ".join(stale))
        print(f"PASS: {alias} has a unique filename/SONAME; all DT_NEEDED references use the engine-specific name.")
        return 0
    except (OSError, ValueError, StopIteration, UnicodeDecodeError, struct.error) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 4


if __name__ == "__main__":
    raise SystemExit(main())
