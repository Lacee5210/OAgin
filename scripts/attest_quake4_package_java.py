#!/usr/bin/env python3
"""Attest the checked-out Quake 4 SDL3 Java bridge used by an OAgin APK package.

The immutable Quake 4 Core's sdlJavaSourceSha256 is retained. This helper adds
an app/package-specific hash and source commit to the temporary restored
manifest so the APK's Java bridge can evolve independently of the Core.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path


def java_source_hash(java_root: Path) -> str:
    if not java_root.is_dir():
        raise SystemExit(f"Quake 4 SDL Java source directory is missing: {java_root}")
    java_files = sorted(java_root.rglob("*.java"))
    if not java_files:
        raise SystemExit(f"No Java source files found under: {java_root}")
    if any(path.is_symlink() or not path.is_file() for path in java_files):
        raise SystemExit("Quake 4 SDL Java source tree contains a symlink or non-file entry.")

    source_text = [path.read_text(encoding="utf-8") for path in java_files]
    if not any("package com.oagin.quake4.sdl;" in item for item in source_text):
        raise SystemExit("Quake 4 SDL Java source package declaration is missing.")
    if any("org.libsdl.app" in item for item in source_text):
        raise SystemExit("Quake 4 SDL Java source contains a conflicting org.libsdl.app reference.")

    digest = hashlib.sha256()
    for path in java_files:
        digest.update(path.relative_to(java_root).as_posix().encode("utf-8") + b"\0")
        digest.update(path.read_bytes() + b"\0")
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--java-root", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()

    source_commit = args.source_commit.strip().lower()
    if not re.fullmatch(r"[0-9a-f]{40}", source_commit):
        raise SystemExit("Source commit must be a full 40-character Git commit SHA.")

    try:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise SystemExit(f"Could not read Quake 4 Core provenance manifest: {error}") from error
    if not isinstance(manifest, dict):
        raise SystemExit("Quake 4 Core provenance manifest must contain a JSON object.")

    # This original field identifies the Java bridge distributed with the Core.
    # It must remain valid and must never be replaced by the APK-side source hash.
    core_java_hash = manifest.get("sdlJavaSourceSha256")
    if not re.fullmatch(r"[0-9a-f]{64}", str(core_java_hash or "")):
        raise SystemExit("Quake 4 Core manifest is missing its original SDL Java source hash.")

    package_hash = java_source_hash(args.java_root)
    manifest["oaginPackageSdlJavaSourceSha256"] = package_hash
    manifest["oaginPackageSdlJavaSourceCommit"] = source_commit

    temporary = args.manifest.with_name(args.manifest.name + ".tmp")
    temporary.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    temporary.replace(args.manifest)

    print(f"Core SDL Java source SHA-256 preserved: {core_java_hash}")
    print(f"OAgin package SDL Java source SHA-256: {package_hash}")
    print(f"OAgin package source commit: {source_commit}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
