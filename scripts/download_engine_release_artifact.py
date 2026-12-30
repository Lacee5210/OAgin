#!/usr/bin/env python3
"""Restore one isolated OAgin ARM64 engine artifact.

By default, restore from the immutable GitHub Release asset and fall back to
the Actions artifact attached to the same run. Use --prefer-actions-artifact
when rebuilding a Release from its original native build output, so an older
or defective Release cannot be mistaken for the source artifact. Only the
expected native .so files and provenance manifest are extracted; paths are
validated and symlinks are rejected.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import shutil
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import urllib.parse
import zipfile


ENGINES: dict[str, tuple[str, str]] = {
    "chocolate-doom": (
        "chocolate-doom-runtime/src/main/jniLibs/arm64-v8a",
        "chocolate-doom-runtime/src/main/assets/chocolate/oagin-chocolate-doom-runtime.json",
    ),
    "uhexen2": (
        "uhexen2-runtime/src/main/jniLibs/arm64-v8a",
        "uhexen2-runtime/src/main/assets/uhexen2/oagin-uhexen2-runtime.json",
    ),
    "serioussam": (
        "serioussam-runtime/src/main/jniLibs/arm64-v8a",
        "serioussam-runtime/src/main/assets/serioussam/oagin-serioussam-runtime.json",
    ),
    "quakespasm": (
        "quakespasm-runtime/src/main/jniLibs/arm64-v8a",
        "quakespasm-runtime/src/main/assets/quakespasm/oagin-quakespasm-runtime.json",
    ),
    "ioquake3": (
        "ioquake3-runtime/src/main/jniLibs/arm64-v8a",
        "ioquake3-runtime/src/main/assets/ioquake3/oagin-ioquake3-runtime.json",
    ),
    "dhewm3": (
        "dhewm3-runtime/src/main/jniLibs/arm64-v8a",
        "dhewm3-runtime/src/main/assets/dhewm3/oagin-dhewm3-runtime.json",
    ),
    "yamagi": (
        "yamagi-runtime/src/main/jniLibs/arm64-v8a",
        "yamagi-runtime/src/main/assets/yamagi/oagin-yamagi-runtime.json",
    ),
    "fteqw": (
        "fteqw-runtime/src/main/jniLibs/arm64-v8a",
        "fteqw-runtime/src/main/assets/fte/oagin-fteqw-runtime.json",
    ),
    "gzdoom": (
        "gzdoom-runtime/src/main/jniLibs/arm64-v8a",
        "gzdoom-runtime/src/main/assets/oagin-gzdoom-runtime.json",
    ),
    "openjk": (
        "openjk-runtime/src/main/jniLibs/arm64-v8a",
        "openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json",
    ),
    "quake4": (
        "quake4-runtime/src/main/jniLibs/arm64-v8a",
        "quake4-runtime/src/main/assets/quake4/oagin-quake4-runtime.json",
    ),
    "doom3bfg": (
        "doom3bfg-runtime/src/main/jniLibs/arm64-v8a",
        "doom3bfg-runtime/src/main/assets/doom3bfg/oagin-doom3bfg-runtime.json",
    ),
    "rtcw": (
        "rtcw-runtime/src/main/jniLibs/arm64-v8a",
        "rtcw-runtime/src/main/assets/rtcw/oagin-rtcw-runtime.json",
    ),
}

RTCW_LIBRARIES = (
    "libRTCWSL.so", "libRTCWGL.so", "libRTCWMain.so",
    "libRTCWCG.so", "libRTCWQG.so", "libRTCWUI.so",
    "libc++_shared.so",
)
RTCW_LICENSES = (
    "3DRTCW-GPL-3.0.txt", "3DRTCW-NOTICE.txt",
    "iortcw-COPYING.txt", "SDL-LICENSE.txt", "GL4ES-LICENSE.txt",
)
RTCW_SOURCE_PINS = {
    "upstreamCommit": "a96888bbd3c1ac42e7300d2526c4f71194371ed2",
    "iortcwCommit": "438e7d413b5f7277187c35b032eb0ef9093ae778",
    "sdlCommit": "0aef2c3612294b8ed4fb9626b8426f4c9c835c6d",
    "gl4esCommit": "a025615bc79ac43ec911dced8fe5b8eb45a0b72d",
    "sourceRevision": "3drtcw:a96888bbd3c1ac42e7300d2526c4f71194371ed2",
}
RTCW_CACHE_DIRECTORY = ".cache/rtcw/native-output/arm64-v8a"

QUAKE4_SURFACE_CONTRACT_PATCH_ID = "oagin-sdl3-native-aspect-surface-v2"
QUAKE4_SURFACE_CONTRACT_MARKER = "OAGIN_QUAKE4_SURFACE_CONTRACT_V2_NATIVE_ASPECT"
QUAKE4_SURFACE_CONTRACT_LEGACY_MARKER = "OAGIN_QUAKE4_SURFACE_CONTRACT_V1"


def fail(message: str) -> "NoReturn":
    raise SystemExit(f"ERROR: {message}")


class _StripGitHubCredentialsOnCrossOriginRedirect(urllib.request.HTTPRedirectHandler):
    """Do not forward GitHub bearer credentials to release/blob storage hosts."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is None:
            return None
        original = urllib.parse.urlsplit(req.full_url)
        target = urllib.parse.urlsplit(newurl)
        same_origin = (
            original.scheme.lower() == target.scheme.lower()
            and (original.hostname or "").lower() == (target.hostname or "").lower()
            and original.port == target.port
        )
        if not same_origin:
            # Request normalizes header spelling (for example X-GitHub-Api-Version
            # becomes X-github-api-version), so strip by case-insensitive name.
            sensitive = {"authorization", "x-github-api-version"}
            for header_name in list(redirected.headers):
                if header_name.lower() in sensitive:
                    redirected.remove_header(header_name)
            for header_name in list(redirected.unredirected_hdrs):
                if header_name.lower() in sensitive:
                    redirected.remove_header(header_name)
        return redirected


