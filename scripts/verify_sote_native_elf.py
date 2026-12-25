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
    report = run([readelf, "-h", "-l", str(library)])
    required = (
        "Class:                             ELF64",
        "Data:                              2's complement, little endian",
        "Machine:                           AArch64",
    )
    if any(fragment not in report for fragment in required):
        raise RuntimeError("The SOTE plugin is not ELF64 little-endian AArch64.")

    load_alignments: list[int] = []
    for line in report.splitlines():
        if re.match(r"^\s*LOAD\s", line):
            fields = line.split()
            try:
                load_alignments.append(int(fields[-1], 0))
            except (IndexError, ValueError) as exc:
                raise RuntimeError("Could not parse an SOTE PT_LOAD alignment.") from exc
    if not load_alignments or any(value < 16 * 1024 for value in load_alignments):
        raise RuntimeError("Every SOTE PT_LOAD segment must be aligned to at least 16 KiB.")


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
        symbols = run([args.nm, "-D", "--defined-only", str(args.plugin)])
    except RuntimeError as exc:
        raise SystemExit("ERROR: " + str(exc)) from exc
    if not any(line.split()[-1:] == ["oagin_core_query_v1"] for line in symbols.splitlines()):
        raise SystemExit("ERROR: the SOTE Core plugin does not export oagin_core_query_v1.")
    print("PASS: SOTE plugin is ELF64/AArch64, 16 KiB PT_LOAD aligned and exports oagin_core_query_v1.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
