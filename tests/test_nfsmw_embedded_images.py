from __future__ import annotations

import hashlib
import json
import re
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import embed_nfsmw_pc_images as embed


def make_pe32(image_base: int, image_size: int, entry_rva: int, *, is_dll: bool) -> bytes:
    data = bytearray(1024)
    data[0:2] = b"MZ"
    struct.pack_into("<I", data, 0x3C, 0x80)
    data[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<H", data, 0x84, 0x014C)  # IMAGE_FILE_MACHINE_I386
    struct.pack_into("<H", data, 0x86, 1)       # one section
    struct.pack_into("<H", data, 0x94, 0xE0)    # optional header size
    struct.pack_into("<H", data, 0x96, 0x2002 if is_dll else 0x0102)
    optional = 0x98
    struct.pack_into("<H", data, optional, 0x010B)
    struct.pack_into("<I", data, optional + 16, entry_rva)
    struct.pack_into("<I", data, optional + 28, image_base)
    struct.pack_into("<I", data, optional + 36, 0x200)
    struct.pack_into("<I", data, optional + 56, image_size)
    struct.pack_into("<I", data, optional + 60, 0x200)
    section = optional + 0xE0
    data[section:section + 5] = b".text"
    struct.pack_into("<I", data, section + 8, 0x100)
    struct.pack_into("<I", data, section + 12, 0x1000)
    struct.pack_into("<I", data, section + 16, 0x200)
    struct.pack_into("<I", data, section + 20, 0x200)
    struct.pack_into("<I", data, section + 36, 0x60000020)
    data[0x200:0x400] = bytes((i % 251 for i in range(0x200)))
    return bytes(data)


def array_payload(cpp: str, array_name: str) -> bytes:
    pattern = r"static const unsigned char " + re.escape(array_name) + r"\[\] = \{\s*(.*?)\s*\};"
    match = re.search(pattern, cpp, re.DOTALL)
    if not match:
        raise AssertionError("Generated C++ array not found: " + array_name)
    return bytes(int(value, 16) for value in re.findall(r"0x([0-9a-fA-F]{2})", match.group(1)))


class NfsmwEmbeddedImageTests(unittest.TestCase):
    def test_generates_round_trippable_embedded_speed_and_d3dx_images(self):
        speed = make_pe32(
            embed.SPEED_IMAGE_BASE, embed.SPEED_IMAGE_SIZE, embed.SPEED_ENTRY_RVA,
            is_dll=False,
        )
        d3dx = make_pe32(
            embed.D3DX_IMAGE_BASE, embed.D3DX_IMAGE_SIZE, 0x1000,
            is_dll=True,
        )
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            speed_path = root / "Speed.exe"
            d3dx_path = root / "d3dx9_26.dll"
            speed_path.write_bytes(speed)
            d3dx_path.write_bytes(d3dx)
            output = root / "generated"
            with patch.object(embed, "SPEED_EXE_SHA256", hashlib.sha256(speed).hexdigest()):
                manifest = embed.generate(speed_path, d3dx_path, output)

            cpp = (output / "nfsmw_embedded_images.cpp").read_text(encoding="utf-8")
            self.assertEqual(zlib.decompress(array_payload(cpp, "kSpeedPeZ")), speed)
            self.assertEqual(zlib.decompress(array_payload(cpp, "kD3dxPeZ")), d3dx)
            self.assertTrue((output / "nfsmw_embedded_images.h").is_file())
            self.assertIn("nfsmwEmbeddedSpeedPe()", cpp)
            self.assertIn("nfsmwEmbeddedD3dxPe()", cpp)
            self.assertFalse(manifest["runtimeExternalPeFilesRequired"])
            self.assertEqual(
                manifest["embeddedImages"][0]["sha256"],
                hashlib.sha256(speed).hexdigest(),
            )
            on_disk = json.loads(
                (output / "nfsmw-embedded-images.json").read_text(encoding="utf-8")
            )
            self.assertFalse(on_disk["runtimeExternalPeFilesRequired"])

    def test_rejects_wrong_speed_hash_and_pe_layout(self):
        speed = make_pe32(
            embed.SPEED_IMAGE_BASE, embed.SPEED_IMAGE_SIZE, embed.SPEED_ENTRY_RVA,
            is_dll=False,
        )
        d3dx = make_pe32(
            embed.D3DX_IMAGE_BASE, embed.D3DX_IMAGE_SIZE, 0x1000,
            is_dll=True,
        )
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            speed_path = root / "Speed.exe"
            d3dx_path = root / "d3dx9_26.dll"
            speed_path.write_bytes(speed)
            d3dx_path.write_bytes(d3dx)
            with self.assertRaisesRegex(embed.ImageError, "SHA-256"):
                embed.compress_image(
                    speed_path, "Speed.exe", require_dll=False,
                    expected_image_base=embed.SPEED_IMAGE_BASE,
                    expected_image_size=embed.SPEED_IMAGE_SIZE,
                    expected_entry_rva=embed.SPEED_ENTRY_RVA,
                    expected_sha256="0" * 64,
                )
            bad_speed = make_pe32(
                embed.SPEED_IMAGE_BASE + 0x1000, embed.SPEED_IMAGE_SIZE,
                embed.SPEED_ENTRY_RVA, is_dll=False,
            )
            speed_path.write_bytes(bad_speed)
            with patch.object(embed, "SPEED_EXE_SHA256", hashlib.sha256(bad_speed).hexdigest()):
                with self.assertRaisesRegex(embed.ImageError, "image layout"):
                    embed.generate(speed_path, d3dx_path, root / "bad-output")

    def test_rejects_dll_as_speed_exe_and_exe_as_d3dx_module(self):
        speed_dll = make_pe32(
            embed.SPEED_IMAGE_BASE, embed.SPEED_IMAGE_SIZE, embed.SPEED_ENTRY_RVA,
            is_dll=True,
        )
        d3dx_exe = make_pe32(
            embed.D3DX_IMAGE_BASE, embed.D3DX_IMAGE_SIZE, 0x1000,
            is_dll=False,
        )
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            speed_path = root / "Speed.exe"
            d3dx_path = root / "d3dx9_26.dll"
            speed_path.write_bytes(speed_dll)
            d3dx_path.write_bytes(d3dx_exe)
            with self.assertRaisesRegex(embed.ImageError, "expected a PE executable"):
                embed.inspect_pe32(speed_dll, label="Speed.exe", require_dll=False)
            with self.assertRaisesRegex(embed.ImageError, "expected a PE DLL"):
                embed.inspect_pe32(d3dx_exe, label="d3dx9_26.dll", require_dll=True)


if __name__ == "__main__":
    unittest.main()
