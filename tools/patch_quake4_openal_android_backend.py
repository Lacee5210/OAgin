#!/usr/bin/env python3
"""Require OpenAL Soft's OpenSL playback backend in the Android Quake 4 Core."""
from __future__ import annotations
import argparse
from pathlib import Path
import sys

PATCH_ID = "android-opensl-required-v1"
CMAKE_FILE = Path("CMakeLists.txt")
MARKER = "# OAGIN_ANDROID_OPENSL_REQUIRED_V1"
ANCHOR = "# Check for Oboe (Android) backend"
BLOCK = """# OAGIN_ANDROID_OPENSL_REQUIRED_V1
# Quake 4's Android runtime uses the platform media output backend explicitly.
# Do not silently package a Null/Wave-only OpenAL build when the NDK lacks OpenSL.
if(ANDROID)
    set(ALSOFT_BACKEND_OBOE OFF CACHE BOOL "OAgin Quake 4 uses the pinned OpenSL backend" FORCE)
    set(ALSOFT_BACKEND_OPENSL ON CACHE BOOL "Require Android OpenSL playback" FORCE)
    set(ALSOFT_REQUIRE_OPENSL ON CACHE BOOL "Fail if the Android OpenSL backend is unavailable" FORCE)
endif()

"""


def transform(source: str) -> str:
    if "VERSION 1.25.2" not in source:
        raise ValueError("OpenAL Soft source is not the pinned 1.25.2 release.")
    if MARKER in source:
        if source.count(MARKER) != 1:
            raise ValueError("Duplicate OpenSL backend patch marker.")
        block_start = source.index(MARKER)
        block_end = source.find(ANCHOR, block_start)
        block = source[block_start:block_end] if block_end >= 0 else ""
        for required in ("ALSOFT_BACKEND_OBOE OFF", "ALSOFT_BACKEND_OPENSL ON", "ALSOFT_REQUIRE_OPENSL ON"):
            if required not in block:
                raise ValueError(f"OpenSL backend patch is incomplete: {required}")
        return source
    if source.count(ANCHOR) != 1:
        raise ValueError("Pinned OpenAL Soft Oboe backend anchor changed.")
    for option in ("ALSOFT_BACKEND_OBOE", "ALSOFT_BACKEND_OPENSL", "ALSOFT_REQUIRE_OPENSL"):
        if source.count(f'option({option} ') != 1:
            raise ValueError(f"Pinned OpenAL Soft option is missing or ambiguous: {option}")
    return source.replace(ANCHOR, BLOCK + ANCHOR, 1)


def patch(root: Path) -> None:
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"Unsafe or missing OpenAL Soft source root: {root}")
    path = root / CMAKE_FILE
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing or unsafe OpenAL Soft CMakeLists.txt: {path}")
    original = path.read_text(encoding="utf-8")
    updated = transform(original)
    if updated != original:
        temporary = path.with_suffix(path.suffix + ".oagin-tmp")
        temporary.write_text(updated, encoding="utf-8")
        temporary.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path,
                        help="Pinned OpenAL Soft 1.25.2 source directory")
    args = parser.parse_args()
    try:
        patch(args.source.resolve())
    except (OSError, UnicodeError, ValueError) as error:
        print(f"ERROR: Android OpenSL configuration patch failed: {error}", file=sys.stderr)
        return 2
    print(f"PASS: {PATCH_ID} requires OpenAL Soft's Android OpenSL backend.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
