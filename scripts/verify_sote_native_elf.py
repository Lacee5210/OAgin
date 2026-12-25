#!/usr/bin/env python3
"""Verify the SOTE ARM64 Core plugin and required 16 KiB ELF alignment."""
from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path


def run(command: list[str]) -> str:
    result = subprocess.run(command, check=False, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError("An NDK ELF inspection command failed.")
    return result.stdout


def verify_elf(readelf: str, library: Path) -> None:
    report = run([readelf, "-h", "-lW", str(library)])
    required = (
        r"^\s*Class:\s+ELF64$",
        r"^\s*Data:\s+2's complement, little endian$",
        r"^\s*Machine:\s+AArch64$",
    )
    if any(re.search(pattern, report, re.MULTILINE) is None for pattern in required):
        raise RuntimeError("The SOTE plugin is not ELF64 little-endian AArch64.")

    load_alignments: list[int] = []
    for line in report.splitlines():
        if re.match(r"^\s*LOAD\s", line):
            fields = line.split()
            # -lW places each program header on one row. The final field is
            # p_align; -l (narrow mode) wraps the row and can be misparsed.
            if len(fields) < 8:
                raise RuntimeError("Could not parse a wide SOTE PT_LOAD program header.")
            try:
                alignment = int(fields[-1], 0)
            except ValueError as exc:
                raise RuntimeError("Could not parse an SOTE PT_LOAD alignment.") from exc
            load_alignments.append(alignment)
    if not load_alignments or any(value < 16 * 1024 for value in load_alignments):
        raise RuntimeError("Every SOTE PT_LOAD segment must be aligned to at least 16 KiB.")


def verify_export_symbol(nm: str, library: Path) -> None:
    symbols = run([nm, "-D", "--defined-only", str(library)])
    if not any(
        line.split()[-1:] == ["oagin_core_query_v1"]
        for line in symbols.splitlines()
    ):
        raise RuntimeError("The SOTE Core plugin does not export oagin_core_query_v1.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readelf", required=True)
    parser.add_argument("--nm", required=True)
    parser.add_argument("--plugin", type=Path, required=True)
    args = parser.parse_args()
    if not args.plugin.is_file() or args.plugin.is_symlink():
        raise SystemExit("SOTE plugin output is missing or is a symbolic link.")
    try:
        verify_elf(args.readelf, args.plugin)
        verify_export_symbol(args.nm, args.plugin)
    except RuntimeError as exc:
        raise SystemExit("ERROR: " + str(exc)) from exc
    print("PASS: SOTE plugin is ELF64/AArch64, 16 KiB PT_LOAD aligned and exports oagin_core_query_v1.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
