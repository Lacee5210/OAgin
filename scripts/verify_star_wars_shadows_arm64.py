#!/usr/bin/env python3
"""Verify the non-launchable Shadows foundation plugin's Android ELF contract."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import subprocess

def run(readelf: Path, *args: str) -> str:
    result = subprocess.run([str(readelf), *args], check=True, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return result.stdout

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readelf", required=True, type=Path)
    parser.add_argument("--plugin", required=True, type=Path)
    args = parser.parse_args()
    if not args.readelf.is_file() or not args.plugin.is_file() or args.plugin.stat().st_size == 0:
        raise SystemExit("FAIL: llvm-readelf or the Shadows ARM64 plugin is missing.")
    header = run(args.readelf, "-hW", str(args.plugin))
    if "AArch64" not in header or not re.search(r"Type:\s+DYN", header):
        raise SystemExit("FAIL: plugin is not an AArch64 ELF shared object.")
    symbols = run(args.readelf, "--dyn-syms", "--wide", str(args.plugin))
    rows = [line for line in symbols.splitlines() if "oagin_core_query_v1" in line]
    if not rows or not any(re.search(r"\bFUNC\s+GLOBAL\s+DEFAULT\b", line) for line in rows):
        raise SystemExit("FAIL: ABI v1 entrypoint is not globally exported in .dynsym.")
    headers = run(args.readelf, "-lW", str(args.plugin))
    alignments = []
    for line in headers.splitlines():
        columns = line.split()
        if columns and columns[0] == "LOAD":
            match = re.fullmatch(r"0x([0-9a-fA-F]+)", columns[-1])
            if not match:
                raise SystemExit("FAIL: could not parse PT_LOAD alignment.")
            alignments.append(int(match.group(1), 16))
    if not alignments or any(value < 16384 for value in alignments):
        raise SystemExit("FAIL: PT_LOAD segments are missing or not 16 KB aligned.")
    print("PASS: Shadows development plugin is AArch64 ET_DYN.")
    print("PASS: oagin_core_query_v1 is a global/default-visible dynamic function.")
    print("PASS: every PT_LOAD is aligned to at least 16 KB.")
    print("Plugin bytes: %d" % args.plugin.stat().st_size)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
