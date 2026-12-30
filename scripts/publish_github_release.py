#!/usr/bin/env python3
"""Publish the verified OAgin APK and SHA-256 file through the GitHub REST API.

This intentionally avoids a third-party GitHub Action so a self-hosted runner
without codeload.github.com access can still publish the completed package.
Large APK uploads are streamed and retried on transient GitHub upload timeouts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
USER_AGENT = "OAgin-release-publisher"
RETRYABLE_HTTP_CODES = {408, 425, 429, 500, 502, 503, 504}
API_RETRY_ATTEMPTS = 4
UPLOAD_RETRY_ATTEMPTS = 4
RETRY_DELAYS_SECONDS = (3, 10, 25)


def _delay(attempt: int) -> int:
    return RETRY_DELAYS_SECONDS[min(attempt, len(RETRY_DELAYS_SECONDS) - 1)]


def api_request(token: str, url: str, method: str = "GET", payload: dict | None = None):
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": USER_AGENT,
    }
    if body is not None:
        headers["Content-Type"] = "application/json"

    for attempt in range(API_RETRY_ATTEMPTS):
        request = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                raw = response.read()
                return json.loads(raw.decode("utf-8")) if raw else {}
        except urllib.error.HTTPError as exc:
            if exc.code not in RETRYABLE_HTTP_CODES or attempt == API_RETRY_ATTEMPTS - 1:
                raise
            message = exc.read(2048).decode("utf-8", errors="replace")
            print(f"WARN: transient GitHub API HTTP {exc.code}: {message[:300]}; retrying.")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            if attempt == API_RETRY_ATTEMPTS - 1:
                raise
            print(f"WARN: transient GitHub API connection failure: {exc}; retrying.")
        time.sleep(_delay(attempt))
    raise RuntimeError(f"GitHub API request failed after {API_RETRY_ATTEMPTS} attempts: {url}")


def asset_content_type(path: Path) -> str:
    name = path.name.lower()
    if name.endswith(".apk"):
        return "application/vnd.android.package-archive"
    if name.endswith((".tar.gz", ".tgz", ".gz")):
        return "application/gzip"
    return "text/plain"


def validate_assets(apk: Path, checksum: Path) -> str:
    if not apk.is_file() or apk.stat().st_size <= 0:
        raise ValueError(f"APK is missing or empty: {apk}")
    if not checksum.is_file() or checksum.stat().st_size <= 0:
        raise ValueError(f"SHA-256 sidecar is missing or empty: {checksum}")
    digest = hashlib.sha256()
    with apk.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    actual = digest.hexdigest()
    expected_line = checksum.read_text(encoding="ascii").strip()
    expected = f"{actual}  {apk.name}"
    if expected_line != expected:
        raise ValueError(f"SHA-256 sidecar mismatch: expected {expected!r}, found {expected_line!r}")
    return actual


def find_release(token: str, release_base: str, tag: str) -> dict | None:
    encoded_tag = urllib.parse.quote(tag, safe="")
    try:
        release = api_request(token, f"{release_base}/tags/{encoded_tag}")
        if release.get("tag_name") == tag:
            return release
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            raise

    # Draft releases are visible in the release collection even when the
    # tag-specific endpoint cannot return them. Reuse an existing draft rather
    # than creating another untagged draft for the same version on retry.
    for page in range(1, 6):
        items = api_request(token, f"{release_base}?per_page=100&page={page}")
        if not isinstance(items, list):
            raise ValueError("GitHub release listing returned an unexpected response.")
        for release in items:
            if isinstance(release, dict) and release.get("tag_name") == tag:
                return release
        if len(items) < 100:
            break
    return None


def _find_asset(release: dict, asset_name: str) -> dict | None:
    for asset in release.get("assets", []):
        if isinstance(asset, dict) and asset.get("name") == asset_name:
            return asset
    return None


def _refresh_asset(token: str, release_base: str, release_id: int,
                   path: Path) -> bool:
    """Return true for a completed upload; remove any incomplete same-name asset."""
    release = api_request(token, f"{release_base}/{release_id}")
    asset = _find_asset(release, path.name)
    if asset is None:
        return False
    if asset.get("state") == "uploaded" and asset.get("size") == path.stat().st_size:
        print(f"PASS: GitHub already has the complete asset {path.name} ({asset['size']} bytes).")
        return True
    api_request(token, f"{release_base}/assets/{asset['id']}", method="DELETE")
    print(f"WARN: removed incomplete prior upload {path.name}; will retry from byte zero.")
    return False


def upload_asset(token: str, release_base: str, release_id: int,
                 upload_base: str, path: Path) -> dict:
    url = upload_base + "?name=" + urllib.parse.quote(path.name, safe="")
    content_type = asset_content_type(path)
    for attempt in range(UPLOAD_RETRY_ATTEMPTS):
        if _refresh_asset(token, release_base, release_id, path):
            return {"name": path.name, "size": path.stat().st_size, "state": "uploaded"}
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "Content-Type": content_type,
            "Content-Length": str(path.stat().st_size),
            "User-Agent": USER_AGENT,
        }
        try:
            # Stream from disk rather than materializing a ~500 MB APK in RAM.
            # Content-Length is explicit so uploads.github.com does not need
            # chunked transfer encoding for release assets.
            with path.open("rb") as stream:
                request = urllib.request.Request(url, data=stream, headers=headers, method="POST")
                with urllib.request.urlopen(request, timeout=600) as response:
                    uploaded = json.loads(response.read().decode("utf-8"))
            if uploaded.get("name") != path.name or uploaded.get("state") != "uploaded":
                raise ValueError(f"GitHub did not confirm upload of {path.name}: {uploaded!r}")
            if uploaded.get("size") != path.stat().st_size:
                raise ValueError(
                    f"GitHub asset size mismatch for {path.name}: expected {path.stat().st_size}, "
                    f"received {uploaded.get('size')!r}"
                )
            print(f"Uploaded {path.name}: {uploaded.get('size')} bytes.")
            return uploaded
        except urllib.error.HTTPError as exc:
            if exc.code not in RETRYABLE_HTTP_CODES or attempt == UPLOAD_RETRY_ATTEMPTS - 1:
                raise
            message = exc.read(2048).decode("utf-8", errors="replace")
            # A timeout can be returned after GitHub has finished receiving the
            # bytes. Check release metadata before sending the same large file again.
            if _refresh_asset(token, release_base, release_id, path):
                return {"name": path.name, "size": path.stat().st_size, "state": "uploaded"}
            delay = _delay(attempt)
            print(
                f"WARN: transient GitHub asset-upload HTTP {exc.code} for {path.name}: "
                f"{message[:300]}; retrying {attempt + 1}/{UPLOAD_RETRY_ATTEMPTS - 1} in {delay}s."
            )
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            if attempt == UPLOAD_RETRY_ATTEMPTS - 1:
                raise
            if _refresh_asset(token, release_base, release_id, path):
                return {"name": path.name, "size": path.stat().st_size, "state": "uploaded"}
            delay = _delay(attempt)
            print(
                f"WARN: transient connection failure uploading {path.name}: {exc}; "
                f"retrying {attempt + 1}/{UPLOAD_RETRY_ATTEMPTS - 1} in {delay}s."
            )
        time.sleep(_delay(attempt))
    raise RuntimeError(f"GitHub asset upload failed after {UPLOAD_RETRY_ATTEMPTS} attempts: {path.name}")


def publish(repo: str, token: str, tag: str, name: str, target: str,
            apk: Path, checksum: Path, *, prerelease: bool = False,
            make_latest: bool = True) -> tuple[str, str]:
    digest = validate_assets(apk, checksum)
    release_base = f"{API}/repos/{repo}/releases"
    release = find_release(token, release_base, tag)
    if release is None:
        release = api_request(
            token,
            release_base,
            method="POST",
            payload={
                "tag_name": tag,
                "target_commitish": target,
                "name": name,
                "generate_release_notes": True,
                "draft": True,
                "prerelease": prerelease,
            },
        )
        print(f"Created draft GitHub Release {tag} (id {release['id']}).")
    else:
        print(f"Reusing existing GitHub Release {tag} (id {release['id']}, draft={release.get('draft')}).")

    release_id = release["id"]
    upload_base = release.get("upload_url", "").split("{", 1)[0]
    if not upload_base:
        raise ValueError("GitHub Release response does not contain upload_url")

    for path in (apk, checksum):
        upload_asset(token, release_base, release_id, upload_base, path)

    release = api_request(
        token,
        f"{release_base}/{release_id}",
        method="PATCH",
        payload={"name": name, "draft": False, "prerelease": prerelease,
                 "make_latest": "true" if make_latest else "false"},
    )
    if release.get("draft") is not False:
        raise ValueError("GitHub Release remained a draft after publishing")
    return release.get("html_url", f"https://github.com/{repo}/releases/tag/{tag}"), digest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apk", "--asset", dest="apk", type=Path, required=True,
                        help="Path to the release asset (APK or standalone Core archive).")
    parser.add_argument("--checksum", type=Path, required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--prerelease", action="store_true",
                        help="Publish as a non-stable GitHub prerelease.")
    parser.add_argument("--make-latest", action=argparse.BooleanOptionalAction, default=True,
                        help="Mark a stable release as latest (default: true).")
    args = parser.parse_args()

    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    token = os.environ.get("GH_TOKEN", "").strip()
    if not repo or "/" not in repo:
        raise SystemExit("ERROR: GITHUB_REPOSITORY is not available")
    if not token:
        raise SystemExit("ERROR: GH_TOKEN is not available")

    url, digest = publish(repo, token, args.tag, args.name, args.target, args.apk, args.checksum,
                          prerelease=args.prerelease, make_latest=args.make_latest)
    print(f"PASS: published {url}")
    print(f"SHA-256: {digest}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, urllib.error.URLError, KeyError) as exc:
        raise SystemExit(f"ERROR: {exc}") from exc
