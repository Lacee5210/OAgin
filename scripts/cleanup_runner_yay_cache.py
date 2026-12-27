#!/usr/bin/env python3
"""Safely prune only stale AUR build products from the dedicated Linux runner cache."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

GIB = 1024 ** 3
MIN_AGE_SECONDS = 14 * 24 * 60 * 60

STALE_ARTIFACTS = {
    "android-studio": (
        "android-studio-quail4-linux.tar.gz",
        "android-studio-2026.1.2.11-1-x86_64.pkg.tar.zst",
        "android-studio-2026.1.4.7-1-x86_64.pkg.tar.zst",
        "android-studio-quail2-patch1-linux.tar.gz",
    ),
    "lmstudio-bin": (
        "LM-Studio-0.4.24-1-x64.AppImage",
        "LM-Studio-0.4.20-1-x64.AppImage",
        "LM-Studio-0.4.19-2-x64.AppImage",
        "lmstudio-bin-0.4.20-1-x86_64.pkg.tar.zst",
        "lmstudio-bin-0.4.19-2-x86_64.pkg.tar.zst",
        "lmstudio-bin-0.4.24-1-x86_64.pkg.tar.zst",
    ),
    "visual-studio-code-electron-bin": (
        "visual-studio-code-electron-1.125.0-x86_64.rpm",
        "visual-studio-code-electron-1.130.0-x86_64.rpm",
        "visual-studio-code-electron-1.128.0-x86_64.rpm",
        "visual-studio-code-electron-1.137.0-x86_64.rpm",
        "visual-studio-code-electron-bin-1.137.0-1-x86_64.pkg.tar.zst",
        "visual-studio-code-electron-bin-1.130.0-1-x86_64.pkg.tar.zst",
    ),
}

EXPECTED_INSTALLED = {
    "android-studio": "2026.2.2.11-1",
    "lmstudio-bin": "0.4.30-2",
    "visual-studio-code-electron-bin": "1.149.0-1",
}

# Keep the current installed VS Code package archive even though the current
# PKGBUILD lists the upstream RPM as source rather than this yay package tarball.
PRESERVED_ARTIFACTS = {
    "visual-studio-code-electron-bin": (
        "visual-studio-code-electron-bin-1.149.0-1-x86_64.pkg.tar.zst",
    ),
}

def run(args: list[str], *, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=cwd, text=True, capture_output=True, check=False)

def safe_child(root: Path, candidate: Path) -> bool:
    root_real = root.resolve(strict=True)
    if candidate.is_symlink():
        return False
    candidate_real = candidate.resolve(strict=False)
    return candidate_real != root_real and root_real in candidate_real.parents

def metadata_references(name: str, *metadata: str) -> bool:
    return any(name in text for text in metadata)

def parse_recipe_version(text: str) -> str | None:
    version = re.search(r"(?m)^pkgver\s*=\s*['\"]?([^'\"\s#]+)", text)
    release = re.search(r"(?m)^pkgrel\s*=\s*['\"]?([^'\"\s#]+)", text)
    if not version or not release:
        return None
    return f"{version.group(1)}-{release.group(1)}"

def require_idle_package_tools() -> None:
    for process in ("yay", "makepkg", "pacman", "cmake", "ninja"):
        result = run(["pgrep", "-x", process])
        if result.returncode == 0:
            raise RuntimeError(f"active {process} process detected; refusing AUR cache cleanup")
        if result.returncode not in (1,):
            raise RuntimeError(f"could not check for active {process} process: {result.stderr.strip()}")

def untracked_item_is_approved(name: str, package_artifacts: tuple[str, ...], metadata: tuple[str, str]) -> bool:
    # yay keeps downloaded/extracted source under src/ as untracked cache data.
    # Preserve all of it except the one explicitly selected generated build subtree.
    if name.startswith("src/"):
        return True
    basename = Path(name).name
    return name in package_artifacts or any(basename in text for text in metadata)


def package_repo(
    cache_root: Path,
    package: str,
    package_artifacts: tuple[str, ...] = (),
) -> tuple[Path, str, str]:
    root = cache_root / package
    if root.is_symlink() or not root.is_dir():
        raise RuntimeError(f"expected regular AUR package cache is absent or symlinked: {root}")
    root = root.resolve(strict=True)
    if not safe_child(cache_root, root):
        raise RuntimeError(f"AUR package cache escapes the approved root: {root}")
    top = run(["git", "-C", str(root), "rev-parse", "--show-toplevel"])
    remote = run(["git", "-C", str(root), "remote", "get-url", "origin"])
    tracked = run(["git", "-C", str(root), "status", "--porcelain=v1", "--untracked-files=no"])
    others = run(["git", "-C", str(root), "-c", "core.quotePath=false", "ls-files", "--others", "--exclude-standard"])
    if top.returncode or Path(top.stdout.strip()).resolve() != root:
        raise RuntimeError(f"AUR cache is not its own Git root: {root}")
    if remote.returncode or "aur.archlinux.org" not in remote.stdout.lower() or package not in remote.stdout.lower():
        raise RuntimeError(f"unexpected AUR Git remote for {package}: {remote.stdout.strip()}")
    if tracked.returncode or tracked.stdout.strip():
        raise RuntimeError(f"AUR recipe checkout has modified tracked files; preserving {root}: {tracked.stdout.strip()}")
    pkgbuild = root / "PKGBUILD"
    srcinfo = root / ".SRCINFO"
    if pkgbuild.is_symlink() or srcinfo.is_symlink() or not pkgbuild.is_file() or not srcinfo.is_file():
        raise RuntimeError(f"missing or unsafe PKGBUILD/.SRCINFO for {package}")
    pkgbuild_text = pkgbuild.read_text(encoding="utf-8")
    srcinfo_text = srcinfo.read_text(encoding="utf-8")
    metadata = (pkgbuild_text, srcinfo_text)
    if others.returncode:
        raise RuntimeError(f"could not enumerate untracked AUR cache files for {package}: {others.stderr.strip()}")
    unexpected = [
        name for name in others.stdout.splitlines()
        if not untracked_item_is_approved(name, package_artifacts, metadata)
    ]
    if unexpected:
        raise RuntimeError(f"unexpected untracked files in AUR cache {root}; preserving it: " + ", ".join(unexpected[:8]))
    return root, pkgbuild_text, srcinfo_text

def installed_version(package: str) -> str | None:
    result = run(["pacman", "-Q", package])
    if result.returncode:
        return None
    fields = result.stdout.strip().split()
    if len(fields) != 2 or fields[0] != package:
        raise RuntimeError(f"unexpected pacman query response for {package}: {result.stdout.strip()}")
    return fields[1]

def remove_file(root: Path, name: str, metadata: tuple[str, str], now: float, apply: bool) -> int:
    candidate = root / name
    if not candidate.exists():
        return 0
    if candidate.is_symlink() or not candidate.is_file() or not safe_child(root, candidate):
        raise RuntimeError(f"refusing unsafe stale-artifact candidate: {candidate}")
    if metadata_references(name, *metadata):
        print(f"KEEP metadata still references {candidate}")
        return 0
    age = now - candidate.stat().st_mtime
    if age < MIN_AGE_SECONDS:
        print(f"KEEP recent cache file ({age / 86400:.1f} days old): {candidate}")
        return 0
    size = candidate.stat().st_size
    action = "REMOVE" if apply else "WOULD REMOVE"
    print(f"{action} stale package artifact: {candidate} ({size / (1024 ** 2):.1f} MiB)")
    if apply:
        candidate.unlink()
    return size if apply else 0

def clean_orca_build(cache_root: Path, now: float, apply: bool) -> int:
    package = "orca-slicer"
    query = run(["pacman", "-Qq"])
    if query.returncode:
        raise RuntimeError("could not enumerate installed pacman packages; preserving OrcaSlicer AUR cache")
    similar = [item for item in query.stdout.splitlines() if re.search(r"orca|slicer", item, re.I)]
    if similar:
        print(f"KEEP OrcaSlicer cache because a related package is installed: {', '.join(similar)}")
        return 0

    root, pkgbuild, srcinfo = package_repo(cache_root, package, ("OrcaSlicer-v2.4.2.tar.gz",))
    recipe_version = parse_recipe_version(pkgbuild)
    if recipe_version != "2.5.3-1" or "OrcaSlicer-v2.5.3.tar.gz" not in srcinfo:
        print("KEEP OrcaSlicer cache because current AUR recipe identity differs from the inspected 2.5.3 source.")
        return 0

    source = root / "src/OrcaSlicer-2.5.3"
    target = source / "deps/build"
    if not source.is_dir() or source.is_symlink() or not target.is_dir() or not safe_child(root, target):
        print("KEEP OrcaSlicer dependencies: expected generated deps/build directory is absent or unsafe.")
        return 0
    relative = target.relative_to(root).as_posix()
    tracked = run(["git", "-C", str(root), "ls-files", "--", relative])
    if tracked.returncode or tracked.stdout.strip() or not relative.startswith("src/"):
        print("KEEP OrcaSlicer deps/build because Git does not prove it is an untracked source-cache path.")
        return 0
    age = now - target.stat().st_mtime
    if age < MIN_AGE_SECONDS:
        print(f"KEEP OrcaSlicer deps/build because it was modified recently ({age / 86400:.1f} days).")
        return 0
    size = int(run(["du", "-s", "-B1", "--", str(target)]).stdout.split()[0])
    action = "REMOVE" if apply else "WOULD REMOVE"
    print(f"{action} uninstalled OrcaSlicer generated dependency build: {target} ({size / GIB:.2f} GiB)")
    if apply:
        shutil.rmtree(target)
    # The obsolete 2.4.2 source archive is retained: only remove it when the
    # recipe metadata no longer references it and its age/path checks pass.
    obsolete = remove_file(root, "OrcaSlicer-v2.4.2.tar.gz", (pkgbuild, srcinfo), now, apply)
    return (size if apply else 0) + obsolete

def cleanup(home: Path, apply: bool) -> int:
    expected_home = Path.home().resolve(strict=True)
    home = home.resolve(strict=True)
    if home != expected_home:
        raise RuntimeError(f"refusing unexpected home directory: {home}")
    cache_root = home / ".cache/yay"
    if cache_root.is_symlink() or not cache_root.is_dir():
        print(f"No regular yay cache directory exists: {cache_root}")
        return 0
    cache_root = cache_root.resolve(strict=True)

    require_idle_package_tools()
    now = time.time()
    removed = 0

    removed += clean_orca_build(cache_root, now, apply)

    for package, candidates in STALE_ARTIFACTS.items():
        expected = EXPECTED_INSTALLED[package]
        installed = installed_version(package)
        if installed != expected:
            print(f"KEEP {package}: installed version {installed or 'not installed'} does not match expected current version {expected}.")
            continue
        root, pkgbuild, srcinfo = package_repo(
            cache_root, package, candidates + PRESERVED_ARTIFACTS.get(package, ())
        )
        recipe_version = parse_recipe_version(pkgbuild)
        if recipe_version != expected:
            print(f"KEEP {package}: PKGBUILD version {recipe_version!r} does not match installed {installed}.")
            continue
        for filename in candidates:
            removed += remove_file(root, filename, (pkgbuild, srcinfo), now, apply)

    print(f"Total reclaimed: {removed / GIB:.2f} GiB" if apply else "Dry-run only; no AUR cache files were removed.")
    return removed

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home())
    parser.add_argument("--apply", action="store_true", help="actually remove only verified stale files")
    args = parser.parse_args()
    try:
        reclaimed = cleanup(args.home, args.apply)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"Verified AUR cache cleanup complete; reclaimed {reclaimed / GIB:.2f} GiB.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
