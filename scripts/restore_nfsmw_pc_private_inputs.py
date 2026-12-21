#!/usr/bin/env python3
"""Restore NFSMW PC build inputs from the actual private per-file v2 upload manifest.

The upload contains ten large files as ordered Git chunks, while Speed.exe and
SOUND/**/*.abk are ordinary tracked Git blobs. No ZIP archive is assumed.
The PC builder still requires a separately supplied x86 d3dx9_26.dll reference;
that input is optional for restore/Ghidra but is a hard pre-compilation gate.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import struct
import subprocess
import sys
import tarfile

REPOSITORY = "Lacee5210/Reverse_enginering"
MANIFEST_PATH = "RE_UPLOAD_MANIFEST.txt"
GAME_PREFIX = "need-for-speed-most-wanted-black-edition/"
SOUND_PREFIX = GAME_PREFIX + "SOUND/"
SPEED_PATH = GAME_PREFIX + "speed.exe"
SPEED_GIT_BLOB = "6818660308b1a0da4174bc118e11f77f203407b3"
SPEED_SIZE = 6_029_312
SPEED_EXE_SHA256 = "80774c2e5d619b4f120b48d4462896fd504c263399d203a238769cffde1d253c"
D3D9_PATH = GAME_PREFIX + "d3d9.dll"
D3D9_GIT_BLOB = "048bf53b756968ce0fda8352fdb304b133fc326b"
D3D9_SIZE = 86_016
DINPUT8_PATH = GAME_PREFIX + "dinput8.dll"
DINPUT8_GIT_BLOB = "484d558f7be31ae0bbac91c61e8ee533487d6752"
DINPUT8_SIZE = 2_208_256
CHUNK_SIZE = 45 * 1024 * 1024
MAX_FILE_SIZE = 2 * 1024 * 1024 * 1024

# Exact reviewed identity for the ten large NFSMW files in the current v2 manifest.
EXPECTED_NFSMW_FILES: dict[str, tuple[int, str, int]] = {
    GAME_PREFIX + "MOVIES/storyfmv_bus12_english_ntsc.vp6": (101_812_552, "71c50ac185e6b304736be0c91d056d4b78823a2e1693d967ef6f08e6b504300b", 3),
    GAME_PREFIX + "MOVIES/storyfmv_cro06_coh06a_english_ntsc.vp6": (121_615_116, "0059c283c103c5b87895102175c17060b63f45f641947be2cfaf3d487e789278", 3),
    GAME_PREFIX + "MOVIES/storyfmv_her136_english_ntsc.vp6": (61_727_620, "b9ada92cb117b0ad49f1100d7cf6941ce11d2b9073bb450afc3719adedab08d4", 2),
    GAME_PREFIX + "MOVIES/storyfmv_raz08_english_ntsc.vp6": (85_207_528, "bcebfc9bb5e46375f05a3c1b8b650c908fdd690087a2d9146179772e5de51490", 2),
    GAME_PREFIX + "MOVIES/storyfmv_roc02_english_ntsc.vp6": (56_605_804, "b24a38694eaf183488a1979da9bf63c51c07271ee2c18855d2d4907c27eaaa2d", 2),
    GAME_PREFIX + "SOUND/PFData/MW_Music.mus": (533_877_888, "bb191d34c4c3ac3b5bd33a9e02049a08df13014e4fb5c8d7d07320abae1c5811", 12),
    GAME_PREFIX + "SOUND/Speech/copspeech.big": (192_753_408, "15e44320183035e38dd7732afd1c6d62ed9a1b3ad466856f45d72b4c7fb1acb6", 5),
    GAME_PREFIX + "SOUND/Streams/NISAudio.big": (184_221_440, "01c6839b59222cb8539ed696c42db541d1b49a5f3b14f8d5d6f26005249674ad", 4),
    GAME_PREFIX + "TRACKS/L2RA/TrackMaps.bin": (63_560_768, "50102cb41245b41d48b0ca3d7c62286afbffa1482579166466f7f05002b7d4a9", 2),
    GAME_PREFIX + "TRACKS/STREAML2RA.BUN": (532_663_556, "0fb369d58b681568897188752bc47df5d93a193317996af377f13c7df5ad806b", 12),
}
EXPECTED_TOTAL_BYTES = 1_934_045_680
EXPECTED_TOTAL_PARTS = 47
EXPECTED_DIRECT_TREE_FILE_COUNT = 3_433
EXPECTED_DIRECT_TREE_BYTES = 1_449_111_529
EXPECTED_SOUND_BANK_COUNT = 301
EXPECTED_SOUND_BANK_BYTES = 27_316_016


class RestoreError(RuntimeError):
    """Raised when a private input cannot be safely restored or verified."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_relative_path(value: str) -> PurePosixPath:
    if "\\" in value or "\x00" in value or ":" in value:
        raise RestoreError("Unsafe path in private upload manifest: " + value)
    path = PurePosixPath(value)
    if path.is_absolute() or not path.parts or any(part in ("", ".", "..") for part in path.parts):
        raise RestoreError("Unsafe path in private upload manifest: " + value)
    return path