NETWORK_RETRY_ATTEMPTS = 5
NETWORK_RETRY_INITIAL_SECONDS = 2
NETWORK_RETRY_MAX_SECONDS = 30
RETRYABLE_HTTP_STATUSES = {408, 425, 429, 500, 502, 503, 504}


def request_bytes(url: str, token: str, accept: str) -> bytes:
    """Fetch one GitHub asset with bounded retries for transient network failures.

    Artifact restores are deliberately independent of engine compilation. A short
    runner/network interruption must not force rebuilding an already verified
    engine or immediately fail the complete APK packaging job.
    """
    request = urllib.request.Request(
        url,
        headers={
            "Accept": accept,
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "OAgin-engine-artifact-downloader",
        },
    )
    last_error: BaseException | None = None
    for attempt in range(NETWORK_RETRY_ATTEMPTS):
        opener = urllib.request.build_opener(_StripGitHubCredentialsOnCrossOriginRedirect)
        try:
            with opener.open(request, timeout=180) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            if exc.code not in RETRYABLE_HTTP_STATUSES:
                raise
            last_error = exc
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
            last_error = exc

        if attempt + 1 >= NETWORK_RETRY_ATTEMPTS:
            break
        delay = min(NETWORK_RETRY_MAX_SECONDS,
                    NETWORK_RETRY_INITIAL_SECONDS * (2 ** attempt))
        host = urllib.parse.urlsplit(url).hostname or "unknown host"
        print(
            f"WARN: transient download failure from {host}: {last_error}; "
            f"retrying {attempt + 1}/{NETWORK_RETRY_ATTEMPTS - 1} in {delay}s.",
            file=sys.stderr,
        )
        time.sleep(delay)

    if last_error is not None:
        raise last_error
    raise RuntimeError(f"Download failed without a response: {url}")


def request_json(url: str, token: str) -> dict:
    raw = request_bytes(url, token, "application/vnd.github+json")
    value = json.loads(raw.decode("utf-8"))
    if not isinstance(value, dict):
        fail(f"GitHub API returned an unexpected response for {url}")
    return value


def allowed_file(name: str, native_dir: str, manifest: str) -> bool:
    if name == manifest:
        return True
    prefix = native_dir.rstrip("/") + "/"
    if name.startswith(prefix) and name.endswith(".so") and "/" not in name[len(prefix):]:
        return True
    if native_dir.startswith("openjk-runtime/"):
        if name == "openjk-runtime/src/main/assets/jk2mv/base/oagin-jk2mv-assetsmv-7d6014-4c7c46.pk3":
            return True
        if name == "openjk-runtime/src/main/assets/openjk/jk2mv-source-lock.json":
            return True
    if native_dir.startswith("quake4-runtime/"):
        asset_root = "quake4-runtime/src/main/assets/"
        java_root = "quake4-runtime/src/main/java/com/oagin/quake4/sdl/"
        if name.startswith(asset_root + "baseoq4/") or name.startswith(asset_root + "quake4/"):
            return True
        if name in {
            asset_root + "openq4-package-manifest.txt",
            asset_root + "openq4-package-version.txt",
        }:
            return True
        if name.startswith(java_root) and name.endswith(".java"):
            return True
    if native_dir.startswith("doom3bfg-runtime/"):
        license_root = "doom3bfg-runtime/src/main/assets/doom3bfg/licenses/"
        if name in {license_root + "LICENSE.md", license_root + "LICENSE_EXCEPTIONS.md", license_root + "README.md"}:
            return True
    return False


def safe_relative(name: str) -> PurePosixPath:
    path = PurePosixPath(name)
    if path.is_absolute() or not path.parts or any(part in ("", ".", "..") for part in path.parts):
        fail(f"Unsafe archive path: {name!r}")
    if re.match(r"^[A-Za-z]:", name):
        fail(f"Absolute archive path is not allowed: {name!r}")
    return path


