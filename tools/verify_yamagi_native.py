#!/usr/bin/env python3
"""Verify the four Yamagi Android native libraries before they enter the app package."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import subprocess
from pathlib import Path

EXPECTED = {
    "libYQ2S.so": None,
    "libyquake2.so": "SDL_main",
    "libref_gles3.so": "GetRefAPI",
    "libgame.so": "GetGameAPI",
}
ALLOWED_NEEDED = {
    "libc.so", "libm.so", "libdl.so", "liblog.so", "libandroid.so", "libEGL.so",
    "libGLESv1_CM.so", "libGLESv2.so", "libGLESv3.so", "libz.so", "libYQ2S.so", "libOpenSLES.so", "libvulkan.so",
    "libmediandk.so", "libjnigraphics.so", "libcamera2ndk.so", "libaaudio.so",
    "libnativewindow.so", "libsync.so", "libc++_shared.so",
}
ET_DYN = 3
EM_AARCH64 = 183
PT_LOAD = 1
SHT_DYNAMIC = 6
DT_NEEDED = 1
DT_SONAME = 14


def parse_elf(path: Path) -> dict:
    data = path.read_bytes()
    if len(data) < 64 or data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
        raise ValueError("not ELF64 little-endian")
    e_type, machine = struct.unpack_from("<HH", data, 16)
    if e_type != ET_DYN or machine != EM_AARCH64:
        raise ValueError(f"wrong ELF type/machine (type={e_type}, machine={machine})")
    phoff = struct.unpack_from("<Q", data, 32)[0]
    shoff = struct.unpack_from("<Q", data, 40)[0]
    phentsize, phnum = struct.unpack_from("<HH", data, 54)
    shentsize, shnum = struct.unpack_from("<HH", data, 58)
    if phentsize < 56 or phnum == 0 or phoff + phentsize * phnum > len(data):
        raise ValueError("invalid ELF program header table")
    loads = []
    for index in range(phnum):
        off = phoff + index * phentsize
        p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = struct.unpack_from("<IIQQQQQQ", data, off)
        if p_type == PT_LOAD:
            loads.append(p_align)
    if not loads or any(value < 16384 or value % 16384 for value in loads):
        raise ValueError(f"PT_LOAD alignment is not a 16 KB multiple: {loads}")

    if shentsize < 64 or shnum == 0 or shoff + shentsize * shnum > len(data):
        raise ValueError("invalid ELF section header table")
    sections = []
    for index in range(shnum):
        off = shoff + index * shentsize
        values = struct.unpack_from("<IIQQQQIIQQ", data, off)
        sections.append({"type": values[1], "offset": values[4], "size": values[5], "link": values[6], "entsize": values[9]})
    needed = []
    soname = None
    for section in sections:
        if section["type"] != SHT_DYNAMIC:
            continue
        linked = section["link"]
        if linked >= len(sections):
            raise ValueError("invalid dynamic section string table link")
        string_section = sections[linked]
        strings = data[string_section["offset"]:string_section["offset"] + string_section["size"]]
        entry_size = section["entsize"] or 16
        if entry_size < 16:
            raise ValueError("invalid dynamic section entry size")
        start = section["offset"]
        end = start + section["size"]
        if end > len(data):
            raise ValueError("dynamic section outside file")
        for pos in range(start, end, entry_size):
            tag, value = struct.unpack_from("<qQ", data, pos)
            if tag == 0:
                break
            if tag in (DT_NEEDED, DT_SONAME):
                if value >= len(strings):
                    raise ValueError("dynamic string offset outside string table")
                finish = strings.find(b"\0", value)
                if finish < 0:
                    raise ValueError("unterminated dynamic string")
                name = strings[value:finish].decode("utf-8", errors="strict")
                if tag == DT_NEEDED: needed.append(name)
                else: soname = name
    return {"soname": soname, "needed": sorted(set(needed)), "loadAlignments": loads, "sha256": hashlib.sha256(data).hexdigest()}


def exported_symbols(path: Path, nm: str) -> set[str]:
    result = subprocess.run([nm, "-D", "--defined-only", str(path)], text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, check=True)
    names = set()
    for line in result.stdout.splitlines():
        columns = line.split()
        if columns:
            names.add(columns[-1].split("@@", 1)[0])
    return names


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--nm", default="llvm-nm")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    errors: list[str] = []
    library_dir = args.library_dir
    actual = {p.name for p in library_dir.glob("*.so")} if library_dir.is_dir() else set()
    expected = set(EXPECTED)
    if actual != expected:
        errors.append(f"native library inventory mismatch: expected {sorted(expected)}, found {sorted(actual)}")
    report = {"abi": "arm64-v8a", "androidApi": 29, "renderer": "GLES3", "libraries": {}}
    all_needed = set()
    for name, required_symbol in EXPECTED.items():
        path = library_dir / name
        if not path.is_file():
            continue
        try:
            info = parse_elf(path)
            if info["soname"] != name:
                errors.append(f"{name}: SONAME is {info['soname']!r}, expected {name!r}")
            bad_needed = set(info["needed"]) - ALLOWED_NEEDED
            if bad_needed:
                errors.append(f"{name}: unexpected DT_NEEDED dependencies: {sorted(bad_needed)}")
            all_needed.update(info["needed"])
            if required_symbol:
                symbols = exported_symbols(path, args.nm)
                if required_symbol not in symbols:
                    errors.append(f"{name}: required dynamic export {required_symbol} is missing")
            report["libraries"][name] = info
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            errors.append(f"{name}: {exc}")
    if "libYQ2S.so" in actual and "libYQ2S.so" not in all_needed:
        errors.append("SDL alias exists but no engine/renderer DT_NEEDED reference to libYQ2S.so was found")
    report["errors"] = errors
    report["passed"] = not errors
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if errors:
        for error in errors: print("FAIL:", error)
        return 1
    print("PASS: four ELF64/AArch64 libraries; expected SONAMEs/exports; 16 KB PT_LOAD alignment; native dependency allowlist.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
