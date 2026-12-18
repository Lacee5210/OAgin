#!/usr/bin/env python3
"""Package a verified Q2REPRO Android build as a strict USTAR OAgin Core."""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import tarfile
import tempfile

UPSTREAM_COMMIT = "d9b759715e798cdba37200998607152480231850"
RERELEASE_GAME_COMMIT = "e4e233a5f38bd0a7c2c143916723386051241091"
Q2PROTO_COMMIT = "17cdce41baa1032dee9e79cfe2f110a90f7b13e8"
SDL3_VERSION = "3.4.14"
SDL3_SHA256 = "30d4aa2b3037718142b32dffd4e72f917ebb6cc5227150e7bb9c45efb2153aeb"
NDK_VERSION = "28.2.13676358"
LIBRARIES = (
    "libOQ2SDL3.so",
    "libOQ2Cxx.so",
    "libq2repro.so",
    "libOQ2Game.so",
)


def fail(message: str) -> None:
    raise SystemExit(f"ERROR: {message}")


def sha256(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validate_path(name: str) -> None:
    normalized = name[:-1] if name.endswith("/") else name
    if (not normalized or normalized.startswith("/") or normalized.startswith("\\")
            or "\\" in normalized or re.match(r"^[A-Za-z]:", normalized)
            or len(normalized) > 240):
        fail(f"unsafe or excessive Core archive path: {name!r}")
    if any(part in ("", ".", "..") for part in normalized.split("/")):
        fail(f"Core archive path contains traversal: {name!r}")


def strict_filter(info: tarfile.TarInfo) -> tarfile.TarInfo:
    validate_path(info.name)
    if not (info.isfile() or info.isdir()):
        fail(f"unsupported Core archive entry type: {info.name}")
    info.uid = 0
    info.gid = 0
    info.uname = ""
    info.gname = ""
    info.mtime = 0
    info.pax_headers = {}
    return info


def write_ustar(archive_path: pathlib.Path, root: pathlib.Path) -> None:
    with tarfile.open(archive_path, "w:gz", format=tarfile.USTAR_FORMAT) as archive:
        for path in sorted(root.rglob("*")):
            if path.is_symlink():
                fail(f"symlink is forbidden in Core payload: {path}")
            if not (path.is_file() or path.is_dir()):
                fail(f"non-regular Core payload entry is forbidden: {path}")
            relative = path.relative_to(root).as_posix()
            archive.add(path, arcname=relative, recursive=False, filter=strict_filter)

    seen: set[str] = set()
    with tarfile.open(archive_path, "r:gz") as archive:
        members = archive.getmembers()
        if not members:
            fail("refusing to publish an empty Core archive")
        for member in members:
            validate_path(member.name)
            normalized = member.name.rstrip("/")
            if normalized in seen:
                fail(f"duplicate Core archive member: {member.name}")
            seen.add(normalized)
            if member.pax_headers or not (member.isfile() or member.isdir()):
                fail(f"Core archive is not plain USTAR: {member.name}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--native-dir", type=pathlib.Path, required=True)
    parser.add_argument("--upstream-dir", type=pathlib.Path, required=True)
    parser.add_argument("--sdl-source-dir", type=pathlib.Path, required=True)
    parser.add_argument("--build-number", required=True)
    parser.add_argument("--output-dir", type=pathlib.Path, required=True)
    args = parser.parse_args()

    if not re.fullmatch(r"[0-9]{5,20}", args.build_number):
        fail("Core build number must be a numeric GitHub Actions run ID.")
    native = args.native_dir.resolve()
    upstream = args.upstream_dir.resolve()
    sdl_source = args.sdl_source_dir.resolve()
    output = args.output_dir.resolve()
    if not native.is_dir() or not upstream.is_dir() or not sdl_source.is_dir():
        fail("native output or pinned upstream/SDL3 source directory is missing.")
    actual = {path.name for path in native.glob("*.so") if path.is_file() and not path.is_symlink()}
    if actual != set(LIBRARIES):
        fail(f"unexpected native inventory; expected {sorted(LIBRARIES)}, found {sorted(actual)}")
    if not (upstream / "LICENSE").is_file() or not (upstream / "README.md").is_file():
        fail("pinned Q2REPRO license or README is missing.")
    if not (sdl_source / "LICENSE.txt").is_file():
        fail("pinned SDL3 LICENSE.txt is missing.")
    if not (upstream / "subprojects/rerelease-game").is_dir():
        fail("pinned rerelease-game submodule is missing.")

    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="oagin-q2repro-core-") as temporary:
        root = pathlib.Path(temporary) / "q2repro-runtime/src/main"
        jni = root / "jniLibs/arm64-v8a"
        assets = root / "assets/q2repro"
        licenses = assets / "licenses"
        jni.mkdir(parents=True)
        licenses.mkdir(parents=True)
        hashes = {}
        for name in LIBRARIES:
            source = native / name
            destination = jni / name
            destination.write_bytes(source.read_bytes())
            hashes[name] = sha256(destination)

        manifest = {
            "schemaVersion": 1,
            "engineId": "q2repro",
            "engine": "Q2REPRO Quake II Enhanced",
            "upstreamVersion": "2026-11-18",
            "sourceRepository": "https://github.com/Paril/q2repro",
            "sourceCommit": UPSTREAM_COMMIT,
            "rereleaseGameRepository": "https://github.com/Paril/quake2-rerelease-dll",
            "rereleaseGameCommit": RERELEASE_GAME_COMMIT,
            "q2protoRepository": "https://github.com/res2k/q2proto",
            "q2protoCommit": Q2PROTO_COMMIT,
            "sdlVersion": SDL3_VERSION,
            "sdlSourceArchiveSha256": SDL3_SHA256,
            "sdlSoname": "libOQ2SDL3.so",
            "sdlJavaPackage": "com.oagin.quake4.sdl",
            "sdlNativeJniPrefix": "com_oagin_quake4_sdl",
            "sdlJniNamespaceRelocated": True,
            "androidActivityBridge": "OAgin Quake 4 SDL3 3.4.18 Android Java bridge (isolated :q2repro process)",
            "sourceCmakePatched": False,
            "androidGles3RendererConfigured": True,
            "renderer": "GLES3",
            "nativeBuildMethod": "SDL3 CMake + Q2REPRO Meson + Android NDK",
            "nativeBuildAbi": "arm64-v8a",
            "nativeBuildNdkVersion": NDK_VERSION,
            "androidApi": 29,
            "nativeBuildCompleted": True,
            "nativeSonameInventoryVerified": True,
            "native16kAligned": True,
            "nativeLibrariesPackagedVerified": True,
            "nativeLibrariesExpected": list(LIBRARIES),
            "nativeLibrariesPackaged": list(LIBRARIES),
            "nativeLibrarySha256": hashes,
            "commercialGameDataBundled": False,
            "gameDataDirectories": ["rerelease/baseq2"],
            "requiredGameFiles": ["rerelease/baseq2/pak0.pak"],
            "gameDataFormat": "Quake II Enhanced / KEX rerelease",
            "externalModsEnabled": False,
            "androidDeviceSmokeTested": False,
            "buildNotes": (
                "Independent Android ARM64 build from the pinned Q2REPRO/rerelease-game/q2proto "
                "sources with SDL3 3.4.14 built using upstream Android CMake, GLES3 and 16 KB PT_LOAD "
                "alignment. The SDL3 Android JNI namespace is isolated for the dedicated Java host. "
                "The Core does not include commercial game data. Device launch and gameplay remain unverified."
            ),
        }
        manifest_path = assets / "oagin-q2repro-runtime.json"
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        (licenses / "Q2REPRO-LICENSE").write_bytes((upstream / "LICENSE").read_bytes())
        (licenses / "SDL3-LICENSE.txt").write_bytes((sdl_source / "LICENSE.txt").read_bytes())
        game_license = upstream / "subprojects/rerelease-game/LICENSE"
        if game_license.is_file():
            (licenses / "RERELEASE-GAME-LICENSE").write_bytes(game_license.read_bytes())
        (assets / "UPSTREAM-README.md").write_bytes((upstream / "README.md").read_bytes())

        archive_name = f"OAgin-ARM64-q2repro-{args.build_number}.tar.gz"
        archive = output / archive_name
        write_ustar(archive, pathlib.Path(temporary))
        digest = sha256(archive)
        (output / (archive_name + ".sha256")).write_text(f"{digest}  {archive_name}\n", encoding="ascii")
        print(json.dumps({
            "archive": str(archive),
            "size": archive.stat().st_size,
            "sha256": digest,
            "libraries": hashes,
        }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