def decode_text_manifest_path(encoded: str, line_number: int) -> str:
    try:
        decoded = base64.b64decode(encoded, validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError, ValueError) as exc:
        raise RestoreError("Invalid Base64/UTF-8 path in TXT manifest at line %d." % line_number) from exc
    if not decoded or "\x00" in decoded:
        raise RestoreError("Empty or invalid path in TXT manifest at line %d." % line_number)
    return decoded


def parse_text_upload_manifest(text: str) -> dict[str, object]:
    headers: dict[str, str] = {}
    files: list[dict[str, object]] = []
    current: dict[str, object] | None = None
    expected_part_count = 0
    allowed_headers = {"FORMAT", "VERSION", "REPOSITORY", "SOURCE_FOLDER_B64", "CHUNK_SIZE_BYTES"}

    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.split("|")
        kind = fields[0]
        if kind in allowed_headers:
            if current is not None or len(fields) != 2 or kind in headers:
                raise RestoreError("Malformed or duplicate TXT manifest header at line %d." % line_number)
            headers[kind] = fields[1]
        elif kind == "FILE":
            if current is not None or len(fields) != 5:
                raise RestoreError("Malformed/nested FILE record at line %d." % line_number)
            try:
                length, expected_part_count = int(fields[2], 10), int(fields[4], 10)
            except ValueError as exc:
                raise RestoreError("Invalid FILE length/part count at line %d." % line_number) from exc
            if length <= 0 or expected_part_count <= 0 or len(fields[3]) != 64:
                raise RestoreError("Invalid FILE identity at line %d." % line_number)
            try:
                int(fields[3], 16)
            except ValueError as exc:
                raise RestoreError("Invalid FILE SHA-256 at line %d." % line_number) from exc
            current = {
                "Path": decode_text_manifest_path(fields[1], line_number),
                "Length": length,
                "Sha256": fields[3].lower(),
                "Parts": [],
            }
        elif kind == "PART":
            if current is None or len(fields) != 3:
                raise RestoreError("PART record appears outside FILE at line %d." % line_number)
            try:
                size = int(fields[2], 10)
            except ValueError as exc:
                raise RestoreError("Invalid PART length at line %d." % line_number) from exc
            if size <= 0:
                raise RestoreError("Non-positive PART length at line %d." % line_number)
            current["Parts"].append({
                "Path": decode_text_manifest_path(fields[1], line_number),
                "Length": size,
            })
        elif kind == "END_FILE":
            if current is None or len(fields) != 1:
                raise RestoreError("Unexpected END_FILE at line %d." % line_number)
            if len(current["Parts"]) != expected_part_count:
                raise RestoreError("PART records differ from FILE declaration at line %d." % line_number)
            files.append(current)
            current = None
            expected_part_count = 0
        else:
            raise RestoreError("Unsupported manifest record %r at line %d." % (kind, line_number))

    if current is not None:
        raise RestoreError("TXT manifest ended before END_FILE.")
    required = ("FORMAT", "VERSION", "REPOSITORY", "CHUNK_SIZE_BYTES")
    missing = [key for key in required if key not in headers]
    if missing:
        raise RestoreError("TXT manifest is missing headers: " + ", ".join(missing))
    if headers["FORMAT"] != "ReverseEngineeringChunkUpload" or headers["VERSION"] != "2":
        raise RestoreError("Unsupported private TXT manifest format/version.")
    if headers["REPOSITORY"] != REPOSITORY:
        raise RestoreError("TXT manifest repository identity does not match.")
    try:
        chunk_size = int(headers["CHUNK_SIZE_BYTES"], 10)
    except ValueError as exc:
        raise RestoreError("Invalid CHUNK_SIZE_BYTES in TXT manifest.") from exc
    if chunk_size != CHUNK_SIZE:
        raise RestoreError("TXT manifest chunk size differs from the uploader's 45 MiB format.")
    if "SOURCE_FOLDER_B64" in headers:
        safe_relative_path(decode_text_manifest_path(headers["SOURCE_FOLDER_B64"], 0))
    if not files:
        raise RestoreError("TXT manifest contains no FILE records.")
    return {
        "Format": "ReverseEngineeringChunkUpload",
        "FormatVersion": 1,
        "Repository": headers["REPOSITORY"],
        "ChunkSizeBytes": chunk_size,
        "Files": files,
    }


def load_upload_manifest_from_git(repo_cache: Path, commit: str, env: dict[str, str]) -> tuple[dict[str, object], str]:
    text_ref = commit + ":" + MANIFEST_PATH
    try:
        blob_sha = run_git(repo_cache, ["rev-parse", text_ref], env).lower()
        raw = subprocess.check_output(
            ["git", "-C", str(repo_cache), "show", text_ref],
            stderr=subprocess.PIPE,
            env=env,
        )
        return parse_text_upload_manifest(raw.decode("utf-8-sig")), blob_sha
    except (OSError, subprocess.CalledProcessError, UnicodeDecodeError) as exc:
        raise RestoreError("Could not read the v2 TXT upload manifest from the private repository.") from exc