def write_member(root: Path, relative: PurePosixPath, payload: bytes) -> None:
    target = root.joinpath(*relative.parts)
    resolved_root = root.resolve()
    resolved_target = target.resolve()
    if resolved_target != resolved_root and resolved_root not in resolved_target.parents:
        fail(f"Archive member escapes workspace: {relative}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)


def extract_rtcw_tar(raw: bytes, root: Path, native_dir: str, manifest: str) -> int:
    """Map the published RTCW Core USTAR layout into host-only verification paths."""
    expected_libraries = set(RTCW_LIBRARIES)
    expected_licenses = set(RTCW_LICENSES)
    found_libraries: set[str] = set()
    found_licenses: set[str] = set()
    seen: set[str] = set()
    manifest_found = False
    written: set[str] = set()
    allowed_directories = {"rtcw", "rtcw/arm64-v8a", "rtcw/licenses"}
    library_prefix = "rtcw/arm64-v8a/"
    license_prefix = "rtcw/licenses/"
    count = 0

    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for member in archive.getmembers():
            relative = safe_relative(member.name)
            name = relative.as_posix()
            if name in seen:
                fail(f"RTCW Core archive contains a duplicate path: {member.name}")
            seen.add(name)
            if member.pax_headers:
                fail(f"RTCW Core must use strict USTAR entries without PAX headers: {member.name}")
            if member.isdir():
                if name not in allowed_directories:
                    fail(f"Unexpected directory in RTCW Core archive: {member.name}")
                continue
            if not member.isfile() or member.issym() or member.islnk() or member.isdev() or member.isfifo():
                fail(f"RTCW Core contains a link or unsupported file type: {member.name}")
            if member.size <= 0:
                fail(f"RTCW Core contains an empty file: {member.name}")

            if name.startswith(library_prefix):
                library = name[len(library_prefix):]
                if "/" in library or library not in expected_libraries:
                    fail(f"Unexpected RTCW native library path: {member.name}")
                target = PurePosixPath(native_dir) / library
                found_libraries.add(library)
                count += 1
            elif name == "rtcw/oagin-rtcw-runtime.json":
                if manifest_found:
                    fail("RTCW Core contains more than one runtime manifest.")
                manifest_found = True
                target = PurePosixPath(manifest)
            elif name.startswith(license_prefix):
                license_name = name[len(license_prefix):]
                if "/" in license_name or license_name not in expected_licenses:
                    fail(f"Unexpected RTCW license/notice path: {member.name}")
                found_licenses.add(license_name)
                target = PurePosixPath("rtcw-runtime/src/main/assets/rtcw/licenses") / license_name
            else:
                fail(f"Unexpected file in RTCW Core archive: {member.name}")

            target_name = target.as_posix()
            if target_name in written:
                fail(f"RTCW Core archive contains a duplicate target path: {target_name}")
            written.add(target_name)
            stream = archive.extractfile(member)
            if stream is None:
                fail(f"Unable to read RTCW Core archive member: {member.name}")
            payload = stream.read(member.size + 1)
            if len(payload) != member.size:
                fail(f"Truncated or oversized RTCW Core archive member: {member.name}")
            write_member(root, target, payload)

    if found_libraries != expected_libraries:
        fail(
            "RTCW Core native inventory is incomplete: "
            f"missing={sorted(expected_libraries - found_libraries)}, "
            f"extra={sorted(found_libraries - expected_libraries)}"
        )
    if found_licenses != expected_licenses:
        fail(
            "RTCW Core license/notice inventory is incomplete: "
            f"missing={sorted(expected_licenses - found_licenses)}, "
            f"extra={sorted(found_licenses - expected_licenses)}"
        )
    if not manifest_found:
        fail("RTCW Core runtime manifest is missing.")
    return count


def extract_tar(raw: bytes, root: Path, native_dir: str, manifest: str) -> int:
    if native_dir == ENGINES["rtcw"][0]:
        return extract_rtcw_tar(raw, root, native_dir, manifest)
    count = 0
    extracted_regular_files: set[str] = set()
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for member in archive.getmembers():
            if member.isdir():
                continue
            if member.issym():
                fail(f"Symlink is not allowed in release archive: {member.name}")
            relative = safe_relative(member.name)
            name = relative.as_posix()

            # Yamagi Core Releases intentionally include their GPL/zlib license
            # notices. They are source-distribution metadata, not build outputs;
            # keep the pinned checkout copies as the APK's license source-of-truth.
            # Ignore only these two exact, traversal-validated archive members.
            if native_dir.startswith("yamagi-runtime/") and name in {
                "yamagi-runtime/src/main/assets/yamagi/licenses/YAMAGI-LICENSE",
                "yamagi-runtime/src/main/assets/yamagi/licenses/SDL2-LICENSE.txt",
            } and member.isfile():
                continue

            if not allowed_file(name, native_dir, manifest):
                fail(f"Unexpected file in release archive: {member.name}")

            # GNU tar can encode a second occurrence of the exact same file as
            # a hard-link header when the pack list names both the file and its
            # parent directory. Accept only this harmless duplicate form: the
            # same path must already have been extracted as a regular file.
            # Cross-path hard links remain rejected to avoid link traversal.
            if member.islnk():
                link_relative = safe_relative(member.linkname)
                link_name = link_relative.as_posix()
                if link_name != name or name not in extracted_regular_files:
                    fail(f"Unsupported hard link in release archive: {member.name} -> {member.linkname}")
                target = root.joinpath(*relative.parts)
                if target.is_symlink() or not target.is_file():
                    fail(f"Hard-link duplicate does not refer to an extracted regular file: {member.name}")
                continue

            if not member.isfile():
                fail(f"Unsupported special file in release archive: {member.name}")
            stream = archive.extractfile(member)
            if stream is None:
                fail(f"Unable to read release archive member: {member.name}")
            write_member(root, relative, stream.read())
            extracted_regular_files.add(name)
            if name.startswith(native_dir.rstrip("/") + "/"):
                count += 1
    return count


def extract_actions_zip(raw: bytes, root: Path, native_dir: str, manifest: str) -> int:
    count = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue
            relative = safe_relative(member.filename)
            mode = (member.external_attr >> 16) & 0xFFFF
            if stat.S_ISLNK(mode):
                fail(f"Symlink is not allowed in Actions artifact: {member.filename}")
            name = relative.as_posix()
            if not allowed_file(name, native_dir, manifest):
                # The Actions artifact also contains a build log at the repository root.
                if name.startswith("engine-") and name.endswith("-build.log"):
                    continue
                fail(f"Unexpected file in Actions artifact: {member.filename}")
            write_member(root, relative, archive.read(member))
            if name.startswith(native_dir.rstrip("/") + "/"):
                count += 1
    return count


def clear_native_output(root: Path, native_dir: str) -> None:
    """Remove unverified/prebuilt .so files before installing the authoritative artifact."""
    relative = safe_relative(native_dir)
    target = root.joinpath(*relative.parts)
    resolved_root = root.resolve()
    if target.is_symlink():
        fail(f"Refusing to replace a symlinked native output directory: {native_dir}")
    resolved_target = target.resolve()
    if resolved_target != resolved_root and resolved_root not in resolved_target.parents:
        fail(f"Native output directory escapes the workspace: {native_dir}")
    if target.exists():
        if not target.is_dir():
            fail(f"Native output path is not a directory: {native_dir}")
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)


