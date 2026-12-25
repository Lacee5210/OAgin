#!/usr/bin/env python3
"""Keep only regression-required Git LFS payloads materialized for Quake 4 jobs.

The Quake 4 builder fetches openQ4, SDL3 and OpenAL from their independently
pinned upstream sources. It does not consume the unrelated engine source
archives tracked with Git LFS in the OAgin repository. The shared per-engine
regression suite consumes seven archives, including the ioquake3 source archive,
which are kept and byte-verified.
All other tracked LFS paths are restored to their tiny pointer blobs and their
unused local media objects are removed. Native engine build caches are untouched.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
from typing import NamedTuple

REQUIRED_TEST_INPUTS = frozenset({
    "third_party/sources/chocolate-doom-master.zip",
    "third_party/sources/dhewm3-master.zip",
    "third_party/sources/SDL2-2.32.10.tar.gz",
    "third_party/sources/openal-soft-1.25.2.tar.gz",
    "third_party/sources/quake2-8.70.zip",
    "third_party/sources/uhexen2-master.zip",
    "third_party/sources/ioq3-main.zip",
})
OPTIONAL_KEEP_INPUTS = frozenset({
    # Preserve the locally supplied Gradle distribution cache if it was
    # already materialized; the native Quake 4 builder itself does not fetch it.
    "gradle/distributions/gradle-9.6.0-bin.zip",
})
POINTER_HEADER = b"version https://git-lfs.github.com/spec/v1\n"


class LfsEntry(NamedTuple):
    oid: str
    state: str
    path: str


def run_git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()
        raise RuntimeError(f"git {' '.join(args)} failed: {detail}")
    return result.stdout


def parse_lfs_listing(output: str) -> dict[str, LfsEntry]:
    entries: dict[str, LfsEntry] = {}
    for line in output.splitlines():
        if not line.strip():
            continue
        parts = line.split(maxsplit=2)
        if len(parts) != 3:
            raise ValueError(f"Unexpected 'git lfs ls-files --long' row: {line!r}")
        oid, state, relative = parts
        if re.fullmatch(r"[0-9a-fA-F]{64}", oid) is None:
            raise ValueError(f"Invalid Git LFS SHA-256 in listing: {line!r}")
        if state not in {"*", "-"}:
            raise ValueError(f"Unexpected Git LFS materialization marker: {line!r}")
        path = PurePosixPath(relative)
        if path.is_absolute() or ".." in path.parts or path.as_posix() != relative:
            raise ValueError(f"Unsafe Git LFS path in listing: {relative!r}")
        if relative in entries:
            raise ValueError(f"Duplicate Git LFS path in listing: {relative}")
        entries[relative] = LfsEntry(oid.lower(), state, relative)
    return entries


def pointer_blob(root: Path, commit: str, entry: LfsEntry) -> bytes:
    blob = subprocess.run(
        ["git", "-C", str(root), "cat-file", "blob", f"{commit}:{entry.path}"],
        capture_output=True,
        check=False,
    )
    if blob.returncode:
        raise RuntimeError(f"Cannot read pinned Git LFS pointer for {entry.path}: {blob.stderr.decode(errors='replace')}")
    data = blob.stdout
    if not data.startswith(POINTER_HEADER):
        raise ValueError(f"Expected a Git LFS pointer blob at {entry.path}")
    match = re.search(rb"(?m)^oid sha256:([0-9a-f]{64})$", data)
    if match is None or match.group(1).decode("ascii") != entry.oid:
        raise ValueError(f"Git LFS pointer OID does not match the index listing for {entry.path}")
    size = re.search(rb"(?m)^size ([0-9]+)$", data)
    if size is None:
        raise ValueError(f"Git LFS pointer has no size field: {entry.path}")
    return data


def repository_git_dir(root: Path) -> Path:
    """Resolve Git's absolute metadata directory without retaining CLI whitespace."""
    raw = run_git(root, "rev-parse", "--absolute-git-dir").strip()
    if not raw:
        raise ValueError("git rev-parse --absolute-git-dir returned an empty path")
    candidate = Path(raw)
    if not candidate.is_absolute():
        raise ValueError(f"Git metadata directory is not absolute: {raw!r}")
    resolved = candidate.resolve(strict=True)
    if not resolved.is_dir():
        raise ValueError(f"Git metadata path is not a directory: {resolved}")
    return resolved


def local_media_dir(root: Path) -> Path:
    output = run_git(root, "lfs", "env")
    for line in output.splitlines():
        if line.startswith("LocalMediaDir="):
            value = line.partition("=")[2].strip()
            media = Path(value).resolve(strict=False)
            if not media.is_absolute():
                raise ValueError(f"Git LFS LocalMediaDir is not absolute: {value}")
            return media
    raise ValueError("git lfs env did not report LocalMediaDir")