def validate_file_record(item: object) -> tuple[str, int, str, list[tuple[str, int]]]:
    if not isinstance(item, dict):
        raise RestoreError("Malformed manifest FILE record.")
    path, length, digest, parts = item.get("Path"), item.get("Length"), item.get("Sha256"), item.get("Parts")
    if not isinstance(path, str):
        raise RestoreError("FILE path is missing or invalid.")
    safe_relative_path(path)
    if not isinstance(length, int) or isinstance(length, bool) or length <= 0 or length > MAX_FILE_SIZE:
        raise RestoreError("FILE length is outside the permitted size range: " + path)
    if not isinstance(digest, str) or len(digest) != 64:
        raise RestoreError("FILE SHA-256 is missing: " + path)
    try:
        int(digest, 16)
    except ValueError as exc:
        raise RestoreError("FILE SHA-256 is malformed: " + path) from exc
    if not isinstance(parts, list) or not parts:
        raise RestoreError("FILE has no PART records: " + path)

    checked: list[tuple[str, int]] = []
    total = 0
    for index, part in enumerate(parts, start=1):
        if not isinstance(part, dict):
            raise RestoreError("Malformed PART in FILE: " + path)
        part_path, part_length = part.get("Path"), part.get("Length")
        if not isinstance(part_path, str) or not isinstance(part_length, int) or isinstance(part_length, bool):
            raise RestoreError("Malformed PART path/length in FILE: " + path)
        rel = safe_relative_path(part_path)
        if len(rel.parts) != 4 or rel.parts[0] != "RE_UPLOAD_PARTS" or rel.parts[2] != digest.lower():
            raise RestoreError("PART path is outside the expected upload layout: " + part_path)
        if rel.name != "part-%06d.bin" % index:
            raise RestoreError("PART ordering differs from the declared file: " + part_path)
        expected = min(CHUNK_SIZE, length - total)
        if part_length != expected:
            raise RestoreError("PART %d has an unexpected length for %s." % (index, path))
        total += part_length
        checked.append((part_path, part_length))
    if total != length:
        raise RestoreError("PART lengths do not reconstruct FILE length: " + path)
    return path, length, digest.lower(), checked


def validate_nfsmw_manifest(manifest: object) -> list[tuple[str, int, str, list[tuple[str, int]]]]:
    if not isinstance(manifest, dict) or manifest.get("Format") != "ReverseEngineeringChunkUpload":
        raise RestoreError("Unsupported private upload manifest object.")
    if manifest.get("FormatVersion") != 1 or manifest.get("Repository") != REPOSITORY:
        raise RestoreError("Manifest repository or version does not match.")
    if manifest.get("ChunkSizeBytes") != CHUNK_SIZE:
        raise RestoreError("Manifest chunk size differs from the uploader's 45 MiB format.")
    files = manifest.get("Files")
    if not isinstance(files, list):
        raise RestoreError("Manifest FILE list is missing.")

    by_path: dict[str, object] = {}
    for item in files:
        if isinstance(item, dict) and isinstance(item.get("Path"), str) and item["Path"].startswith(GAME_PREFIX):
            if item["Path"] in by_path:
                raise RestoreError("Duplicate NFSMW FILE record: " + item["Path"])
            by_path[item["Path"]] = item
    if set(by_path) != set(EXPECTED_NFSMW_FILES):
        missing = sorted(set(EXPECTED_NFSMW_FILES) - set(by_path))
        extra = sorted(set(by_path) - set(EXPECTED_NFSMW_FILES))
        raise RestoreError(
            "NFSMW manifest inventory mismatch. Missing: %s; unexpected: %s."
            % (", ".join(missing) or "<none>", ", ".join(extra) or "<none>")
        )

    validated = []
    total_bytes = total_parts = 0
    for path in sorted(EXPECTED_NFSMW_FILES):
        expected_length, expected_sha, expected_parts = EXPECTED_NFSMW_FILES[path]
        entry_path, length, digest, parts = validate_file_record(by_path[path])
        if (length, digest, len(parts)) != (expected_length, expected_sha, expected_parts):
            raise RestoreError("NFSMW file size/SHA-256/chunk-count differs from reviewed upload: " + path)
        validated.append((entry_path, length, digest, parts))
        total_bytes += length
        total_parts += len(parts)
    if total_bytes != EXPECTED_TOTAL_BYTES or total_parts != EXPECTED_TOTAL_PARTS:
        raise RestoreError("NFSMW manifest total size/chunk count differs from the reviewed upload.")
    return validated


def git_environment(token: str) -> dict[str, str]:
    encoded = base64.b64encode(("x-access-token:" + token).encode("utf-8")).decode("ascii")
    env = os.environ.copy()
    env.update({
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "http.https://github.com/.extraheader",
        "GIT_CONFIG_VALUE_0": "AUTHORIZATION: basic " + encoded,
    })
    return env


def run_git(repo_cache: Path, args: list[str], env: dict[str, str]) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(repo_cache), *args],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RestoreError("Git access to the private Reverse_enginering repository failed.") from exc
    return result.stdout.strip()


