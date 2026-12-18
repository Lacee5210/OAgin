#!/usr/bin/env python3
"""Build the exact default Android Q2REPRO outputs, excluding desktop variants."""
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


def validate_default_target_plan(
    targets: list[dict], source_dir: pathlib.Path
) -> list[str]:
    source_root = source_dir.resolve()
    root_targets = [
        target for target in targets
        if isinstance(target.get("defined_in"), str)
        and pathlib.Path(target["defined_in"]).resolve() == (source_root / "meson.build").resolve()
    ]
    expected = {"q2repro": True, "copy_game_dll": True}
    for name, expected_default in expected.items():
        matches = [target for target in root_targets if target.get("name") == name]
        if len(matches) != 1:
            fail(f"Meson introspection expected exactly one top-level target {name!r}, found {len(matches)}")
        actual_default = matches[0].get("build_by_default")
        if not isinstance(actual_default, bool) or actual_default is not expected_default:
            fail(
                f"Meson target {name!r} has build_by_default={actual_default!r}; "
                f"expected {expected_default!r}"
            )

    # Desktop-only targets must not exist in Android's root target graph.
    # Meson introspection still reported q2reproded as enabled despite the
    # earlier build_by_default=false patch, so enforce declaration absence.
    for name in ("q2reproded", "game_arm64"):
        if any(target.get("name") == name for target in root_targets):
            fail(f"Desktop-only Meson target {name!r} must be absent from the Android build graph")
    return list(expected)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--meson", type=pathlib.Path, required=True,
                        help="Path to the pinned upstream meson.py entry point")
    parser.add_argument("--source-dir", type=pathlib.Path, required=True)
    parser.add_argument("--build-dir", type=pathlib.Path, required=True)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()

    meson = args.meson.resolve()
    source = args.source_dir.resolve()
    build = args.build_dir.resolve()
    if not meson.is_file() or not (source / "meson.build").is_file() or not (build / "build.ninja").is_file():
        fail("pinned Meson entry point, Q2REPRO source or configured Ninja build is missing")
    if args.jobs < 1 or args.jobs > 64:
        fail("parallel job count must be between 1 and 64")

    raw = run([sys.executable, str(meson), "introspect", "--targets", str(build)])
    try:
        targets = json.loads(raw)
    except json.JSONDecodeError as error:
        fail(f"Meson introspection returned invalid JSON: {error}")
    if not isinstance(targets, list):
        fail("Meson introspection did not return a target list")

    selected = validate_default_target_plan(targets, source)
    print("Validated Q2REPRO default target plan:")
    for target in selected:
        print(f"  build: {target}")
    print("  excluded: q2reproded, game_arm64 (classic desktop game module)")

    ninja = shutil.which("ninja")
    if not ninja:
        fail("Ninja is required to build the isolated Q2REPRO targets")

    # Meson/Ninja's default graph now contains only q2repro and copy_game_dll
    # at the top level. Their dependencies (SDL-independent fallback libraries
    # and the rerelease-game C++ subproject) are built automatically.
    subprocess.run(
        [ninja, "-C", str(build), "-j", str(args.jobs)],
        check=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