def write_pointer(root: Path, relative: str, pointer: bytes) -> int:
    destination = root.joinpath(*PurePosixPath(relative).parts)
    resolved_parent = destination.parent.resolve(strict=False)
    try:
        resolved_parent.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"Refusing to write an LFS pointer outside the repository: {relative}") from exc
    if destination.is_symlink():
        raise ValueError(f"Refusing to replace symlinked LFS working-tree path: {relative}")
    if destination.exists() and not destination.is_file():
        raise ValueError(f"Expected regular LFS working-tree file: {relative}")
    previous_size = destination.stat().st_size if destination.is_file() else 0
    if destination.is_file() and destination.stat().st_size == len(pointer) and destination.read_bytes() == pointer:
        return 0
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".oagin-lfs-pointer.tmp")
    if temporary.exists() or temporary.is_symlink():
        temporary.unlink()
    temporary.write_bytes(pointer)
    os.replace(temporary, destination)
    return max(0, previous_size - len(pointer))


def prune_unneeded_media(media_dir: Path, entries: dict[str, LfsEntry], keep_paths: set[str]) -> tuple[int, int]:
    keep_oids = {entries[path].oid for path in keep_paths}
    removed_count = 0
    removed_bytes = 0
    for oid in sorted({entry.oid for entry in entries.values()} - keep_oids):
        first_shard = media_dir / oid[:2]
        second_shard = first_shard / oid[2:4]
        if first_shard.is_symlink() or second_shard.is_symlink():
            raise ValueError(f"Refusing to traverse a symlink in the Git LFS object cache for {oid}")
        candidate = second_shard / oid
        resolved_candidate = candidate.resolve(strict=False)
        try:
            resolved_candidate.relative_to(media_dir)
        except ValueError as exc:
            raise ValueError(f"Refusing to prune an LFS object outside the repository cache: {oid}") from exc
        if candidate.is_symlink():
            candidate.unlink()
            removed_count += 1
        elif candidate.is_file():
            removed_bytes += candidate.stat().st_size
            candidate.unlink()
            removed_count += 1
        elif candidate.exists():
            raise ValueError(f"Unexpected non-regular Git LFS media object: {candidate}")
        for parent in (candidate.parent, candidate.parent.parent):
            try:
                parent.rmdir()
            except OSError:
                pass
    return removed_count, removed_bytes


def prepare(root: Path, commit: str) -> dict[str, int]:
    root = root.resolve(strict=True)
    if not (root / ".git").exists():
        # A worktree may store a .git text file, which is also valid.
        raise ValueError(f"Repository metadata is missing from {root}")
    if re.fullmatch(r"[0-9a-fA-F]{40}", commit) is None:
        raise ValueError("commit must be a full 40-character SHA")

    entries = parse_lfs_listing(run_git(root, "lfs", "ls-files", "--long"))
    missing_entries = sorted(REQUIRED_TEST_INPUTS - entries.keys())
    if missing_entries:
        raise ValueError(f"Required regression LFS inputs are not tracked at this commit: {missing_entries}")
    keep_paths = set(REQUIRED_TEST_INPUTS) | (set(OPTIONAL_KEEP_INPUTS) & set(entries))
    media_dir = local_media_dir(root)
    git_dir = repository_git_dir(root)
    expected_media_dir = (git_dir / "lfs" / "objects").resolve(strict=False)
    may_prune_media = media_dir == expected_media_dir
    if not may_prune_media:
        print(
            "WARN: Git LFS uses an external/shared media directory; "
            f"leaving it untouched: {media_dir}",
            file=sys.stderr,
        )

    # Verify the exact archive contents used by the shared regression suite.
    for relative in sorted(REQUIRED_TEST_INPUTS):
        entry = entries[relative]
        path = root.joinpath(*PurePosixPath(relative).parts)
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Required LFS test archive is missing or unsafe: {relative}")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != entry.oid:
            raise ValueError(f"Required LFS archive is still a pointer or has a bad SHA-256: {relative}")
        if path.read_bytes().startswith(POINTER_HEADER):
            raise ValueError(f"Required LFS archive was not materialized: {relative}")

    # Restore unrelated archives to their small pointer blobs before discarding
    # their cached media objects. Other engines can fetch their own inputs later.
    restored_paths = 0
    restored_bytes = 0
    for relative, entry in sorted(entries.items()):
        if relative in keep_paths:
            continue
        pointer = pointer_blob(root, commit, entry)
        freed = write_pointer(root, relative, pointer)
        if freed:
            restored_paths += 1
            restored_bytes += freed

    if may_prune_media:
        removed_objects, removed_object_bytes = prune_unneeded_media(media_dir, entries, keep_paths)
    else:
        removed_objects, removed_object_bytes = 0, 0
    return {
        "tracked_lfs_files": len(entries),
        "kept_files": len(keep_paths),
        "restored_pointer_paths": restored_paths,
        "restored_worktree_bytes": restored_bytes,
        "removed_media_objects": removed_objects,
        "removed_media_bytes": removed_object_bytes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--commit", required=True, help="Full commit SHA being built")
    args = parser.parse_args()
    try:
        result = prepare(args.root, args.commit)
    except (OSError, RuntimeError, ValueError) as error:
        print(f"ERROR: Quake 4 LFS preparation failed: {error}", file=sys.stderr)
        return 2
    print(
        "PASS: Quake 4 regression LFS inputs verified; "
        f"tracked={result['tracked_lfs_files']}, kept={result['kept_files']}, "
        f"restoredPointers={result['restored_pointer_paths']}, "
        f"freedWorkingTree={result['restored_worktree_bytes']} bytes, "
        f"removedObjects={result['removed_media_objects']}, "
        f"freedLfsCache={result['removed_media_bytes']} bytes."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