def stream_git_object(repo_cache: Path, commit: str, repo_path: str, destination: Path,
                      expected_length: int, env: dict[str, str],
                      expected_sha256: str | None = None) -> str:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".partial")
    temporary.unlink(missing_ok=True)
    digest = hashlib.sha256()
    written = 0
    try:
        process = subprocess.Popen(
            ["git", "-C", str(repo_cache), "cat-file", "blob", commit + ":" + repo_path],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
        )
    except OSError as exc:
        raise RestoreError("Could not start Git object streaming for " + repo_path) from exc
    try:
        assert process.stdout is not None
        with temporary.open("xb") as target:
            for block in iter(lambda: process.stdout.read(1024 * 1024), b""):
                written += len(block)
                if written > expected_length:
                    raise RestoreError("Git object exceeds its expected length: " + repo_path)
                digest.update(block)
                target.write(block)
        process.stdout.close()
        if process.wait() != 0:
            raise RestoreError("Git object is missing from the pinned source commit: " + repo_path)
        actual_sha = digest.hexdigest()
        if written != expected_length:
            raise RestoreError("Git object length differs from its expected value: " + repo_path)
        if expected_sha256 and actual_sha != expected_sha256:
            raise RestoreError("Git object SHA-256 differs from its expected value: " + repo_path)
        os.replace(temporary, destination)
        return actual_sha
    except Exception:
        try:
            process.kill()
        except OSError:
            pass
        temporary.unlink(missing_ok=True)
        raise


