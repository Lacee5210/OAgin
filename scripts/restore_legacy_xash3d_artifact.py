#!/usr/bin/env python3
"""Restore the attested legacy Xash3D runtime from a GitHub Actions artifact.

Only Xash3D ARM64 shared objects and its matching provenance manifest are
extracted. Every file is checked against the manifest before it is accepted.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import urllib.error
import urllib.parse
import urllib.request
import zipfile

ARTIFACT_RUN_ID = 48264162000
ARTIFACT_NAME = "OAgin-0.5.27-ARM64-build-diagnostics"
MODULE = "xash3d-runtime"
LIB_DIR = f"{MODULE}/src/main/jniLibs/arm64-v8a"
MANIFEST = f"{MODULE}/src/main/assets/xash/oagin-xash3d-runtime.json"


class _StripAuthOnRedirect(urllib.request.HTTPRedirectHandler):
    """Never forward GitHub bearer credentials to artifact storage hosts."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is None:
            return None
        old = urllib.parse.urlsplit(req.full_url)
        new = urllib.parse.urlsplit(newurl)
        same_origin = (old.scheme.lower(), old.hostname, old.port) == (
            new.scheme.lower(), new.hostname, new.port
        )
        if not same_origin:
            for key in list(redirected.headers):
                if key.lower() in {"authorization", "x-github-api-version"}:
                    redirected.remove_header(key)
            for key in list(redirected.unredirected_hdrs):
                if key.lower() in {"authorization", "x-github-api-version"}:
                    redirected.remove_header(key)
        return redirected


def request_bytes(url: str, token: str, accept: str) -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": accept,
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "OAgin-legacy-runtime-restorer",
        },
    )
    with urllib.request.build_opener(_StripAuthOnRedirect).open(request, timeout=240) as response:
        return response.read()


def safe_name(name: str) -> PurePosixPath:
    path = PurePosixPath(name)
    if path.is_absolute() or not path.parts or any(p in ("", ".", "..") for p in path.parts):
        raise ValueError(f"Unsafe ZIP member path: {name!r}")
    if re.match(r"^[A-Za-z]:", name):
        raise ValueError(f"Drive-qualified ZIP path is forbidden: {name!r}")
    return path


def extract_xash_payload(raw: bytes, destination: Path) -> int:
    destination.mkdir(parents=True, exist_ok=True)
    manifest_bytes: bytes | None = None
    libraries: dict[str, bytes] = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue
            relative = safe_name(member.filename).as_posix()
            mode = (member.external_attr >> 16) & 0xFFFF
            in_xash_area = relative == MANIFEST or relative.startswith(LIB_DIR + "/")
            if not in_xash_area:
                continue  # This legacy diagnostics artifact also contains other engines.
            if stat.S_ISLNK(mode):
                raise ValueError(f"Symlink in Xash3D artifact is forbidden: {relative}")
            if relative == MANIFEST:
                if manifest_bytes is not None:
                    raise ValueError("Duplicate Xash3D provenance manifest in artifact")
                manifest_bytes = archive.read(member)
                continue
            prefix = LIB_DIR + "/"
            filename = relative[len(prefix):] if relative.startswith(prefix) else ""
            if not filename or "/" in filename or not filename.endswith(".so"):
                raise ValueError(f"Unexpected Xash3D native payload path: {relative}")
            if filename in libraries:
                raise ValueError(f"Duplicate Xash3D library in artifact: {filename}")
            libraries[filename] = archive.read(member)

    if manifest_bytes is None:
        raise ValueError("Xash3D provenance manifest is missing from legacy artifact")
    try:
        manifest = json.loads(manifest_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid Xash3D provenance manifest: {exc}") from exc
    if not isinstance(manifest, dict):
        raise ValueError("Xash3D provenance manifest must be a JSON object")
    if manifest.get("nativeBuildCompleted") is not True:
        raise ValueError("Legacy Xash3D manifest does not attest a completed native build")
    if manifest.get("native16kAligned") is not True or manifest.get("nativeBuildAbi") != "arm64-v8a":
        raise ValueError("Legacy Xash3D manifest does not attest ARM64/16 KB readiness")

    expected = manifest.get("nativeLibrariesExpected")
    packaged = manifest.get("nativeLibrariesPackaged")
    hashes = manifest.get("nativeLibrarySha256")
    if not isinstance(expected, list) or not expected or not all(isinstance(x, str) for x in expected):
        raise ValueError("Xash3D manifest has no valid expected-library inventory")
    if not isinstance(packaged, list) or sorted(packaged) != sorted(expected):
        raise ValueError("Xash3D expected and packaged library inventories differ")
    if sorted(libraries) != sorted(expected):
        raise ValueError(
            f"Xash3D artifact library inventory differs from manifest: "
            f"expected={sorted(expected)}, found={sorted(libraries)}"
        )
    if not isinstance(hashes, dict):
        raise ValueError("Xash3D manifest has no SHA-256 inventory")
    for filename, payload in libraries.items():
        expected_hash = hashes.get(filename)
        actual_hash = hashlib.sha256(payload).hexdigest()
        if not isinstance(expected_hash, str) or actual_hash != expected_hash:
            raise ValueError(f"Xash3D SHA-256 mismatch for {filename}")

    module_root = destination / MODULE
    if module_root.is_symlink():
        module_root.unlink()
    elif module_root.exists():
        shutil.rmtree(module_root)
    for filename, payload in libraries.items():
        target = module_root / "src/main/jniLibs/arm64-v8a" / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    manifest_target = module_root / "src/main/assets/xash/oagin-xash3d-runtime.json"
    manifest_target.parent.mkdir(parents=True, exist_ok=True)
    manifest_target.write_bytes(manifest_bytes)
    return len(libraries)


def get_actions_artifact(repo: str, run_id: int, token: str) -> bytes:
    url = f"https://api.github.com/repos/{repo}/actions/runs/{run_id}/artifacts?per_page=100"
    data = json.loads(request_bytes(url, token, "application/vnd.github+json").decode("utf-8"))
    matches = [
        item for item in data.get("artifacts", [])
        if isinstance(item, dict)
        and item.get("name") == ARTIFACT_NAME
        and item.get("expired") is False
    ]
    if len(matches) != 1:
        raise ValueError(
            f"Expected one unexpired artifact {ARTIFACT_NAME!r} in run {run_id}; found {len(matches)}"
        )
    return request_bytes(matches[0]["archive_download_url"], token, "application/vnd.github+json")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, default=Path("previous-engine-runtimes"))
    parser.add_argument("--archive", type=Path, help="Use a local artifact ZIP for offline validation")
    parser.add_argument("--run-id", type=int, default=ARTIFACT_RUN_ID)
    args = parser.parse_args()

    if args.archive:
        raw = args.archive.read_bytes()
    else:
        repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
        token = os.environ.get("GH_TOKEN", "").strip()
        if not repo or "/" not in repo:
            raise SystemExit("ERROR: GITHUB_REPOSITORY is not available")
        if not token:
            raise SystemExit("ERROR: GH_TOKEN is not available")
        raw = get_actions_artifact(repo, args.run_id, token)

    count = extract_xash_payload(raw, args.destination)
    print(f"PASS: restored {count} Xash3D ARM64 libraries and the matching SHA-256-attested manifest.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, zipfile.BadZipFile, urllib.error.URLError) as exc:
        raise SystemExit(f"ERROR: {exc}") from exc
