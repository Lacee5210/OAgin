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
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import restore_nfsmw_pc_private_inputs as restore


def fake_pe32_x86() -> bytes:
    image = bytearray(512)
    image[0:2] = b"MZ"
    struct.pack_into("<I", image, 0x3C, 0x80)
    image[0x80:0x84] = b"PE\x00\x00"
    struct.pack_into("<H", image, 0x84, 0x014C)
    struct.pack_into("<H", image, 0x98, 0x010B)
    return bytes(image)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class NfsmwPrivateInputRestoreTests(unittest.TestCase):
    def make_upload_manifest(self):
        chunks = []
        total = 0
        count = (restore.UPLOAD_ARCHIVE_LENGTH + restore.UPLOAD_CHUNK_SIZE - 1) // restore.UPLOAD_CHUNK_SIZE
        for index in range(1, count + 1):
            size = min(restore.UPLOAD_CHUNK_SIZE, restore.UPLOAD_ARCHIVE_LENGTH - total)
            chunks.append({
                "Path": (
                    "RE_UPLOAD_PARTS/upload-id/"
                    + restore.UPLOAD_ARCHIVE_SHA256
                    + "/part-%06d.bin" % index
                ),
                "Length": size,
            })
            total += size
        return {
            "Format": "ReverseEngineeringChunkUpload",
            "FormatVersion": 1,
            "Repository": restore.REPOSITORY,
            "ChunkSizeBytes": restore.UPLOAD_CHUNK_SIZE,
            "Files": [{
                "Path": restore.UPLOAD_ARCHIVE_PATH,
                "Length": restore.UPLOAD_ARCHIVE_LENGTH,
                "Sha256": restore.UPLOAD_ARCHIVE_SHA256,
                "Parts": chunks,
            }],
        }

    def make_text_upload_manifest(self):
        manifest = self.make_upload_manifest()
        lines = [
            "# Reverse Engineering large-file merge manifest",
            "FORMAT|ReverseEngineeringChunkUpload",
            "VERSION|2",
            "REPOSITORY|" + restore.REPOSITORY,
            "SOURCE_FOLDER_B64|" + base64.b64encode(b"UPLOAD").decode("ascii"),
            "CHUNK_SIZE_BYTES|" + str(restore.UPLOAD_CHUNK_SIZE),
        ]
        for item in manifest["Files"]:
            encoded_path = base64.b64encode(item["Path"].encode("utf-8")).decode("ascii")
            lines.append(
                "FILE|%s|%d|%s|%d" % (
                    encoded_path, item["Length"], item["Sha256"], len(item["Parts"])
                )
            )
            for part in item["Parts"]:
                encoded_part = base64.b64encode(part["Path"].encode("utf-8")).decode("ascii")
                lines.append("PART|%s|%d" % (encoded_part, part["Length"]))
            lines.append("END_FILE")
        return "\n".join(lines) + "\n"

    def test_text_v2_manifest_accepts_base64_paths_and_exact_archive(self):
        parsed = restore.parse_text_upload_manifest(self.make_text_upload_manifest())
        path, length, sha, chunks = restore.validate_upload_manifest(parsed)
        self.assertEqual(path, restore.UPLOAD_ARCHIVE_PATH)
        self.assertEqual(length, restore.UPLOAD_ARCHIVE_LENGTH)
        self.assertEqual(sha, restore.UPLOAD_ARCHIVE_SHA256)
        self.assertEqual(len(chunks), 52)
        self.assertEqual(chunks[-1][1], 34_303_717)

    def test_text_v2_manifest_rejects_bad_base64_and_part_count(self):
        valid = self.make_text_upload_manifest()
        broken_path = valid.replace("FILE|", "FILE|not-base64!|", 1)
        with self.assertRaisesRegex(restore.RestoreError, "Base64/UTF-8"):
            restore.parse_text_upload_manifest(broken_path)
        wrong_count = valid.replace("|52\nPART|", "|51\nPART|", 1)
        with self.assertRaisesRegex(restore.RestoreError, "part count"):
            restore.parse_text_upload_manifest(wrong_count)

    def test_private_upload_manifest_accepts_exact_52_chunk_archive(self):
        path, length, sha, chunks = restore.validate_upload_manifest(self.make_upload_manifest())
        self.assertEqual(path, restore.UPLOAD_ARCHIVE_PATH)
        self.assertEqual(length, restore.UPLOAD_ARCHIVE_LENGTH)
        self.assertEqual(sha, restore.UPLOAD_ARCHIVE_SHA256)
        self.assertEqual(len(chunks), 52)
        self.assertEqual(chunks[-1][1], 34_303_717)

    def test_private_upload_manifest_rejects_traversal_and_chunk_order_changes(self):
        manifest = self.make_upload_manifest()
        manifest["Files"][0]["Parts"][0]["Path"] = (
            "../RE_UPLOAD_PARTS/part-000001.bin"
        )
        with self.assertRaises(restore.RestoreError):
            restore.validate_upload_manifest(manifest)

        manifest = self.make_upload_manifest()
        manifest["Files"][0]["Parts"][0]["Path"] = manifest["Files"][0]["Parts"][0]["Path"].replace(
            "part-000001.bin", "part-000002.bin"
        )
        with self.assertRaises(restore.RestoreError):
            restore.validate_upload_manifest(manifest)

    def test_private_upload_manifest_rejects_different_archive_identity(self):
        manifest = self.make_upload_manifest()
        manifest["Files"][0]["Sha256"] = "0" * 64
        with self.assertRaises(restore.RestoreError):
            restore.validate_upload_manifest(manifest)

    def test_private_upload_manifest_reports_available_files_when_nfsmw_is_missing(self):
        manifest = {
            "Format": "ReverseEngineeringChunkUpload",
            "FormatVersion": 1,
            "Repository": restore.REPOSITORY,
            "ChunkSizeBytes": restore.UPLOAD_CHUNK_SIZE,
            "Files": [{"Path": "Outlast.zip"}],
        }
        with self.assertRaisesRegex(restore.RestoreError, "Outlast.zip"):
            restore.validate_upload_manifest(manifest)

    def test_pe32_detector_accepts_only_x86_pe32(self):
        valid = fake_pe32_x86()
        self.assertTrue(restore.is_pe32_x86(valid))

        pe64 = bytearray(valid)
        struct.pack_into("<H", pe64, 0x98, 0x020B)
        self.assertFalse(restore.is_pe32_x86(bytes(pe64)))

        amd64 = bytearray(valid)
        struct.pack_into("<H", amd64, 0x84, 0x8664)
        self.assertFalse(restore.is_pe32_x86(bytes(amd64)))

        self.assertFalse(restore.is_pe32_x86(b"not a PE file"))

    def test_extracts_only_the_four_required_input_categories(self):
        speed = b"verified Speed.exe test fixture"
        d3dx = fake_pe32_x86()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive_path = root / "owned-game.zip"
            with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("Black Edition/speed.exe", speed)
                archive.writestr("Black Edition/d3dx9_26.dll", d3dx)
                archive.writestr("Black Edition/SOUND/FE/FEABK001.abk", b"sound bank one")
                archive.writestr("Black Edition/SOUND/VO/VOABK001.abk", b"sound bank two")
                archive.writestr("Black Edition/FRONTEND/FRONTEND.BUN", b"commercial game content")
            archive_bytes = archive_path.read_bytes()
            with patch.object(restore, "UPLOAD_ARCHIVE_LENGTH", len(archive_bytes)), \
                 patch.object(restore, "UPLOAD_ARCHIVE_SHA256", digest(archive_bytes)), \
                 patch.object(restore, "SPEED_EXE_SHA256", digest(speed)):
                input_root = root / "private-game-inputs"
                report = restore.extract_game_inputs(archive_path, input_root, "a" * 40)

            self.assertEqual(report["soundBankCount"], 2)
            self.assertFalse(report["commercialGameDataBundledInBuild"])
            self.assertEqual((input_root / "Speed.exe").read_bytes(), speed)
            self.assertFalse((input_root / "server.dll").exists())
            self.assertEqual((input_root / "d3dx9_26.dll").read_bytes(), d3dx)
            self.assertTrue((input_root / "SOUND/FE/FEABK001.abk").is_file())
            self.assertTrue((input_root / "SOUND/VO/VOABK001.abk").is_file())
            self.assertFalse((input_root / "FRONTEND/FRONTEND.BUN").exists())
            marker = json.loads((input_root / ".oagin-private-inputs.json").read_text(encoding="utf-8"))
            self.assertEqual(marker["sourceRepository"], restore.REPOSITORY)
            self.assertEqual(marker["sourceRepositoryCommit"], "a" * 40)

    def test_extraction_rejects_unsafe_zip_member_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive_path = root / "unsafe.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("../Speed.exe", b"unsafe")
            data = archive_path.read_bytes()
            with patch.object(restore, "UPLOAD_ARCHIVE_LENGTH", len(data)), \
                 patch.object(restore, "UPLOAD_ARCHIVE_SHA256", digest(data)):
                with self.assertRaises(restore.RestoreError):
                    restore.extract_game_inputs(archive_path, root / "inputs", "b" * 40)

    def test_extraction_does_not_accept_d3d9_as_a_d3dx9_26_substitute(self):
        speed = b"verified Speed.exe test fixture"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive_path = root / "missing-d3dx.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("speed.exe", speed)
                archive.writestr("d3d9.dll", fake_pe32_x86())
                archive.writestr("SOUND/ABK/one.abk", b"bank")
            data = archive_path.read_bytes()
            with patch.object(restore, "UPLOAD_ARCHIVE_LENGTH", len(data)), \
                 patch.object(restore, "UPLOAD_ARCHIVE_SHA256", digest(data)), \
                 patch.object(restore, "SPEED_EXE_SHA256", digest(speed)):
                with self.assertRaisesRegex(restore.RestoreError, "d3dx9_26.dll"):
                    restore.extract_game_inputs(archive_path, root / "inputs", "c" * 40)

    def test_extraction_refuses_to_overwrite_unowned_private_input_directory(self):
        speed = b"verified Speed.exe test fixture"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive_path = root / "game.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("speed.exe", speed)
                archive.writestr("d3dx9_26.dll", fake_pe32_x86())
                archive.writestr("SOUND/one.abk", b"bank")
            data = archive_path.read_bytes()
            input_root = root / "inputs"
            input_root.mkdir()
            (input_root / "do-not-delete.txt").write_text("preserve", encoding="utf-8")
            with patch.object(restore, "UPLOAD_ARCHIVE_LENGTH", len(data)), \
                 patch.object(restore, "UPLOAD_ARCHIVE_SHA256", digest(data)), \
                 patch.object(restore, "SPEED_EXE_SHA256", digest(speed)):
                with self.assertRaisesRegex(restore.RestoreError, "unowned files"):
                    restore.extract_game_inputs(archive_path, input_root, "d" * 40)
            self.assertEqual((input_root / "do-not-delete.txt").read_text(encoding="utf-8"), "preserve")


if __name__ == "__main__":
    unittest.main()
