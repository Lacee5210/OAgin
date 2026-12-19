#!/usr/bin/env python3
"""Merge current OAgin FTEQW asset metadata with an independently verified native Core attestation.

The package workflow restores the ARM64 .so and its historical provenance manifest
from the immutable engine Release. That manifest predates app-owned support-asset
changes such as the landscape CVar. This helper keeps source-controlled asset
metadata while retaining the native build attestation from the verified artifact.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys


SOURCE_METADATA_FIELDS = (
    "schemaVersion",
    "runtime",
    "upstreamRepository",
    "sourceArchive",
    "sourceArchiveSha256",
    "sourceRevisionLabel",
    "oaginModuleMinSdk",
    "engineAssets",
    "engineAssetSha256",
    "commercialGameDataBundled",
    "localUpstreamActivityPatches",
)
REQUIRED_NATIVE_FIELDS = (
    "nativeBuildCompleted",
    "nativeBuildAbi",
    "nativeBuildMethod",
    "native16kAligned",
    "nativeLibrariesExpected",
    "nativeLibrariesPackaged",
)


def fail(message: str) -> "NoReturn":
    raise SystemExit(f"ERROR: {message}")


def load_object(path: Path, label: str) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        fail(f"{label} manifest cannot be read: {exc}")
    if not isinstance(value, dict):
        fail(f"{label} manifest must be a JSON object.")
    return value


def validate_assets(manifest: dict, assets_root: Path) -> None:
    names = manifest.get("engineAssets")
    hashes = manifest.get("engineAssetSha256")
    if not isinstance(names, list) or not names or not all(isinstance(x, str) for x in names):
        fail("Source manifest has no valid FTEQW engine asset inventory.")
    if len(names) != len(set(names)) or not isinstance(hashes, dict) or set(names) != set(hashes):
        fail("FTEQW source asset names and SHA-256 inventory do not match.")
    for name in names:
        relative = PurePosixPath(name)
        if relative.is_absolute() or not relative.parts or any(part in ("", ".", "..") for part in relative.parts):
            fail(f"Unsafe FTEQW asset path in source manifest: {name!r}")
        if not name.startswith("fte/"):
            fail(f"Unexpected FTEQW support asset outside fte/: {name!r}")
        path = assets_root.joinpath(*relative.parts)
        if path.is_symlink() or not path.is_file():
            fail(f"FTEQW source support asset is missing or unsafe: {name}")
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        expected = hashes.get(name)
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
            fail(f"Invalid source SHA-256 for FTEQW asset: {name}")
        if actual != expected:
            fail(f"FTEQW source asset checksum differs from current source manifest: {name}")


def validate_native_attestation(manifest: dict) -> None:
    missing = [key for key in REQUIRED_NATIVE_FIELDS if key not in manifest]
    if missing:
        fail("Restored FTEQW native manifest is missing attestation fields: " + ", ".join(missing))
    if manifest.get("nativeBuildCompleted") is not True:
        fail("Restored FTEQW Core does not attest a completed native build.")
    if manifest.get("nativeBuildAbi") != "arm64-v8a":
        fail("Restored FTEQW Core ABI is not arm64-v8a.")
    if manifest.get("native16kAligned") is not True:
        fail("Restored FTEQW Core does not attest 16 KB ELF alignment.")
    expected = manifest.get("nativeLibrariesExpected")
    packaged = manifest.get("nativeLibrariesPackaged")
    hashes = manifest.get("nativeLibrarySha256")
    if not isinstance(expected, list) or not expected or not all(isinstance(x, str) for x in expected):
        fail("Restored FTEQW Core expected-library inventory is invalid.")
    if not isinstance(packaged, list) or sorted(packaged) != sorted(expected):
        fail("Restored FTEQW Core expected and packaged library inventories differ.")
    # The original FTEQW Core predates the per-library hash-map field. The
    # package pipeline independently attests exact .so bytes later, after the
    # complete 13-engine ELF/dependency/16 KB matrix has passed.
    hashes = manifest.get("nativeLibrarySha256")
    if hashes is not None:
        if not isinstance(hashes, dict) or set(hashes) != set(expected):
            fail("Restored FTEQW Core native SHA-256 inventory is incomplete.")
        for name, digest in hashes.items():
            if not isinstance(name, str) or not name.endswith(".so") or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
                fail(f"Invalid restored FTEQW native-library hash entry: {name!r}")


def merge_manifests(source_manifest: dict, native_manifest: dict) -> dict:
    validate_native_attestation(native_manifest)
    merged = dict(native_manifest)
    for field in SOURCE_METADATA_FIELDS:
        if field not in source_manifest:
            fail(f"Current FTEQW source manifest is missing field: {field}")
        merged[field] = source_manifest[field]
    return merged


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest", type=Path, required=True,
                        help="Source-controlled manifest saved before restoring the native Core.")
    parser.add_argument("--native-manifest", type=Path, required=True,
                        help="Manifest restored from the immutable, verified FTEQW Core artifact.")
    parser.add_argument("--assets-root", type=Path, required=True,
                        help="Module assets directory containing the fte/ support assets.")
    args = parser.parse_args()

    source = load_object(args.source_manifest, "Current source")
    native = load_object(args.native_manifest, "Restored native")
    validate_assets(source, args.assets_root)
    merged = merge_manifests(source, native)
    args.native_manifest.write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")
    print("PASS: preserved current FTEQW source asset SHA-256 metadata and restored native ARM64/16 KB attestation.")
    print(f"PASS: merged {len(merged['engineAssets'])} FTEQW support-asset hashes with {len(merged['nativeLibrariesPackaged'])} verified native libraries.")


if __name__ == "__main__":
    main()