def remove_quake4_payload(root: Path) -> None:
    """Clear only Quake 4-owned resources before restoring the signed-off artifact."""
    targets = [
        "quake4-runtime/src/main/assets/baseoq4",
        "quake4-runtime/src/main/assets/quake4",
        "quake4-runtime/src/main/assets/openq4-package-manifest.txt",
        "quake4-runtime/src/main/assets/openq4-package-version.txt",
        "quake4-runtime/src/main/java/com/oagin/quake4/sdl",
    ]
    resolved_root = root.resolve()
    for relative in targets:
        target = root / relative
        if target.is_symlink():
            fail(f"Refusing to replace a symlinked Quake 4 artifact path: {relative}")
        resolved = target.resolve()
        if resolved != resolved_root and resolved_root not in resolved.parents:
            fail(f"Quake 4 artifact path escapes workspace: {relative}")
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()


def verify_quake4_surface_contract(root: Path, metadata: dict, java_root: Path) -> None:
    """Verify exact native-aspect SDL3 patch provenance and its generated Java source."""
    if metadata.get("androidSurfaceContractPatchId") != QUAKE4_SURFACE_CONTRACT_PATCH_ID:
        fail("Quake 4 SDL3 surface-contract patch ID is not the native-aspect v2 contract.")
    recorded_hash = metadata.get("androidSurfaceContractPatchSha256")
    if not re.fullmatch(r"[0-9a-f]{64}", str(recorded_hash or "")):
        fail("Quake 4 SDL3 surface-contract patch SHA-256 is missing or malformed.")
    patcher_path = root / "tools/patch_quake4_sdl_surface_contract.py"
    if patcher_path.is_symlink() or not patcher_path.is_file():
        fail("The checked-out Quake 4 SDL3 surface-contract patcher is missing or unsafe.")
    patcher_hash = hashlib.sha256(patcher_path.read_bytes()).hexdigest()
    if recorded_hash != patcher_hash:
        fail("Quake 4 SDL3 surface-contract patcher SHA-256 does not match the Core manifest.")
    surface_path = java_root / "SDLSurface.java"
    if surface_path.is_symlink() or not surface_path.is_file():
        fail("Quake 4 SDL3 SDLSurface.java is missing or unsafe.")
    surface_source = surface_path.read_text(encoding="utf-8")
    if QUAKE4_SURFACE_CONTRACT_MARKER not in surface_source:
        fail("Quake 4 SDL3 Java surface does not contain the native-aspect v2 contract marker.")
    if QUAKE4_SURFACE_CONTRACT_LEGACY_MARKER in surface_source:
        fail("Quake 4 SDL3 Java surface still contains the obsolete fixed-16:9 contract.")


