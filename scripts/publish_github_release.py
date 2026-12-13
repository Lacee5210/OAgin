#!/usr/bin/env python3
"""Publish the verified OAgin APK and SHA-256 file through the GitHub REST API.

This intentionally avoids a third-party GitHub Action so a self-hosted runner
without codeload.github.com access can still publish the completed package.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
USER_AGENT = "OAgin-release-publisher"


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
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(request, timeout=300) as response:
        raw = response.read()
        return json.loads(raw.decode("utf-8")) if raw else {}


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


def publish(repo: str, token: str, tag: str, name: str, target: str,
            apk: Path, checksum: Path) -> tuple[str, str]:
    digest = validate_assets(apk, checksum)
    release_base = f"{API}/repos/{repo}/releases"
    encoded_tag = urllib.parse.quote(tag, safe="")
    try:
        release = api_request(token, f"{release_base}/tags/{encoded_tag}")
        release_id = release["id"]
        print(f"Reusing existing GitHub Release {tag} (id {release_id}).")
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            raise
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
                "prerelease": False,
            },
        )
        release_id = release["id"]
        print(f"Created draft GitHub Release {tag} (id {release_id}).")

    expected_assets = {apk.name, checksum.name}
    for asset in release.get("assets", []):
        if asset.get("name") in expected_assets:
            api_request(token, f"{release_base}/assets/{asset['id']}", method="DELETE")
            print(f"Removed previous asset {asset['name']} before replacement.")

    upload_base = release.get("upload_url", "").split("{", 1)[0]
    if not upload_base:
        raise ValueError("GitHub Release response does not contain upload_url")
    for path in (apk, checksum):
        url = upload_base + "?name=" + urllib.parse.quote(path.name, safe="")
        content_type = "application/vnd.android.package-archive" if path.suffix == ".apk" else "text/plain"
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "Content-Type": content_type,
            "User-Agent": USER_AGENT,
        }
        request = urllib.request.Request(url, data=path.read_bytes(), headers=headers, method="POST")
        with urllib.request.urlopen(request, timeout=600) as response:
            uploaded = json.loads(response.read().decode("utf-8"))
        if uploaded.get("name") != path.name or uploaded.get("state") != "uploaded":
            raise ValueError(f"GitHub did not confirm upload of {path.name}")
        print(f"Uploaded {path.name}: {uploaded.get('size')} bytes.")

    release = api_request(
        token,
        f"{release_base}/{release_id}",
        method="PATCH",
        payload={"name": name, "draft": False, "prerelease": False, "make_latest": "true"},
    )
    if release.get("draft") is not False:
        raise ValueError("GitHub Release remained a draft after publishing")
    return release.get("html_url", f"https://github.com/{repo}/releases/tag/{tag}"), digest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apk", type=Path, required=True)
    parser.add_argument("--checksum", type=Path, required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--target", required=True)
    args = parser.parse_args()

    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    token = os.environ.get("GH_TOKEN", "").strip()
    if not repo or "/" not in repo:
        raise SystemExit("ERROR: GITHUB_REPOSITORY is not available")
    if not token:
        raise SystemExit("ERROR: GH_TOKEN is not available")

    url, digest = publish(repo, token, args.tag, args.name, args.target, args.apk, args.checksum)
    print(f"PASS: published {url}")
    print(f"SHA-256: {digest}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, urllib.error.URLError, KeyError) as exc:
        raise SystemExit(f"ERROR: {exc}") from exc
