from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
import sys
sys.path.insert(0, str(SCRIPTS))
import restore_nfsmw_pc_private_inputs as restore


def b64(value: str) -> str:
    return base64.b64encode(value.encode("utf-8")).decode("ascii")


def build_current_manifest() -> str:
    rows = [
        "FORMAT|ReverseEngineeringChunkUpload",
        "VERSION|2",
        "REPOSITORY|" + restore.REPOSITORY,
        "SOURCE_FOLDER_B64|" + b64("UPLOAD"),
        "CHUNK_SIZE_BYTES|%d" % restore.CHUNK_SIZE,
    ]
    for path, (length, digest, count) in sorted(restore.EXPECTED_NFSMW_FILES.items()):
        rows.append("FILE|%s|%d|%s|%d" % (b64(path), length, digest, count))
        remaining = length
        for index in range(1, count + 1):
            size = min(restore.CHUNK_SIZE, remaining)
            part_path = "RE_UPLOAD_PARTS/%s/%s/part-%06d.bin" % ("upload-id", digest, index)
            rows.append("PART|%s|%d" % (b64(part_path), size))
            remaining -= size
        rows.append("END_FILE")
    return "\n".join(rows) + "\n"


def make_git_repo(root: Path, files: dict[str, bytes]) -> str:
    subprocess.run(["git", "init", str(root)], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["git", "-C", str(root), "config", "user.name", "OAgin tests"], check=True)
    subprocess.run(["git", "-C", str(root), "config", "user.email", "oagin-tests@example.invalid"], check=True)
    for name, data in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    subprocess.run(["git", "-C", str(root), "add", "."], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-m", "fixture"], check=True,
                   stdout=subprocess.DEVNULL)
    return subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()


def fake_pe32_dll() -> bytes:
    data = bytearray(0x300)
    data[:2] = b"MZ"
    offset = 0x80
    data[0x3C:0x40] = offset.to_bytes(4, "little")
    data[offset:offset + 4] = b"PE\0\0"
    data[offset + 4:offset + 6] = (0x014C).to_bytes(2, "little")
    data[offset + 22:offset + 24] = (0x2000).to_bytes(2, "little")
    data[offset + 24:offset + 26] = (0x010B).to_bytes(2, "little")
    return bytes(data)


class NfsmwManifestV2Tests(unittest.TestCase):
    def test_current_v2_manifest_matches_ten_files_and_47_chunks(self) -> None:
        parsed = restore.parse_text_upload_manifest(build_current_manifest())
        entries = restore.validate_nfsmw_manifest(parsed)
        self.assertEqual(10, len(entries))
        self.assertEqual(47, sum(len(item[3]) for item in entries))
        self.assertEqual(1_934_045_680, sum(item[1] for item in entries))
        self.assertEqual(
            "need-for-speed-most-wanted-black-edition/SOUND/PFData/MW_Music.mus",
            next(item[0] for item in entries if item[0].endswith("MW_Music.mus")),
        )

    def test_v2_parser_accepts_base64_and_validates_chunk_lengths(self) -> None:
        parsed = restore.parse_text_upload_manifest(build_current_manifest())
        self.assertEqual("ReverseEngineeringChunkUpload", parsed["Format"])
        self.assertEqual(restore.CHUNK_SIZE, parsed["ChunkSizeBytes"])

    def test_manifest_rejects_wrong_repository(self) -> None:
        source = build_current_manifest().replace(
            "REPOSITORY|" + restore.REPOSITORY,
            "REPOSITORY|other/private-repo",
            1,
        )
        with self.assertRaisesRegex(restore.RestoreError, "repository identity"):
            restore.parse_text_upload_manifest(source)

    def test_manifest_rejects_missing_or_unexpected_file(self) -> None:
        parsed = restore.parse_text_upload_manifest(build_current_manifest())
        parsed["Files"].pop()
        with self.assertRaisesRegex(restore.RestoreError, "inventory mismatch"):
            restore.validate_nfsmw_manifest(parsed)

    def test_manifest_rejects_wrong_file_hash(self) -> None:
        parsed = restore.parse_text_upload_manifest(build_current_manifest())
        replacement_sha = "0" * 64
        parsed["Files"][0]["Sha256"] = replacement_sha
        for part in parsed["Files"][0]["Parts"]:
            segments = part["Path"].split("/")
            segments[2] = replacement_sha
            part["Path"] = "/".join(segments)
        with self.assertRaisesRegex(restore.RestoreError, "size/SHA-256/chunk-count"):
            restore.validate_nfsmw_manifest(parsed)

    def test_manifest_rejects_chunk_order_and_unsafe_paths(self) -> None:
        parsed = restore.parse_text_upload_manifest(build_current_manifest())
        parsed["Files"][0]["Parts"][0]["Path"] = parsed["Files"][0]["Parts"][0]["Path"].replace(
            "part-000001.bin", "part-000002.bin"
        )
        with self.assertRaisesRegex(restore.RestoreError, "ordering"):
            restore.validate_nfsmw_manifest(parsed)

        parsed = restore.parse_text_upload_manifest(build_current_manifest())
        parsed["Files"][0]["Parts"][0]["Path"] = "../escape.bin"
        with self.assertRaisesRegex(restore.RestoreError, "Unsafe path"):
            restore.validate_nfsmw_manifest(parsed)

    def test_manifest_rejects_wrong_chunk_length(self) -> None:
        parsed = restore.parse_text_upload_manifest(build_current_manifest())
        parsed["Files"][0]["Parts"][0]["Length"] = 1
        with self.assertRaisesRegex(restore.RestoreError, "unexpected length"):
            restore.validate_nfsmw_manifest(parsed)