def verify_restored(root: Path, native_dir: str, manifest: str, count: int) -> None:
    native_path = root / native_dir
    manifest_path = root / manifest
    libraries = sorted(native_path.glob("*.so")) if native_path.is_dir() else []
    if not libraries or count != len(libraries):
        fail(f"Expected ARM64 native libraries were not restored from the artifact ({count} extracted, {len(libraries)} present).")
    if not manifest_path.is_file() or manifest_path.stat().st_size == 0:
        fail(f"Native provenance manifest is missing: {manifest}")
    try:
        metadata = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        fail(f"Native provenance manifest is invalid: {exc}")
    if not isinstance(metadata, dict):
        fail("Native provenance manifest must be a JSON object.")
    if native_dir.startswith("openjk-runtime/"):
        expected = {
            "libOJK2.so", "libGL.so", "libjagame.so", "librdsp-vanilla.so", "libopenjk_sp.so",
            "libjospgame.so", "librdjosp-vanilla.so", "libopenjo_sp.so",
            "libjampgame.so", "libcgame.so", "libui.so", "librd-vanilla.so", "libopenjk_mp.so",
            "libjk2mpgame_arm64.so", "libcgame_arm64.so", "libui_arm64.so",
            "libjk2mvmenu_arm64.so", "libjk2mvmp.so", "libc++_shared.so",
        }
        actual = {item.name for item in libraries}
        if actual != expected or count != len(expected):
            fail(
                "OpenJK/JK2MV native inventory mismatch: "
                f"missing={sorted(expected - actual)}, extra={sorted(actual - expected)}"
            )
        if any(item.is_symlink() for item in libraries):
            fail("OpenJK/JK2MV native payload must not contain symbolic links.")
        for key, value in (
            ("nativeBuildCompleted", True),
            ("native16kAligned", True),
            ("nativeBuildAbi", "arm64-v8a"),
            ("commercialGameDataBundled", False),
        ):
            if metadata.get(key) != value:
                fail(f"OpenJK/JK2MV Core manifest does not attest {key}={value!r}.")
        expected_list = set(metadata.get("nativeLibrariesExpected", []))
        packaged_list = set(metadata.get("nativeLibrariesPackaged", []))
        if expected_list != expected or packaged_list != expected:
            fail("OpenJK/JK2MV Core manifest native-library inventory is incomplete.")
        hashes = metadata.get("nativeLibrarySha256")
        if not isinstance(hashes, dict) or set(hashes) != expected:
            fail("OpenJK/JK2MV Core native-library SHA-256 manifest is incomplete.")
        for item in libraries:
            digest = hashlib.sha256(item.read_bytes()).hexdigest()
            if hashes.get(item.name) != digest:
                fail(f"OpenJK/JK2MV native library SHA-256 mismatch: {item.name}")

        lock_path = root / "openjk-runtime/src/main/assets/openjk/jk2mv-source-lock.json"
        if not lock_path.is_file() or lock_path.is_symlink():
            fail("OpenJK Core is missing the pinned JK2MV/MVSDK source lock.")
        try:
            lock = json.loads(lock_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            fail(f"OpenJK Core JK2MV/MVSDK source lock is invalid: {exc}")
        for key, repository, commit_key in (
            ("jk2mv", "https://github.com/mvdevs/jk2mv.git", "jk2mvSourceCommit"),
            ("mvsdk", "https://github.com/mvdevs/mvsdk.git", "mvsdkSourceCommit"),
        ):
            source = lock.get(key, {})
            if source.get("repository") != repository or source.get("commit") != metadata.get(commit_key):
                fail(f"OpenJK Core {key} source lock does not match the native build manifest.")
            if not re.fullmatch(r"[0-9a-f]{40}", str(source.get("commit", ""))):
                fail(f"OpenJK Core {key} source commit is malformed.")

        asset_name = "oagin-jk2mv-assetsmv-7d6014-4c7c46.pk3"
        asset_path = root / "openjk-runtime/src/main/assets/jk2mv/base" / asset_name
        if (metadata.get("jk2mvAssetsBuilt") is not True
                or metadata.get("jk2mvAssetsFileName") != asset_name
                or metadata.get("jk2mvAssetsStagedFileName") != "assetsmv.pk3"
                or not re.fullmatch(r"[0-9a-f]{64}", str(metadata.get("jk2mvAssetsSha256", "")))
                or asset_path.is_symlink() or not asset_path.is_file()):
            fail("OpenJK Core is missing its provenance-attested JK2MV menu/compatibility PK3.")
        if asset_path.stat().st_size != metadata.get("jk2mvAssetsSize"):
            fail("OpenJK Core JK2MV PK3 size does not match its provenance manifest.")
        asset_hash = hashlib.sha256(asset_path.read_bytes()).hexdigest()
        if asset_hash != metadata.get("jk2mvAssetsSha256"):
            fail("OpenJK Core JK2MV PK3 SHA-256 does not match its provenance manifest.")
        try:
            with zipfile.ZipFile(asset_path) as archive:
                if archive.testzip() is not None or not archive.namelist():
                    fail("OpenJK Core JK2MV menu/compatibility PK3 is corrupt or empty.")
        except zipfile.BadZipFile as exc:
            fail(f"OpenJK Core JK2MV menu/compatibility PK3 is not a valid ZIP: {exc}")
        print("PASS: restored 19 OpenJK/JK2MV ARM64 libraries, pinned source lock and verified JK2MV menu PK3.")
        return

    if native_dir.startswith("rtcw-runtime/"):
        expected = set(RTCW_LIBRARIES)
        actual = {item.name for item in libraries}
        if actual != expected or count != len(expected):
            fail(
                "RTCW native inventory mismatch: "
                f"missing={sorted(expected - actual)}, extra={sorted(actual - expected)}"
            )
        if any(item.is_symlink() for item in libraries):
            fail("RTCW native payload must not contain symbolic links.")
        for key, value in RTCW_SOURCE_PINS.items():
            if metadata.get(key) != value:
                fail(f"RTCW runtime manifest has an unexpected {key}.")
        required_true = (
            "nativeBuildCompleted", "native16kAligned", "androidApi29BuildVerified",
            "androidActivityImported", "androidSdlHostVerified",
            "nativeLibrariesPackagedVerified", "nativeCorePackage",
            "nativeCorePackageIncludesLicenses",
        )
        for key in required_true:
            if metadata.get(key) is not True:
                fail(f"RTCW Core manifest does not attest {key}=true.")
        for key in ("commercialGameDataBundled", "nativeCorePackageIncludesGameData"):
            if metadata.get(key) is not False:
                fail(f"RTCW Core manifest must attest {key}=false.")
        if (
            metadata.get("schemaVersion") != 1
            or metadata.get("engineId") != "rtcw"
            or metadata.get("nativeBuildAbi") != "arm64-v8a"
            or metadata.get("nativeBuildNdkVersion") != "28.2.13676358"
            or metadata.get("nativeBuildNdkVersionRequired") != "28.2.13676358"
            or metadata.get("nativeCorePackageFormat") != "POSIX-USTAR"
            or not isinstance(metadata.get("coreBuildNumber"), int)
            or metadata.get("coreBuildNumber", 0) <= 0
        ):
            fail("RTCW Core source/build/package provenance is incomplete.")
        if (
            metadata.get("sdlSoname") != "libRTCWSL.so"
            or metadata.get("sdlLoadLibraryName") != "RTCWSL"
            or metadata.get("sdlJavaPackage") != "com.oagin.rtcw.sdl"
            or metadata.get("androidSdlJavaPackageVerified") != "com.oagin.rtcw.sdl"
        ):
            fail("RTCW Core SDL2/JNI namespace attestation is incorrect.")

        expected_list = set(metadata.get("nativeLibrariesExpected", []))
        packaged_list = set(metadata.get("nativeLibrariesPackaged", []))
        if expected_list != expected or packaged_list != expected:
            fail("RTCW Core manifest native-library inventory is incomplete or unexpected.")
        hashes = metadata.get("nativeLibrarySha256")
        if not isinstance(hashes, dict) or set(hashes) != expected:
            fail("RTCW Core native-library SHA-256 manifest is incomplete.")
        for item in libraries:
            digest = hashlib.sha256(item.read_bytes()).hexdigest()
            if hashes.get(item.name) != digest:
                fail(f"RTCW native library SHA-256 mismatch: {item.name}")
        license_dir = root / "rtcw-runtime/src/main/assets/rtcw/licenses"
        for name in RTCW_LICENSES:
            notice = license_dir / name
            if not notice.is_file() or notice.is_symlink() or notice.stat().st_size <= 0:
                fail(f"RTCW Core license/notice is missing or unsafe: {name}")
        print("PASS: restored seven RTCW ARM64 Core libraries, pinned provenance and five notices.")
        return
    if native_dir.startswith("quake4-runtime/"):
        expected = {
            "libOQ4Cxx.so", "libSDL3.so", "libquake4.so", "librenderer-gles_arm64.so",
            "libgame-sp_arm64.so", "libgame-mp_arm64.so", "libOQ4OpenAL.so",
        }
        actual = {item.name for item in libraries}
        if actual != expected:
            fail(f"Quake 4 native inventory mismatch: missing={sorted(expected-actual)}, extra={sorted(actual-expected)}")
        hashes = metadata.get("nativeLibrarySha256", {})
        if not isinstance(hashes, dict) or set(hashes) != expected:
            fail("Quake 4 native-library SHA-256 manifest is incomplete.")
        for item in libraries:
            digest = hashlib.sha256(item.read_bytes()).hexdigest()
            if hashes.get(item.name) != digest:
                fail(f"Quake 4 native library hash does not match manifest: {item.name}")
        assets = metadata.get("engineAssets")
        asset_hashes = metadata.get("engineAssetSha256")
        if not isinstance(assets, list) or not assets or not isinstance(asset_hashes, dict) or set(assets) != set(asset_hashes):
            fail("Quake 4 engine asset SHA-256 inventory is incomplete.")
        asset_root = root / "quake4-runtime/src/main/assets"
        for relative in assets:
            if not isinstance(relative, str) or not relative or relative.startswith("/") or ".." in PurePosixPath(relative).parts:
                fail(f"Unsafe Quake 4 engine asset path in manifest: {relative!r}")
            item = asset_root / relative
            if not item.is_file():
                fail(f"Quake 4 engine asset was not restored: {relative}")
            if hashlib.sha256(item.read_bytes()).hexdigest() != asset_hashes[relative]:
                fail(f"Quake 4 engine asset SHA-256 mismatch: {relative}")
        java_root = root / "quake4-runtime/src/main/java/com/oagin/quake4/sdl"
        java_files = sorted(java_root.rglob("*.java")) if java_root.is_dir() else []
        if not java_files:
            fail("Quake 4 relocated SDL3 Java Activity sources were not restored.")
        java_hash = hashlib.sha256()
        for item in java_files:
            java_hash.update(item.relative_to(java_root).as_posix().encode("utf-8") + b"\0")
            java_hash.update(item.read_bytes() + b"\0")
        if java_hash.hexdigest() != metadata.get("sdlJavaSourceSha256"):
            fail("Quake 4 SDL3 relocated Java sources do not match the recorded SHA-256.")
        if not any("package com.oagin.quake4.sdl;" in item.read_text(encoding="utf-8") for item in java_files):
            fail("Quake 4 SDL3 Java package namespace is missing.")
        if any("org.libsdl.app" in item.read_text(encoding="utf-8") for item in java_files):
            fail("Quake 4 restored SDL3 Java sources still reference the conflicting org.libsdl.app namespace.")
        for relative in ("baseoq4/mod.json", "baseoq4/pak0.pk4", "baseoq4/pak1.pk4", "baseoq4/pak2.pk4",
                         "openq4-package-manifest.txt", "openq4-package-version.txt",
                         "quake4/LICENSE", "quake4/LICENSING.md", "quake4/CONTRIBUTORS.md"):
            if not (asset_root / relative).is_file():
                fail(f"Quake 4 redistributable runtime/attribution file is missing: {relative}")
        if metadata.get("sdlJavaPackage") != "com.oagin.quake4.sdl" or metadata.get("sdlNativeJniPrefix") != "com_oagin_quake4_sdl":
            fail("Quake 4 SDL3 Java/JNI namespace attestation is incorrect.")
        verify_quake4_surface_contract(root, metadata, java_root)
    print(f"PASS: restored {len(libraries)} native libraries and provenance for {native_dir.split('/')[0]}.")


def mirror_rtcw_cache_artifact(root: Path, native_dir: str, manifest: str) -> None:
    """Mirror verified Core metadata/libraries for the APK Core-exclusion audit only."""
    cache_dir = root / RTCW_CACHE_DIRECTORY
    clear_native_output(root, RTCW_CACHE_DIRECTORY)
    source_dir = root / native_dir
    for library in RTCW_LIBRARIES:
        shutil.copy2(source_dir / library, cache_dir / library)
    shutil.copy2(root / manifest, cache_dir / Path(manifest).name)
    print("PASS: mirrored the verified RTCW Core into .cache for APK-exclusion checks only.")



def quake4_sdl_java_source_hash(java_root: Path) -> str:
    """Hash the relocated SDL3 Java source tree using the Engine Core manifest format."""
    if java_root.is_symlink() or not java_root.is_dir():
        fail("Quake 4 SDL3 Java source tree is missing or unsafe.")
    java_files = sorted(java_root.rglob("*.java"))
    if not java_files:
        fail("Quake 4 SDL3 Java source tree contains no Java files.")
    digest = hashlib.sha256()
    package_found = False
    for item in java_files:
        if item.is_symlink() or not item.is_file():
            fail(f"Quake 4 SDL3 Java source contains an unsafe entry: {item}")
        try:
            content = item.read_bytes()
            text = content.decode("utf-8")
        except (OSError, UnicodeDecodeError) as error:
            fail(f"Cannot read Quake 4 SDL3 Java source {item}: {error}")
        if "package com.oagin.quake4.sdl;" in text:
            package_found = True
        if "org.libsdl.app" in text:
            fail("Quake 4 SDL3 Java source still references the conflicting org.libsdl.app namespace.")
        digest.update(item.relative_to(java_root).as_posix().encode("utf-8") + b"\0")
        digest.update(content + b"\0")
    if not package_found:
        fail("Quake 4 SDL3 Java package namespace is missing.")
    return digest.hexdigest()


def apply_quake4_java_host_overlay(root: Path, source_backup: Path) -> None:
    """Reapply the APK-owned SDL3 Java host after validating the immutable Core archive."""
    if source_backup.is_symlink() or not source_backup.is_dir():
        fail("The checked-out Quake 4 SDL3 APK host source backup is missing or unsafe.")
    activity = source_backup / "SDLActivity.java"
    surface = source_backup / "SDLSurface.java"
    if not activity.is_file() or activity.is_symlink() or not surface.is_file() or surface.is_symlink():
        fail("The checked-out Quake 4 SDL3 host is missing SDLActivity.java or SDLSurface.java.")
    activity_text = activity.read_text(encoding="utf-8")
    surface_text = surface.read_text(encoding="utf-8")
    if any(marker in activity_text for marker in (
        "OaginTouchControlsView", "mOaginTouchControls", "OAGIN_HIDDEN_CURSOR_IDS",
    )):
        fail("The APK-owned Quake 4 SDLActivity still contains the event-consuming Java touch overlay.")
    for marker in (
        "OAGIN_QUAKE4_NATIVE_TOUCH_COORDINATES_V1",
        "import com.oagin.quake4.Quake4TouchCoordinates;",
        "SDLActivity.onNativeTouch(touchDevId, pointerId, action, x, y, p)",
        'Quake4ProcessDiagnostics.info("QUAKE4_SDL_TOUCH_EVENT"',
    ):
        if marker not in surface_text:
            fail(f"The checked-out Quake 4 SDLSurface is missing its native touch integration: {marker}")

    java_root = root / "quake4-runtime/src/main/java/com/oagin/quake4/sdl"
    resolved_root = root.resolve()
    if java_root.is_symlink():
        fail("Refusing to replace a symlinked Quake 4 SDL3 Java host directory.")
    resolved_java_root = java_root.resolve()
    if resolved_java_root != resolved_root and resolved_root not in resolved_java_root.parents:
        fail("Quake 4 SDL3 Java host directory escapes the package workspace.")
    if java_root.exists():
        if not java_root.is_dir():
            fail("Quake 4 SDL3 Java host path is not a directory.")
        shutil.rmtree(java_root)
    java_root.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source_backup, java_root)
    java_hash = quake4_sdl_java_source_hash(java_root)

    manifest_path = root / "quake4-runtime/src/main/assets/quake4/oagin-quake4-runtime.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        fail("The verified Quake 4 runtime manifest is missing while applying the APK Java host.")
    try:
        metadata = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        fail(f"Cannot read the verified Quake 4 runtime manifest: {error}")
    if not isinstance(metadata, dict):
        fail("The verified Quake 4 runtime manifest is not a JSON object.")
    if metadata.get("sdlJavaPackage") != "com.oagin.quake4.sdl" \
            or metadata.get("sdlNativeJniPrefix") != "com_oagin_quake4_sdl":
        fail("The restored Quake 4 Core does not attest the relocated SDL3 Java/JNI namespace.")
    if not re.fullmatch(r"[0-9a-f]{64}", str(metadata.get("sdlJavaSourceSha256", ""))):
        fail("The restored Quake 4 Core has no valid original SDL3 Java source attestation.")

    # The immutable Release still supplied and passed validation for its original Java
    # inventory. The APK must compile the newer checked-out host instead, so update only
    # the package workspace copy of the metadata after replacing those Java sources.
    metadata["sdlJavaSourceSha256"] = java_hash
    metadata["oaginJavaHostOverlayPatchId"] = "oagin-quake4-sdl3-native-touch-v1"
    metadata["oaginJavaHostOverlaySourceSha256"] = java_hash
    temporary = manifest_path.with_name(manifest_path.name + ".oagin-tmp")
    if temporary.exists() or temporary.is_symlink():
        fail("A stale Quake 4 Java-host manifest temporary file already exists.")
    temporary.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    temporary.replace(manifest_path)
    print(
        "PASS: reapplied the current APK-owned Quake 4 SDL3 Java host after validating "
        "the immutable Core; updated only the package-workspace Java source attestation."
    )


