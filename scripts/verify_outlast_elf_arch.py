#!/usr/bin/env python3
"""Verify that extracted Outlast Android archive members are ELF64 AArch64."""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path


EM_AARCH64 = 183
ELF_HEADER_SIZE_64 = 64
MACHINE_NAMES = {
    3: "Intel 80386",
    40: "ARM",
    62: "x86-64",
    183: "AArch64",
}


class ElfValidationError(ValueError):
    """Raised when an object file is not a valid Android ARM64 ELF object."""


def validate_elf_header(header: bytes, label: str = "<memory>") -> int:
    """Return e_machine after checking ELF64, little-endian, and header bounds."""
    if len(header) < ELF_HEADER_SIZE_64:
        raise ElfValidationError(
            f"{label}: truncated ELF64 header ({len(header)} bytes; need 64)"
        )
    if header[:4] != b"\x7fELF":
        raise ElfValidationError(f"{label}: invalid ELF magic")
    if header[4] != 2:
        raise ElfValidationError(
            f"{label}: expected ELFCLASS64 (2), found EI_CLASS={header[4]}"
        )
    if header[5] != 1:
        raise ElfValidationError(
            f"{label}: expected little-endian ELF (1), found EI_DATA={header[5]}"
        )

    machine = struct.unpack_from("<H", header, 18)[0]
    version = struct.unpack_from("<I", header, 20)[0]
    header_size = struct.unpack_from("<H", header, 52)[0]
    if version != 1:
        raise ElfValidationError(
            f"{label}: unsupported ELF header version {version}"
        )
    if header_size != ELF_HEADER_SIZE_64:
        raise ElfValidationError(
            f"{label}: expected 64-byte ELF header, found {header_size}"
        )
    if machine != EM_AARCH64:
        actual = MACHINE_NAMES.get(machine, f"unknown machine {machine}")
        raise ElfValidationError(
            f"{label}: expected AArch64 e_machine=183, found {actual} "
            f"(e_machine={machine})"
        )
    return machine


def validate_elf_file(path: Path) -> int:
    """Read and validate one ELF header without loading the complete object."""
    try:
        with path.open("rb") as stream:
            header = stream.read(ELF_HEADER_SIZE_64)
    except OSError as exc:
        raise ElfValidationError(f"{path}: cannot read object: {exc}") from exc
    return validate_elf_header(header, str(path))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("objects", nargs="+", type=Path, help="extracted ELF object files")
    args = parser.parse_args(argv)

    try:
        for path in args.objects:
            validate_elf_file(path)
            print(f"PASS: {path.name} is ELF64 little-endian AArch64 (e_machine=183)")
    except ElfValidationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
