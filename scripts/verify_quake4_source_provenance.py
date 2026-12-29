#!/usr/bin/env python3
"""Verify a pinned openQ4 source checkout and its bounded Android patch worktree.

The pristine repository cache is the release provenance anchor. Android-specific
SDL3 and retained-menu input adaptations are applied only in a detached worktree.
This checker proves that the cache remains clean at the approved commit, the build
worktree differs only in the twenty-two reviewed Android input/SDL/display/dependency-pin files, and
the configured game source inventory is byte-identical to the pristine commit.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

SOURCE_SUFFIXES = {".cpp", ".c", ".cc", ".cxx", ".h", ".hpp", ".inl"}
EXPECTED_PATCHED_PATHS = {
    "src/sys/sdl3/sdl3_backend.cpp",
    "src/ui/RetainedUI.cpp",
    "src/framework/EventLoop.cpp",
    "src/framework/Session_menu.cpp",
    "src/framework/Session.h",
    "src/framework/Session_local.h",
    "subprojects/rmlui.wrap",
    "tools/tests/sdl3_strict_window.py",
    "tools/tests/sdl3_multidisplay_windowing.py",
    "content/baseoq4/pak0/guis/menu/settings/system.gui",
    "content/baseoq4/pak0/strings/brazilian_openq4.lang",
    "content/baseoq4/pak0/strings/czech_openq4.lang",
    "content/baseoq4/pak0/strings/english_openq4.lang",
    "content/baseoq4/pak0/strings/french_openq4.lang",
    "content/baseoq4/pak0/strings/german_openq4.lang",
    "content/baseoq4/pak0/strings/hungarian_openq4.lang",
    "content/baseoq4/pak0/strings/italian_openq4.lang",
    "content/baseoq4/pak0/strings/polish_openq4.lang",
    "content/baseoq4/pak0/strings/russian_openq4.lang",
    "content/baseoq4/pak0/strings/spanish_openq4.lang",
    "content/baseoq4/pak0/strings/turkish_openq4.lang",
    "content/baseoq4/pak0/strings/ukrainian_openq4.lang",
}
REQUIRED_LICENSES = (
    "src/game/LICENSE",
    "src/mpgame/LICENSE",
    "LICENSES/QUAKE-4-SDK-EULA.rtf",
    "LICENSING.md",
)


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise ValueError(f"git {' '.join(args)} failed in {root}: {detail}")
    return result.stdout.rstrip("\n")


def repository_root(path: Path, label: str) -> Path:
    if path.is_symlink():
        raise ValueError(f"{label} must not be a symlink: {path}")
    resolved = path.resolve(strict=True)
    if not resolved.is_dir():
        raise ValueError(f"{label} is not a directory: {resolved}")
    actual_root = Path(git(resolved, "rev-parse", "--show-toplevel")).resolve()
    if actual_root != resolved:
        raise ValueError(f"{label} must be the root of its Git checkout: {resolved}")
    return resolved


def status_entries(root: Path) -> dict[str, str]:
    output = git(root, "status", "--porcelain=v1", "--untracked-files=all")
    entries: dict[str, str] = {}
    for line in output.splitlines():
        if len(line) < 4:
            raise ValueError(f"unparseable Git status entry in {root}: {line!r}")
        status, name = line[:2], line[3:]
        if " -> " in name:
            raise ValueError(f"renamed paths are not allowed in the Quake 4 patch worktree: {name}")
        entries[name] = status
    return entries


def source_inventory(root: Path) -> dict[str, object]:
    files: list[dict[str, str]] = []
    digest = hashlib.sha256()
    for tree in ("src/game", "src/mpgame"):
        directory = root / tree
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError(f"missing or unsafe canonical game source directory: {directory}")
        for path in sorted(directory.rglob("*")):
            if path.is_symlink():
                raise ValueError(f"game source contains a symlink: {path}")
            if path.is_file() and path.suffix in SOURCE_SUFFIXES:
                relative = path.relative_to(root).as_posix()
                file_digest = hashlib.sha256(path.read_bytes()).hexdigest()
                files.append({"path": relative, "sha256": file_digest})
                digest.update(relative.encode("utf-8") + b"\0")
                digest.update(bytes.fromhex(file_digest))
    return {
        "files": sorted(files, key=lambda value: value["path"]),
        "fileCount": len(files),
        "sourceDigest": digest.hexdigest(),
    }


def require_commit(root: Path, expected: str, label: str) -> None:
    actual = git(root, "rev-parse", "--verify", "HEAD^{commit}").lower()
    if actual != expected:
        raise ValueError(f"{label} commit {actual} does not match pinned commit {expected}")


def verify(args: argparse.Namespace) -> None:
    expected = args.expected_project_commit.strip().lower()
    if len(expected) != 40 or any(ch not in "0123456789abcdef" for ch in expected):
        raise ValueError("expected project commit must be a full 40-character Git SHA")

    clean = repository_root(args.clean_source, "pristine openQ4 cache")
    build = repository_root(args.patched_source, "Android-patched openQ4 worktree")
    if clean == build:
        raise ValueError("pristine provenance cache and Android build worktree must be separate")
    require_commit(clean, expected, "pristine openQ4")
    require_commit(build, expected, "Android build worktree")

    clean_status = status_entries(clean)
    if clean_status:
        raise ValueError(
            "pristine openQ4 cache is not clean: "
            + ", ".join(sorted(f"{status} {name}" for name, status in clean_status.items()))
        )

    build_status = status_entries(build)
    if set(build_status) != EXPECTED_PATCHED_PATHS:
        unexpected = sorted(set(build_status) - EXPECTED_PATCHED_PATHS)
        missing = sorted(EXPECTED_PATCHED_PATHS - set(build_status))
        raise ValueError(
            "Android worktree changes do not match the reviewed Android source/dependency patch set; "
            f"unexpected={unexpected}, missing={missing}"
        )
    if any(status != " M" for status in build_status.values()):
        raise ValueError(f"Android worktree contains staged, added or untracked changes: {build_status}")

    clean_inventory = source_inventory(clean)
    build_inventory = source_inventory(build)
    if clean_inventory != build_inventory:
        raise ValueError("Android patch worktree changed src/game or src/mpgame source contents")

    for relative in REQUIRED_LICENSES:
        path = clean / relative
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"missing canonical game licensing in pristine source: {relative}")

    build_dir = args.build_dir.resolve(strict=True)
    try:
        build_dir.relative_to(build)
    except ValueError as exc:
        raise ValueError("Meson build directory is outside the Android source worktree") from exc
    snapshot_path = build_dir / "openq4_game_sources.json"
    try:
        configured = json.loads(snapshot_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"configured game source inventory is unreadable: {snapshot_path}") from exc

    actual_snapshot = source_inventory(build)
    actual_snapshot.update({
        "format": 1,
        "sourceRoot": build.as_posix(),
        "projectGitCommit": expected,
        "gameLibsGitCommit": expected,
        "projectGitDirty": True,
        "gameLibsGitDirty": True,
    })
    if configured != actual_snapshot:
        raise ValueError("configured in-tree game source inventory differs from the verified Android worktree")

    print(
        "PASS: pristine openQ4 commit and bounded Android patch worktree verified; "
        f"commit={expected}, patchedFiles={len(build_status)}, "
        f"gameSources={actual_snapshot['fileCount']} unchanged"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clean-source", required=True, type=Path)
    parser.add_argument("--patched-source", required=True, type=Path)
    parser.add_argument("--build-dir", required=True, type=Path)
    parser.add_argument("--expected-project-commit", required=True)
    args = parser.parse_args()
    try:
        verify(args)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