class NfsmwPrivateRestoreTests(unittest.TestCase):
    def test_manifest_file_is_reassembled_from_ordered_git_chunks(self) -> None:
        payload = b"NFSMW track-map fixture" * 31
        sha = hashlib.sha256(payload).hexdigest()
        split = len(payload) // 2
        chunks = [payload[:split], payload[split:]]
        chunk_paths = [
            "RE_UPLOAD_PARTS/test/%s/part-000001.bin" % sha,
            "RE_UPLOAD_PARTS/test/%s/part-000002.bin" % sha,
        ]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            commit = make_git_repo(root / "repo", dict(zip(chunk_paths, chunks)))
            result = restore.restore_manifest_file(
                root / "repo",
                commit,
                (restore.GAME_PREFIX + "TRACKS/L2RA/sample.bin", len(payload), sha,
                 list(zip(chunk_paths, map(len, chunks)))),
                root / "inputs",
                os.environ.copy(),
            )
            output = root / "inputs/TRACKS/L2RA/sample.bin"
            self.assertEqual(payload, output.read_bytes())
            self.assertEqual(sha, result["sha256"])
            self.assertEqual(2, result["chunkCount"])

    def test_direct_speed_exe_and_sound_banks_restore_from_git(self) -> None:
        speed = b"speed executable fixture"
        abk = b"AEMS bank fixture"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            files = {
                restore.SPEED_PATH: speed,
                restore.SOUND_PREFIX + "FE/one.abk": abk,
                restore.SOUND_PREFIX + "FE/ignore.big": b"not abk",
            }
            commit = make_git_repo(root / "repo", files)
            blob = subprocess.check_output(
                ["git", "-C", str(root / "repo"), "rev-parse", commit + ":" + restore.SPEED_PATH],
                text=True,
            ).strip()
            with patch.multiple(
                restore,
                SPEED_GIT_BLOB=blob,
                SPEED_SIZE=len(speed),
                SPEED_EXE_SHA256=hashlib.sha256(speed).hexdigest(),
            ):
                copied_sha = restore.stream_git_object(
                    root / "repo", commit, restore.SPEED_PATH,
                    root / "inputs/speed.exe", len(speed), os.environ.copy(),
                    hashlib.sha256(speed).hexdigest(),
                )
            banks = restore.list_sound_bank_blobs(root / "repo", commit, os.environ.copy())
            self.assertEqual(hashlib.sha256(speed).hexdigest(), copied_sha)
            self.assertEqual(1, len(banks))
            self.assertTrue(banks[0][0].endswith("one.abk"))
            self.assertEqual(len(abk), banks[0][2])

    def test_d3dx_detector_requires_a_real_x86_pe32_dll(self) -> None:
        self.assertTrue(restore.is_pe32_x86_dll(fake_pe32_dll()))
        no_dll_characteristic = bytearray(fake_pe32_dll())
        no_dll_characteristic[0x96:0x98] = (0).to_bytes(2, "little")
        self.assertFalse(restore.is_pe32_x86_dll(bytes(no_dll_characteristic)))
        self.assertFalse(restore.is_pe32_x86_dll(b"d3d9.dll is not a PE"))

    def test_full_restore_materializes_complete_tree_and_marks_missing_d3dx(self) -> None:
        payload = b"track data used as a restore fixture"
        payload_sha = hashlib.sha256(payload).hexdigest()
        speed = b"speed exe fixture"
        speed_sha = hashlib.sha256(speed).hexdigest()
        sound = b"AEMS sound bank fixture"
        sound_sha = hashlib.sha256(sound).hexdigest()
        chunk_path = "RE_UPLOAD_PARTS/test/%s/part-000001.bin" % payload_sha
        manifest = {
            "Format": "ReverseEngineeringChunkUpload",
            "FormatVersion": 1,
            "Repository": restore.REPOSITORY,
            "ChunkSizeBytes": restore.CHUNK_SIZE,
            "Files": [{
                "Path": restore.GAME_PREFIX + "TRACKS/L2RA/sample.bin",
                "Length": len(payload),
                "Sha256": payload_sha,
                "Parts": [{"Path": chunk_path, "Length": len(payload)}],
            }],
        }
        server = b"LAN server DLL is retained only as user game data"
        d3d9 = fake_pe32_dll()
        dinput8 = fake_pe32_dll()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            commit = make_git_repo(root / "repo", {
                chunk_path: payload,
                restore.SPEED_PATH: speed,
                restore.SOUND_PREFIX + "FE/one.abk": sound,
                restore.GAME_PREFIX + "server.dll": server,
                restore.D3D9_PATH: d3d9,
                restore.DINPUT8_PATH: dinput8,
            })
            speed_blob = subprocess.check_output(
                ["git", "-C", str(root / "repo"), "rev-parse", commit + ":" + restore.SPEED_PATH],
                text=True,
            ).strip()
            d3d9_blob = subprocess.check_output(
                ["git", "-C", str(root / "repo"), "rev-parse", commit + ":" + restore.D3D9_PATH],
                text=True,
            ).strip()
            dinput8_blob = subprocess.check_output(
                ["git", "-C", str(root / "repo"), "rev-parse", commit + ":" + restore.DINPUT8_PATH],
                text=True,
            ).strip()
            with patch.multiple(
                restore,
                EXPECTED_NFSMW_FILES={
                    restore.GAME_PREFIX + "TRACKS/L2RA/sample.bin": (len(payload), payload_sha, 1)
                },
                EXPECTED_TOTAL_BYTES=len(payload),
                EXPECTED_TOTAL_PARTS=1,
                EXPECTED_DIRECT_TREE_FILE_COUNT=5,
                EXPECTED_DIRECT_TREE_BYTES=len(speed) + len(sound) + len(server) + len(d3d9) + len(dinput8),
                D3D9_GIT_BLOB=d3d9_blob,
                D3D9_SIZE=len(d3d9),
                DINPUT8_GIT_BLOB=dinput8_blob,
                DINPUT8_SIZE=len(dinput8),
                EXPECTED_SOUND_BANK_COUNT=1,
                EXPECTED_SOUND_BANK_BYTES=len(sound),
                SPEED_GIT_BLOB=speed_blob,
                SPEED_SIZE=len(speed),
                SPEED_EXE_SHA256=speed_sha,
            ):
                marker = restore.restore_game_inputs(
                    root / "repo", commit, manifest, root / "input", os.environ.copy(), "a" * 40,
                    root / "private-dev-inputs/d3dx9_26.dll",
                )
            self.assertEqual(1, marker["sourceManifestFileCount"])
            self.assertEqual(5, marker["trackedGameTreeFileCount"])
            self.assertEqual(5, marker["restoredDirectFileCount"])
            self.assertEqual(hashlib.sha256(d3d9).hexdigest(), marker["d3d9DllSha256"])
            self.assertEqual(d3d9_blob, marker["d3d9DllGitBlobSha"])
            self.assertEqual(hashlib.sha256(dinput8).hexdigest(), marker["dinput8DllSha256"])
            self.assertEqual(dinput8_blob, marker["dinput8DllGitBlobSha"])
            self.assertEqual(1, marker["soundBankCount"])
            self.assertEqual(["d3dx9_26.dll"], marker["missingBuildInputs"])
            self.assertFalse(marker["serverDllRequiredForSinglePlayer"])
            self.assertTrue(marker["serverDllRestored"])
            self.assertFalse(marker["commercialGameDataBundledInBuild"])
            self.assertEqual(payload, (root / "input/TRACKS/L2RA/sample.bin").read_bytes())
            self.assertEqual(speed, (root / "input/speed.exe").read_bytes())
            self.assertEqual(server, (root / "input/server.dll").read_bytes())
            self.assertEqual(d3d9, (root / "input/d3d9.dll").read_bytes())
            self.assertEqual(dinput8, (root / "input/dinput8.dll").read_bytes())
            self.assertEqual(sound, (root / "input/SOUND/FE/one.abk").read_bytes())
            self.assertEqual("a" * 40, marker["sourceRepositoryCommit"])


    def test_full_restore_detects_d3dx_from_the_tracked_game_tree(self) -> None:
        payload = b"track data used as a restore fixture"
        payload_sha = hashlib.sha256(payload).hexdigest()
        speed = b"speed exe fixture"
        speed_sha = hashlib.sha256(speed).hexdigest()
        sound = b"AEMS sound bank fixture"
        server = b"LAN server DLL remains user data"
        d3d9 = fake_pe32_dll()
        dinput8 = fake_pe32_dll()
        d3dx = fake_pe32_dll()
        d3dx_sha = hashlib.sha256(d3dx).hexdigest()
        chunk_path = "RE_UPLOAD_PARTS/test/%s/part-000001.bin" % payload_sha
        manifest = {
            "Format": "ReverseEngineeringChunkUpload",
            "FormatVersion": 1,
            "Repository": restore.REPOSITORY,
            "ChunkSizeBytes": restore.CHUNK_SIZE,
            "Files": [{
                "Path": restore.GAME_PREFIX + "TRACKS/L2RA/sample.bin",
                "Length": len(payload),
                "Sha256": payload_sha,
                "Parts": [{"Path": chunk_path, "Length": len(payload)}],
            }],
        }
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            commit = make_git_repo(root / "repo", {
                chunk_path: payload,
                restore.SPEED_PATH: speed,
                restore.SOUND_PREFIX + "FE/one.abk": sound,
                restore.GAME_PREFIX + "server.dll": server,
                restore.D3D9_PATH: d3d9,
                restore.DINPUT8_PATH: dinput8,
                restore.GAME_PREFIX + "d3dx9_26.dll": d3dx,
            })
            speed_blob = subprocess.check_output(
                ["git", "-C", str(root / "repo"), "rev-parse", commit + ":" + restore.SPEED_PATH],
                text=True,
            ).strip()
            d3d9_blob = subprocess.check_output(
                ["git", "-C", str(root / "repo"), "rev-parse", commit + ":" + restore.D3D9_PATH],
                text=True,
            ).strip()
            dinput8_blob = subprocess.check_output(
                ["git", "-C", str(root / "repo"), "rev-parse", commit + ":" + restore.DINPUT8_PATH],
                text=True,
            ).strip()
            with patch.multiple(
                restore,
                EXPECTED_NFSMW_FILES={
                    restore.GAME_PREFIX + "TRACKS/L2RA/sample.bin": (len(payload), payload_sha, 1)
                },
                EXPECTED_TOTAL_BYTES=len(payload),
                EXPECTED_TOTAL_PARTS=1,
                EXPECTED_DIRECT_TREE_FILE_COUNT=6,
                EXPECTED_DIRECT_TREE_BYTES=len(speed) + len(sound) + len(server) + len(d3d9) + len(dinput8) + len(d3dx),
                D3D9_GIT_BLOB=d3d9_blob,
                D3D9_SIZE=len(d3d9),
                DINPUT8_GIT_BLOB=dinput8_blob,
                DINPUT8_SIZE=len(dinput8),
                EXPECTED_SOUND_BANK_COUNT=1,
                EXPECTED_SOUND_BANK_BYTES=len(sound),
                SPEED_GIT_BLOB=speed_blob,
                SPEED_SIZE=len(speed),
                SPEED_EXE_SHA256=speed_sha,
            ):
                marker = restore.restore_game_inputs(
                    root / "repo", commit, manifest, root / "input", os.environ.copy(), "d" * 40
                )
            self.assertEqual(d3d9_blob, marker["d3d9DllGitBlobSha"])
            self.assertEqual(hashlib.sha256(d3d9).hexdigest(), marker["d3d9DllSha256"])
            self.assertEqual(dinput8_blob, marker["dinput8DllGitBlobSha"])
            self.assertEqual(hashlib.sha256(dinput8).hexdigest(), marker["dinput8DllSha256"])
            self.assertEqual(d3dx_sha, marker["d3dx9_26DllSha256"])
            self.assertEqual([], marker["missingBuildInputs"])
            self.assertEqual(d3d9, (root / "input/d3d9.dll").read_bytes())
            self.assertEqual(dinput8, (root / "input/dinput8.dll").read_bytes())
            self.assertEqual(d3dx, (root / "input/d3dx9_26.dll").read_bytes())
            self.assertTrue(marker["serverDllRestored"])
            self.assertFalse(marker["serverDllRequiredForSinglePlayer"])


    def test_restore_refuses_unowned_input_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            input_root = root / "inputs"
            input_root.mkdir()
            (input_root / "keep.txt").write_text("preserve", encoding="utf-8")
            repo = root / "repo"
            commit = make_git_repo(repo, {
                restore.SOUND_PREFIX + "FE/one.abk": b"fixture sound bank",
            })
            marker = restore.parse_text_upload_manifest(build_current_manifest())
            with self.assertRaisesRegex(restore.RestoreError, "unowned files"):
                restore.restore_game_inputs(
                    repo, commit, marker, input_root, os.environ.copy(), "c" * 40
                )
            self.assertEqual("preserve", (input_root / "keep.txt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
