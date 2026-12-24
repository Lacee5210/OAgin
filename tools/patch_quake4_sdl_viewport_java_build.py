#!/usr/bin/env python3
"""Stage OAgin's shared 16:9 viewport sources into the isolated SDL3 Java-jar build.

SDL 3.4.18's CMakeLists.txt only globs org/libsdl/app/*.java. Quake 4's patched
SDLActivity imports OaginGameViewport from :oagin-touchcontrols, but that
Gradle project is not on the classpath of the standalone SDL3-jar javac task.
This patch adds the two shared viewport sources to SDL3-jar only. It deliberately
leaves SDL_JAVA_SOURCES unchanged, so SDL's source jar and the copied SDL host
remain free of duplicate OAgin touch-control classes.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

PATCH_MARKER = "# OAgin Quake 4: compile the shared viewport with the SDL3 Android host."
STAGE_RELATIVE = Path("android-project/oagin-touchcontrols")
HELPERS = ("OaginGameViewport.java", "OaginViewportGeometry.java")
CMAKE_RELATIVE = Path("CMakeLists.txt")


def _read_helper_sources(touchcontrols_source: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for name in HELPERS:
        path = touchcontrols_source / name
        if not path.is_file() or path.is_symlink():
            raise SystemExit(f"Required OAgin viewport Java source is missing or unsafe: {path}")
        value = path.read_text(encoding="utf-8")
        if "package com.oagin.touchcontrols;" not in value:
            raise SystemExit(f"Unexpected Java package in {path}; expected com.oagin.touchcontrols.")
        result[name] = value

    if "OaginViewportGeometry.fit(availableWidth, availableHeight)" not in result["OaginGameViewport.java"]:
        raise SystemExit("OaginGameViewport no longer uses the shared OaginViewportGeometry implementation.")
    if "DEFAULT_GAME_ASPECT_RATIO = 16.0f / 9.0f" not in result["OaginViewportGeometry.java"]:
        raise SystemExit("OaginViewportGeometry no longer declares the expected 16:9 game aspect.")
    return result


def _patch_cmake(source: str) -> str:
    staged_prefix = "${SDL3_SOURCE_DIR}/android-project/oagin-touchcontrols/"
    expected_sources_pattern = re.compile(
        r"(?m)^[ \t]*set\(OAGIN_QUAKE4_VIEWPORT_JAVA_SOURCES[ \t]*\r?\n"
        rf"^[ \t]*\"{re.escape(staged_prefix)}OaginGameViewport\.java\"[ \t]*\r?\n"
        rf"^[ \t]*\"{re.escape(staged_prefix)}OaginViewportGeometry\.java\"[ \t]*\r?\n"
        r"^[ \t]*\)[ \t]*$"
    )
    expected_jar_sources = "SOURCES ${SDL_JAVA_SOURCES} ${OAGIN_QUAKE4_VIEWPORT_JAVA_SOURCES}"

    if PATCH_MARKER in source:
        if source.count(PATCH_MARKER) != 1:
            raise SystemExit("SDL3 CMakeLists contains duplicate OAgin viewport patch markers.")
        if len(expected_sources_pattern.findall(source)) != 1 or source.count(expected_jar_sources) != 1:
            raise SystemExit("SDL3 CMakeLists contains a partial or modified OAgin viewport Java-jar patch.")
        if "list(APPEND SDL_JAVA_SOURCES" in source:
            raise SystemExit("OAgin viewport sources must not be added to SDL_JAVA_SOURCES/source-jar inventory.")
        return source

    pattern = re.compile(
        r"(?m)^(?P<indent>[ \t]*)add_jar\(SDL3-jar[ \t]*\r?\n"
        r"(?P<source_indent>[ \t]*)SOURCES \$\{SDL_JAVA_SOURCES\}[ \t]*\r?\n"
    )
    matches = list(pattern.finditer(source))
    if len(matches) != 1:
        raise SystemExit(
            "Pinned SDL3 CMake Java target changed: expected one add_jar(SDL3-jar command "
            f"with SOURCES ${{SDL_JAVA_SOURCES}}, found {len(matches)}."
        )

    match = matches[0]
    indent = match.group("indent")
    source_indent = match.group("source_indent")
    replacement = (
        f"{indent}{PATCH_MARKER}\n"
        f"{indent}set(OAGIN_QUAKE4_VIEWPORT_JAVA_SOURCES\n"
        f'{indent}  "${{SDL3_SOURCE_DIR}}/android-project/oagin-touchcontrols/OaginGameViewport.java"\n'
        f'{indent}  "${{SDL3_SOURCE_DIR}}/android-project/oagin-touchcontrols/OaginViewportGeometry.java"\n'
        f"{indent})\n"
        f"{indent}add_jar(SDL3-jar\n"
        f"{source_indent}SOURCES ${{SDL_JAVA_SOURCES}} ${{OAGIN_QUAKE4_VIEWPORT_JAVA_SOURCES}}\n"
    )
    patched = source[:match.start()] + replacement + source[match.end():]
    if patched.count(PATCH_MARKER) != 1 or len(expected_sources_pattern.findall(patched)) != 1 or patched.count(expected_jar_sources) != 1:
        raise SystemExit("SDL3 CMake viewport compile patch did not satisfy its exact postconditions.")
    if "list(APPEND SDL_JAVA_SOURCES" in patched:
        raise SystemExit("Refusing to alter SDL3's standalone source-jar inventory.")
    return patched


def patch_source_tree(sdl_source: Path, touchcontrols_source: Path) -> None:
    sdl_source = sdl_source.resolve(strict=True)
    touchcontrols_source = touchcontrols_source.resolve(strict=True)
    if not sdl_source.is_dir() or not touchcontrols_source.is_dir():
        raise SystemExit("SDL source and OAgin touch-controls source arguments must be directories.")

    cmake_path = sdl_source / CMAKE_RELATIVE
    if not cmake_path.is_file() or cmake_path.is_symlink():
        raise SystemExit(f"Pinned SDL3 CMakeLists.txt is missing or unsafe: {cmake_path}")

    helper_sources = _read_helper_sources(touchcontrols_source)
    cmake_before = cmake_path.read_text(encoding="utf-8")
    cmake_after = _patch_cmake(cmake_before)

    stage_dir = sdl_source / STAGE_RELATIVE
    if stage_dir.exists() and (stage_dir.is_symlink() or not stage_dir.is_dir()):
        raise SystemExit(f"SDL3 OAgin helper staging path is unsafe: {stage_dir}")
    stage_dir.mkdir(parents=True, exist_ok=True)

    for name, value in helper_sources.items():
        destination = stage_dir / name
        if destination.exists() and destination.is_symlink():
            raise SystemExit(f"Refusing to overwrite a symlinked SDL3 helper destination: {destination}")
        if not destination.is_file() or destination.read_text(encoding="utf-8") != value:
            temporary = destination.with_suffix(destination.suffix + ".tmp")
            temporary.write_text(value, encoding="utf-8")
            temporary.replace(destination)

    # CMake is written last: a failed source copy never leaves a half-enabled target.
    if cmake_after != cmake_before:
        temporary = cmake_path.with_suffix(".txt.tmp")
        temporary.write_text(cmake_after, encoding="utf-8")
        temporary.replace(cmake_path)

    if cmake_path.read_text(encoding="utf-8").count(PATCH_MARKER) != 1:
        raise SystemExit("OAgin viewport Java-jar patch marker was not persisted exactly once.")
    for name in HELPERS:
        staged = stage_dir / name
        if not staged.is_file() or staged.read_text(encoding="utf-8") != helper_sources[name]:
            raise SystemExit(f"Staged OAgin viewport Java source verification failed: {staged}")

    print(
        "PASS: OAginGameViewport and OaginViewportGeometry are compiled by SDL3-jar "
        "without changing SDL_JAVA_SOURCES or the final SDL Java source inventory."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdl-source", required=True, type=Path, help="Pinned SDL3 3.4.18 source tree")
    parser.add_argument(
        "--touchcontrols-source",
        required=True,
        type=Path,
        help="OAgin touch-controls Java source directory containing both viewport classes",
    )
    args = parser.parse_args()
    patch_source_tree(args.sdl_source, args.touchcontrols_source)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
