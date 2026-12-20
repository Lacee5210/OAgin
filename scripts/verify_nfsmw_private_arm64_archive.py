#!/usr/bin/env python3
"""Verify the private NFSMW PC ARM64 bundle without extracting it to disk."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import PurePosixPath
import tarfile
from pathlib import Path

EXPECTED_LIBRARIES = {
    "libnfsmw_android.so",
    "libnfsmw_diagnostics.so",
    "libc++_shared.so",
    "libmain_hook.so",
    "libfile_redirect_hook.so",
    "libgsl_alloc_hook.so",
    "libhook_impl.so",
}
EXPECTED_FILES = {
    "README.txt",
    "oagin-nfsmw-pc-arm64.json",
} | {"payload/" + name for name in EXPECTED_LIBRARIES}


class BundleError(RuntimeError):
    pass


def normalized_member_name(name: str) -> str:
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name:
        raise BundleError("Unsafe path in private ARM64 bundle.")
    parts = tuple(part for part in path.parts if part not in ("", ".", "./"))
    return "/".join(parts)


def digest_stream(stream) -> str:
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(chunk)
    return digest.hexdigest()


def verify_archive(path: Path) -> dict[str, object]:
    if not path.is_file() or path.stat().st_size <= 0:
        raise BundleError("Private NFSMW PC ARM64 archive is missing or empty.")

    try:
        bundle = tarfile.open(path, "r:gz")
    except (OSError, tarfile.TarError) as exc:
        raise BundleError("Private NFSMW PC archive is not a valid gzip tar.") from exc

    with bundle:
        files: dict[str, tarfile.TarInfo] = {}
        for member in bundle.getmembers():
            name = normalized_member_name(member.name)
            if not name:
                if member.isdir():
                    continue
                raise BundleError("Private bundle contains an unnamed non-directory entry.")
            if member.issym() or member.islnk() or not (member.isfile() or member.isdir()):
                raise BundleError("Private bundle contains a link or unsupported file type.")
            if member.isdir():
                if name not in ("payload",):
                    raise BundleError("Private bundle contains an unexpected directory.")
                continue
            if name in files:
                raise BundleError("Private bundle contains a duplicate path.")
            files[name] = member

        actual = set(files)
        if actual != EXPECTED_FILES:
            missing = sorted(EXPECTED_FILES - actual)
            extra = sorted(actual - EXPECTED_FILES)
            raise BundleError("Private bundle inventory mismatch (missing=%s, extra=%s)." %
                              (missing, extra))

        readme_stream = bundle.extractfile(files["README.txt"])
        if readme_stream is None:
            raise BundleError("Private bundle README cannot be read.")
        readme = readme_stream.read().decode("utf-8", "strict")
        if "not yet a playable OAgin Core" not in readme:
            raise BundleError("Private bundle README does not state the integration boundary.")
        if "Do not upload to public GitHub Releases" not in readme:
            raise BundleError("Private bundle README is missing the private-distribution restriction.")

        manifest_stream = bundle.extractfile(files["oagin-nfsmw-pc-arm64.json"])
        if manifest_stream is None:
            raise BundleError("Private bundle provenance manifest cannot be read.")
        try:
            manifest = json.loads(manifest_stream.read().decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BundleError("Private bundle provenance manifest is invalid JSON.") from exc

        if manifest.get("schemaVersion") != 1 or manifest.get("engine") != "pc":
            raise BundleError("Private bundle manifest identifies an unexpected engine or schema.")
        if manifest.get("target") != "Android arm64-v8a" or manifest.get("nativeBuildCompleted") is not True:
            raise BundleError("Private bundle manifest does not attest a completed ARM64 build.")
        if manifest.get("native16kAligned") is not True:
            raise BundleError("Private bundle manifest does not attest 16 KB alignment.")
        if manifest.get("androidDeviceSmokeTested") is not False:
            raise BundleError("Private bundle must keep physical-device validation pending.")
        if manifest.get("publicRedistributionAllowed") is not False:
            raise BundleError("Private bundle must explicitly deny public redistribution.")

        native_entries = manifest.get("nativeLibraries")
        if not isinstance(native_entries, list) or len(native_entries) != len(EXPECTED_LIBRARIES):
            raise BundleError("Private bundle manifest has no complete seven-library inventory.")
        native_by_name = {
            item.get("name"): item for item in native_entries if isinstance(item, dict)
        }
        if set(native_by_name) != EXPECTED_LIBRARIES:
            raise BundleError("Private bundle manifest native inventory differs from the seven-library PC target.")
        private_inputs = manifest.get("privateInputDigestsAndPins")
        ghidra_sha = private_inputs.get("ghidra.analysis.summary.sha256") if isinstance(private_inputs, dict) else None
        if not isinstance(ghidra_sha, str) or len(ghidra_sha) != 64 or any(ch not in "0123456789abcdef" for ch in ghidra_sha):
            raise BundleError("Private bundle manifest is missing the verified Ghidra summary digest.")

        for name in sorted(EXPECTED_LIBRARIES):
            stream = bundle.extractfile(files["payload/" + name])
            if stream is None:
                raise BundleError("Private bundle native library cannot be read: " + name)
            with stream:
                actual_sha = digest_stream(stream)
            expected_sha = native_by_name[name].get("sha256")
            if actual_sha != expected_sha:
                raise BundleError("Private bundle native-library SHA-256 mismatch: " + name)

        return {
            "libraryCount": len(EXPECTED_LIBRARIES),
            "manifestSha256": hashlib.sha256(
                bundle.extractfile(files["oagin-nfsmw-pc-arm64.json"]).read()
            ).hexdigest(),
            "privateArchiveSha256": digest_file(path),
        }


def digest_file(path: Path) -> str:
    with path.open("rb") as stream:
        return digest_stream(stream)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    args = parser.parse_args()
    result = verify_archive(args.archive)
    print("PASS: private NFSMW PC ARM64 archive contains only seven verified native libraries and provenance/readme files.")
    print("Library count: %d" % result["libraryCount"])
    print("Private archive SHA-256: %s" % result["privateArchiveSha256"])
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BundleError as exc:
        raise SystemExit("ERROR: " + str(exc))
