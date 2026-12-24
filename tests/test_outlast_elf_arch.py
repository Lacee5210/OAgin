from __future__ import annotations

import struct
import unittest

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from verify_outlast_elf_arch import ElfValidationError, validate_elf_header


def make_elf_header(*, elf_class: int = 2, data: int = 1, machine: int = 183,
                    version: int = 1, header_size: int = 64) -> bytes:
    header = bytearray(64)
    header[:4] = b"\x7fELF"
    header[4] = elf_class
    header[5] = data
    header[6] = 1
    endian = "<" if data == 1 else ">"
    struct.pack_into(endian + "H", header, 18, machine)
    struct.pack_into(endian + "I", header, 20, version)
    struct.pack_into(endian + "H", header, 52, header_size)
    return bytes(header)


class OutlastElfArchitectureTests(unittest.TestCase):
    def test_accepts_elf64_little_endian_aarch64(self) -> None:
        self.assertEqual(validate_elf_header(make_elf_header()), 183)

    def test_rejects_x86_64_object_and_reports_machine(self) -> None:
        with self.assertRaisesRegex(ElfValidationError, "x86-64.*e_machine=62"):
            validate_elf_header(make_elf_header(machine=62), "object_graph.cpp.o")

    def test_rejects_32_bit_elf(self) -> None:
        with self.assertRaisesRegex(ElfValidationError, "ELFCLASS64"):
            validate_elf_header(make_elf_header(elf_class=1))

    def test_rejects_big_endian_elf(self) -> None:
        with self.assertRaisesRegex(ElfValidationError, "little-endian"):
            validate_elf_header(make_elf_header(data=2))

    def test_rejects_invalid_magic(self) -> None:
        header = bytearray(make_elf_header())
        header[:4] = b"NOPE"
        with self.assertRaisesRegex(ElfValidationError, "invalid ELF magic"):
            validate_elf_header(bytes(header))

    def test_rejects_truncated_header(self) -> None:
        with self.assertRaisesRegex(ElfValidationError, "truncated ELF64 header"):
            validate_elf_header(b"\x7fELF")

    def test_rejects_invalid_header_version(self) -> None:
        with self.assertRaisesRegex(ElfValidationError, "header version"):
            validate_elf_header(make_elf_header(version=0))

    def test_rejects_invalid_header_size(self) -> None:
        with self.assertRaisesRegex(ElfValidationError, "64-byte ELF header"):
            validate_elf_header(make_elf_header(header_size=52))


if __name__ == "__main__":
    unittest.main()
