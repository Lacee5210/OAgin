from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest import mock

import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import verify_sote_native_elf as VERIFY


ELF_HEADER_AND_PROGRAM = """ELF Header:
  Class: ELF64
  Data: 2's complement, little endian
  Machine: AArch64
Program Headers:
  Type           Offset             VirtAddr           PhysAddr
                 FileSiz            MemSiz              Flags  Align
  LOAD           0x0000000000000000 0x0000000000000000 0x0000000000000000
                 0x0000000000004000 0x0000000000004000  R E    0x4000
  LOAD           0x0000000000004000 0x0000000000004000 0x0000000000004000
                 0x0000000000004000 0x0000000000004000  RW     0x4000
"""


class SoteNativeElfTests(unittest.TestCase):
    def setUp(self):
        handle = tempfile.NamedTemporaryFile(delete=False)
        self.library = Path(handle.name)
        handle.write(b"synthetic ELF marker")
        handle.close()
        self.addCleanup(lambda: self.library.unlink(missing_ok=True))

    def mock_run(self, command, **kwargs):
        if command[1:3] == ["-h", "-l"]:
            return SimpleNamespace(returncode=0, stdout=ELF_HEADER_AND_PROGRAM)
        if command[1:3] == ["-D", "--defined-only"]:
            return SimpleNamespace(
                returncode=0,
                stdout="0000000000001000 T oagin_core_query_v1\n",
            )
        raise AssertionError("Unexpected ELF verification command.")

    def test_accepts_arm64_elf_with_16k_load_segments_and_query_symbol(self):
        with mock.patch.object(VERIFY.subprocess, "run", side_effect=self.mock_run):
            VERIFY.verify_elf("llvm-readelf", self.library)
            VERIFY.verify_export_symbol("llvm-nm", self.library)

    def test_rejects_non_16k_load_segment(self):
        output = ELF_HEADER_AND_PROGRAM.replace("0x4000", "0x1000")
        with mock.patch.object(
            VERIFY,
            "run",
            side_effect=[output],
        ):
            with self.assertRaisesRegex(RuntimeError, "16 KiB"):
                VERIFY.verify_elf("llvm-readelf", self.library)

    def test_rejects_non_aarch64_elf(self):
        output = ELF_HEADER_AND_PROGRAM.replace("Machine: AArch64", "Machine: Intel 80386")
        with mock.patch.object(VERIFY, "run", return_value=output):
            with self.assertRaisesRegex(RuntimeError, "AArch64"):
                VERIFY.verify_elf("llvm-readelf", self.library)

    def test_rejects_missing_abi_query_symbol(self):
        with mock.patch.object(
            VERIFY,
            "run",
            return_value="0000000000001000 T another_symbol\n",
        ):
            with self.assertRaisesRegex(RuntimeError, "oagin_core_query_v1"):
                VERIFY.verify_export_symbol("llvm-nm", self.library)


if __name__ == "__main__":
    unittest.main()
