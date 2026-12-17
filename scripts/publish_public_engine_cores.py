#!/usr/bin/env python3
"""Copy only the pinned, CI-verified ARM64 Cores into OAgin's public Core repository.

This is a release-asset migration only. It never builds, modifies, or republishes
an engine binary under a new build number.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path, PurePosixPath

SOURCE_REPOSITORY = "Lacee5210/OAgin"
TARGET_REPOSITORY = os.environ.get(
    "OAGIN_PUBLIC_CORE_REPOSITORY", "Lacee5210/OAgin-Engine-Cores"
)
API_ROOT = "https://api.github.com"
MAX_CORE_BYTES = 2 * 1024 * 1024 * 1024

# Frozen inventory: one latest published Core per engine, and only source runs
# whose Build <engine> (ARM64) job was checked as completed/success.
COMPLETED_CORES = (
    {"engine": "gzdoom", "build": 49753493713},
    {"engine": "quake4", "build": 49219816681},
    {"engine": "doom3bfg", "build": 49367346653},
    {"engine": "openjk", "build": 49140667702},
    {"engine": "fteqw", "build": 49090407738},
)


class MigrationError(RuntimeError):
    pass


def require_token(variable: str) -> str:
    value = os.environ.get(variable, "").strip()
    if not value:
        raise MigrationError(
            f"{variable} is missing. Store a fine-grained token in GitHub Actions "
            "Secrets; never place it in source code or the APK."
        )
    return value


def api_request(
    method: str,
    path: str,
    token: str,
    payload: dict | None = None,
    *,
    allow_404: bool = False,
) -> dict | None:
    url = path if path.startswith("https://") else API_ROOT + path
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + token,
        "User-Agent": "OAgin-Verified-Core-Migration",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    data = None
    if payload is not None:
        data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = response.read(8 * 1024 * 1024 + 1)
            if len(raw) > 8 * 1024 * 1024:
                raise MigrationError(f"GitHub API response is unexpectedly large: {url}")
            return json.loads(raw.decode("utf-8")) if raw else {}
    except urllib.error.HTTPError as error:
        if allow_404 and error.code == 404:
            return None
        detail = error.read(4096).decode("utf-8", errors="replace")
        raise MigrationError(
            f"GitHub API {method} {url} failed with HTTP {error.code}: {detail[:1000]}"
        ) from error
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        raise MigrationError(f"GitHub API request failed for {url}: {error}") from error


def check_successful_build(engine: str, build: int, source_token: str) -> None:
    run = api_request(
        "GET", f"/repos/{SOURCE_REPOSITORY}/actions/runs/{build}", source_token
    )
    if not run or run.get("status") != "completed" or run.get("conclusion") != "success":
        raise MigrationError(f"{engine} build {build} is not completed/success.")
    if run.get("name") != "OAgin Android ARM64 — isolated engine builds":
        raise MigrationError(f"{engine} build {build} is not the expected isolated-engine workflow.")
    jobs = api_request(
        "GET",
        f"/repos/{SOURCE_REPOSITORY}/actions/runs/{build}/jobs?per_page=100",
        source_token,
    )
    expected_job = f"Build {engine} (ARM64)"
    matching = [
        item for item in (jobs or {}).get("jobs", [])
        if isinstance(item, dict) and item.get("name") == expected_job
    ]
    if not any(
        item.get("status") == "completed" and item.get("conclusion") == "success"
        for item in matching
    ):
        raise MigrationError(
            f"{engine} build {build} has no successful {expected_job!r} job."
        )
    print(f"PASS build provenance: {engine} / {build}")


def get_release(repository: str, tag: str, token: str, *, missing_ok: bool = False):
    encoded_tag = urllib.parse.quote(tag, safe="")
    return api_request(
        "GET",
        f"/repos/{repository}/releases/tags/{encoded_tag}",
        token,
        allow_404=missing_ok,
    )


def run_curl(args: list[str], *, description: str) -> None:
    try:
        completed = subprocess.run(
            ["curl", "--fail", "--silent", "--show-error", *args],
            check=False,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60 * 60,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise MigrationError(f"{description} failed: {error}") from error
    if completed.returncode != 0:
        raise MigrationError(
            f"{description} failed (curl exit {completed.returncode}): "
            f"{completed.stderr[-2000:]}"
        )


def download_asset(asset: dict, token: str, destination: Path) -> None:
    size = int(asset.get("size", 0))
    if size <= 0 or size > MAX_CORE_BYTES:
        raise MigrationError(f"Invalid source asset size for {asset.get('name')}: {size}")
    url = asset.get("browser_download_url")
    if not isinstance(url, str) or not url.startswith("https://github.com/"):
        raise MigrationError(f"Untrusted source Core URL for {asset.get('name')}")
    run_curl(
        [
            "--location", "--retry", "3", "--retry-delay", "2",
            "--retry-all-errors", "--connect-timeout", "30",
            "-H", f"Authorization: Bearer {token}",
            "-H", "Accept: application/octet-stream",
            "-H", "User-Agent: OAgin-Verified-Core-Migration",
            "--output", str(destination), url,
        ],
        description=f"download {asset.get('name')}",
    )
    if not destination.is_file() or destination.stat().st_size != size:
        raise MigrationError(f"Downloaded size mismatch for {asset.get('name')}")


def verify_archive(archive: Path, sidecar: Path, engine: str, build: int, release: dict) -> tuple[str, dict]:
    archive_name = f"OAgin-ARM64-{engine}-{build}.tar.gz"
    sidecar_text = sidecar.read_text(encoding="utf-8", errors="strict").strip()
    fields = sidecar_text.split()
    if not fields or not re.fullmatch(r"[0-9a-fA-F]{64}", fields[0]):
        raise MigrationError(f"{engine} Core checksum sidecar is malformed.")
    if len(fields) > 1 and Path(fields[-1].lstrip("*")).name != archive_name:
        raise MigrationError(f"{engine} Core checksum sidecar names a different archive.")
    expected_hash = fields[0].lower()

    digest = hashlib.sha256()
    with archive.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    actual_hash = digest.hexdigest()
    if actual_hash != expected_hash:
        raise MigrationError(f"{engine} Core archive SHA-256 does not match its sidecar.")

    source_asset = next(
        item for item in release["assets"] if item.get("name") == archive_name
    )
    declared_digest = source_asset.get("digest")
    if declared_digest and declared_digest != "sha256:" + actual_hash:
        raise MigrationError(f"{engine} Core archive does not match GitHub's source asset digest.")

    listing = subprocess.run(
        ["tar", "-tzf", str(archive)],
        check=False,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=15 * 60,
    )
    if listing.returncode != 0:
        raise MigrationError(f"{engine} Core archive is not a readable TAR.GZ: {listing.stderr[-1000:]}")
    members = [line.rstrip("/") for line in listing.stdout.splitlines() if line]
    for member in members:
        member_path = PurePosixPath(member)
        if member_path.is_absolute() or ".." in member_path.parts or "\\" in member:
            raise MigrationError(f"{engine} Core archive contains an unsafe path: {member!r}")

    manifests = [
        member for member in members
        if PurePosixPath(member).name.startswith("oagin-")
        and PurePosixPath(member).name.endswith("-runtime.json")
    ]
    if len(manifests) != 1:
        raise MigrationError(
            f"{engine} Core must contain exactly one oagin-*-runtime.json manifest."
        )
    manifest_result = subprocess.run(
        ["tar", "-xOzf", str(archive), manifests[0]],
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=60,
    )
    if manifest_result.returncode != 0 or len(manifest_result.stdout) > 2 * 1024 * 1024:
        raise MigrationError(f"{engine} Core manifest cannot be read safely.")
    try:
        manifest = json.loads(manifest_result.stdout.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise MigrationError(f"{engine} Core manifest is invalid JSON.") from error

    abi = manifest.get("nativeBuildAbi", manifest.get("nativeAbi"))
    if manifest.get("nativeBuildCompleted") is not True:
        raise MigrationError(f"{engine} Core manifest does not confirm a completed native build.")
    if abi != "arm64-v8a" or manifest.get("native16kAligned") is not True:
        raise MigrationError(f"{engine} Core is not verified ARM64/16 KB aligned.")
    if manifest.get("commercialGameDataBundled") is not False:
        raise MigrationError(f"{engine} Core does not explicitly exclude commercial game data.")
    if manifest.get("engineId") not in (None, "", engine):
        raise MigrationError(f"{engine} Core manifest identifies a different engine.")
    expected = manifest.get("nativeLibrariesExpected")
    packaged = manifest.get("nativeLibrariesPackaged")
    hashes = manifest.get("nativeLibrarySha256")
    if not isinstance(expected, list) or not expected or sorted(expected) != sorted(packaged or []):
        raise MigrationError(f"{engine} Core manifest native-library inventory is inconsistent.")
    if not isinstance(hashes, dict) or sorted(hashes) != sorted(expected):
        raise MigrationError(f"{engine} Core manifest SHA-256 inventory is incomplete.")
    if any(
        not isinstance(name, str)
        or not re.fullmatch(r"lib[A-Za-z0-9_.+-]+\.so", name)
        or not isinstance(hashes.get(name), str)
        or not re.fullmatch(r"[0-9a-f]{64}", hashes[name])
        for name in expected
    ):
        raise MigrationError(f"{engine} Core manifest contains invalid library names or hashes.")
    print(
        f"PASS Core manifest: {engine} / ARM64 / 16 KB / "
        f"{len(expected)} native libraries / no commercial data"
    )
    return actual_hash, manifest


def upload_asset(release: dict, asset_path: Path, token: str, content_type: str) -> None:
    upload_base = release.get("upload_url", "").split("{", 1)[0]
    if not upload_base.startswith("https://uploads.github.com/"):
        raise MigrationError("Target GitHub Release returned an unexpected upload URL.")
    name = urllib.parse.quote(asset_path.name, safe="")
    url = upload_base + "?name=" + name
    run_curl(
        [
            "--request", "POST",
            "-H", f"Authorization: Bearer {token}",
            "-H", "Accept: application/vnd.github+json",
            "-H", f"Content-Type: {content_type}",
            "-H", "User-Agent: OAgin-Verified-Core-Migration",
            "--data-binary", "@" + str(asset_path),
            url,
        ],
        description=f"upload {asset_path.name}",
    )


def ensure_target_release(
    engine: str,
    build: int,
    archive: Path,
    sidecar: Path,
    archive_hash: str,
    manifest: dict,
    target_token: str,
) -> None:
    tag = f"oagin-engine-{engine}-{build}"
    release = get_release(TARGET_REPOSITORY, tag, target_token, missing_ok=True)
    if release is None:
        body = (
            f"Verified OAgin ARM64 Engine Core: {engine}.\n\n"
            f"- Build run: https://github.com/{SOURCE_REPOSITORY}/actions/runs/{build}\n"
            f"- Source release: https://github.com/{SOURCE_REPOSITORY}/releases/tag/{tag}\n"
            f"- ABI: arm64-v8a\n"
            f"- 16 KB ELF alignment: verified\n"
            f"- Native libraries: {len(manifest['nativeLibrariesExpected'])}\n"
            f"- Commercial game data: not included\n"
            f"- Archive SHA-256: {archive_hash}\n\n"
            "This repository contains released Core packages only; engine source trees and "
            "unfinished build artifacts are not published here."
        )
        release = api_request(
            "POST",
            f"/repos/{TARGET_REPOSITORY}/releases",
            target_token,
            {
                "tag_name": tag,
                "name": f"OAgin {engine} ARM64 Engine Core - {build}",
                "body": body,
                "draft": False,
                "prerelease": False,
            },
        )

    expected_assets = {
        archive.name: (archive.stat().st_size, "sha256:" + archive_hash),
        sidecar.name: (
            sidecar.stat().st_size,
            "sha256:" + hashlib.sha256(sidecar.read_bytes()).hexdigest(),
        ),
    }
    existing = {item.get("name"): item for item in release.get("assets", [])}
    for asset_path, content_type in (
        (archive, "application/gzip"),
        (sidecar, "text/plain"),
    ):
        expected_size, expected_digest = expected_assets[asset_path.name]
        current = existing.get(asset_path.name)
        if current:
            if current.get("size") != expected_size or current.get("digest") != expected_digest:
                raise MigrationError(
                    f"Target release {tag} already has a conflicting asset {asset_path.name}; "
                    "refusing to overwrite an immutable Core."
                )
            print(f"PASS existing public asset: {tag} / {asset_path.name}")
        else:
            upload_asset(release, asset_path, target_token, content_type)
            print(f"UPLOADED public asset: {tag} / {asset_path.name}")

    verified = get_release(TARGET_REPOSITORY, tag, target_token)
    final_assets = {item.get("name"): item for item in verified.get("assets", [])}
    if set(final_assets) != set(expected_assets):
        raise MigrationError(f"Target release {tag} does not contain exactly the archive and checksum.")
    for name, (size, digest_value) in expected_assets.items():
        item = final_assets[name]
        if item.get("size") != size or item.get("digest") != digest_value:
            raise MigrationError(f"Public release asset verification failed for {tag}/{name}.")
    if verified.get("draft") or verified.get("prerelease"):
        raise MigrationError(f"Public Core release {tag} is not a final release.")
    print(f"PASS public Core release: https://github.com/{TARGET_REPOSITORY}/releases/tag/{tag}")


def validate_public_repository(token: str) -> None:
    root_items = api_request("GET", f"/repos/{TARGET_REPOSITORY}/contents", token)
    if not isinstance(root_items, list):
        raise MigrationError("Public Core repository root could not be inspected.")
    unexpected_files = sorted(
        item.get("name", "<invalid>") if isinstance(item, dict) else "<invalid>"
        for item in root_items
        if not isinstance(item, dict) or item.get("name") != "README.md"
    )
    if unexpected_files:
        raise MigrationError(
            "The public Core repository may contain only README.md at its root; "
            "engine source trees and unfinished files are not allowed: "
            + ", ".join(unexpected_files)
        )

    allowed_tags = {
        f"oagin-engine-{item['engine']}-{item['build']}"
        for item in COMPLETED_CORES
    }
    existing_tags = set()
    for page in range(1, 6):
        payload = api_request(
            "GET",
            f"/repos/{TARGET_REPOSITORY}/releases?per_page=100&page={page}",
            token,
        )
        releases = payload if isinstance(payload, list) else []
        existing_tags.update(
            item.get("tag_name", "") for item in releases if isinstance(item, dict)
        )
        if len(releases) < 100:
            break
    unexpected_tags = sorted(tag for tag in existing_tags if tag not in allowed_tags)
    if unexpected_tags:
        raise MigrationError(
            "The public repository already contains releases outside the pinned "
            "completed-Core inventory: " + ", ".join(unexpected_tags)
        )


def main() -> int:
    source_token = require_token("GH_SOURCE_TOKEN")
    target_token = require_token("OAGIN_PUBLIC_CORE_TOKEN")
    if TARGET_REPOSITORY != "Lacee5210/OAgin-Engine-Cores":
        raise MigrationError("The destination repository is pinned; refusing an unreviewed target.")
    target = api_request("GET", f"/repos/{TARGET_REPOSITORY}", target_token)
    if target.get("visibility") != "public" or target.get("private") is True:
        raise MigrationError(
            f"{TARGET_REPOSITORY} must already exist and be public before Core migration."
        )
    if target.get("permissions", {}).get("push") is False:
        raise MigrationError("The Core publisher token cannot write to the public destination repository.")
    validate_public_repository(target_token)

    with tempfile.TemporaryDirectory(prefix="oagin-public-core-transfer-") as temporary:
        root = Path(temporary)
        for item in COMPLETED_CORES:
            engine = item["engine"]
            build = item["build"]
            tag = f"oagin-engine-{engine}-{build}"
            archive_name = f"OAgin-ARM64-{engine}-{build}.tar.gz"
            sidecar_name = archive_name + ".sha256"

            check_successful_build(engine, build, source_token)
            source_release = get_release(SOURCE_REPOSITORY, tag, source_token)
            if source_release.get("draft") is True:
                raise MigrationError(f"Source Core release {tag} is still a draft.")
            source_assets = {asset.get("name"): asset for asset in source_release.get("assets", [])}
            if set(source_assets) != {archive_name, sidecar_name}:
                raise MigrationError(
                    f"Source Core release {tag} must contain exactly the archive and its SHA-256 sidecar."
                )

            archive = root / archive_name
            sidecar = root / sidecar_name
            download_asset(source_assets[archive_name], source_token, archive)
            download_asset(source_assets[sidecar_name], source_token, sidecar)
            archive_hash, manifest = verify_archive(
                archive, sidecar, engine, build, source_release
            )
            ensure_target_release(
                engine, build, archive, sidecar, archive_hash, manifest, target_token
            )
            archive.unlink(missing_ok=True)
            sidecar.unlink(missing_ok=True)

    print(
        f"SUCCESS: migrated exactly {len(COMPLETED_CORES)} completed ARM64 Cores "
        f"to https://github.com/{TARGET_REPOSITORY}. No engine was rebuilt."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except MigrationError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(2)
