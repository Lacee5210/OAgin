from __future__ import annotations

import base64
import hashlib
import json
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import inspect_outlast_private_archive as inspect_outlast


def fake_pe(machine: int = 0x014C, magic: int = 0x010B) -> bytes:
    image = bytearray(512)
    image[0:2] = b"MZ"
    struct.pack_into("<I", image, 0x3C, 0x80)
    image[0x80:0x84] = b"PE\x00\x00"
    struct.pack_into("<H", image, 0x84, machine)
    struct.pack_into("<H", image, 0x98, magic)
    return bytes(image)


def fake_elf(machine: int = 62, elf_class: int = 2) -> bytes:
    image = bytearray(128)
    image[0:4] = b"\x7fELF"
    image[4] = elf_class
    image[5] = 1
    struct.pack_into("<H", image, 18, machine)
    return bytes(image)


class OutlastPrivateArchiveTests(unittest.TestCase):
    def manifest(self):
        archive_length = 19
        chunk_size = 8
        archive_sha = hashlib.sha256(b"private-outlast-zip").hexdigest()
        parts = []
        total = 0
        for index in range(1, 4):
            length = min(chunk_size, archive_length - total)
            name = "RE_UPLOAD_PARTS/test/%s/part-%06d.bin" % (archive_sha, index)
            parts.append({
                "Path": name,
                "Length": length,
            })
            total += length
        return {
            "Format": "ReverseEngineeringChunkUpload",
            "FormatVersion": 1,
            "Repository": inspect_outlast.REPOSITORY,
            "ChunkSizeBytes": chunk_size,
            "Files": [{
                "Path": inspect_outlast.ARCHIVE_PATH,
                "Length": archive_length,
                "Sha256": archive_sha,
                "Parts": parts,
            }],
        }

    def text_manifest(self):
        value = self.manifest()
        lines = [
            "# Reverse Engineering chunk manifest",
            "FORMAT|ReverseEngineeringChunkUpload",
            "VERSION|2",
            "REPOSITORY|" + inspect_outlast.REPOSITORY,
            "SOURCE_FOLDER_B64|" + base64.b64encode(b"UPLOAD").decode("ascii"),
            "CHUNK_SIZE_BYTES|8",
        ]
        for entry in value["Files"]:
            name = base64.b64encode(entry["Path"].encode("utf-8")).decode("ascii")
            lines.append("FILE|%s|%d|%s|%d" % (
                name, entry["Length"], entry["Sha256"], len(entry["Parts"])
            ))
            for part in entry["Parts"]:
                part_name = base64.b64encode(part["Path"].encode("utf-8")).decode("ascii")
                lines.append("PART|%s|%d" % (part_name, part["Length"]))
            lines.append("END_FILE")
        return "\n".join(lines) + "\n"

    def test_txt_v2_manifest_decodes_base64_paths_and_ordered_parts(self):
        parsed = inspect_outlast.parse_text_manifest(self.text_manifest())
        self.assertEqual(parsed["Repository"], inspect_outlast.REPOSITORY)
        self.assertEqual(parsed["ChunkSizeBytes"], 8)
        entry = parsed["Files"][0]
        self.assertEqual(entry["Path"], inspect_outlast.ARCHIVE_PATH)
        self.assertEqual(len(entry["Parts"]), 3)
        self.assertTrue(entry["Parts"][0]["Path"].endswith("part-000001.bin"))

    def test_txt_v2_manifest_rejects_invalid_base64_and_part_count(self):
        source = self.text_manifest()
        with self.assertRaisesRegex(inspect_outlast.InspectionError, "Base64/UTF-8"):
            inspect_outlast.parse_text_manifest(source.replace("FILE|", "FILE|***|", 1))
        with self.assertRaisesRegex(inspect_outlast.InspectionError, "declared"):
            inspect_outlast.parse_text_manifest(source.replace("|3\nPART|", "|2\nPART|", 1))

    def test_outlast_manifest_requires_exact_archive_identity_and_safe_chunk_order(self):
        manifest = self.manifest()
        with patch.object(inspect_outlast, "ARCHIVE_LENGTH", 19), \
             patch.object(inspect_outlast, "ARCHIVE_SHA256", manifest["Files"][0]["Sha256"]), \
             patch.object(inspect_outlast, "CHUNK_SIZE", 8):
            path, length, digest, chunks = inspect_outlast.validate_outlast_upload_manifest(manifest)
        self.assertEqual(path, inspect_outlast.ARCHIVE_PATH)
        self.assertEqual(length, 19)
        self.assertEqual(digest, manifest["Files"][0]["Sha256"])
        self.assertEqual([x[1] for x in chunks], [8, 8, 3])

        manifest = self.manifest()
        manifest["Files"][0]["Parts"][0]["Path"] = "../outside/part-000001.bin"
        with patch.object(inspect_outlast, "ARCHIVE_LENGTH", 19), \
             patch.object(inspect_outlast, "ARCHIVE_SHA256", manifest["Files"][0]["Sha256"]), \
             patch.object(inspect_outlast, "CHUNK_SIZE", 8):
            with self.assertRaises(inspect_outlast.InspectionError):
                inspect_outlast.validate_outlast_upload_manifest(manifest)

    def test_missing_outlast_entry_reports_current_manifest_files(self):
        manifest = {
            "Format": "ReverseEngineeringChunkUpload",
            "FormatVersion": 1,
            "Repository": inspect_outlast.REPOSITORY,
            "ChunkSizeBytes": inspect_outlast.CHUNK_SIZE,
            "Files": [{"Path": "AnotherGame.zip"}],
        }
        with self.assertRaisesRegex(inspect_outlast.InspectionError, "AnotherGame.zip"):
            inspect_outlast.validate_outlast_upload_manifest(manifest)

    def test_executable_identity_recognizes_win32_win64_and_linux_x64(self):
        self.assertEqual(
            inspect_outlast.executable_identity(fake_pe())["machine"], "I386"
        )
        self.assertEqual(
            inspect_outlast.executable_identity(fake_pe(0x8664, 0x020B))["machine"], "AMD64"
        )
        self.assertEqual(
            inspect_outlast.executable_identity(fake_elf())["machine"], "EM_X86_64"
        )

    def test_zip_inventory_counts_ue3_content_and_identifies_executables(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive_path = root / "Outlast.zip"
            with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("Outlast/Binaries/Win32/OLGame.exe", fake_pe())
                archive.writestr("Outlast/Binaries/Win64/OLGame.exe", fake_pe(0x8664, 0x020B))
                archive.writestr("Outlast/Binaries/Win64/OLGame_R.exe", fake_pe(0x8664, 0x020B))
                archive.writestr("Outlast/Engine/Config/BaseEngine.ini", b"[Engine.Engine]\n")
                archive.writestr("Outlast/OLGame/CookedPCConsole/Core.upk", b"UE3 cooked package")
                archive.writestr("Outlast/OLGame/CookedPCConsole/GlobalPersistent.upk", b"UE3 cooked package")
                archive.writestr("Outlast/OLGame/CookedPCConsole/Textures.tfc", b"texture cache")
            report = inspect_outlast.inspect_zip(archive_path)
            self.assertTrue(report["containsEngineAndOlGameData"])
            self.assertEqual(report["engineDirectoryFileCount"], 1)
            self.assertEqual(report["olgameDirectoryFileCount"], 3)
            self.assertEqual(report["cookedUpkCount"], 2)
            self.assertEqual(report["textureCacheTfcCount"], 1)
            self.assertEqual(len(report["executables"]), 3)
            machines = {x["identity"]["machine"] for x in report["executables"]}
            self.assertEqual(machines, {"I386", "AMD64"})

    def test_only_executable_references_are_extracted_outside_the_zip(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive_path = root / "Outlast.zip"
            image = fake_pe()
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("Outlast/Binaries/Win32/OLGame.exe", image)
                archive.writestr("Outlast/OLGame/CookedPCConsole/Core.upk", b"must stay inside ZIP")
            report = inspect_outlast.inspect_zip(archive_path)
            output_dir = root / "private" / "executables"
            extracted = inspect_outlast.extract_executable_references(archive_path, report, output_dir)
            self.assertEqual(len(extracted), 1)
            output = Path(extracted[0]["localPath"])
            self.assertEqual(output.read_bytes(), image)
            self.assertEqual(extracted[0]["sha256"], hashlib.sha256(image).hexdigest())
            self.assertEqual(sorted(p.name for p in output_dir.iterdir()), [output.name])


if __name__ == "__main__":
    unittest.main()
