#!/usr/bin/env python3
"""Remove Meson's empty Android RPATH token from the Quake 4 shared-library link edge.

Meson 1.13 emits "-Wl,-rpath," when the Android build RPATH is empty. With
NDK Clang this leaves an empty -rpath value immediately before Meson's
--start-group, so LLD consumes the group marker as the missing RPATH value
and later rejects --end-group as stray. The Android package resolves its
shared libraries through the APK/nativeLibraryDir, not an ELF RPATH.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

MARKER = "# OAGIN_QUAKE4_ANDROID_EMPTY_RPATH_FIXED_V1"
TARGET = re.compile(r"^build\s+libquake4\.so:")


def _target_block(lines: list[str]) -> tuple[int, int]:
    starts = [i for i, line in enumerate(lines) if TARGET.match(line)]
    if len(starts) != 1:
        raise ValueError(f"expected exactly one libquake4.so build edge, found {len(starts)}")
    start = starts[0]
    end = len(lines)
    for i in range(start + 1, len(lines)):
        line = lines[i]
        if line.startswith(("build ", "rule ", "pool ", "default ")):
            end = i
            break
    return start, end


def patch(path: Path) -> bool:
    if not path.is_file() or path.is_symlink():
        raise ValueError(f"Meson Ninja build file is missing or unsafe: {path}")
    original = path.read_text(encoding="utf-8")
    lines = original.splitlines(keepends=True)
    start, end = _target_block(lines)
    block = "".join(lines[start:end])
    link_lines = [line for line in lines[start:end] if line.lstrip().startswith("LINK_ARGS = ")]
    if len(link_lines) != 1:
        raise ValueError(f"libquake4.so must have exactly one LINK_ARGS property, found {len(link_lines)}")
    link_line = link_lines[0]
    if link_line.count("-Wl,--start-group") != 1 or link_line.count("-Wl,--end-group") != 1:
        raise ValueError("libquake4.so linker group must contain exactly one ordered start/end pair")
    if link_line.index("-Wl,--start-group") > link_line.index("-Wl,--end-group"):
        raise ValueError("libquake4.so linker group markers are reversed")
    if MARKER in original:
        if "-Wl,-rpath," in link_line:
            raise ValueError("empty Quake 4 Android RPATH remains after the patch marker")
        print(f"PASS: Quake 4 Android empty-RPATH link fix already applied: {path}")
        return False

    count = link_line.count("-Wl,-rpath,")
    if count != 1:
        raise ValueError(f"expected exactly one empty -Wl,-rpath, token in libquake4.so LINK_ARGS, found {count}")
    patched_link_line = link_line.replace("-Wl,-rpath,", "", 1)
    if "-Wl,-rpath," in patched_link_line:
        raise ValueError("empty Quake 4 Android RPATH token remains after replacement")

    line_index = lines.index(link_line, start, end)
    lines[line_index] = patched_link_line
    lines.insert(0, MARKER + "\n")
    result = "".join(lines)
    # Re-parse the modified edge before touching the build file.
    checked_lines = result.splitlines(keepends=True)
    _, checked_end = _target_block(checked_lines)
    checked_block = "".join(checked_lines[:checked_end])
    checked_link_lines = [line for line in checked_lines if line.lstrip().startswith("LINK_ARGS = ")]
    target_link_lines = [line for line in checked_block.splitlines() if line.lstrip().startswith("LINK_ARGS = ")]
    if len(target_link_lines) != 1 or "-Wl,-rpath," in target_link_lines[0]:
        raise ValueError("patched Quake 4 LINK_ARGS did not pass post-write validation")
    if target_link_lines[0].count("-Wl,--start-group") != 1 or target_link_lines[0].count("-Wl,--end-group") != 1:
        raise ValueError("patched Quake 4 linker group markers changed unexpectedly")
    if len(checked_link_lines) < 1:
        raise ValueError("Ninja linker properties disappeared during patching")

    temporary = path.with_name(path.name + ".oagin-tmp")
    temporary.write_text(result, encoding="utf-8")
    temporary.replace(path)
    print(f"PASS: removed the empty Android RPATH token from libquake4.so LINK_ARGS: {path}")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build_ninja", type=Path, help="Meson-generated build.ninja for the isolated Quake 4 build")
    args = parser.parse_args()
    try:
        patch(args.build_ninja.resolve())
    except (OSError, ValueError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
