#!/usr/bin/env python3
"""Free package-only source staging space without touching engine build caches."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess

# Temporary inputs consumed before APK assembly. This is intentionally a small
# allowlist. Never add SDK/NDK, Gradle dependency caches, per-engine build caches,
# tracked OpenJK source, or verified native runtime payload directories here.
PACKAGE_ONLY_SCRATCH = (
    Path("third_party/GZDoom-Android-2026"),
    Path(".cache/openjk"),
    Path("previous-engine-runtimes"),
)
GIB = 1024 ** 3


def fail(message: str) -> "NoReturn":
    raise SystemExit(f"ERROR: {message}")


def repository_root(path: Path) -> Path:
    try:
        top = subprocess.check_output(
            ["git", "-C", str(path), "rev-parse", "--show-toplevel"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        fail(f"not a Git checkout: {path}")
    root = Path(top).resolve()
    if root != path.resolve():
        fail(f"cleanup root must be the repository root ({root}), not {path}")
    for required in (
        "settings.gradle",
        "app/build.gradle",
        ".github/workflows/android-arm64-package-verified.yml",
    ):
        if not (root / required).is_file():
            fail(f"required OAgin package marker is missing: {required}")
    return root


def tracked_entries(root: Path, relative: Path) -> list[str]:
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "--", relative.as_posix()],
        check=True,
        text=True,
        capture_output=True,
    )
    return [line for line in result.stdout.splitlines() if line]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--minimum-free-gib", type=float, default=4.0)
    args = parser.parse_args()
    if args.minimum_free_gib < 0:
        fail("--minimum-free-gib must be non-negative")

    root = repository_root(args.root.resolve())
    initial_free = shutil.disk_usage(root).free
    print(f"Packaging filesystem before scratch cleanup: {initial_free / GIB:.2f} GiB free")

    removed: list[str] = []
    for relative in PACKAGE_ONLY_SCRATCH:
        target = root / relative
        if target.is_symlink():
            fail(f"refusing to remove symlinked package scratch path: {relative}")
        resolved = target.resolve()
        if resolved != root and root not in resolved.parents:
            fail(f"package scratch path escapes repository root: {relative}")
        if not target.exists():
            continue

        try:
            measured = subprocess.run(
                ["du", "-s", "-B1", "--", str(target)],
                check=True, text=True, capture_output=True,
            )
            size_bytes = int(measured.stdout.split()[0])
        except (OSError, subprocess.CalledProcessError, ValueError, IndexError):
            fail(f"could not measure package scratch safely before removal: {relative}")
        print(f"Allowlisted package scratch size: {relative} = {size_bytes / (1024 ** 2):.1f} MiB")

        tracked = tracked_entries(root, relative)
        if tracked:
            fail(
                f"refusing to delete tracked files from package scratch path {relative}: "
                + ", ".join(tracked[:5])
            )
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()
        removed.append(relative.as_posix())
        print(f"Removed package-only scratch: {relative}")

    free = shutil.disk_usage(root).free
    print(f"Packaging filesystem after scratch cleanup: {free / GIB:.2f} GiB free")
    print(
        "Preserved: Android SDK/NDK, Gradle dependency caches, tracked OpenJK source, "
        "all per-engine CMake/Ninja build caches, and verified native .so payloads."
    )
    print("Removed package-only scratch paths: " + (", ".join(removed) if removed else "none"))

    required = int(args.minimum_free_gib * GIB)
    if free < required:
        fail(
            f"only {free / GIB:.2f} GiB is free after safe package cleanup; "
            f"at least {args.minimum_free_gib:.2f} GiB is required before Gradle packaging"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
