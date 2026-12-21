#!/usr/bin/env python3
"""Privately reconstruct and inspect the owner-uploaded Outlast archive.

The game ZIP, extracted executable references and inspection report stay on the
Reverse_enginering self-hosted runner. Nothing from this script is uploaded to
Actions artifacts, committed, or published in a Core Release.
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
ARCHIVE_PATH = "Outlast.zip"
ARCHIVE_LENGTH = 5_281_010_612
ARCHIVE_SHA256 = "171a56641cb7ad87fcc1aee85e111229e1783df003e449b200e4bb90707cd381"
CHUNK_SIZE = 45 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 250_000
MAX_EXECUTABLE_REFERENCE_BYTES = 256 * 1024 * 1024


class InspectionError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_environment(token: str) -> dict[str, str]:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    if token:
        encoded = base64.b64encode(("x-access-token:" + token).encode("utf-8")).decode("ascii")
        env.update({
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
        detail = ""
        if isinstance(exc, subprocess.CalledProcessError) and exc.stderr:
            detail = exc.stderr.strip()[:500]
        raise InspectionError(
            "Could not read the private Reverse_enginering Git objects. "
            "Check runner access/token and repository network access. " + detail
        ) from exc
    return result.stdout.strip()


def decode_manifest_path(encoded: str, line_number: int) -> str:
    try:
        value = base64.b64decode(encoded, validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError, ValueError) as exc:
        raise InspectionError(
            "Invalid Base64/UTF-8 path in RE_UPLOAD_MANIFEST.txt at line %d." % line_number
        ) from exc
    if not value or "\x00" in value:
        raise InspectionError("Empty or invalid upload path at line %d." % line_number)
    return value


def parse_text_manifest(text: str) -> dict[str, object]:
    headers: dict[str, str] = {}
    files: list[dict[str, object]] = []
    current: dict[str, object] | None = None
    expected_part_count = 0
    allowed_headers = {
        "FORMAT", "VERSION", "REPOSITORY", "SOURCE_FOLDER_B64", "CHUNK_SIZE_BYTES"
    }

    for line_number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.split("|")
        kind = fields[0]

        if kind in allowed_headers:
            if current is not None or len(fields) != 2 or kind in headers:
                raise InspectionError("Malformed/duplicate manifest header at line %d." % line_number)
            headers[kind] = fields[1]
        elif kind == "FILE":
            if current is not None or len(fields) != 5:
                raise InspectionError("Malformed/nested FILE record at line %d." % line_number)
            try:
                length = int(fields[2], 10)
                expected_part_count = int(fields[4], 10)
            except ValueError as exc:
                raise InspectionError("Invalid FILE length or part count at line %d." % line_number) from exc
            if length <= 0 or expected_part_count <= 0:
                raise InspectionError("Non-positive FILE length or part count at line %d." % line_number)
            digest = fields[3].lower()
            if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
                raise InspectionError("Invalid FILE SHA-256 at line %d." % line_number)
            current = {
                "Path": decode_manifest_path(fields[1], line_number),
                "Length": length,
                "Sha256": digest,
                "Parts": [],
            }
        elif kind == "PART":
            if current is None or len(fields) != 3:
                raise InspectionError("PART appears outside a FILE record at line %d." % line_number)
            try:
                length = int(fields[2], 10)
            except ValueError as exc:
                raise InspectionError("Invalid PART length at line %d." % line_number) from exc
            if length <= 0:
                raise InspectionError("Non-positive PART length at line %d." % line_number)
            parts = current["Parts"]
            assert isinstance(parts, list)
            parts.append({
                "Path": decode_manifest_path(fields[1], line_number),
                "Length": length,
            })
        elif kind == "END_FILE":
            if current is None or len(fields) != 1:
                raise InspectionError("Unexpected END_FILE at line %d." % line_number)
            parts = current["Parts"]
            assert isinstance(parts, list)
            if len(parts) != expected_part_count:
                raise InspectionError("FILE declared %d parts but contains %d." % (expected_part_count, len(parts)))
            files.append(current)
            current = None
            expected_part_count = 0
        else:
            raise InspectionError("Unsupported text manifest record %r at line %d." % (kind, line_number))

    if current is not None:
        raise InspectionError("Text upload manifest ended before END_FILE.")
    required = ("FORMAT", "VERSION", "REPOSITORY", "CHUNK_SIZE_BYTES")
    missing = [key for key in required if key not in headers]
    if missing:
        raise InspectionError("Text manifest is missing headers: " + ", ".join(missing))
    if headers["FORMAT"] != "ReverseEngineeringChunkUpload" or headers["VERSION"] != "2":
        raise InspectionError("Unsupported Reverse_enginering text manifest format/version.")
    if headers["REPOSITORY"] != REPOSITORY:
        raise InspectionError("Text manifest repository identity does not match.")
    try:
        chunk_size = int(headers["CHUNK_SIZE_BYTES"], 10)
    except ValueError as exc:
        raise InspectionError("Invalid CHUNK_SIZE_BYTES header.") from exc
    if chunk_size != CHUNK_SIZE:
        raise InspectionError("Text manifest chunk size differs from the reviewed upload layout.")
    if "SOURCE_FOLDER_B64" in headers:
        folder = PurePosixPath(decode_manifest_path(headers["SOURCE_FOLDER_B64"], 0))
        if folder.is_absolute() or ".." in folder.parts:
            raise InspectionError("Unsafe SOURCE_FOLDER_B64 in text manifest.")
    return {
        "Format": "ReverseEngineeringChunkUpload",
        "FormatVersion": 1,
        "Repository": headers["REPOSITORY"],
        "ChunkSizeBytes": chunk_size,
        "Files": files,
    }


def load_manifest(repo_cache: Path, commit: str, env: dict[str, str]) -> dict[str, object]:
    txt_ref = commit + ":RE_UPLOAD_MANIFEST.txt"
    probe = subprocess.run(
        ["git", "-C", str(repo_cache), "cat-file", "-e", txt_ref],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=env,
        check=False,
    )
    if probe.returncode == 0:
        return parse_text_manifest(run_git(repo_cache, ["show", txt_ref], env))

    json_ref = commit + ":RE_UPLOAD_MANIFEST.json"
    try:
        raw = subprocess.check_output(
            ["git", "-C", str(repo_cache), "show", json_ref],
            stderr=subprocess.PIPE,
            env=env,
        )
        manifest = json.loads(raw.decode("utf-8-sig"))
    except (OSError, subprocess.CalledProcessError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InspectionError("Neither the primary TXT nor fallback JSON upload manifest could be read.") from exc
    if not isinstance(manifest, dict):
        raise InspectionError("JSON upload manifest is not an object.")
    return manifest


def validate_outlast_upload_manifest(
    manifest: object,
) -> tuple[str, int, str, list[tuple[str, int]]]:
    if not isinstance(manifest, dict):
        raise InspectionError("Private upload manifest is not an object.")
    if manifest.get("Format") != "ReverseEngineeringChunkUpload" or manifest.get("FormatVersion") != 1:
        raise InspectionError("Unsupported private upload manifest format.")
    if manifest.get("Repository") != REPOSITORY:
        raise InspectionError("Private upload manifest repository identity does not match.")
    if manifest.get("ChunkSizeBytes") != CHUNK_SIZE:
        raise InspectionError("Private upload manifest chunk size does not match 45 MiB.")
    entries = manifest.get("Files")
    if not isinstance(entries, list):
        raise InspectionError("Private upload manifest has no Files array.")
    candidates = [
        item for item in entries
        if isinstance(item, dict) and item.get("Path") == ARCHIVE_PATH
    ]
    if len(candidates) != 1:
        available = ", ".join(
            str(item.get("Path")) for item in entries if isinstance(item, dict)
        ) or "<none>"
        raise InspectionError(
            "Outlast.zip must appear exactly once in the private upload manifest. "
            "Currently listed: " + available
        )
    entry = candidates[0]
    if entry.get("Length") != ARCHIVE_LENGTH or entry.get("Sha256") != ARCHIVE_SHA256:
        raise InspectionError("Outlast.zip size/SHA-256 differs from the reviewed upload identity.")
    raw_parts = entry.get("Parts")
    expected_count = (ARCHIVE_LENGTH + CHUNK_SIZE - 1) // CHUNK_SIZE
    if not isinstance(raw_parts, list) or len(raw_parts) != expected_count:
        raise InspectionError("Outlast.zip must contain exactly %d ordered chunks." % expected_count)

    checked: list[tuple[str, int]] = []
    total = 0
    for index, part in enumerate(raw_parts, start=1):
        if not isinstance(part, dict):
            raise InspectionError("Malformed Outlast.zip PART record.")
        path = part.get("Path")
        length = part.get("Length")
        if not isinstance(path, str) or not isinstance(length, int) or isinstance(length, bool):
            raise InspectionError("Malformed Outlast.zip chunk path/length.")
        relative = PurePosixPath(path)
        if relative.is_absolute() or ".." in relative.parts or "\\" in path:
            raise InspectionError("Unsafe path in Outlast.zip chunk manifest.")
        if relative.parts[:1] != ("RE_UPLOAD_PARTS",):
            raise InspectionError("Outlast.zip chunk is outside RE_UPLOAD_PARTS.")
        if relative.name != "part-%06d.bin" % index:
            raise InspectionError("Outlast.zip chunk sequence is not contiguous.")
        expected_length = min(CHUNK_SIZE, ARCHIVE_LENGTH - total)
        if length != expected_length:
            raise InspectionError("Outlast.zip chunk %d has an unexpected length." % index)
        total += length
        checked.append((path, length))
    if total != ARCHIVE_LENGTH:
        raise InspectionError("Outlast.zip chunk lengths do not reconstruct the declared size.")
    return ARCHIVE_PATH, ARCHIVE_LENGTH, ARCHIVE_SHA256, checked


def ensure_partial_clone(repo_cache: Path, token: str) -> tuple[str, dict[str, str]]:
    env = git_environment(token)
    remote_url = "https://github.com/" + REPOSITORY + ".git"
    if repo_cache.exists():
        if not (repo_cache / ".git").is_dir():
            raise InspectionError(
                "Outlast upload source-cache path exists but is not a Git repository; refusing to overwrite it."
            )
        configured = run_git(repo_cache, ["remote", "get-url", "origin"], env).rstrip("/")
        if configured != remote_url.rstrip("/"):
            raise InspectionError("Outlast upload cache points to a different Git repository.")
    else:
        repo_cache.parent.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.run(
                ["git", "clone", "--filter=blob:none", "--no-checkout", "--depth=1",
                 "--single-branch", "--branch", "main", remote_url, str(repo_cache)],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
            )
        except (OSError, subprocess.CalledProcessError) as exc:
            detail = exc.stderr.strip()[:500] if isinstance(exc, subprocess.CalledProcessError) and exc.stderr else ""
            raise InspectionError("Could not clone Reverse_enginering as a partial clone. " + detail) from exc
    run_git(repo_cache, ["fetch", "--filter=blob:none", "--depth=1", "origin", "main"], env)
    commit = run_git(repo_cache, ["rev-parse", "FETCH_HEAD"], env)
    return commit, env


def restore_outlast_archive(repo_cache: Path, archive: Path, token: str) -> str:
    archive.parent.mkdir(parents=True, exist_ok=True)
    commit_file = archive.with_name(archive.name + ".source-commit")
    archive_ok = archive.is_file() and archive.stat().st_size == ARCHIVE_LENGTH
    if archive_ok:
        archive_ok = sha256_file(archive) == ARCHIVE_SHA256
    if archive_ok and commit_file.is_file():
        commit = commit_file.read_text(encoding="ascii").strip()
        if len(commit) == 40 and all(c in "0123456789abcdef" for c in commit):
            print("PASS: verified local Outlast.zip cache reused.")
            return commit

    # A partial Git clone retains chunk blobs while the ZIP is reconstructed.
    # Require room for both copies and a safety margin before downloading any chunks.
    minimum_free = ARCHIVE_LENGTH * 2 + 1024 * 1024 * 1024
    free = shutil.disk_usage(archive.parent).free
    if free < minimum_free:
        raise InspectionError(
            "Insufficient free space for the private chunk cache and reconstructed Outlast.zip: "
            "need %d bytes; have %d." % (minimum_free, free)
        )

    commit, env = ensure_partial_clone(repo_cache, token)
    manifest = load_manifest(repo_cache, commit, env)
    _, length, expected_sha, chunks = validate_outlast_upload_manifest(manifest)
    temporary = archive.with_name(archive.name + ".partial")
    temporary.unlink(missing_ok=True)
    digest = hashlib.sha256()
    written = 0
    try:
        with temporary.open("xb") as target:
            for index, (part_path, part_length) in enumerate(chunks, start=1):
                try:
                    process = subprocess.Popen(
                        ["git", "-C", str(repo_cache), "cat-file", "blob", commit + ":" + part_path],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        env=env,
                    )
                except OSError as exc:
                    raise InspectionError("Could not start Git chunk streaming for Outlast.zip.") from exc
                part_written = 0
                assert process.stdout is not None
                for block in iter(lambda: process.stdout.read(1024 * 1024), b""):
                    target.write(block)
                    digest.update(block)
                    part_written += len(block)
                    written += len(block)
                process.stdout.close()
                error = process.stderr.read() if process.stderr else b""
                if process.stderr:
                    process.stderr.close()
                code = process.wait()
                if code != 0:
                    raise InspectionError(
                        "Could not read Outlast.zip chunk %d: %s" %
                        (index, error.decode("utf-8", "replace")[:400])
                    )
                if part_written != part_length:
                    raise InspectionError(
                        "Outlast.zip chunk %d length mismatch: expected %d; got %d." %
                        (index, part_length, part_written)
                    )
                print("Restored Outlast.zip chunk %d/%d (%d bytes)." % (index, len(chunks), part_written))
        if written != length or digest.hexdigest() != expected_sha:
            raise InspectionError("Reconstructed Outlast.zip failed full length/SHA-256 verification.")
        os.replace(temporary, archive)
        commit_file = archive.with_name(archive.name + ".source-commit")
        commit_file.write_text(commit + "\n", encoding="ascii")
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    print("PASS: Outlast.zip reconstructed and verified; source commit " + commit)
    # Remove only the cache created/validated by this script; the ZIP and its
    # source-commit marker remain in the private runner workspace.
    shutil.rmtree(repo_cache)
    return commit


def executable_identity(prefix: bytes) -> dict[str, object]:
    if prefix.startswith(b"\x7fELF") and len(prefix) >= 20:
        elf_class = prefix[4]
        endian = prefix[5]
        if endian == 1:
            machine = struct.unpack_from("<H", prefix, 18)[0]
        elif endian == 2:
            machine = struct.unpack_from(">H", prefix, 18)[0]
        else:
            machine = -1
        names = {3: "EM_386", 62: "EM_X86_64", 183: "EM_AARCH64"}
        return {
            "format": "ELF",
            "class": {1: "ELF32", 2: "ELF64"}.get(elf_class, "unknown"),
            "machine": names.get(machine, "unknown"),
            "machineId": machine,
            "endianness": {1: "little", 2: "big"}.get(endian, "unknown"),
        }
    if prefix.startswith(b"MZ") and len(prefix) >= 0x40:
        pe_offset = struct.unpack_from("<I", prefix, 0x3C)[0]
        if pe_offset + 26 <= len(prefix) and prefix[pe_offset:pe_offset + 4] == b"PE\x00\x00":
            machine = struct.unpack_from("<H", prefix, pe_offset + 4)[0]
            optional_magic = struct.unpack_from("<H", prefix, pe_offset + 24)[0]
            return {
                "format": "PE",
                "class": {0x10B: "PE32", 0x20B: "PE32+"}.get(optional_magic, "unknown"),
                "machine": {0x14C: "I386", 0x8664: "AMD64", 0xAA64: "ARM64"}.get(machine, "unknown"),
                "machineId": machine,
                "optionalHeaderMagic": optional_magic,
            }
    return {"format": "unknown", "class": "unknown", "machine": "unknown"}


def inspect_zip(archive_path: Path) -> dict[str, object]:
    try:
        with zipfile.ZipFile(archive_path, "r") as archive:
            infos = archive.infolist()
            if len(infos) > MAX_ARCHIVE_ENTRIES:
                raise InspectionError("Outlast.zip exceeds the safe ZIP entry-count limit.")
            candidates: list[dict[str, object]] = []
            top_level: set[str] = set()
            engine_files = 0
            olgame_files = 0
            upk_count = 0
            tfc_count = 0
            unreal_script_source_count = 0
            cpp_source_count = 0
            total_uncompressed = 0
            regular_files = 0
            unsafe_members = 0

            for info in infos:
                if info.is_dir():
                    continue
                name = info.filename.replace("\\", "/")
                parts = PurePosixPath(name).parts
                if not parts or PurePosixPath(name).is_absolute() or ".." in parts:
                    unsafe_members += 1
                    continue
                mode = (info.external_attr >> 16) & 0xFFFF
                if (mode & 0o170000) == 0o120000:
                    unsafe_members += 1
                    continue
                regular_files += 1
                total_uncompressed += info.file_size
                top_level.add(parts[0])
                folded = [part.casefold() for part in parts]
                if "engine" in folded[:-1]:
                    engine_files += 1
                if "olgame" in folded[:-1]:
                    olgame_files += 1
                suffix = PurePosixPath(name).suffix.casefold()
                if suffix == ".upk":
                    upk_count += 1
                elif suffix == ".tfc":
                    tfc_count += 1
                if suffix == ".uc" and any(part in ("development", "src") for part in folded[:-1]):
                    unreal_script_source_count += 1
                if suffix in (".cpp", ".h", ".hpp", ".c") and any(
                    part in ("development", "src") for part in folded[:-1]
                ):
                    cpp_source_count += 1

                basename = PurePosixPath(name).name.casefold()
                if basename in ("olgame.exe", "olgame.x86_64", "olgame_r.exe", "outlastlauncher.exe"):
                    with archive.open(info, "r") as stream:
                        identity = executable_identity(stream.read(4096))
                    candidates.append({
                        "path": name,
                        "sizeBytes": info.file_size,
                        "compressedBytes": info.compress_size,
                        "identity": identity,
                    })

            if not regular_files:
                raise InspectionError("Outlast.zip contains no regular file entries.")
            return {
                "schemaVersion": 1,
                "archiveName": ARCHIVE_PATH,
                "archiveSizeBytes": archive_path.stat().st_size,
                "archiveSha256": sha256_file(archive_path),
                "zipEntryCount": len(infos),
                "regularFileCount": regular_files,
                "totalUncompressedBytes": total_uncompressed,
                "unsafeMemberCount": unsafe_members,
                "topLevelEntries": sorted(top_level, key=str.casefold),
                "engineDirectoryFileCount": engine_files,
                "olgameDirectoryFileCount": olgame_files,
                "cookedUpkCount": upk_count,
                "textureCacheTfcCount": tfc_count,
                "unrealScriptSourceFileCount": unreal_script_source_count,
                "cppHeaderSourceFileCount": cpp_source_count,
                "executables": candidates,
                "containsEngineAndOlGameData": engine_files > 0 and olgame_files > 0,
                "containsUnrealScriptSource": unreal_script_source_count > 0,
                "containsNativeEngineSource": cpp_source_count > 0,
            }
    except (OSError, zipfile.BadZipFile, zipfile.LargeZipFile) as exc:
        raise InspectionError("Could not inspect the reconstructed Outlast ZIP: " + str(exc)) from exc


def extract_executable_references(archive_path: Path, report: dict[str, object], output_dir: Path) -> list[dict[str, object]]:
    entries = report.get("executables")
    if not isinstance(entries, list):
        raise InspectionError("Outlast inspection report has no executable inventory.")
    output_dir.mkdir(parents=True, exist_ok=True)
    extracted: list[dict[str, object]] = []
    with zipfile.ZipFile(archive_path, "r") as archive:
        by_name = {info.filename.replace("\\", "/"): info for info in archive.infolist() if not info.is_dir()}
        for index, item in enumerate(entries, start=1):
            if not isinstance(item, dict):
                continue
            path = item.get("path")
            size = item.get("sizeBytes")
            if not isinstance(path, str) or not isinstance(size, int) or size <= 0:
                continue
            if size > MAX_EXECUTABLE_REFERENCE_BYTES:
                raise InspectionError("Executable reference exceeds the private extraction safety limit: " + path)
            info = by_name.get(path)
            if info is None:
                raise InspectionError("Executable inventory changed during inspection: " + path)
            destination = output_dir / ("%03d-%s" % (index, PurePosixPath(path).name))
            temporary = destination.with_name(destination.name + ".partial")
            digest = hashlib.sha256()
            written = 0
            try:
                with archive.open(info, "r") as source, temporary.open("xb") as target:
                    for block in iter(lambda: source.read(1024 * 1024), b""):
                        written += len(block)
                        if written > MAX_EXECUTABLE_REFERENCE_BYTES:
                            raise InspectionError("Executable reference exceeded its extraction bound: " + path)
                        target.write(block)
                        digest.update(block)
                if written != size:
                    raise InspectionError("Executable reference length mismatch: " + path)
                os.replace(temporary, destination)
            except Exception:
                temporary.unlink(missing_ok=True)
                raise
            extracted.append({
                "archivePath": path,
                "localPath": str(destination),
                "sizeBytes": written,
                "sha256": digest.hexdigest(),
                "identity": item.get("identity", {}),
            })
    return extracted


def parse_args() -> argparse.Namespace:
    runner_root = Path(os.environ.get("RUNNER_WORKSPACE") or os.environ.get("HOME") or ".").resolve()
    game_root = Path(os.environ.get("OAGIN_PRIVATE_GAME_DATA_ROOT") or runner_root / "oagin-private-game-data")
    engine_root = Path(os.environ.get("OAGIN_PRIVATE_ENGINE_CACHE_ROOT") or runner_root / "oagin-private-engine-cache")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-cache", type=Path, default=game_root / "outlast-reverse-repo")
    parser.add_argument("--archive", type=Path, default=game_root / "outlast" / ARCHIVE_PATH)
    parser.add_argument("--output-dir", type=Path, default=engine_root / "outlast" / "inspection")
    parser.add_argument("--token", default=os.environ.get("OAGIN_REVERSE_REPO_TOKEN", ""))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    archive = args.archive.resolve()
    repo_cache = args.repo_cache.resolve()
    output_dir = args.output_dir.resolve()
    commit = restore_outlast_archive(repo_cache, archive, args.token)
    report = inspect_zip(archive)
    report["sourceRepository"] = REPOSITORY
    report["sourceRepositoryCommit"] = commit
    references = extract_executable_references(archive, report, output_dir / "executables")
    report["privateExecutableReferences"] = references
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "outlast-inspection.json"
    temporary = report_path.with_name(report_path.name + ".partial")
    temporary.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, report_path)

    print("PASS: private Outlast archive integrity verified.")
    print("ZIP entries: %d; regular files: %d; uncompressed bytes: %d" % (
        report["zipEntryCount"], report["regularFileCount"], report["totalUncompressedBytes"]
    ))
    print("Cooked UPK files: %d; TFC caches: %d" % (
        report["cookedUpkCount"], report["textureCacheTfcCount"]
    ))
    print("Engine files: %d; OLGame files: %d" % (
        report["engineDirectoryFileCount"], report["olgameDirectoryFileCount"]
    ))
    print("Native Unreal source files: %d; UnrealScript source files: %d" % (
        report["cppHeaderSourceFileCount"], report["unrealScriptSourceFileCount"]
    ))
    for item in references:
        identity = item.get("identity", {})
        print("Executable reference: %s | %s %s %s | %d bytes" % (
            item["archivePath"],
            identity.get("format", "unknown"),
            identity.get("class", "unknown"),
            identity.get("machine", "unknown"),
            item["sizeBytes"],
        ))
    print("Private report: " + str(report_path))
    print("Private executable-reference count: %d" % len(references))
    print("No game data or executable was copied into the OAgin source tree, APK, Actions artifact or Core Release.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except InspectionError as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        raise SystemExit(2)
