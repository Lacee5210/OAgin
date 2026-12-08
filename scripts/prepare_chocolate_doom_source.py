#!/usr/bin/env python3
"""Idempotently patch the pinned Chocolate Doom source for Android shared entrypoints."""
from __future__ import annotations
import argparse
from pathlib import Path

EXPECTED = {
    'chocolate-doom': ('cdoom', 'SOURCE_FILES_WITH_DEH'),
    'chocolate-heretic': ('cheretic', 'SOURCE_FILES_WITH_DEH'),
    'chocolate-hexen': ('chexen', 'SOURCE_FILES'),
    'chocolate-strife': ('cstrife', 'SOURCE_FILES_WITH_DEH'),
}


def replace_once(text: str, old: str, new: str, label: str) -> str:
    if new in text:
        return text
    if old not in text:
        raise SystemExit(f'Upstream CMake changed: missing expected patch anchor {label}')
    return text.replace(old, new, 1)


def prepare(source: Path) -> None:
    root = source / 'CMakeLists.txt'
    text = root.read_text(encoding='utf-8')
    text = replace_once(text,
        'if (NOT DEFINED EMSCRIPTEN)\n    find_package(SDL2 2.0.14)\nendif()',
        'if (NOT DEFINED EMSCRIPTEN)\n    if (NOT TARGET SDL2::SDL2)\n        message(FATAL_ERROR "OAgin Android build must provide the pinned SDL2::SDL2 target")\n    endif()\nendif()',
        'SDL2 system package lookup')
    root.write_text(text, encoding='utf-8')

    cmake = source / 'src/CMakeLists.txt'
    text = cmake.read_text(encoding='utf-8')
    for target, (output, variable) in EXPECTED.items():
        short = target.removeprefix('chocolate-')
        old = f'add_executable("${{PROGRAM_PREFIX}}{short}" ${{{variable}}})'
        new = f'add_library("${{PROGRAM_PREFIX}}{short}" SHARED ${{{variable}}})'
        if old in text:
            text = text.replace(old, new, 1)
        elif new not in text:
            raise SystemExit(f'Upstream CMake changed: no shared-library patch anchor for {target}')
        add_line = new
        property_line = f'    set_target_properties("${{PROGRAM_PREFIX}}{short}" PROPERTIES OUTPUT_NAME "{output}" POSITION_INDEPENDENT_CODE ON)'
        if property_line not in text:
            if add_line not in text:
                raise SystemExit(f'Could not locate target declaration for {target}')
            text = text.replace(add_line, add_line + '\n' + property_line, 1)
    cmake.write_text(text, encoding='utf-8')

    if 'project("Chocolate Doom" VERSION 3.1.1 LANGUAGES C)' not in root.read_text(encoding='utf-8'):
        raise SystemExit('Pinned Chocolate Doom source version is not 3.1.1.')
    for target, (output, _) in EXPECTED.items():
        if f'OUTPUT_NAME "{output}"' not in cmake.read_text(encoding='utf-8'):
            raise SystemExit(f'Output name for {target} is not set.')
    print('PASS: pinned Chocolate Doom sources expose four shared SDL_main entrypoints.')


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.source)
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
