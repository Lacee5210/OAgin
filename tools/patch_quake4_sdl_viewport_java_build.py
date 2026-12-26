#!/usr/bin/env python3
"""Stage OAgin runtime helpers into SDL3's temporary Java-jar build.

SDL 3.4.18's CMakeLists.txt only globs org/libsdl/app/*.java. The patched
SDLSurface directly references Quake4TouchCoordinates and
Quake4ProcessDiagnostics; the latter also supports the OAgin viewport helpers.
The SDL3-jar target is built before the Quake 4 Android runtime module is
compiled, so these Java sources must be added explicitly to this isolated
compile target. SDL_JAVA_SOURCES is not modified: these helpers are not
appended to it or copied into the SDL source inventory.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

PATCH_MARKER = "# OAgin Quake 4: compile the shared viewport and diagnostics bridge with the SDL3 Android host."
VIEWPORT_STAGE_RELATIVE = Path("android-project/oagin-touchcontrols")
DIAGNOSTICS_STAGE_RELATIVE = Path("android-project/oagin-quake4")
HELPERS = ("OaginGameViewport.java", "OaginViewportGeometry.java")
DIAGNOSTICS_HELPER = "Quake4ProcessDiagnostics.java"
TOUCH_COORDINATES_HELPER = "Quake4TouchCoordinates.java"
CMAKE_RELATIVE = Path("CMakeLists.txt")


def _read_helper_sources(
    touchcontrols_source: Path,
    diagnostics_source: Path,
    touch_coordinates_source: Path,
) -> dict[str, str]:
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

    if diagnostics_source.is_symlink() or not diagnostics_source.is_file():
        raise SystemExit(f"Quake 4 process diagnostics Java source is missing or unsafe: {diagnostics_source}")
    diagnostics_path = diagnostics_source.resolve(strict=True)
    diagnostics = diagnostics_path.read_text(encoding="utf-8")
    if "package com.oagin.quake4;" not in diagnostics:
        raise SystemExit("Quake4ProcessDiagnostics must remain in package com.oagin.quake4.")
    if "public final class Quake4ProcessDiagnostics" not in diagnostics or "public static void info(" not in diagnostics:
        raise SystemExit("Quake4ProcessDiagnostics no longer exposes the required public info bridge.")
    result[DIAGNOSTICS_HELPER] = diagnostics

    if touch_coordinates_source.is_symlink() or not touch_coordinates_source.is_file():
        raise SystemExit(
            f"Quake 4 touch-coordinate Java source is missing or unsafe: {touch_coordinates_source}"
        )
    touch_coordinates_path = touch_coordinates_source.resolve(strict=True)
    touch_coordinates = touch_coordinates_path.read_text(encoding="utf-8")
    if "package com.oagin.quake4;" not in touch_coordinates:
        raise SystemExit("Quake4TouchCoordinates must remain in package com.oagin.quake4.")
    if ("public final class Quake4TouchCoordinates" not in touch_coordinates
            or "public static float normalize(" not in touch_coordinates):
        raise SystemExit("Quake4TouchCoordinates no longer exposes the required public normalize helper.")
    result[TOUCH_COORDINATES_HELPER] = touch_coordinates
    return result


def _patch_cmake(source: str) -> str:
    staged_prefix = "$" + "{SDL3_SOURCE_DIR}/android-project/"
    staged_sources = (
        staged_prefix + "oagin-touchcontrols/OaginGameViewport.java",
        staged_prefix + "oagin-touchcontrols/OaginViewportGeometry.java",
        staged_prefix + "oagin-quake4/Quake4ProcessDiagnostics.java",
        staged_prefix + "oagin-quake4/Quake4TouchCoordinates.java",
    )
    source_pattern = re.compile(
        r"(?m)^[ \t]*set\(OAGIN_QUAKE4_ANDROID_JAVA_SOURCES[ \t]*\r?\n"
        + "".join(rf"^[ \t]*\"{re.escape(path)}\"[ \t]*\r?\n" for path in staged_sources)
        + r"^[ \t]*\)[ \t]*$"
    )
    sdl_sources = "$" + "{SDL_JAVA_SOURCES}"
    oagin_sources = "$" + "{OAGIN_QUAKE4_ANDROID_JAVA_SOURCES}"
    expected_jar_sources = "SOURCES " + sdl_sources + " " + oagin_sources

    if PATCH_MARKER in source:
        if source.count(PATCH_MARKER) != 1:
            raise SystemExit("SDL3 CMakeLists contains duplicate OAgin Quake 4 Java-source patch markers.")
        if source.count(expected_jar_sources) != 1:
            raise SystemExit("SDL3 CMakeLists contains a partial or modified OAgin Quake 4 Java-jar source target.")
        if "list(APPEND SDL_JAVA_SOURCES" in source:
            raise SystemExit("OAgin helpers must not be added to SDL_JAVA_SOURCES/source-jar inventory.")
        if len(source_pattern.findall(source)) == 1:
            return source

        # A persistent runner cache may still contain the previous three-helper
        # patch. Upgrade that exact known shape in place without invalidating the
        # SDL3/OpenQ4 dependency build cache.
        legacy_sources = staged_sources[:-1]
        legacy_pattern = re.compile(
            r"(?m)^(?P<indent>[ \t]*)set\(OAGIN_QUAKE4_ANDROID_JAVA_SOURCES[ \t]*\r?\n"
            r"(?P<body>(?:[ \t]+\"[^\r\n]+\"[ \t]*\r?\n){3})"
            r"(?P=indent)\)[ \t]*$"
        )
        legacy_matches = list(legacy_pattern.finditer(source))
        if len(legacy_matches) != 1:
            raise SystemExit(
                "SDL3 CMakeLists contains neither the current four-helper nor the known three-helper "
                "OAgin Quake 4 Java-source patch."
            )
        match = legacy_matches[0]
        old_paths = [line.strip().strip('"') for line in match.group("body").splitlines()]
        if old_paths != list(legacy_sources):
            raise SystemExit("Cached SDL3 OAgin Java-source patch contains unexpected helper paths.")
        indent = match.group("indent")
        upgraded_set = (
            f"{indent}set(OAGIN_QUAKE4_ANDROID_JAVA_SOURCES\n"
            + "".join(f'{indent}  "{path}"\n' for path in staged_sources)
            + f"{indent})"
        )
        upgraded = source[:match.start()] + upgraded_set + source[match.end():]
        if len(source_pattern.findall(upgraded)) != 1 or upgraded.count(PATCH_MARKER) != 1:
            raise SystemExit("Cached SDL3 OAgin Java-source patch did not upgrade to the four-helper contract.")
        return upgraded

    pattern = re.compile(
        r"(?m)^(?P<indent>[ \t]*)add_jar\(SDL3-jar[ \t]*\r?\n"
        r"(?P<source_indent>[ \t]*)SOURCES \$\{SDL_JAVA_SOURCES\}[ \t]*\r?\n"
    )
    matches = list(pattern.finditer(source))
    if len(matches) != 1:
        raise SystemExit(
            "Pinned SDL3 CMake Java target changed: expected one add_jar(SDL3-jar command "
            + "with SOURCES " + "$" + "{SDL_JAVA_SOURCES}, found " + str(len(matches)) + "."
        )

    match = matches[0]
    indent = match.group("indent")
    source_indent = match.group("source_indent")
    replacement = (
        f"{indent}{PATCH_MARKER}\n"
        f"{indent}set(OAGIN_QUAKE4_ANDROID_JAVA_SOURCES\n"
        + "".join(f'{indent}  "{path}"\n' for path in staged_sources)
        + f"{indent})\n"
        f"{indent}add_jar(SDL3-jar\n"
        f"{source_indent}{expected_jar_sources}\n"
    )
    patched = source[:match.start()] + replacement + source[match.end():]
    if patched.count(PATCH_MARKER) != 1 or len(source_pattern.findall(patched)) != 1 or patched.count(expected_jar_sources) != 1:
        raise SystemExit("SDL3 CMake Quake 4 Java-source patch did not satisfy its exact postconditions.")
    if "list(APPEND SDL_JAVA_SOURCES" in patched:
        raise SystemExit("Refusing to alter SDL3's standalone source-jar inventory.")
    return patched


def patch_source_tree(
    sdl_source: Path,
    touchcontrols_source: Path,
    diagnostics_source: Path,
    touch_coordinates_source: Path,
) -> None:
    sdl_source = sdl_source.resolve(strict=True)
    touchcontrols_source = touchcontrols_source.resolve(strict=True)
    if diagnostics_source.is_symlink() or not diagnostics_source.is_file():
        raise SystemExit("Quake 4 process diagnostics Java source must be a regular, non-symlinked file.")
    diagnostics_source = diagnostics_source.resolve(strict=True)
    if touch_coordinates_source.is_symlink() or not touch_coordinates_source.is_file():
        raise SystemExit("Quake 4 touch-coordinate Java source must be a regular, non-symlinked file.")
    touch_coordinates_source = touch_coordinates_source.resolve(strict=True)
    if not sdl_source.is_dir() or not touchcontrols_source.is_dir():
        raise SystemExit("SDL source and OAgin touch-controls source directories must exist.")

    cmake_path = sdl_source / CMAKE_RELATIVE
    if not cmake_path.is_file() or cmake_path.is_symlink():
        raise SystemExit(f"Pinned SDL3 CMakeLists.txt is missing or unsafe: {cmake_path}")

    helper_sources = _read_helper_sources(
        touchcontrols_source, diagnostics_source, touch_coordinates_source
    )
    cmake_before = cmake_path.read_text(encoding="utf-8")
    cmake_after = _patch_cmake(cmake_before)

    viewport_stage = sdl_source / VIEWPORT_STAGE_RELATIVE
    diagnostics_stage = sdl_source / DIAGNOSTICS_STAGE_RELATIVE
    for stage_dir in (viewport_stage, diagnostics_stage):
        if stage_dir.exists() and (stage_dir.is_symlink() or not stage_dir.is_dir()):
            raise SystemExit(f"SDL3 OAgin Java helper staging path is unsafe: {stage_dir}")
        stage_dir.mkdir(parents=True, exist_ok=True)

    for name in HELPERS:
        destination = viewport_stage / name
        value = helper_sources[name]
        if destination.exists() and destination.is_symlink():
            raise SystemExit(f"Refusing to overwrite a symlinked SDL3 helper destination: {destination}")
        if not destination.is_file() or destination.read_text(encoding="utf-8") != value:
            temporary = destination.with_suffix(destination.suffix + ".tmp")
            temporary.write_text(value, encoding="utf-8")
            temporary.replace(destination)

    for helper_name in (DIAGNOSTICS_HELPER, TOUCH_COORDINATES_HELPER):
        destination = diagnostics_stage / helper_name
        value = helper_sources[helper_name]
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
        raise SystemExit("OAgin Quake 4 Java-jar patch marker was not persisted exactly once.")
    for name in HELPERS:
        staged = viewport_stage / name
        if not staged.is_file() or staged.read_text(encoding="utf-8") != helper_sources[name]:
            raise SystemExit(f"Staged OAgin viewport Java source verification failed: {staged}")
    for helper_name in (DIAGNOSTICS_HELPER, TOUCH_COORDINATES_HELPER):
        staged = diagnostics_stage / helper_name
        if not staged.is_file() or staged.read_text(encoding="utf-8") != helper_sources[helper_name]:
            raise SystemExit(f"Staged Quake 4 Java helper verification failed: {staged}")

    print(
        "PASS: OaginGameViewport, OaginViewportGeometry, Quake4ProcessDiagnostics and "
        "Quake4TouchCoordinates are compiled by SDL3-jar without changing SDL_JAVA_SOURCES."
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
    parser.add_argument(
        "--diagnostics-source",
        required=True,
        type=Path,
        help="Quake4ProcessDiagnostics.java from quake4-runtime/src/main/java/com/oagin/quake4",
    )
    parser.add_argument(
        "--touch-coordinates-source",
        required=True,
        type=Path,
        help="Quake4TouchCoordinates.java from quake4-runtime/src/main/java/com/oagin/quake4",
    )
    args = parser.parse_args()
    patch_source_tree(
        args.sdl_source,
        args.touchcontrols_source,
        args.diagnostics_source,
        args.touch_coordinates_source,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
