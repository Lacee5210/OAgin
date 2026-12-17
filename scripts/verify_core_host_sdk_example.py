#!/usr/bin/env python3
"""Verify the OAgin Core Host SDK example is a loadable Android ARM64 ABI v1 plugin."""

from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path


def fail(message: str) -> None:
    raise SystemExit("FAIL: " + message)


def run_readelf(readelf: Path, *arguments: str) -> str:
    try:
        completed = subprocess.run(
            [str(readelf), *arguments],
            check=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        detail = getattr(error, "stderr", "") or str(error)
        fail(f"llvm-readelf {' '.join(arguments)} failed: {detail.strip()}")
    return completed.stdout


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readelf", required=True, type=Path)
    parser.add_argument("--plugin", required=True, type=Path)
    args = parser.parse_args()

    if not args.readelf.is_file():
        fail(f"llvm-readelf was not found: {args.readelf}")
    if not args.plugin.is_file() or args.plugin.stat().st_size <= 0:
        fail(f"SDK example plugin is missing or empty: {args.plugin}")

    header = run_readelf(args.readelf, "-hW", str(args.plugin))
    if "AArch64" not in header:
        fail("SDK example plugin is not an AArch64 ELF.")
    if not re.search(r"Type:\s+DYN", header):
        fail("SDK example plugin is not an ELF shared object (ET_DYN).")

    symbols = run_readelf(args.readelf, "--dyn-syms", "--wide", str(args.plugin))
    entrypoint_lines = [
        line for line in symbols.splitlines()
        if "oagin_core_query_v1" in line
    ]
    if not entrypoint_lines:
        fail("SDK example does not export oagin_core_query_v1 in .dynsym.")
    if not any(re.search(r"\bFUNC\s+GLOBAL\s+DEFAULT\b", line) for line in entrypoint_lines):
        fail("oagin_core_query_v1 is not a globally visible function.")

    program_headers = run_readelf(args.readelf, "-lW", str(args.plugin))
    load_alignments: list[int] = []
    for line in program_headers.splitlines():
        columns = line.split()
        if not columns or columns[0] != "LOAD":
            continue
        match = re.fullmatch(r"0x([0-9a-fA-F]+)", columns[-1])
        if not match:
            fail("Could not parse a PT_LOAD alignment from llvm-readelf output.")
        load_alignments.append(int(match.group(1), 16))
    if not load_alignments:
        fail("SDK example has no PT_LOAD segments.")
    if any(alignment < 16384 for alignment in load_alignments):
        fail("SDK example contains a PT_LOAD segment that is not 16 KB aligned.")

    print("PASS: Core Host SDK example is AArch64 ET_DYN.")
    print("PASS: oagin_core_query_v1 is exported as a global/default-visible function.")
    print("PASS: every PT_LOAD segment is aligned to at least 16 KB.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