def finalize_restored_engine(root: Path, native_dir: str, manifest: str, count: int) -> None:
    verify_restored(root, native_dir, manifest, count)
    if native_dir == ENGINES["rtcw"][0]:
        mirror_rtcw_cache_artifact(root, native_dir, manifest)


def finalize_restored_engine_with_apk_host(
    root: Path,
    engine: str,
    native_dir: str,
    manifest: str,
    count: int,
    java_source_backup: Path | None,
) -> None:
    finalize_restored_engine(root, native_dir, manifest, count)
    if engine == "quake4":
        if java_source_backup is None:
            fail("Quake 4 package restore did not preserve the checked-out APK Java host.")
        apply_quake4_java_host_overlay(root, java_source_backup)


def download_release(repo: str, engine: str, run_id: int, token: str) -> bytes | None:
    tag = f"oagin-engine-{engine}-{run_id}"
    url = f"https://api.github.com/repos/{repo}/releases/tags/{tag}"
    try:
        release = request_json(url, token)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    asset_name = f"OAgin-ARM64-{engine}-{run_id}.tar.gz"
    checksum_name = asset_name + ".sha256"
    assets = release.get("assets", [])
    by_name = {item.get("name"): item for item in assets if isinstance(item, dict)}
    if asset_name not in by_name or checksum_name not in by_name:
        return None
    archive_asset = by_name[asset_name]
    checksum_asset = by_name[checksum_name]
    archive = request_bytes(archive_asset["url"], token, "application/octet-stream")
    checksum = request_bytes(checksum_asset["url"], token, "application/octet-stream").decode("ascii").strip()
    match = re.fullmatch(r"([0-9a-f]{64})\s+.+", checksum)
    if not match:
        fail(f"Invalid SHA-256 sidecar for {asset_name}")
    actual = hashlib.sha256(archive).hexdigest()
    if actual != match.group(1):
        fail(f"SHA-256 mismatch for {asset_name}: expected {match.group(1)}, got {actual}")
    print(f"Verified Release asset {tag} (SHA-256 {actual}).")
    return archive


