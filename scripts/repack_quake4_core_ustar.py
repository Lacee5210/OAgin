#!/usr/bin/env python3
"""Verify and repackage the existing Quake 4 Core as strict POSIX USTAR; never builds an engine."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import posixpath
import shutil
import tempfile
import tarfile
import urllib.request
from pathlib import Path, PurePosixPath

API = "https://api.github.com/repos"
NATIVE = "quake4-runtime/src/main/jniLibs/arm64-v8a"
ASSETS = "quake4-runtime/src/main/assets"
JAVA = "quake4-runtime/src/main/java/com/oagin/quake4/sdl"
MANIFEST = ASSETS + "/quake4/oagin-quake4-runtime.json"
LIBS = {"libOQ4Cxx.so", "libSDL3.so", "libquake4.so", "librenderer-gles_arm64.so",
        "libgame-sp_arm64.so", "libgame-mp_arm64.so", "libOQ4OpenAL.so"}
ROOTS = (NATIVE, ASSETS + "/baseoq4", ASSETS + "/openq4-package-manifest.txt",
         ASSETS + "/openq4-package-version.txt", ASSETS + "/quake4", JAVA)
MAX_ENTRIES = 100_000
MAX_BYTES = 4 * 1024**3


def fail(message: str) -> None:
    raise ValueError(message)


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_path(value: str) -> str:
    if not value or value.startswith("/") or value.startswith("\\") or "\\" in value:
        fail(f"unsafe archive path: {value!r}")
    value = value.rstrip("/")
    parts = value.split("/")
    if not value or any(p in ("", ".", "..") for p in parts):
        fail(f"unsafe archive path: {value!r}")
    if not any(value == r or value.startswith(r + "/") or r.startswith(value + "/") for r in ROOTS):
        fail(f"unexpected path in Quake 4 Core archive: {value!r}")
    return value


def link_target(name: str, target: str, hard: bool) -> str:
    if not target or target.startswith("/") or "\\" in target:
        fail(f"unsafe link target: {name} -> {target}")
    resolved = posixpath.normpath(target if hard else posixpath.join(posixpath.dirname(name), target))
    if resolved in ("", ".", "..") or resolved.startswith("../"):
        fail(f"link target escapes the Core: {name} -> {target}")
    return safe_path(resolved)


def extract_source(archive: Path, root: Path) -> int:
    root.mkdir(parents=True, exist_ok=True)
    files: set[str] = set()
    dirs: set[str] = set()
    links: list[tuple[str, str, int]] = []
    total, count = 0, 0
    with tarfile.open(archive, "r:gz") as tar:
        for item in tar:
            count += 1
            if count > MAX_ENTRIES:
                fail("too many entries in the source Core archive")
            name = safe_path(item.name)
            path = root.joinpath(*PurePosixPath(name).parts)
            if item.isdir():
                if name in files:
                    fail(f"path is both file and directory: {name}")
                dirs.add(name)
                path.mkdir(parents=True, exist_ok=True)
            elif item.isfile():
                if name in files or name in dirs or path.exists():
                    fail(f"duplicate archive path: {name}")
                if item.size < 0 or total + item.size > MAX_BYTES:
                    fail("source archive exceeds the extraction-size limit")
                path.parent.mkdir(parents=True, exist_ok=True)
                source = tar.extractfile(item)
                if source is None:
                    fail(f"could not read archive member: {name}")
                with source, path.open("wb") as target:
                    shutil.copyfileobj(source, target, 1024 * 1024)
                os.chmod(path, item.mode & 0o777)
                files.add(name)
                total += item.size
            elif item.issym() or item.islnk():
                resolved_link = link_target(name, item.linkname, item.islnk())
                if name in files or name in dirs or path.exists():
                    source = root.joinpath(*PurePosixPath(resolved_link).parts)
                    # GNU tar can emit an additional hardlink record for a path
                    # already present as a regular file. Ignore it only if the
                    # verified internal target has exactly the same bytes.
                    if (
                        name in files
                        and path.is_file()
                        and not path.is_symlink()
                        and source.is_file()
                        and not source.is_symlink()
                        and digest(path) == digest(source)
                    ):
                        continue
                    fail(
                        f"duplicate link path with non-identical or unsafe target: {name}; "
                        f"type={item.type!r}; linkname={item.linkname!r}"
                    )
                links.append((name, resolved_link, item.mode & 0o777))
            else:
                fail(f"unsupported source TAR entry type {item.type!r}: {item.name}")
    # Android rejects links. Only internal links to regular files are materialized.
    for name, target, mode in links:
        source = root.joinpath(*PurePosixPath(target).parts)
        destination = root.joinpath(*PurePosixPath(name).parts)
        if source.is_symlink() or not source.is_file() or destination.exists():
            fail(f"link is not a unique internal regular file: {name} -> {target}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        os.chmod(destination, mode or 0o644)
        total += destination.stat().st_size
        if total > MAX_BYTES:
            fail("materialized Core links exceed the extraction-size limit")
        files.add(name)
    return count


def verify_core(root: Path) -> None:
    path = root / MANIFEST
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        fail("Quake 4 provenance manifest is not a JSON object")
    if manifest.get("nativeBuildCompleted") is not True:
        fail("Quake 4 native build is not marked complete")
    if manifest.get("nativeBuildAbi") != "arm64-v8a" or manifest.get("native16kAligned") is not True:
        fail("Quake 4 manifest does not attest ARM64/16 KB compatibility")
    if manifest.get("commercialGameDataBundled") is not False:
        fail("Quake 4 Core must not contain commercial retail game data")
    if manifest.get("sdlJavaPackage") != "com.oagin.quake4.sdl" or manifest.get("sdlNativeJniPrefix") != "com_oagin_quake4_sdl":
        fail("Quake 4 SDL3 Java/JNI namespace is incorrect")

    libdir = root / NATIVE
    libs = sorted(p for p in libdir.glob("*.so") if p.is_file() and not p.is_symlink())
    if {p.name for p in libs} != LIBS:
        fail("Quake 4 Core must contain the exact seven native libraries")
    hashes = manifest.get("nativeLibrarySha256")
    if not isinstance(hashes, dict) or set(hashes) != LIBS:
        fail("Quake 4 native-library hash inventory is incomplete")
    if set(manifest.get("nativeLibrariesExpected", [])) != LIBS or set(manifest.get("nativeLibrariesPackaged", [])) != LIBS:
        fail("Quake 4 native-library manifest inventory is incorrect")
    for lib in libs:
        if digest(lib) != hashes[lib.name]:
            fail(f"Quake 4 native-library SHA-256 mismatch: {lib.name}")

    asset_root = root / ASSETS
    asset_hashes = manifest.get("engineAssetSha256")
    if not isinstance(asset_hashes, dict) or set(manifest.get("engineAssets", [])) != set(asset_hashes):
        fail("Quake 4 support-asset hash inventory is incomplete")
    for name, expected in asset_hashes.items():
        relative = safe_asset_path(name)
        file = asset_root.joinpath(*PurePosixPath(relative).parts)
        if file.is_symlink() or not file.is_file() or digest(file) != expected:
            fail(f"Quake 4 support-asset verification failed: {name}")
    for name in ("baseoq4/mod.json", "baseoq4/pak0.pk4", "baseoq4/pak1.pk4", "baseoq4/pak2.pk4",
                 "openq4-package-manifest.txt", "openq4-package-version.txt", "quake4/LICENSE",
                 "quake4/LICENSING.md", "quake4/CONTRIBUTORS.md"):
        file = asset_root / name
        if file.is_symlink() or not file.is_file():
            fail(f"required Quake 4 support file is missing: {name}")
    version = (asset_root / "openq4-package-version.txt").read_text(encoding="ascii").strip()
    if version != manifest.get("overlayPackageVersion"):
        fail("Quake 4 overlay version marker differs from its manifest")

    java_root = root / JAVA
    java_files = sorted(java_root.rglob("*.java"))
    if not java_files:
        fail("Quake 4 relocated SDL3 Java files are missing")
    java_hash = hashlib.sha256()
    for item in java_files:
        if item.is_symlink() or not item.is_file():
            fail(f"invalid Quake 4 SDL3 Java source: {item}")
        content = item.read_text(encoding="utf-8")
        if "org.libsdl.app" in content:
            fail(f"conflicting SDL package reference in {item.name}")
        java_hash.update(item.relative_to(java_root).as_posix().encode("utf-8") + b"\0")
        java_hash.update(item.read_bytes() + b"\0")
    if not any("package com.oagin.quake4.sdl;" in p.read_text(encoding="utf-8") for p in java_files):
        fail("Quake 4 SDL3 Java package declaration is missing")
    if java_hash.hexdigest() != manifest.get("sdlJavaSourceSha256"):
        fail("Quake 4 SDL3 Java source hash mismatch")


def safe_asset_path(name: str) -> str:
    if not isinstance(name, str) or name.startswith("/") or "\\" in name:
        fail(f"unsafe support-asset path: {name!r}")
    if not name or any(p in ("", ".", "..") for p in name.split("/")):
        fail(f"unsafe support-asset path: {name!r}")
    return name


def write_ustar(root: Path, output: Path) -> int:
    output.parent.mkdir(parents=True, exist_ok=True)
    entries = sorted(root.rglob("*"), key=lambda p: p.relative_to(root).as_posix())
    with tarfile.open(output, "w:gz", format=tarfile.USTAR_FORMAT) as tar:
        for path in entries:
            if path.is_symlink():
                fail(f"refusing symlink in USTAR output: {path}")
            name = path.relative_to(root).as_posix()
            info = tar.gettarinfo(str(path), arcname=name)
            if not (info.isfile() or info.isdir()):
                fail(f"unsupported output entry type: {name}")
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            info.mtime = 0
            info.mode = 0o755 if info.isdir() else 0o644
            info.pax_headers = {}
            if info.isfile():
                with path.open("rb") as stream:
                    tar.addfile(info, stream)
            else:
                tar.addfile(info)
    verify_ustar(output)
    return len(entries)


def octal(field: bytes) -> int:
    value = field.rstrip(b"\0 ").lstrip(b" ")
    if not value:
        return 0
    if any(c < 48 or c > 55 for c in value):
        fail("invalid octal field in USTAR header")
    return int(value, 8)


def verify_ustar(archive: Path) -> int:
    count = 0
    with gzip.open(archive, "rb") as stream:
        while True:
            header = stream.read(512)
            if not header:
                break
            if len(header) != 512:
                fail("truncated USTAR header")
            if header == b"\0" * 512:
                break
            if header[156:157] not in (b"\0", b"0", b"5"):
                fail(f"unsupported TAR type flag in output: {header[156:157]!r}")
            if header[257:263] != b"ustar\0" or header[263:265] != b"00":
                fail("output header is not POSIX USTAR")
            if octal(header[148:156]) != sum(header[:148]) + 8 * 32 + sum(header[156:]):
                fail("invalid USTAR header checksum")
            size = octal(header[124:136])
            if header[156:157] == b"5" and size != 0:
                fail("directory TAR entry has non-zero data")
            remaining = size + ((512 - size % 512) % 512)
            while remaining:
                chunk = stream.read(min(1024 * 1024, remaining))
                if not chunk:
                    fail("truncated USTAR file data")
                remaining -= len(chunk)
            count += 1
            if count > MAX_ENTRIES:
                fail("too many USTAR entries")
    if count == 0:
        fail("empty USTAR archive")
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar:
            if member.pax_headers or not (member.isfile() or member.isdir()):
                fail(f"non-regular USTAR entry: {member.name}")
    return count


def download(url: str, destination: Path, size: int | None = None) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "OAgin-Quake4-Core-Repacker"})
    written = 0
    with urllib.request.urlopen(request, timeout=180) as response, destination.open("wb") as output:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            output.write(chunk)
            written += len(chunk)
    if size is not None and written != size:
        fail(f"asset size mismatch: expected {size}, downloaded {written}")


def fetch_source(repository: str, build: int, temp: Path, token: str | None) -> Path:
    tag = f"oagin-engine-quake4-{build}"
    headers = {"User-Agent": "OAgin-Quake4-Core-Repacker", "Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    url = f"{API}/{repository}/releases/tags/{tag}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as response:
        release = json.loads(response.read().decode("utf-8"))
    if release.get("draft") or release.get("tag_name") != tag:
        fail(f"source Core release is unavailable: {tag}")
    assets = {item.get("name"): item for item in release.get("assets", [])}
    name = f"OAgin-ARM64-quake4-{build}.tar.gz"
    sidecar = name + ".sha256"
    if name not in assets or sidecar not in assets:
        fail("source Core archive or checksum sidecar is missing")
    archive, checksum = temp / name, temp / sidecar
    download(assets[name]["browser_download_url"], archive, int(assets[name]["size"]))
    download(assets[sidecar]["browser_download_url"], checksum, int(assets[sidecar]["size"]))
    fields = checksum.read_text(encoding="ascii").split()
    if not fields or fields[0].lower() != digest(archive):
        fail("source Core archive failed its published SHA-256 check")
    return archive


def repack(repository: str, old_build: int, new_build: int, output_dir: Path) -> tuple[Path, Path]:
    if new_build <= old_build:
        fail("new build number must be greater than the source Core build")
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="oagin-q4-core-ustar-") as temp:
        temp_root = Path(temp)
        source = fetch_source(repository, old_build, temp_root, token)
        payload = temp_root / "payload"
        entry_count = extract_source(source, payload)
        verify_core(payload)
        name = f"OAgin-ARM64-quake4-{new_build}.tar.gz"
        archive = output_dir / name
        member_count = write_ustar(payload, archive)
        checksum = output_dir / (name + ".sha256")
        checksum.write_text(f"{digest(archive)}  {name}\n", encoding="ascii")
        print(f"Verified source Core: {old_build}; source entries: {entry_count}")
        print(f"Strict USTAR members: {member_count}; archive size: {archive.stat().st_size}")
        print(f"SHA-256: {checksum.read_text(encoding='ascii').split()[0]}")
        return archive, checksum


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", default="Lacee5210/OAgin")
    parser.add_argument("--source-build", type=int)
    parser.add_argument("--new-build", type=int)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--verify-ustar", type=Path)
    args = parser.parse_args()
    try:
        if args.verify_ustar:
            print(f"PASS: {verify_ustar(args.verify_ustar)} strict USTAR headers.")
        else:
            if args.source_build is None or args.new_build is None or args.output_dir is None:
                parser.error("--source-build, --new-build and --output-dir are required")
            repack(args.repository, args.source_build, args.new_build, args.output_dir)
        return 0
    except (OSError, tarfile.TarError, ValueError, urllib.error.URLError) as error:
        parser.exit(1, f"ERROR: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
