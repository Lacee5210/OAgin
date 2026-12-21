#!/usr/bin/env python3
"""Restore only the owner-supplied NFSMW PC build inputs from the private upload repository.

The multi-gigabyte game archive and all extracted commercial files stay on the
self-hosted runner. This script never writes game data into the OAgin checkout,
Git LFS, Actions artifacts, or public Releases.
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
import zipfile

REPOSITORY = "Lacee5210/Reverse_enginering"
UPLOAD_ARCHIVE_PATH = "need-for-speed-most-wanted-black-edition.zip"
UPLOAD_ARCHIVE_LENGTH = 2_440_785_637
UPLOAD_ARCHIVE_SHA256 = "697afeae80e3d15ec70a541dc0f0810731476cc6e5a137b76b9f4505fd98ec87"
UPLOAD_CHUNK_SIZE = 45 * 1024 * 1024
SPEED_EXE_SHA256 = "80774c2e5d619b4f120b48d4462896fd504c263399d203a238769cffde1d253c"
MAX_REQUIRED_MEMBER_BYTES = 512 * 1024 * 1024


class RestoreError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_environment(token: str) -> dict[str, str]:
    import base64

    encoded = base64.b64encode(("x-access-token:" + token).encode("utf-8")).decode("ascii")
    env = os.environ.copy()
    env.update({
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "http.https://github.com/.extraheader",
        "GIT_CONFIG_VALUE_0": "AUTHORIZATION: basic " + encoded,
    })
    return env


def run_git(repo_cache: Path, args: list[str], env: dict[str, str], *, capture: bool = True) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(repo_cache), *args],
            check=True,
            stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
            env=env,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RestoreError("Git access to the private Reverse_enginering repository failed; "
                           "check the private-repository read token and runner network access.") from exc
    return result.stdout.strip() if capture else ""


def decode_text_manifest_path(encoded: str, line_number: int) -> str:
    try:
        decoded = base64.b64decode(encoded, validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError, ValueError) as exc:
        raise RestoreError("Invalid Base64/UTF-8 path in text upload manifest at line %d." % line_number) from exc
    if not decoded or "\x00" in decoded:
        raise RestoreError("Empty or invalid path in text upload manifest at line %d." % line_number)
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
        record = fields[0]

        if record in allowed_headers:
            if current is not None or len(fields) != 2 or record in headers:
                raise RestoreError("Malformed or duplicate text manifest header at line %d." % line_number)
            headers[record] = fields[1]
        elif record == "FILE":
            if current is not None or len(fields) != 5:
                raise RestoreError("Malformed/nested FILE record in text manifest at line %d." % line_number)
            try:
                file_length = int(fields[2], 10)
                expected_part_count = int(fields[4], 10)
            except ValueError as exc:
                raise RestoreError("Invalid file length or part count in text manifest at line %d." % line_number) from exc
            if file_length <= 0 or expected_part_count <= 0:
                raise RestoreError("Non-positive file length or part count in text manifest at line %d." % line_number)
            current = {
                "Path": decode_text_manifest_path(fields[1], line_number),
                "Length": file_length,
                "Sha256": fields[3].lower(),
                "Parts": [],
            }
        elif record == "PART":
            if current is None or len(fields) != 3:
                raise RestoreError("PART record appears outside a FILE record at line %d." % line_number)
            try:
                part_length = int(fields[2], 10)
            except ValueError as exc:
                raise RestoreError("Invalid part length in text manifest at line %d." % line_number) from exc
            if part_length <= 0:
                raise RestoreError("Non-positive part length in text manifest at line %d." % line_number)
            parts = current["Parts"]
            assert isinstance(parts, list)
            parts.append({
                "Path": decode_text_manifest_path(fields[1], line_number),
                "Length": part_length,
            })
        elif record == "END_FILE":
            if current is None or len(fields) != 1:
                raise RestoreError("Unexpected END_FILE record in text manifest at line %d." % line_number)
            parts = current["Parts"]
            assert isinstance(parts, list)
            if len(parts) != expected_part_count:
                raise RestoreError("Text manifest part count does not match FILE declaration at line %d." % line_number)
            files.append(current)
            current = None
            expected_part_count = 0
        else:
            raise RestoreError("Unsupported text upload manifest record %r at line %d." % (record, line_number))

    if current is not None:
        raise RestoreError("Text upload manifest ended before END_FILE.")
    required = ("FORMAT", "VERSION", "REPOSITORY", "CHUNK_SIZE_BYTES")
    missing = [key for key in required if key not in headers]
    if missing:
        raise RestoreError("Text upload manifest is missing headers: " + ", ".join(missing))
    if headers["FORMAT"] != "ReverseEngineeringChunkUpload" or headers["VERSION"] != "2":
        raise RestoreError("Unsupported text upload manifest format/version.")
    if headers["REPOSITORY"] != REPOSITORY:
        raise RestoreError("Text upload manifest repository identity does not match.")
    try:
        chunk_size = int(headers["CHUNK_SIZE_BYTES"], 10)
    except ValueError as exc:
        raise RestoreError("Invalid CHUNK_SIZE_BYTES in text upload manifest.") from exc
    if chunk_size != UPLOAD_CHUNK_SIZE:
        raise RestoreError("Text upload chunk size differs from the reviewed upload layout.")
    if "SOURCE_FOLDER_B64" in headers:
        source_folder = decode_text_manifest_path(headers["SOURCE_FOLDER_B64"], 0)
        source_parts = PurePosixPath(source_folder)
        if source_parts.is_absolute() or ".." in source_parts.parts:
            raise RestoreError("Unsafe SOURCE_FOLDER_B64 in text upload manifest.")
    if not files:
        raise RestoreError("Text upload manifest contains no FILE records.")

    # Normalize TXT v2 into the already-reviewed internal schema so all existing
    # archive size, SHA-256, chunk ordering and safe-path checks remain shared.
    return {
        "Format": "ReverseEngineeringChunkUpload",
        "FormatVersion": 1,
        "Repository": headers["REPOSITORY"],
        "ChunkSizeBytes": chunk_size,
        "Files": files,
    }


def load_upload_manifest_from_git(repo_cache: Path, commit: str, env: dict[str, str]) -> object:
    text_ref = commit + ":RE_UPLOAD_MANIFEST.txt"
    probe = subprocess.run(
        ["git", "-C", str(repo_cache), "cat-file", "-e", text_ref],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=env,
        check=False,
    )
    if probe.returncode == 0:
        return parse_text_upload_manifest(run_git(repo_cache, ["show", text_ref], env))

    json_ref = commit + ":RE_UPLOAD_MANIFEST.json"
    try:
        raw = subprocess.check_output(
            ["git", "-C", str(repo_cache), "show", json_ref],
            stderr=subprocess.DEVNULL,
            env=env,
        )
        return json.loads(raw.decode("utf-8-sig"))
    except (OSError, subprocess.CalledProcessError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RestoreError("Could not read the primary text or fallback JSON upload manifest from the private repository.") from exc


def validate_upload_manifest(manifest: object) -> tuple[str, int, str, list[tuple[str, int]]]:
    if not isinstance(manifest, dict):
        raise RestoreError("Private upload manifest is not a JSON object.")
    if manifest.get("Format") != "ReverseEngineeringChunkUpload" or manifest.get("FormatVersion") != 1:
        raise RestoreError("Unsupported private upload manifest format.")
    if manifest.get("Repository") != REPOSITORY:
        raise RestoreError("Private upload manifest repository identity does not match.")
    if manifest.get("ChunkSizeBytes") != UPLOAD_CHUNK_SIZE:
        raise RestoreError("Private upload chunk size differs from the reviewed upload layout.")

    files = manifest.get("Files")
    if not isinstance(files, list):
        raise RestoreError("Private upload manifest has no file list.")
    candidates = [item for item in files if isinstance(item, dict)
                  and item.get("Path") == UPLOAD_ARCHIVE_PATH]
    if len(candidates) != 1:
        available = [str(entry.get("Path")) for entry in files if isinstance(entry, dict) and isinstance(entry.get("Path"), str)]
        listed = ", ".join(available[:12]) if available else "<none>"
        raise RestoreError(
            "The expected NFSMW Black Edition PC archive is not present exactly once in the private upload manifest. "
            "Currently listed files: " + listed + ". Upload the verified need-for-speed-most-wanted-black-edition.zip first."
        )
    item = candidates[0]
    length = item.get("Length")
    digest = item.get("Sha256")
    parts = item.get("Parts")
    if length != UPLOAD_ARCHIVE_LENGTH or digest != UPLOAD_ARCHIVE_SHA256:
        raise RestoreError("The private upload archive size/SHA-256 differs from the reviewed Black Edition image.")
    if not isinstance(parts, list) or not parts:
        raise RestoreError("The private upload archive has no chunks.")

    checked: list[tuple[str, int]] = []
    total = 0
    for index, part in enumerate(parts, start=1):
        if not isinstance(part, dict):
            raise RestoreError("Malformed private upload chunk record.")
        path = part.get("Path")
        size = part.get("Length")
        if not isinstance(path, str) or not isinstance(size, int) or isinstance(size, bool) or size <= 0:
            raise RestoreError("Malformed private upload chunk path or length.")
        rel = PurePosixPath(path)
        if rel.is_absolute() or ".." in rel.parts or rel.parts[:1] != ("RE_UPLOAD_PARTS",):
            raise RestoreError("Unsafe path in private upload manifest.")
        expected_name = "part-%06d.bin" % index
        if rel.name != expected_name:
            raise RestoreError("Private upload chunks are not in the expected ordered sequence.")
        expected_size = min(UPLOAD_CHUNK_SIZE, UPLOAD_ARCHIVE_LENGTH - total)
        if size != expected_size:
            raise RestoreError("A private upload chunk has an unexpected size.")
        total += size
        checked.append((path, size))
    if total != length:
        raise RestoreError("Private upload chunk lengths do not reconstruct the declared archive size.")
    return UPLOAD_ARCHIVE_PATH, length, digest, checked


def restore_archive_from_git(repo_cache: Path, archive_path: Path, token: str) -> str:
    repo_cache.parent.mkdir(parents=True, exist_ok=True)
    env = git_environment(token)
    remote_url = "https://github.com/" + REPOSITORY + ".git"

    if repo_cache.exists():
        if not (repo_cache / ".git").is_dir():
            raise RestoreError("The private source cache exists but is not a Git repository; refusing to overwrite it.")
        configured = run_git(repo_cache, ["remote", "get-url", "origin"], env)
        if configured.rstrip("/") != remote_url.rstrip("/"):
            raise RestoreError("The existing private source cache points to a different repository.")
    else:
        try:
            subprocess.run(
                ["git", "clone", "--filter=blob:none", "--no-checkout", "--depth=1",
                 "--single-branch", "--branch", "main", remote_url, str(repo_cache)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env,
            )
        except (OSError, subprocess.CalledProcessError) as exc:
            raise RestoreError("Could not clone the private Reverse_enginering repository; "
                               "check that the configured token has Contents: read access.") from exc

    run_git(repo_cache, ["fetch", "--filter=blob:none", "--depth=1", "origin", "main"], env,
            capture=False)
    commit = run_git(repo_cache, ["rev-parse", "FETCH_HEAD"], env)
    manifest = load_upload_manifest_from_git(repo_cache, commit, env)

    _, expected_length, expected_sha, chunks = validate_upload_manifest(manifest)
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    # The partial Git clone holds all 45 MiB chunk blobs while the reconstructed ZIP
    # is written. Fail before downloading anything if both copies cannot fit safely.
    minimum_free = expected_length * 2 + 1024 * 1024 * 1024
    free_bytes = shutil.disk_usage(archive_path.parent).free
    if free_bytes < minimum_free:
        raise RestoreError(
            "Insufficient free space on the private runner for the chunk store and reconstructed ZIP "
            "(need at least %d bytes, have %d)." % (minimum_free, free_bytes)
        )
    temporary = archive_path.with_name(archive_path.name + ".partial")
    temporary.unlink(missing_ok=True)
    digest = hashlib.sha256()
    written = 0
    try:
        with temporary.open("xb") as target:
            for part_path, expected_part_size in chunks:
                object_spec = commit + ":" + part_path
                try:
                    process = subprocess.Popen(
                        ["git", "-C", str(repo_cache), "cat-file", "blob", object_spec],
                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
                    )
                except OSError as exc:
                    raise RestoreError("Could not start Git object streaming for the private upload.") from exc
                part_written = 0
                assert process.stdout is not None
                for chunk in iter(lambda: process.stdout.read(1024 * 1024), b""):
                    target.write(chunk)
                    digest.update(chunk)
                    part_written += len(chunk)
                    written += len(chunk)
                process.stdout.close()
                if process.wait() != 0:
                    raise RestoreError("A private upload chunk could not be streamed from Git.")
                if part_written != expected_part_size:
                    raise RestoreError("A private upload chunk failed its declared-length check.")
        if written != expected_length or digest.hexdigest() != expected_sha:
            raise RestoreError("The reconstructed Black Edition ZIP failed its size/SHA-256 verification.")
        os.replace(temporary, archive_path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return commit


def safe_zip_parts(name: str) -> tuple[str, ...] | None:
    normalized = name.replace("\\", "/")
    path = PurePosixPath(normalized)
    if path.is_absolute() or not path.parts or any(part in ("", ".", "..") for part in path.parts):
        return None
    if any(":" in part or "\x00" in part for part in path.parts):
        return None
    return path.parts


def is_pe32_x86(prefix: bytes) -> bool:
    if len(prefix) < 0x40 or prefix[:2] != b"MZ":
        return False
    pe_offset = struct.unpack_from("<I", prefix, 0x3C)[0]
    if pe_offset + 26 > len(prefix) or prefix[pe_offset:pe_offset + 4] != b"PE\x00\x00":
        return False
    machine = struct.unpack_from("<H", prefix, pe_offset + 4)[0]
    optional_magic = struct.unpack_from("<H", prefix, pe_offset + 24)[0]
    return machine == 0x014C and optional_magic == 0x010B


def hash_zip_member(archive: zipfile.ZipFile, info: zipfile.ZipInfo) -> str:
    digest = hashlib.sha256()
    with archive.open(info, "r") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def common_prefix_score(left: tuple[str, ...], right: tuple[str, ...]) -> int:
    score = 0
    for a, b in zip(left[:-1], right[:-1]):
        if a.casefold() != b.casefold():
            break
        score += 1
    return score


def extract_zip_member(archive: zipfile.ZipFile, info: zipfile.ZipInfo, destination: Path) -> str:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".partial")
    temporary.unlink(missing_ok=True)
    digest = hashlib.sha256()
    count = 0
    try:
        with archive.open(info, "r") as source, temporary.open("xb") as target:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                count += len(chunk)
                if count > MAX_REQUIRED_MEMBER_BYTES:
                    raise RestoreError("A required PC build input exceeds the safe extraction limit.")
                target.write(chunk)
                digest.update(chunk)
        if count != info.file_size:
            raise RestoreError("A required PC build input failed its ZIP length check.")
        os.replace(temporary, destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return digest.hexdigest()


def prepare_input_directory(input_root: Path) -> Path:
    input_root.parent.mkdir(parents=True, exist_ok=True)
    staging = input_root.with_name(input_root.name + ".oagin-staging")
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    return staging


def extract_game_inputs(archive_path: Path, input_root: Path, archive_commit: str) -> dict[str, object]:
    if not archive_path.is_file() or archive_path.stat().st_size != UPLOAD_ARCHIVE_LENGTH:
        raise RestoreError("The verified private Black Edition ZIP is not available on the runner.")
    if sha256_file(archive_path) != UPLOAD_ARCHIVE_SHA256:
        raise RestoreError("The private Black Edition ZIP changed after reconstruction.")

    staging = prepare_input_directory(input_root)
    try:
        with zipfile.ZipFile(archive_path, "r") as archive:
            infos = [info for info in archive.infolist() if not info.is_dir()]
            safe_infos: list[tuple[zipfile.ZipInfo, tuple[str, ...]]] = []
            for info in infos:
                parts = safe_zip_parts(info.filename)
                if parts is None:
                    # Reject traversal entries outright rather than ignoring a suspicious archive member.
                    raise RestoreError("The private game ZIP contains an unsafe archive path.")
                mode = (info.external_attr >> 16) & 0xFFFF
                if (mode & 0o170000) == 0o120000:
                    raise RestoreError("The private game ZIP contains an unexpected symbolic link.")
                safe_infos.append((info, parts))

            speed_matches: list[tuple[zipfile.ZipInfo, tuple[str, ...]]] = []
            d3dx_candidates: list[tuple[zipfile.ZipInfo, tuple[str, ...]]] = []
            abk_candidates: list[tuple[zipfile.ZipInfo, tuple[str, ...]]] = []
            for info, parts in safe_infos:
                if info.file_size > MAX_REQUIRED_MEMBER_BYTES:
                    continue
                basename = parts[-1].casefold()
                if basename == "speed.exe":
                    if hash_zip_member(archive, info) == SPEED_EXE_SHA256:
                        speed_matches.append((info, parts))
                elif basename == "d3dx9_26.dll":
                    with archive.open(info, "r") as stream:
                        if is_pe32_x86(stream.read(4096)):
                            d3dx_candidates.append((info, parts))
                elif basename.endswith(".abk") and any(part.casefold() == "sound" for part in parts[:-1]):
                    abk_candidates.append((info, parts))

            if not speed_matches:
                raise RestoreError("The ZIP does not contain the supported PC Speed.exe build.")
            if not d3dx_candidates:
                raise RestoreError("The ZIP does not contain a valid x86 d3dx9_26.dll. d3d9.dll is not a substitute.")
            if not abk_candidates:
                raise RestoreError("The ZIP does not contain EA AEMS .abk sound banks under SOUND/.")

            speed_info, speed_parts = sorted(speed_matches, key=lambda x: x[1])[0]
            d3dx_info, d3dx_parts = sorted(
                d3dx_candidates, key=lambda x: (-common_prefix_score(speed_parts, x[1]), x[1])
            )[0]

            speed_hash = extract_zip_member(archive, speed_info, staging / "Speed.exe")
            d3dx_hash = extract_zip_member(archive, d3dx_info, staging / "d3dx9_26.dll")

            abk_hashes: dict[str, str] = {}
            for info, parts in sorted(abk_candidates, key=lambda x: x[1]):
                sound_index = next(i for i, part in enumerate(parts) if part.casefold() == "sound")
                rel_parts = parts[sound_index + 1:]
                if not rel_parts:
                    continue
                relative = PurePosixPath(*rel_parts)
                destination = staging / "SOUND" / Path(*relative.parts)
                key = relative.as_posix().casefold()
                member_hash = hash_zip_member(archive, info)
                if key in abk_hashes:
                    if abk_hashes[key] != member_hash:
                        raise RestoreError("The ZIP contains conflicting duplicate AEMS sound-bank paths.")
                    continue
                extract_zip_member(archive, info, destination)
                abk_hashes[key] = member_hash

        if speed_hash != SPEED_EXE_SHA256:
            raise RestoreError("The extracted PC executable identity check failed.")
        if not abk_hashes:
            raise RestoreError("No sound banks were extracted from the private game ZIP.")
        abk_tree = hashlib.sha256()
        for relative, digest in sorted(abk_hashes.items()):
            abk_tree.update((relative + "\0" + digest + "\n").encode("utf-8"))

        details = {
            "schemaVersion": 1,
            "sourceRepository": REPOSITORY,
            "sourceArchive": UPLOAD_ARCHIVE_PATH,
            "sourceArchiveSha256": UPLOAD_ARCHIVE_SHA256,
            "sourceRepositoryCommit": archive_commit,
            "speedExeSha256": speed_hash,
            "d3dx9_26DllSha256": d3dx_hash,
            "soundBankCount": len(abk_hashes),
            "soundBankTreeSha256": abk_tree.hexdigest(),
            "commercialGameDataBundledInBuild": False,
        }
        (staging / ".oagin-private-inputs.json").write_text(
            json.dumps(details, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

        backup = input_root.with_name(input_root.name + ".oagin-old")
        if input_root.exists():
            marker = input_root / ".oagin-private-inputs.json"
            if not marker.is_file():
                raise RestoreError("The target private input directory already contains unowned files; refusing to overwrite it.")
            try:
                existing_details = json.loads(marker.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise RestoreError("The existing private input directory has an unreadable ownership marker.") from exc
            if (not isinstance(existing_details, dict)
                    or existing_details.get("sourceArchiveSha256") != UPLOAD_ARCHIVE_SHA256
                    or existing_details.get("sourceRepository") != REPOSITORY):
                raise RestoreError("The existing private input directory belongs to a different source archive; refusing to replace it.")
            if backup.exists():
                shutil.rmtree(backup)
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
    parser.add_argument("--repo-cache", type=Path, default=cache_root / "reverse-enginering-source")
    parser.add_argument("--archive", type=Path, default=game_root / "nfsmw-pc-private" / UPLOAD_ARCHIVE_PATH)
    parser.add_argument("--input-dir", type=Path, default=game_root / "nfsmw-pc-reverse-repo")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    archive = args.archive.resolve()
    repo_cache = args.repo_cache.resolve()
    commit_file = archive.with_name(archive.name + ".source-commit")
    token = os.environ.get("OAGIN_REVERSE_REPO_TOKEN", "").strip()

    archive_ok = archive.is_file() and archive.stat().st_size == UPLOAD_ARCHIVE_LENGTH
    if archive_ok:
        archive_ok = sha256_file(archive) == UPLOAD_ARCHIVE_SHA256
    commit = ""
    if archive_ok and commit_file.is_file():
        candidate = commit_file.read_text(encoding="ascii").strip()
        if len(candidate) == 40 and all(ch in "0123456789abcdef" for ch in candidate):
            commit = candidate
    if not archive_ok or not commit:
        if not token:
            raise RestoreError("OAGIN_REVERSE_REPO_TOKEN is missing; the runner needs read access to the private Reverse_enginering repository.")
        archive.unlink(missing_ok=True)
        commit_file.unlink(missing_ok=True)
        commit = restore_archive_from_git(repo_cache, archive, token)
        temporary_commit = commit_file.with_name(commit_file.name + ".partial")
        temporary_commit.write_text(commit + "\n", encoding="ascii")
        os.replace(temporary_commit, commit_file)
        # The verified ZIP is cached separately; remove the partial Git object store to
        # avoid keeping another multi-gigabyte copy of the owner's upload on the runner.
        if (repo_cache / ".git").is_dir():
            shutil.rmtree(repo_cache)
        print("PASS: private upload archive reconstructed and SHA-256 verified.")
    else:
        print("PASS: verified private Black Edition ZIP cache reused.")

    details = extract_game_inputs(archive, args.input_dir.resolve(), commit)
    print("PASS: owner-supplied NFSMW PC build inputs extracted privately.")
    print("Speed.exe SHA-256: " + str(details["speedExeSha256"]))
    print("d3dx9_26.dll SHA-256: " + str(details["d3dx9_26DllSha256"]))
    print("EA AEMS sound banks: " + str(details["soundBankCount"]))
    print("Private input directory: " + str(args.input_dir.resolve()))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RestoreError as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        raise SystemExit(2)
