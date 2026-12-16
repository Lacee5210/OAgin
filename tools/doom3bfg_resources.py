#!/usr/bin/env python3
"""Read-only validator for the DOOM 3 BFG .resources container directory.

The format is derived from the pinned RBDoom3BFG File_Resource.cpp/.h and
File.cpp sources. The validator never extracts or rewrites game content.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

RESOURCE_FILE_MAGIC = 0xD000000D
HEADER_SIZE = 12
MAX_TABLE_BYTES = 256 * 1024 * 1024
MAX_RESOURCE_ENTRIES = 1_000_000
MAX_RESOURCE_PATH_BYTES = 255


class ResourceFormatError(ValueError):
    """Raised when a BFG resource container is malformed or unsafe."""


@dataclass(frozen=True)
class ResourceEntry:
    path: str
    offset: int
    length: int


@dataclass(frozen=True)
class ResourceContainer:
    file_size: int
    table_offset: int
    table_length: int
    entries: tuple[ResourceEntry, ...]
    trailing_table_bytes: int


def _safe_resource_path(raw: bytes, entry_index: int) -> str:
    try:
        decoded = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ResourceFormatError(
            f"entry {entry_index}: resource path is not valid UTF-8"
        ) from exc

    normalized = decoded.replace("\\", "/")
    if not normalized or normalized.startswith("/"):
        raise ResourceFormatError(f"entry {entry_index}: empty or absolute resource path")
    if len(normalized) >= 2 and normalized[1] == ":":
        raise ResourceFormatError(f"entry {entry_index}: drive-qualified resource path")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in normalized):
        raise ResourceFormatError(f"entry {entry_index}: control character in resource path")

    parts = normalized.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ResourceFormatError(f"entry {entry_index}: unsafe resource path component")

    # The engine canonicalizes names to lowercase before indexing them. Multiple
    # table records may share that canonical key; the pinned reader accepts them.
    return "/".join(parts).lower()


def _parse_table(
    table: bytes,
    *,
    file_size: int,
    table_offset: int,
) -> tuple[tuple[ResourceEntry, ...], int]:
    if len(table) < 4:
        raise ResourceFormatError("resource directory is shorter than its entry-count field")

    count = struct.unpack_from(">i", table, 0)[0]
    if count < 0:
        raise ResourceFormatError("resource directory has a negative entry count")
    if count > MAX_RESOURCE_ENTRIES:
        raise ResourceFormatError(
            f"resource entry count {count} exceeds safety limit {MAX_RESOURCE_ENTRIES}"
        )

    cursor = 4
    entries: list[ResourceEntry] = []

    for index in range(count):
        if cursor + 4 > len(table):
            raise ResourceFormatError(f"entry {index}: truncated string-length field")

        # idFile::ReadString calls ReadInt, which is little-endian.
        path_length = struct.unpack_from("<i", table, cursor)[0]
        cursor += 4
        if path_length <= 0 or path_length > MAX_RESOURCE_PATH_BYTES:
            raise ResourceFormatError(
                f"entry {index}: invalid resource path length {path_length}"
            )
        if cursor + path_length + 8 > len(table):
            raise ResourceFormatError(f"entry {index}: truncated resource record")

        raw_path = table[cursor : cursor + path_length]
        cursor += path_length
        path = _safe_resource_path(raw_path, index)
        # Do not reject repeated canonical keys: the pinned BFG reader accepts
        # duplicate/case-fold-equivalent table records and resolves them at lookup.
        # idResourceCacheEntry::Read uses ReadBig for offset and length.
        offset, length = struct.unpack_from(">ii", table, cursor)
        cursor += 8
        if offset < HEADER_SIZE:
            raise ResourceFormatError(f"entry {index}: resource data overlaps the file header")
        if length < 0:
            raise ResourceFormatError(f"entry {index}: negative resource length")
        end = offset + length
        if end > file_size:
            raise ResourceFormatError(f"entry {index}: resource data extends past end of file")
        if offset > table_offset or end > table_offset:
            raise ResourceFormatError(f"entry {index}: resource data overlaps the directory table")

        entries.append(ResourceEntry(path=path, offset=offset, length=length))

    return tuple(entries), len(table) - cursor


def inspect_resource_stream(stream: BinaryIO, file_size: int) -> ResourceContainer:
    """Validate a .resources file using bounded reads; payload data is never loaded."""
    if file_size < HEADER_SIZE:
        raise ResourceFormatError("file is shorter than the 12-byte BFG resource header")

    stream.seek(0)
    header = stream.read(HEADER_SIZE)
    if len(header) != HEADER_SIZE:
        raise ResourceFormatError("could not read complete BFG resource header")

    magic, table_offset, table_length = struct.unpack(">Iii", header)
    if magic != RESOURCE_FILE_MAGIC:
        raise ResourceFormatError(
            f"wrong BFG resource magic 0x{magic:08x}; expected 0x{RESOURCE_FILE_MAGIC:08x}"
        )
    if table_offset < HEADER_SIZE:
        raise ResourceFormatError("resource directory begins inside the fixed header")
    if table_length < 4:
        raise ResourceFormatError("resource directory length is too small")
    if table_length > MAX_TABLE_BYTES:
        raise ResourceFormatError(
            f"resource directory size {table_length} exceeds safety limit {MAX_TABLE_BYTES}"
        )
    if table_offset + table_length > file_size:
        raise ResourceFormatError("resource directory extends past end of file")

    stream.seek(table_offset)
    table = stream.read(table_length)
    if len(table) != table_length:
        raise ResourceFormatError("could not read complete BFG resource directory")

    entries, trailing = _parse_table(
        table,
        file_size=file_size,
        table_offset=table_offset,
    )
    return ResourceContainer(
        file_size=file_size,
        table_offset=table_offset,
        table_length=table_length,
        entries=entries,
        trailing_table_bytes=trailing,
    )


def inspect_resource_file(path: Path) -> ResourceContainer:
    try:
        if path.is_symlink():
            raise ResourceFormatError(f"symbolic links are not allowed: {path}")
        if not path.is_file():
            raise ResourceFormatError(f"not a regular file: {path}")
        file_size = path.stat().st_size
        with path.open("rb") as stream:
            return inspect_resource_stream(stream, file_size)
    except OSError as exc:
        raise ResourceFormatError(f"cannot read {path}: {exc}") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path, help="BFG .resources files to inspect")
    parser.add_argument("--json", action="store_true", help="print machine-readable results")
    args = parser.parse_args(argv)

    results = []
    failed = False
    for path in args.files:
        try:
            result = inspect_resource_file(path)
            item = {
                "file": str(path),
                "valid": True,
                "fileSize": result.file_size,
                "tableOffset": result.table_offset,
                "tableLength": result.table_length,
                "resourceCount": len(result.entries),
                "trailingTableBytes": result.trailing_table_bytes,
            }
            results.append(item)
            if not args.json:
                print(
                    f"PASS: {path}: {len(result.entries)} BFG resources, "
                    f"{result.file_size} bytes"
                )
        except ResourceFormatError as exc:
            failed = True
            results.append({"file": str(path), "valid": False, "error": str(exc)})
            if not args.json:
                print(f"FAIL: {path}: {exc}", file=sys.stderr)

    if args.json:
        print(json.dumps(results, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
