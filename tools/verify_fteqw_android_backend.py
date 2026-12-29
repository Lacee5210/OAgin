#!/usr/bin/env python3
"""Fail closed unless Android FTEQW's native target compiles the patched GLES renderer, not Vulkan."""
from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path


def _tokens(entry: dict) -> list[str]:
    arguments = entry.get("arguments")
    if isinstance(arguments, list):
        return [str(item) for item in arguments]
    command = entry.get("command")
    if isinstance(command, str):
        return shlex.split(command)
    return []


def _defines(tokens: list[str]) -> set[str]:
    result: set[str] = set()
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token == "-D" and index + 1 < len(tokens):
            result.add(tokens[index + 1].split("=", 1)[0])
            index += 2
            continue
        if token.startswith("-D") and len(token) > 2:
            result.add(token[2:].split("=", 1)[0])
        index += 1
    return result


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: verify_fteqw_android_backend.py <compile_commands.json>", file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    try:
        entries = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(f"Could not read CMake compile commands: {error}", file=sys.stderr)
        return 2
    if not isinstance(entries, list) or not entries:
        print("CMake compile_commands.json is empty or invalid.", file=sys.stderr)
        return 2

    token_sets = []
    for entry in entries:
        if not isinstance(entry, dict):
            print("CMake compile command entry is not an object.", file=sys.stderr)
            return 2
        tokens = _tokens(entry)
        if not tokens:
            print("CMake compile command entry has no command/arguments.", file=sys.stderr)
            return 2
        token_sets.append((entry, _defines(tokens)))

    vulkan_sources = [
        str(entry.get("file", "unknown"))
        for entry, defines in token_sets
        if "VKQUAKE" in defines
    ]
    if vulkan_sources:
        print(
            "VKQUAKE is still defined in FTEQW compile commands: "
            + ", ".join(vulkan_sources[:8]),
            file=sys.stderr,
        )
        return 1

    gl_sources = [
        (entry, defines)
        for entry, defines in token_sets
        if str(entry.get("file", "")).replace("\\", "/").lstrip("./").endswith("engine/gl/gl_viddroid.c")
    ]
    if not gl_sources:
        print("CMake compile commands do not contain engine/gl/gl_viddroid.c.", file=sys.stderr)
        return 1
    for entry, defines in gl_sources:
        missing = {"ANDROID", "GLQUAKE"} - defines
        if missing:
            print(
                "FTEQW Android GLES source is missing required definitions "
                + ", ".join(sorted(missing))
                + ": "
                + str(entry.get("file", "")),
                file=sys.stderr,
            )
            return 1

    print("PASS: FTEQW Android compile target uses GLQUAKE/EGL GLES and has no VKQUAKE macro.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