def restore_manifest_file(repo_cache: Path, commit: str,
                          entry: tuple[str, int, str, list[tuple[str, int]]],
                          input_root: Path, env: dict[str, str]) -> dict[str, object]:
    repo_path, expected_length, expected_sha, chunks = entry
    relative = PurePosixPath(repo_path).relative_to(GAME_PREFIX.rstrip("/"))
    destination = input_root.joinpath(*relative.parts)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".partial")
    temporary.unlink(missing_ok=True)
    digest = hashlib.sha256()
    written = 0
    try:
        with temporary.open("xb") as target:
            for index, (chunk_path, expected_chunk_size) in enumerate(chunks, start=1):
                process = subprocess.Popen(
                    ["git", "-C", str(repo_cache), "cat-file", "blob", commit + ":" + chunk_path],
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
                )
                assert process.stdout is not None
                chunk_written = 0
                for block in iter(lambda: process.stdout.read(1024 * 1024), b""):
                    chunk_written += len(block)
                    written += len(block)
                    if chunk_written > expected_chunk_size or written > expected_length:
                        raise RestoreError("Manifest chunk stream exceeds its declared length: " + repo_path)
                    digest.update(block)
                    target.write(block)
                process.stdout.close()
                if process.wait() != 0:
                    raise RestoreError("Missing Git chunk for " + repo_path + ": " + chunk_path)
                if chunk_written != expected_chunk_size:
                    raise RestoreError("Git chunk length differs from the manifest: " + chunk_path)
        actual_sha = digest.hexdigest()
        if written != expected_length or actual_sha != expected_sha:
            raise RestoreError("Reconstructed NFSMW file failed length/SHA-256 verification: " + repo_path)
        os.replace(temporary, destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return {"repositoryPath": repo_path, "path": relative.as_posix(),
            "sizeBytes": written, "sha256": actual_sha, "chunkCount": len(chunks)}



def restore_tracked_game_tree(repo_cache: Path, commit: str, input_root: Path,
                              env: dict[str, str], chunked_paths: set[str]) -> dict[str, object]:
    """Restore the complete ordinary Git-tracked NFSMW installation tree."""
    command = ["git", "-C", str(repo_cache), "archive", "--format=tar", commit, GAME_PREFIX.rstrip("/")]
    try:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
    except OSError as exc:
        raise RestoreError("Could not start Git archive stream for the tracked NFSMW game tree.") from exc

    file_count = 0
    total_bytes = 0
    restored_count = 0
    restored_bytes = 0
    seen: set[str] = set()
    inventory = hashlib.sha256()
    abk_tree = hashlib.sha256()
    abk_count = 0
    abk_bytes = 0
    try:
        assert process.stdout is not None
        with tarfile.open(fileobj=process.stdout, mode="r|") as archive:
            for member in archive:
                raw_name = member.name.rstrip("/")
                if raw_name == GAME_PREFIX.rstrip("/") and member.isdir():
                    continue
                rel_repo = safe_relative_path(raw_name)
                if len(rel_repo.parts) < 2 or rel_repo.parts[0] != GAME_PREFIX.rstrip("/"):
                    raise RestoreError("Git archive contains a path outside the NFSMW game root: " + raw_name)
                if member.isdir():
                    continue
                if not member.isfile():
                    raise RestoreError("NFSMW Git tree contains a symlink or special file: " + raw_name)
                relative = PurePosixPath(*rel_repo.parts[1:])
                relative_text = relative.as_posix()
                case_key = relative_text.casefold()
                if case_key in seen:
                    raise RestoreError("NFSMW Git tree contains a case-insensitive duplicate path: " + relative_text)
                seen.add(case_key)
                if raw_name in chunked_paths:
                    raise RestoreError("A manifest-chunked NFSMW path is also a direct Git file: " + raw_name)
                if member.size < 0 or member.size > MAX_FILE_SIZE:
                    raise RestoreError("NFSMW direct Git file exceeds the permitted size: " + raw_name)
                file_count += 1
                total_bytes += member.size
                if total_bytes > EXPECTED_DIRECT_TREE_BYTES:
                    raise RestoreError("NFSMW direct Git tree exceeds the reviewed byte inventory.")

                source = archive.extractfile(member)
                if source is None:
                    raise RestoreError("Could not read archived NFSMW Git file: " + raw_name)
                target = input_root.joinpath(*relative.parts)
                temporary = target.with_name(target.name + ".partial")
                target.parent.mkdir(parents=True, exist_ok=True)
                temporary.unlink(missing_ok=True)
                digest = hashlib.sha256()
                written = 0
                try:
                    with temporary.open("xb") as sink, source:
                        for block in iter(lambda: source.read(1024 * 1024), b""):
                            written += len(block)
                            if written > member.size:
                                raise RestoreError("NFSMW direct Git file exceeds its TAR size: " + raw_name)
                            digest.update(block)
                            sink.write(block)
                    if written != member.size:
                        raise RestoreError("NFSMW direct Git file length differs from its TAR header: " + raw_name)
                    sha = digest.hexdigest()
                    inventory.update((relative_text + "\0" + str(written) + "\0" + sha + "\n").encode("utf-8"))
                    if relative.suffix.casefold() == ".abk" and relative.parts[0].casefold() == "sound":
                        sound_relative = PurePosixPath(*relative.parts[1:]).as_posix()
                        abk_tree.update((sound_relative + "\0" + sha + "\n").encode("utf-8"))
                        abk_count += 1
                        abk_bytes += written
                    os.replace(temporary, target)
                    restored_count += 1
                    restored_bytes += written
                except Exception:
                    temporary.unlink(missing_ok=True)
                    raise
                if file_count % 250 == 0:
                    print("Restored %d/%d direct NFSMW Git files (%d bytes)." %
                          (file_count, EXPECTED_DIRECT_TREE_FILE_COUNT, total_bytes), flush=True)
        process.stdout.close()
        if process.wait() != 0:
            raise RestoreError("Git archive stream failed while reading the tracked NFSMW tree.")
    except Exception:
        try:
            process.kill()
        except OSError:
            pass
        raise

    if file_count != EXPECTED_DIRECT_TREE_FILE_COUNT or total_bytes != EXPECTED_DIRECT_TREE_BYTES:
        raise RestoreError(
            "NFSMW direct Git tree inventory mismatch: got %d files / %d bytes; expected %d / %d."
            % (file_count, total_bytes, EXPECTED_DIRECT_TREE_FILE_COUNT, EXPECTED_DIRECT_TREE_BYTES)
        )
    if abk_count != EXPECTED_SOUND_BANK_COUNT or abk_bytes != EXPECTED_SOUND_BANK_BYTES:
        raise RestoreError(
            "NFSMW AEMS sound-bank inventory mismatch: got %d files / %d bytes; expected %d / %d."
            % (abk_count, abk_bytes, EXPECTED_SOUND_BANK_COUNT, EXPECTED_SOUND_BANK_BYTES)
        )
    return {
        "trackedTreeFileCount": file_count,
        "trackedTreeBytes": total_bytes,
        "restoredDirectFileCount": restored_count,
        "restoredDirectBytes": restored_bytes,
        "trackedTreeInventorySha256": inventory.hexdigest(),
        "soundBankCount": abk_count,
        "soundBankBytes": abk_bytes,
        "soundBankTreeSha256": abk_tree.hexdigest(),
    }


def list_sound_bank_blobs(repo_cache: Path, commit: str, env: dict[str, str]) -> list[tuple[str, str, int]]:
    try:
        raw = subprocess.check_output(
            ["git", "-C", str(repo_cache), "ls-tree", "-r", "-z", commit, "--", SOUND_PREFIX],
            stderr=subprocess.PIPE, env=env,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RestoreError("Could not list the uploaded NFSMW SOUND files from the pinned Git tree.") from exc

    result = []
    for record in raw.split(b"\0"):
        if not record:
            continue
        try:
            metadata, raw_path = record.split(b"\t", 1)
            mode, kind, object_sha = metadata.decode("ascii").split(" ", 2)
            repo_path = raw_path.decode("utf-8")
        except (ValueError, UnicodeDecodeError) as exc:
            raise RestoreError("Malformed Git tree entry under NFSMW SOUND/.") from exc
        if not repo_path.casefold().endswith(".abk"):
            continue
        rel = safe_relative_path(repo_path)
        if not repo_path.startswith(SOUND_PREFIX) or kind != "blob" or mode not in ("100644", "100755"):
            raise RestoreError("AEMS sound-bank entry is not a regular Git file: " + repo_path)
        if len(object_sha) != 40:
            raise RestoreError("Malformed Git blob identity for sound bank: " + repo_path)
        size_text = run_git(repo_cache, ["cat-file", "-s", commit + ":" + repo_path], env)
        try:
            size = int(size_text, 10)
        except ValueError as exc:
            raise RestoreError("Invalid sound-bank Git object size: " + repo_path) from exc
        if size <= 0 or size > MAX_FILE_SIZE:
            raise RestoreError("Sound-bank length is outside the permitted range: " + repo_path)
        result.append((repo_path, object_sha, size))
    result.sort(key=lambda item: item[0].casefold())
    if not result:
        raise RestoreError("The private Git tree contains no SOUND/**/*.abk files.")
    return result


def is_pe32_x86_dll(prefix: bytes) -> bool:
    if len(prefix) < 0x40 or prefix[:2] != b"MZ":
        return False
    offset = struct.unpack_from("<I", prefix, 0x3C)[0]
    if offset + 26 > len(prefix) or prefix[offset:offset + 4] != b"PE\x00\x00":
        return False
    machine = struct.unpack_from("<H", prefix, offset + 4)[0]
    magic = struct.unpack_from("<H", prefix, offset + 24)[0]
    characteristics = struct.unpack_from("<H", prefix, offset + 22)[0]
    return machine == 0x014C and magic == 0x010B and bool(characteristics & 0x2000)


def clone_repository(repo_cache: Path, token: str) -> tuple[str, dict[str, str]]:
    repo_cache.parent.mkdir(parents=True, exist_ok=True)
    env = git_environment(token)
    remote_url = "https://github.com/" + REPOSITORY + ".git"
    if repo_cache.exists():
        if not (repo_cache / ".git").is_dir():
            raise RestoreError("Private source cache exists but is not a Git repository; refusing overwrite.")
        if run_git(repo_cache, ["remote", "get-url", "origin"], env).rstrip("/") != remote_url.rstrip("/"):
            raise RestoreError("Existing private source cache points to a different repository.")
    else:
        try:
            subprocess.run(
                ["git", "clone", "--filter=blob:none", "--no-checkout", "--depth=1",
                 "--single-branch", "--branch", "main", remote_url, str(repo_cache)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env=env,
            )
        except (OSError, subprocess.CalledProcessError) as exc:
            raise RestoreError("Could not clone the private Reverse_enginering repository; check Contents: read access.") from exc
    run_git(repo_cache, ["fetch", "--filter=blob:none", "--depth=1", "origin", "main"], env)
    return run_git(repo_cache, ["rev-parse", "FETCH_HEAD"], env), env


def restore_game_inputs(repo_cache: Path, commit: str, manifest: dict[str, object],
                        input_root: Path, env: dict[str, str], manifest_blob_sha: str,
                        d3dx_path: Path | None = None) -> dict[str, object]:
    chunk_entries = validate_nfsmw_manifest(manifest)
    input_root.parent.mkdir(parents=True, exist_ok=True)

    if input_root.exists():
        marker = input_root / ".oagin-private-inputs.json"
        if not marker.is_file():
            raise RestoreError("Private NFSMW input directory contains unowned files; refusing overwrite.")
        try:
            previous = json.loads(marker.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RestoreError("Existing NFSMW ownership marker is unreadable.") from exc
        if not isinstance(previous, dict) or previous.get("sourceRepository") != REPOSITORY:
            raise RestoreError("Existing NFSMW input directory belongs to a different repository.")

    sound_banks = list_sound_bank_blobs(repo_cache, commit, env)
    total_expected = EXPECTED_DIRECT_TREE_BYTES + sum(entry[1] for entry in chunk_entries)
    if d3dx_path and d3dx_path.is_file():
        total_expected += d3dx_path.stat().st_size
    required_space = total_expected * 2 + 1024 * 1024 * 1024
    free = shutil.disk_usage(input_root.parent).free
    if free < required_space:
        raise RestoreError("Insufficient private runner space: need %d bytes, have %d." % (required_space, free))

    staging = input_root.with_name(input_root.name + ".oagin-staging")
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    try:
        chunked_paths = {entry[0] for entry in chunk_entries}
        tracked_tree = restore_tracked_game_tree(repo_cache, commit, staging, env, chunked_paths)
        expected_sound_paths = {
            PurePosixPath(repo_path).relative_to(SOUND_PREFIX.rstrip("/")).as_posix()
            for repo_path, _blob_sha, _size in sound_banks
        }
        actual_sound_paths = {
            PurePosixPath(path).relative_to(PurePosixPath("SOUND")).as_posix()
            for path in (
                str(p.relative_to(staging).as_posix())
                for p in (staging / "SOUND").rglob("*")
                if p.is_file() and p.suffix.casefold() == ".abk"
            )
        }
        if actual_sound_paths != expected_sound_paths:
            raise RestoreError("Restored AEMS .abk paths differ from the pinned Git sound-bank tree.")

        restored_chunked = []
        for index, entry in enumerate(chunk_entries, start=1):
            restored_chunked.append(restore_manifest_file(repo_cache, commit, entry, staging, env))
            print("Restored NFSMW chunked file %d/%d." % (index, len(chunk_entries)), flush=True)

        speed_blob = run_git(repo_cache, ["rev-parse", commit + ":" + SPEED_PATH], env).lower()
        if speed_blob != SPEED_GIT_BLOB:
            raise RestoreError("Tracked NFSMW speed.exe Git blob identity changed: " + speed_blob)
        speed_size = int(run_git(repo_cache, ["cat-file", "-s", commit + ":" + SPEED_PATH], env))
        if speed_size != SPEED_SIZE:
            raise RestoreError("Tracked NFSMW speed.exe size differs from the reviewed file tree.")
        speed_sha = stream_git_object(
            repo_cache, commit, SPEED_PATH, staging / "speed.exe", SPEED_SIZE, env, SPEED_EXE_SHA256
        )

        # The original PC installation tracks d3d9.dll separately from the
        # D3DX9_26 developer module. Preserve and validate the actual Direct3D
        # runtime file from the game tree; never confuse it with D3DX.
        d3d9_blob = run_git(repo_cache, ["rev-parse", commit + ":" + D3D9_PATH], env).lower()
        if d3d9_blob != D3D9_GIT_BLOB:
            raise RestoreError("Tracked NFSMW d3d9.dll Git blob identity changed: " + d3d9_blob)
        d3d9_size = int(run_git(repo_cache, ["cat-file", "-s", commit + ":" + D3D9_PATH], env))
        if d3d9_size != D3D9_SIZE:
            raise RestoreError("Tracked NFSMW d3d9.dll size differs from the reviewed game tree.")
        d3d9_file = staging / "d3d9.dll"
        if not d3d9_file.is_file() or d3d9_file.stat().st_size != D3D9_SIZE:
            raise RestoreError("The complete tracked NFSMW game tree did not restore d3d9.dll.")
        with d3d9_file.open("rb") as stream:
            d3d9_prefix = stream.read(4096)
        if not is_pe32_x86_dll(d3d9_prefix):
            raise RestoreError("The tracked NFSMW d3d9.dll is not a valid x86 PE32 DLL.")
        d3d9_sha = sha256_file(d3d9_file)

        dinput8_blob = run_git(repo_cache, ["rev-parse", commit + ":" + DINPUT8_PATH], env).lower()
        if dinput8_blob != DINPUT8_GIT_BLOB:
            raise RestoreError("Tracked NFSMW dinput8.dll Git blob identity changed: " + dinput8_blob)
        dinput8_size = int(run_git(repo_cache, ["cat-file", "-s", commit + ":" + DINPUT8_PATH], env))
        if dinput8_size != DINPUT8_SIZE:
            raise RestoreError("Tracked NFSMW dinput8.dll size differs from the reviewed game tree.")
        dinput8_file = staging / "dinput8.dll"
        if not dinput8_file.is_file() or dinput8_file.stat().st_size != DINPUT8_SIZE:
            raise RestoreError("The complete tracked NFSMW game tree did not restore dinput8.dll.")
        with dinput8_file.open("rb") as stream:
            dinput8_prefix = stream.read(4096)
        if not is_pe32_x86_dll(dinput8_prefix):
            raise RestoreError("The tracked NFSMW dinput8.dll is not a valid x86 PE32 DLL.")
        dinput8_sha = sha256_file(dinput8_file)

        abk_tree_sha = tracked_tree["soundBankTreeSha256"]
        if tracked_tree["soundBankCount"] != len(sound_banks):
            raise RestoreError("Restored AEMS sound-bank count differs from the direct Git tree listing.")

        d3dx_sha = None
        staged_d3dx = staging / "d3dx9_26.dll"
        if d3dx_path is not None and d3dx_path.expanduser().is_file():
            d3dx_source = d3dx_path.expanduser().resolve()
        elif staged_d3dx.is_file():
            d3dx_source = staged_d3dx.resolve()
        else:
            d3dx_source = None
        if d3dx_source is not None:
            with d3dx_source.open("rb") as stream:
                prefix = stream.read(4096)
            if not is_pe32_x86_dll(prefix):
                raise RestoreError("The optional d3dx9_26.dll must be an x86 PE32 DLL; d3d9.dll is not a substitute.")
            if d3dx_source != staged_d3dx.resolve():
                shutil.copyfile(d3dx_source, staged_d3dx)
            d3dx_sha = sha256_file(staged_d3dx)
        elif d3dx_path is not None:
            print("INFO: configured d3dx9_26.dll developer input is not present: %s" %
                  d3dx_path.expanduser(), flush=True)

        missing = [] if d3dx_sha else ["d3dx9_26.dll"]
        details = {
            "schemaVersion": 2,
            "sourceRepository": REPOSITORY,
            "sourceRepositoryCommit": commit,
            "sourceManifestPath": MANIFEST_PATH,
            "sourceManifestGitBlobSha": manifest_blob_sha,
            "sourceManifestFormat": "ReverseEngineeringChunkUpload v2",
            "trackedGameTreeFileCount": tracked_tree["trackedTreeFileCount"],
            "trackedGameTreeBytes": tracked_tree["trackedTreeBytes"],
            "restoredDirectFileCount": tracked_tree["restoredDirectFileCount"],
            "restoredDirectBytes": tracked_tree["restoredDirectBytes"],
            "trackedGameTreeInventorySha256": tracked_tree["trackedTreeInventorySha256"],
            "sourceManifestFileCount": len(chunk_entries),
            "sourceManifestChunkCount": sum(item["chunkCount"] for item in restored_chunked),
            "sourceManifestBytes": sum(item["sizeBytes"] for item in restored_chunked),
            "chunkedFiles": restored_chunked,
            "speedExePath": "speed.exe",
            "speedExeGitBlobSha": speed_blob,
            "speedExeSha256": speed_sha,
            "d3d9DllPath": "d3d9.dll",
            "d3d9DllGitBlobSha": d3d9_blob,
            "d3d9DllSizeBytes": d3d9_size,
            "d3d9DllSha256": d3d9_sha,
            "d3d9DllArchitecture": "PE32/I386",
            "dinput8DllPath": "dinput8.dll",
            "dinput8DllGitBlobSha": dinput8_blob,
            "dinput8DllSizeBytes": dinput8_size,
            "dinput8DllSha256": dinput8_sha,
            "dinput8DllArchitecture": "PE32/I386",
            "d3dx9_26DllSha256": d3dx_sha,
            "soundBankCount": tracked_tree["soundBankCount"],
            "soundBankBytes": tracked_tree["soundBankBytes"],
            "soundBankTreeSha256": abk_tree_sha,
            "missingBuildInputs": missing,
            "serverDllRequiredForSinglePlayer": False,
            "serverDllRestored": (staging / "server.dll").is_file(),
            "commercialGameDataBundledInBuild": False,
        }
        (staging / ".oagin-private-inputs.json").write_text(
            json.dumps(details, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        backup = input_root.with_name(input_root.name + ".oagin-old")
        if backup.exists():
            shutil.rmtree(backup)
        if input_root.exists():
            os.replace(input_root, backup)
        try:
            os.replace(staging, input_root)
        except Exception:
            if backup.exists() and not input_root.exists():
                os.replace(backup, input_root)
            raise
        if backup.exists():
            shutil.rmtree(backup)
        return details
    except Exception:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        raise


def parse_args() -> argparse.Namespace:
    runner_root = Path(os.environ.get("RUNNER_WORKSPACE") or os.environ.get("HOME") or ".").resolve()
    cache_root = Path(os.environ.get("OAGIN_PRIVATE_ENGINE_CACHE_ROOT") or runner_root / "oagin-private-engine-cache")
    game_root = Path(os.environ.get("OAGIN_PRIVATE_GAME_DATA_ROOT") or runner_root / "oagin-private-game-data")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-cache", type=Path, default=cache_root / "nfsmw-pc" / "reverse-enginering-source")
    parser.add_argument("--input-dir", type=Path, default=game_root / "nfsmw-pc-reverse-repo")
    parser.add_argument("--d3dx", type=Path, default=Path(os.environ["OAGIN_NFSMW_PC_D3DX_DLL"]) if os.environ.get("OAGIN_NFSMW_PC_D3DX_DLL") else None)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    token = os.environ.get("OAGIN_REVERSE_REPO_TOKEN", "").strip()
    if not token:
        raise RestoreError("OAGIN_REVERSE_REPO_TOKEN is missing; private repository read access is required.")
    repo_cache = args.repo_cache.resolve()
    commit, env = clone_repository(repo_cache, token)
    manifest, manifest_blob_sha = load_upload_manifest_from_git(repo_cache, commit, env)
    details = restore_game_inputs(
        repo_cache, commit, manifest, args.input_dir.resolve(), env, manifest_blob_sha, args.d3dx
    )
    print("PASS: NFSMW v2 per-file upload assets, direct Speed.exe and AEMS sound banks restored privately.")
    print("Repository commit: " + commit)
    print("Direct Git game tree files/bytes restored: %d / %d" % (
        details["trackedGameTreeFileCount"], details["trackedGameTreeBytes"]))
    print("Chunked manifest files/chunks/bytes: %d / %d / %d" % (
        details["sourceManifestFileCount"], details["sourceManifestChunkCount"], details["sourceManifestBytes"]))
    print("Speed.exe SHA-256: " + str(details["speedExeSha256"]))
    print("AEMS sound banks restored: %d files / %d bytes" % (
        details["soundBankCount"], details["soundBankBytes"]))
    if details["d3dx9_26DllSha256"]:
        print("d3dx9_26.dll SHA-256: " + str(details["d3dx9_26DllSha256"]))
    else:
        print("BLOCKED: d3dx9_26.dll is not present in the current repository upload; PC static-recomp build cannot start.")
    print("server.dll: retained in the private full game-data tree; not used or compiled by the initial single-player target.")
    print("Private input directory: " + str(args.input_dir.resolve()))
    if (repo_cache / ".git").is_dir():
        shutil.rmtree(repo_cache)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RestoreError as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        raise SystemExit(2)
