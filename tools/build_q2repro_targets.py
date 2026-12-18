#!/usr/bin/env python3
"""Build only the Q2REPRO client and its rerelease game-copy target.

Meson custom targets may write into build_subdir (here: baseq2/). Introspect the
actual output paths rather than asking Meson to infer a Ninja target from the
output basename.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import subprocess
import sys


def fail(message: str) -> None:
    raise SystemExit(f"ERROR: {message}")


def run(argv: list[str]) -> str:
    result = subprocess.run(
        argv, check=False, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )
    if result.returncode:
        fail(f"{' '.join(argv)} failed:\n{result.stdout}{result.stderr}")
    return result.stdout


def select_target_output(
    targets: list[dict], build_dir: pathlib.Path, target_name: str, expected_file: str
) -> str:
    matches = [target for target in targets if target.get("name") == target_name]
    if len(matches) != 1:
        fail(f"Meson introspection expected exactly one target {target_name!r}, found {len(matches)}")
    filenames = matches[0].get("filename")
    if not isinstance(filenames, list) or len(filenames) != 1 or not isinstance(filenames[0], str):
        fail(f"Meson target {target_name!r} does not expose one unambiguous output file")

    build_root = build_dir.resolve()
    output = pathlib.Path(filenames[0])
    if not output.is_absolute():
        output = build_root / output
    output = output.resolve()
    if output.name != expected_file:
        fail(f"Meson target {target_name!r} produced {output.name!r}, expected {expected_file!r}")
    try:
        relative = output.relative_to(build_root)
    except ValueError:
        fail(f"Meson target {target_name!r} escapes the isolated Q2REPRO build directory")
    if not relative.parts:
        fail(f"Meson target {target_name!r} resolved to the build directory itself")
    return relative.as_posix()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--meson", type=pathlib.Path, required=True,
                        help="Path to the pinned upstream meson.py entry point")
    parser.add_argument("--build-dir", type=pathlib.Path, required=True)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()

    meson = args.meson.resolve()
    build = args.build_dir.resolve()
    if not meson.is_file() or not (build / "build.ninja").is_file():
        fail("pinned Meson entry point or configured Ninja build directory is missing")
    if args.jobs < 1 or args.jobs > 64:
        fail("parallel job count must be between 1 and 64")

    raw = run([sys.executable, str(meson), "introspect", "--targets", str(build)])
    try:
        targets = json.loads(raw)
    except json.JSONDecodeError as error:
        fail(f"Meson introspection returned invalid JSON: {error}")
    if not isinstance(targets, list):
        fail("Meson introspection did not return a target list")

    selected = [
        select_target_output(targets, build, "q2repro", "libq2repro.so"),
        select_target_output(targets, build, "copy_game_dll", "game_arm64.so"),
    ]
    if len(set(selected)) != len(selected):
        fail("Q2REPRO client and rerelease game targets resolve to the same output")

    ninja = shutil.which("ninja")
    if not ninja:
        fail("Ninja is required to build the introspected Q2REPRO targets")

    print("Selected isolated Q2REPRO Ninja targets:")
    for target in selected:
        print(f"  {target}")
    subprocess.run(
        [ninja, "-C", str(build), "-j", str(args.jobs), *selected],
        check=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
