#!/usr/bin/env python3
"""Create the corresponding-source archive for the standalone RTCW Engine Core."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = ROOT / ".cache/rtcw/3drtcw"
RTCW_COMMIT = "a96888bbd3c1ac42e7300d2526c4f71194371ed2"
IORTCW_COMMIT = "438e7d413b5f7277187c35b032eb0ef9093ae778"
SDL_COMMIT = "0aef2c3612294b8ed4fb9626b8426f4c9c835c6d"
GL4ES_COMMIT = "a025615bc79ac43ec911dced8fe5b8eb45a0b72d"
REQUIRED_LICENSES = (
    "3DRTCW-GPL-3.0.txt", "3DRTCW-NOTICE.txt", "iortcw-COPYING.txt",
    "SDL-LICENSE.txt", "GL4ES-LICENSE.txt",
)


def fail(message: str) -> "NoReturn":
    raise SystemExit("ERROR: " + message)


def git_head(path: Path) -> str:
    result = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "HEAD"],
        check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    return result.stdout.strip()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_sources() -> None:
    expected = (
        (SOURCE_ROOT, RTCW_COMMIT),
        (SOURCE_ROOT / "engine/iortcw", IORTCW_COMMIT),
        (SOURCE_ROOT / "engine/SDL", SDL_COMMIT),
        (SOURCE_ROOT / "engine/gl4es", GL4ES_COMMIT),
    )
    for path, commit in expected:
        if not path.is_dir() or git_head(path) != commit:
            fail(f"RTCW corresponding source is not at its pinned revision: {path}")
    cmake = (SOURCE_ROOT / "app/app/jni/CMakeLists.txt").read_text(encoding="utf-8")
    sys_main = (SOURCE_ROOT / "engine/iortcw/SP/code/sys/sys_main.c").read_text(encoding="utf-8")
    vm = (SOURCE_ROOT / "engine/iortcw/SP/code/qcommon/vm.c").read_text(encoding="utf-8")
    for marker, text in (
        ("OAGIN_RTCW_TARGET_NAMES", cmake),
        ("OAGIN_RTCW_PRIVATE_PATHS", sys_main),
        ("OAGIN_RTCW_CORE_DIRECTORY", sys_main),
        ("OAGIN_RTCW_NATIVE_MODULE_NAMES", vm),
    ):
        if marker not in text:
            fail(f"RTCW corresponding source is missing the OAgin patch: {marker}")


def copy_tree(source: Path, destination: Path) -> None:
    if not source.is_dir() or source.is_symlink():
        fail(f"RTCW source directory is missing or unsafe: {source}")
    source_root = source.resolve(strict=True)
    # The pinned SDL2 snapshot contains two legacy Android Ant-project symlinks.
    # Dereference only targets that remain inside the selected upstream source tree.
    for current, directories, files in os.walk(source, followlinks=False):
        for name in directories + files:
            candidate = Path(current) / name
            if not candidate.is_symlink():
                continue
            target = candidate.resolve(strict=True)
            if source_root not in target.parents and target != source_root:
                fail(f"RTCW source symlink escapes its upstream tree: {candidate} -> {target}")
            if target.is_dir() and (target == source_root or target in candidate.parents):
                fail(f"RTCW source symlink would create a directory cycle: {candidate} -> {target}")
            if not target.is_file() and not target.is_dir():
                fail(f"RTCW source symlink has an unsupported target: {candidate}")
        # Do not scan Git object databases or generated caches; they are excluded below.
        directories[:] = [name for name in directories if name not in {".git", ".gradle", "__pycache__"}]
    shutil.copytree(
        source, destination, symlinks=False,
        ignore=shutil.ignore_patterns(
            ".git", ".gradle", "__pycache__", "*.pyc",
            "*.dll", "*.a", "*.so", "*.dylib", "*.exe", "*.pk3", "*.pak",
            "*.obj", "*.o", "*.lib", "*.pdb",
        ),
    )
    for path in destination.rglob("*"):
        if path.is_symlink():
            fail(f"RTCW corresponding source still contains a symlink: {path}")


def copy_file(source: Path, destination: Path) -> None:
    if not source.is_file() or source.is_symlink():
        fail(f"RTCW corresponding source file is missing or unsafe: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def validate_archive_path(name: str) -> None:
    normalized = name[:-1] if name.endswith("/") else name
    parts = normalized.split("/")
    if (not normalized or normalized.startswith("/") or "\\" in normalized
            or any(part in ("", ".", "..") for part in parts) or len(normalized) > 240):
        fail(f"Unsafe RTCW source archive path: {name!r}")


def write_ustar(archive_path: Path, source_root: Path) -> None:
    with tarfile.open(archive_path, "w:gz", format=tarfile.USTAR_FORMAT) as archive:
        for source in sorted(source_root.rglob("*"), key=lambda item: item.as_posix()):
            relative = source.relative_to(source_root).as_posix()
            validate_archive_path(relative)
            if source.is_symlink() or not (source.is_file() or source.is_dir()):
                fail(f"Unsupported RTCW source archive entry: {source}")
            info = archive.gettarinfo(str(source), arcname="rtcw-source/" + relative)
            if not (info.isfile() or info.isdir()):
                fail(f"Unsupported RTCW source archive member: {relative}")
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            info.mtime = 0
            info.pax_headers = {}
            if info.isfile():
                with source.open("rb") as stream:
                    archive.addfile(info, stream)
            else:
                archive.addfile(info)

    seen: set[str] = set()
    with tarfile.open(archive_path, "r:gz") as archive:
        members = archive.getmembers()
        if not members:
            fail("RTCW source archive is empty.")
        for member in members:
            validate_archive_path(member.name)
            if member.name in seen:
                fail(f"RTCW source archive contains a duplicate path: {member.name}")
            seen.add(member.name)
            if member.pax_headers or not (member.isfile() or member.isdir()):
                fail(f"RTCW source archive is not strict POSIX USTAR: {member.name}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-number", type=int, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.build_number <= 0:
        fail("RTCW source archive build number must be positive.")
    validate_sources()

    licenses = ROOT / "rtcw-runtime/src/main/assets/rtcw/licenses"
    for name in REQUIRED_LICENSES:
        if not (licenses / name).is_file() or (licenses / name).is_symlink():
            fail(f"RTCW source bundle is missing the upstream license/notice {name}")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    archive_name = f"OAgin-RTCW-Source-{args.build_number}.tar.gz"
    archive_path = args.output_dir / archive_name
    with tempfile.TemporaryDirectory(prefix=".rtcw-source-stage-", dir=args.output_dir) as temporary:
        stage = Path(temporary) / "rtcw-source"
        upstream = stage / "upstream/3drtcw"
        # Include the complete pinned reference project and all nested engine sources,
        # while pruning VCS metadata, generated output and prebuilt binary dependencies.
        copy_tree(SOURCE_ROOT, upstream)

        app_sources = stage / "oagin"
        for relative in (
            "scripts/build_rtcw_android_arm64.sh",
            "scripts/bootstrap_rtcw_android_dependencies.sh",
            "scripts/package_rtcw_core.py",
            "scripts/package_rtcw_source_bundle.py",
            "tools/prepare_rtcw_android.py",
            "tools/verify_rtcw_native.py",
            "tools/relocate_sdl_java_package.py",
            "rtcw-runtime/build.gradle",
            "rtcw-runtime/src/main/jni/CMakeLists.txt",
            "rtcw-runtime/src/main/AndroidManifest.xml",
            "rtcw-runtime/src/main/assets/rtcw/oagin-rtcw-runtime.json",
            "docs/RTCW_ANDROID_PORT_ANALYSIS.md",
            "tests/test_rtcw_core_integration.py",
        ):
            copy_file(ROOT / relative, app_sources / relative)

        copy_tree(ROOT / "rtcw-runtime/src/main/java", app_sources / "rtcw-runtime/src/main/java")
        copy_tree(ROOT / "app/src/main/java/com/oagin/app/engine/rtcw",
                  app_sources / "app/src/main/java/com/oagin/app/engine/rtcw")
        copy_tree(ROOT / "app/src/test/java/com/oagin/app/engine/rtcw",
                  app_sources / "app/src/test/java/com/oagin/app/engine/rtcw")
        copy_tree(ROOT / "rtcw-runtime/src/test/java/com/oagin/rtcw",
                  app_sources / "rtcw-runtime/src/test/java/com/oagin/rtcw")

        for name in REQUIRED_LICENSES:
            copy_file(licenses / name, stage / "licenses" / name)

        forbidden_suffixes = {
            ".dll", ".a", ".so", ".exe", ".pk3", ".pak", ".obj", ".o", ".lib", ".pdb"
        }
        forbidden_files = [
            path.relative_to(stage).as_posix()
            for path in stage.rglob("*")
            if path.is_file() and path.suffix.lower() in forbidden_suffixes
        ]
        if forbidden_files:
            fail("RTCW corresponding-source archive contains compiled binaries or game data: "
                 + ", ".join(forbidden_files[:20]))

        provenance = {
            "schemaVersion": 1,
            "engineId": "rtcw",
            "oaginRepositoryCommit": git_head(ROOT),
            "upstreamCommits": {
                "3drtcw": RTCW_COMMIT,
                "iortcw": IORTCW_COMMIT,
                "SDL2": SDL_COMMIT,
                "GL4ES": GL4ES_COMMIT,
            },
            "appliedOaginPatches": [
                "unique RTCW SDL/GL4ES/engine/module SONAMEs",
                "isolated SDL Java and JNI namespace",
                "private application game-data paths",
                "load native game modules from the installed Core directory",
            ],
            "binaryPayloadIncluded": False,
            "commercialGameDataIncluded": False,
            "generatedFromBuild": args.build_number,
        }
        (stage / "source-manifest.json").write_text(
            json.dumps(provenance, indent=2) + "\n", encoding="utf-8"
        )
        write_ustar(archive_path, stage)

    digest = sha256_file(archive_path)
    (args.output_dir / (archive_name + ".sha256")).write_text(
        f"{digest}  {archive_name}\n", encoding="ascii"
    )
    print(f"PASS: built the pinned RTCW GPL corresponding-source archive ({archive_path.stat().st_size} bytes).")
    print("PASS: OAgin Core/SDL/VM patches, source pins and five upstream notices included; no game data or binaries.")
    print("SHA-256: " + digest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
