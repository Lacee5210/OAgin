#!/usr/bin/env python3
"""Create complete SHA-256 inventories for every already-verified ARM64 runtime.

This is deliberately separate from ELF verification: verify_arm64_runtime_matrix.py
proves ABI, dependency closure and 16 KB alignment. This step binds the exact bytes
that passed that audit to each engine's provenance manifest before APK packaging.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINES = {
    "GZDoom": ("gzdoom-runtime", "src/main/assets/oagin-gzdoom-runtime.json"),
    "FTEQW": ("fteqw-runtime", "src/main/assets/fte/oagin-fteqw-runtime.json"),
    "Xash3D": ("xash3d-runtime", "src/main/assets/xash/oagin-xash3d-runtime.json"),
    "OpenJK": ("openjk-runtime", "src/main/assets/openjk/oagin-openjk-runtime.json"),
    "Jedi Outcast MP": ("openjk-runtime", "src/main/assets/openjk/jk2mv/oagin-jk2mv-runtime.json"),
    "Chocolate Doom": ("chocolate-doom-runtime", "src/main/assets/chocolate/oagin-chocolate-doom-runtime.json"),
    "uHexen2": ("uhexen2-runtime", "src/main/assets/uhexen2/oagin-uhexen2-runtime.json"),
    "Serious Sam": ("serioussam-runtime", "src/main/assets/serioussam/oagin-serioussam-runtime.json"),
    "QuakeSpasm": ("quakespasm-runtime", "src/main/assets/quakespasm/oagin-quakespasm-runtime.json"),
    "ioquake3": ("ioquake3-runtime", "src/main/assets/ioquake3/oagin-ioquake3-runtime.json"),
    "dhewm3": ("dhewm3-runtime", "src/main/assets/dhewm3/oagin-dhewm3-runtime.json"),
    "Yamagi Quake II": ("yamagi-runtime", "src/main/assets/yamagi/oagin-yamagi-runtime.json"),
}


LIBRARY_DIRS = {
    "Jedi Outcast MP": "src/main/jniLibs-jk2mv/arm64-v8a",
}
EXTERNAL_LIBRARIES = {
    "Jedi Outcast MP": (
        "openjk-runtime/src/main/jniLibs/arm64-v8a",
        ("libOJK2.so", "libGL.so", "libc++_shared.so"),
    ),
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def attest_engine(manifest_path: Path, library_dir: Path, external_files: tuple[Path, ...] = ()) -> dict[str, str]:
    """Validate one runtime's declared inventory and persist exact SHA-256 digests."""
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"Cannot read runtime provenance manifest {manifest_path}: {exc}") from exc
    if not isinstance(manifest, dict):
        raise RuntimeError(f"Runtime provenance manifest is not a JSON object: {manifest_path}")

    if manifest.get("nativeBuildCompleted") is not True:
        raise RuntimeError(f"{manifest_path}: nativeBuildCompleted is not true")
    if manifest.get("native16kAligned") is not True:
        raise RuntimeError(f"{manifest_path}: native16kAligned is not true")
    if manifest.get("nativeBuildAbi") != "arm64-v8a":
        raise RuntimeError(f"{manifest_path}: nativeBuildAbi is not arm64-v8a")

    expected = manifest.get("nativeLibrariesExpected")
    packaged = manifest.get("nativeLibrariesPackaged")
    if not isinstance(expected, list) or not expected or not all(isinstance(item, str) for item in expected):
        raise RuntimeError(f"{manifest_path}: nativeLibrariesExpected is invalid")
    if len(expected) != len(set(expected)):
        raise RuntimeError(f"{manifest_path}: duplicate entries in nativeLibrariesExpected")
    if not isinstance(packaged, list) or sorted(packaged) != sorted(expected):
        raise RuntimeError(f"{manifest_path}: expected and packaged native inventories differ")

    if not library_dir.is_dir():
        raise RuntimeError(f"Native library directory is missing: {library_dir}")
    files = sorted(path for path in library_dir.glob("*.so") if path.is_file() and not path.is_symlink())
    for external in external_files:
        if not external.is_file() or external.is_symlink():
            raise RuntimeError(f"Required shared native library is missing or invalid: {external}")
    all_files = files + list(external_files)
    actual_names = [path.name for path in all_files]
    if len(actual_names) != len(set(actual_names)):
        raise RuntimeError(f"{manifest_path}: duplicate local/external native library names")
    if sorted(actual_names) != sorted(expected):
        raise RuntimeError(
            f"{manifest_path}: actual native files differ from provenance "
            f"(expected={sorted(expected)}, actual={sorted(actual_names)})"
        )

    prior = manifest.get("nativeLibrarySha256", {})
    if not isinstance(prior, dict):
        raise RuntimeError(f"{manifest_path}: nativeLibrarySha256 is not an object")
    if set(prior) - set(expected):
        raise RuntimeError(f"{manifest_path}: SHA-256 inventory contains undeclared libraries")

    hashes = {path.name: sha256_file(path) for path in all_files}
    for name, recorded in prior.items():
        if not isinstance(recorded, str) or len(recorded) != 64:
            raise RuntimeError(f"{manifest_path}: malformed prior SHA-256 for {name}")
        if recorded.lower() != hashes[name]:
            raise RuntimeError(f"{manifest_path}: prior SHA-256 mismatch for {name}")

    manifest["nativeLibrarySha256"] = dict(sorted(hashes.items()))
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(
        prefix=manifest_path.name + ".", suffix=".tmp", dir=manifest_path.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(manifest, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(manifest_path)
    finally:
        temporary.unlink(missing_ok=True)
    return hashes


def main() -> int:
    for engine, (module, manifest_relative) in ENGINES.items():
        module_root = ROOT / module
        manifest_path = module_root / manifest_relative
        library_dir = module_root / LIBRARY_DIRS.get(engine, "src/main/jniLibs/arm64-v8a")
        external_dir, external_names = EXTERNAL_LIBRARIES.get(engine, ("", ()))
        external_files = tuple(ROOT / external_dir / name for name in external_names)
        try:
            hashes = attest_engine(manifest_path, library_dir, external_files)
        except RuntimeError as exc:
            print(f"FAIL {engine}: {exc}")
            return 1
        print(f"PASS {engine}: SHA-256 attested for {len(hashes)} ARM64 native libraries")
    print(f"PASS: all {len(ENGINES)} runtime manifests contain complete, exact native SHA-256 inventories.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
