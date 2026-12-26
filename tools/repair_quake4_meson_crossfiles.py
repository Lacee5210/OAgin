#!/usr/bin/env python3
"""Restore only Quake 4 legacy per-run cross files referenced by Meson's cached coredata."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import sys


def restore_legacy_cross_files(
    build_dir: Path, root: Path, commit: str, current_cross_file: Path
) -> list[Path]:
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Expected a full lowercase 40-character openQ4 commit SHA.")
    for path, label in ((root, "repository root"), (current_cross_file, "current cross file")):
        if path.is_symlink():
            raise ValueError(f"Refusing a symlinked {label}: {path}")
    if not root.is_dir():
        raise ValueError(f"Repository root does not exist: {root}")
    if not current_cross_file.is_file():
        raise ValueError(f"Current Quake 4 cross file does not exist: {current_cross_file}")

    temp_root = root / ".tmp"
    if temp_root.is_symlink():
        raise ValueError(f"Refusing a symlinked Quake 4 temporary root: {temp_root}")
    if not temp_root.exists():
        return []
    temp_real = temp_root.resolve(strict=True)

    coredata = build_dir / "meson-private" / "coredata.dat"
    if not coredata.is_file() or coredata.is_symlink():
        return []

    prefix = os.fsencode(temp_real / f"quake4-openq4-{commit}-")
    pattern = re.compile(re.escape(prefix) + rb"([0-9]+-[0-9]+)/arm64\.ini")
    raw = coredata.read_bytes()
    matches = sorted({match.group(0) for match in pattern.finditer(raw)})
    if not matches:
        return []

    payload = current_cross_file.read_bytes()
    restored: list[Path] = []
    for encoded in matches:
        target = Path(os.fsdecode(encoded))
        parent = target.parent
        if parent.parent != temp_real:
            raise ValueError(f"Legacy cross file is not a direct Quake 4 temp child: {target}")
        if not re.fullmatch(rf"quake4-openq4-{commit}-[0-9]+-[0-9]+", parent.name):
            raise ValueError(f"Unexpected legacy Quake 4 workspace name: {parent.name}")
        if parent.is_symlink() or target.is_symlink():
            raise ValueError(f"Refusing a symlink in legacy cross-file path: {target}")
        parent.mkdir(parents=True, exist_ok=True)
        if parent.resolve(strict=True).parent != temp_real:
            raise ValueError(f"Legacy cross-file parent escaped .tmp: {parent}")
        if target.exists() and not target.is_file():
            raise ValueError(f"Legacy cross-file target is not a regular file: {target}")
        temporary = target.with_name(target.name + ".oagin-tmp")
        if temporary.exists() or temporary.is_symlink():
            if temporary.is_dir() and not temporary.is_symlink():
                raise ValueError(f"Refusing a directory at temporary cross-file path: {temporary}")
            temporary.unlink()
        temporary.write_bytes(payload)
        temporary.replace(target)
        restored.append(target)

    return restored


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", required=True, type=Path)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--cross-file", required=True, type=Path)
    args = parser.parse_args()
    try:
        restored = restore_legacy_cross_files(
            args.build_dir.absolute(), args.root.absolute(), args.commit, args.cross_file.absolute()
        )
    except (OSError, UnicodeError, ValueError) as error:
        print(f"ERROR: Cannot repair legacy Quake 4 Meson cross-file reference: {error}", file=sys.stderr)
        return 2
    if restored:
        for path in restored:
            print(f"Restored legacy Quake 4 Meson cross file from the pinned cache: {path}")
    else:
        print("No missing legacy Quake 4 per-run Meson cross-file references found.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