def download_actions_artifact(repo: str, engine: str, run_id: int, token: str) -> bytes:
    url = f"https://api.github.com/repos/{repo}/actions/runs/{run_id}/artifacts?per_page=100"
    data = request_json(url, token)
    artifact_name = f"OAgin-ARM64-{engine}"
    matches = [
        item for item in data.get("artifacts", [])
        if isinstance(item, dict) and item.get("name") == artifact_name and not item.get("expired")
    ]
    if not matches:
        fail(f"No Release asset or unexpired Actions artifact named {artifact_name!r} exists in run {run_id}.")
    matches.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    return request_bytes(matches[0]["archive_download_url"], token, "application/vnd.github+json")



def restore_engine_artifact(
    repo: str,
    engine: str,
    run_id: int,
    token: str,
    prefer_actions_artifact: bool = False,
) -> None:
    """Restore immutable native outputs, then reapply the checked-out Quake 4 APK Java host."""
    native_dir, manifest = ENGINES[engine]
    root = Path.cwd()
    java_source_backup: Path | None = None
    temporary_directory: tempfile.TemporaryDirectory[str] | None = None

    if engine == "quake4":
        java_root = root / "quake4-runtime/src/main/java/com/oagin/quake4/sdl"
        if java_root.is_symlink() or not java_root.is_dir():
            fail("The checked-out Quake 4 SDL3 Java host is missing before Core restore.")
        # Preserve the launcher revision's APK-owned SDL Java host before the immutable
        # Core archive clears/restores the old Java inventory. Native libraries and
        # redistributable assets are still restored and SHA-256 verified as usual.
        temporary_directory = tempfile.TemporaryDirectory(prefix="oagin-quake4-apk-host-")
        java_source_backup = Path(temporary_directory.name) / "sdl"
        try:
            shutil.copytree(java_root, java_source_backup)
            remove_quake4_payload(root)
        except BaseException:
            temporary_directory.cleanup()
            raise

    try:
        if prefer_actions_artifact:
            print(
                f"Restoring {engine} from the original Actions artifact in run {run_id}; "
                "existing Release assets are intentionally skipped."
            )
            archive = download_actions_artifact(repo, engine, run_id, token)
            clear_native_output(root, native_dir)
            count = extract_actions_zip(archive, root, native_dir, manifest)
            finalize_restored_engine_with_apk_host(
                root, engine, native_dir, manifest, count, java_source_backup
            )
            return

        archive = download_release(repo, engine, run_id, token)
        if archive is not None:
            clear_native_output(root, native_dir)
            count = extract_tar(archive, root, native_dir, manifest)
            finalize_restored_engine_with_apk_host(
                root, engine, native_dir, manifest, count, java_source_backup
            )
            return

        print(f"Release asset was not found for {engine}/{run_id}; trying the matching Actions artifact.")
        archive = download_actions_artifact(repo, engine, run_id, token)
        clear_native_output(root, native_dir)
        count = extract_actions_zip(archive, root, native_dir, manifest)
        finalize_restored_engine_with_apk_host(
            root, engine, native_dir, manifest, count, java_source_backup
        )
    finally:
        if temporary_directory is not None:
            temporary_directory.cleanup()


def main() -> None:
    arguments = list(sys.argv[1:])
    prefer_actions_artifact = "--prefer-actions-artifact" in arguments
    if prefer_actions_artifact:
        arguments.remove("--prefer-actions-artifact")
    if len(arguments) != 2:
        fail(
            "Usage: download_engine_release_artifact.py [--prefer-actions-artifact] "
            "<engine-id> <workflow-run-id>"
        )
    engine, run_text = arguments
    if engine not in ENGINES:
        fail(f"Unsupported engine ID: {engine}")
    if not run_text.isdecimal() or int(run_text) <= 0:
        fail(f"Invalid workflow run ID: {run_text!r}")
    run_id = int(run_text)
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    token = os.environ.get("GH_TOKEN", "").strip()
    if not repo or "/" not in repo:
        fail("GITHUB_REPOSITORY is not available.")
    if not token:
        fail("GH_TOKEN is not available.")

    restore_engine_artifact(
        repo,
        engine,
        run_id,
        token,
        prefer_actions_artifact=prefer_actions_artifact,
    )


if __name__ == "__main__":
    main()
