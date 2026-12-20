from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
PACKAGER_PATH = ROOT / "scripts/package_quake4_core.py"
SPEC = importlib.util.spec_from_file_location("oagin_quake4_core_packager", PACKAGER_PATH)
assert SPEC is not None and SPEC.loader is not None
PACKAGER = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = PACKAGER
SPEC.loader.exec_module(PACKAGER)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_fixture(root: Path) -> tuple[Path, dict]:
    native = root / PACKAGER.NATIVE_REL
    assets = root / PACKAGER.ASSET_REL
    java = root / PACKAGER.JAVA_REL
    native.mkdir(parents=True)
    (assets / "baseoq4").mkdir(parents=True)
    (assets / "quake4/licenses").mkdir(parents=True)
    java.mkdir(parents=True)

    for name in sorted(PACKAGER.LIBRARIES):
        (native / name).write_bytes(("verified-fixture:" + name).encode("ascii"))

    required = {
        "baseoq4/mod.json": b'{"name":"baseoq4"}',
        "baseoq4/pak0.pk4": b"runtime overlay fixture 0",
        "baseoq4/pak1.pk4": b"runtime overlay fixture 1",
        "baseoq4/pak2.pk4": b"runtime overlay fixture 2",
        "openq4-package-manifest.txt": b"openQ4-package-v1\n",
        "openq4-package-version.txt": b"fixture-version\n",
        "quake4/LICENSE": b"license\n",
        "quake4/LICENSING.md": b"licensing\n",
        "quake4/CONTRIBUTORS.md": b"contributors\n",
        "quake4/licenses/OPENAL-LICENSE.txt": b"OpenAL license\n",
    }
    for relative, content in required.items():
        target = assets / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)

    java_file = java / "SDLActivity.java"
    java_file.write_text("package com.oagin.quake4.sdl;\npublic class SDLActivity {}\n", encoding="utf-8")
    java_hash = hashlib.sha256()
    java_hash.update(b"SDLActivity.java\0")
    java_hash.update(java_file.read_bytes() + b"\0")

    asset_hashes = {
        item.relative_to(assets).as_posix(): digest(item)
        for item in sorted(assets.rglob("*"))
        if item.is_file() and item.relative_to(assets).as_posix() != "quake4/oagin-quake4-runtime.json"
    }
    manifest = {
        "schemaVersion": 1,
        "engine": "Quake 4 / openQ4",
        "sourceCommit": "fixture",
        "nativeBuildAbi": "arm64-v8a",
        "nativeBuildCompleted": True,
        "native16kAligned": True,
        "nativeLibrariesPackagedVerified": True,
        "nativeLibrariesPackaged": sorted(PACKAGER.LIBRARIES),
        "nativeLibrarySha256": {name: digest(native / name) for name in PACKAGER.LIBRARIES},
        "commercialGameDataBundled": False,
        "engineAssets": sorted(asset_hashes),
        "engineAssetSha256": asset_hashes,
        "sdlJavaSourceSha256": java_hash.hexdigest(),
        "sdlJavaPackage": "com.oagin.quake4.sdl",
        "sdlNativeJniPrefix": "com_oagin_quake4_sdl",
    }
    manifest_path = root / PACKAGER.MANIFEST_REL
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return root, manifest


class Quake4CoreArchiveTests(unittest.TestCase):
    def test_packager_emits_only_plain_ustar_regular_files_and_directories(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            make_fixture(root)
            output = root / "release-assets"
            archive = output / "OAgin-ARM64-quake4-60000000000.tar.gz"
            PACKAGER.write_core_archive(archive, root)

            with tarfile.open(archive, "r:gz") as bundle:
                members = bundle.getmembers()
            self.assertTrue(members)
            manifest_name = PACKAGER.MANIFEST_REL.as_posix()
            self.assertEqual(
                1,
                sum(1 for member in members if member.name.rstrip("/") == manifest_name),
                "The Quake 4 runtime manifest must appear exactly once in the Core archive.",
            )
            names = set()
            for member in members:
                self.assertFalse(member.pax_headers, member.name)
                self.assertTrue(member.isfile() or member.isdir(), member.name)
                normalized = member.name.rstrip("/")
                self.assertNotIn(normalized, names)
                names.add(normalized)
                self.assertNotIn(".", Path(member.name).parts)
                self.assertNotIn("..", Path(member.name).parts)

            self.assertTrue(PACKAGER.LIBRARIES.issubset({
                Path(name).name for name in names if name.endswith(".so")
            }))
            sidecar = archive.with_name(archive.name + ".sha256")
            self.assertEqual(f"{digest(archive)}  {archive.name}\n", sidecar.read_text(encoding="ascii"))

    def test_archive_path_validator_rejects_dot_and_empty_components(self):
        for value in ("base/./escape", "base/../escape", "base//escape", "/absolute/path"):
            with self.subTest(path=value):
                with self.assertRaises(SystemExit):
                    PACKAGER.safe_archive_path(value)

    def test_packager_rejects_symlinked_runtime_assets(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            make_fixture(root)
            source = root / "outside.bin"
            source.write_bytes(b"not part of the Core")
            link = root / PACKAGER.ASSET_REL / "baseoq4/linked.bin"
            link.symlink_to(source)
            with self.assertRaises(SystemExit):
                PACKAGER.write_core_archive(root / "core.tar.gz", root)

    def test_packager_rejects_asset_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _root, manifest = make_fixture(root)
            asset = root / PACKAGER.ASSET_REL / "baseoq4/pak0.pk4"
            asset.write_bytes(b"changed after provenance was generated")
            with self.assertRaises(SystemExit):
                PACKAGER.write_core_archive(root / "core.tar.gz", root)

    def test_regular_quake4_build_uses_strict_packager_instead_of_gnu_tar(self):
        workflow = (ROOT / ".github/workflows/android-arm64-per-engine.yml").read_text(encoding="utf-8")
        self.assertIn("scripts/package_quake4_core.py", workflow)
        quake4_branch = workflow.split('if [[ "$ENGINE_ID" == "quake4" ]]; then', 1)[1].split(
            "elif [[ \"$ENGINE_ID\" == \"outlast\" ]]; then", 1
        )[0]
        self.assertIn("package_quake4_core.py", quake4_branch)
        self.assertNotIn("tar --sort=name", quake4_branch)

    def test_republish_workflow_checks_archive_checksum_from_release_assets_directory(self):
        workflow = (ROOT / ".github/workflows/republish-quake4-core-ustar.yml").read_text(encoding="utf-8")
        verify_step = workflow.split("name: Create and independently verify strict USTAR Core", 1)[1].split(
            "name: Publish corrected Quake 4 Core Release", 1
        )[0]
        self.assertIn("cd release-assets", verify_step)
        self.assertIn('sha256sum --check --strict "$(basename "$checksum")"', verify_step)
        self.assertLess(verify_step.index("cd release-assets"), verify_step.index("sha256sum --check --strict"))

    def test_republish_workflow_runs_automatically_on_fix_branch_updates(self):
        workflow = (ROOT / ".github/workflows/republish-quake4-core-ustar.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("push:", workflow)
        self.assertIn("fix/quake4-core-ustar-archive-2026-12-20", workflow)
        self.assertIn("github.event.inputs.source_build_run_id || '49219816681'", workflow)
        self.assertIn("scripts/package_quake4_core.py", workflow)
        self.assertNotIn("build_quake4_android_arm64.sh", workflow)
        self.assertNotIn("build_one_android_arm64.sh", workflow)

    def test_republish_workflow_restores_the_original_release_without_native_build(self):
        workflow = (ROOT / ".github/workflows/republish-quake4-core-ustar.yml").read_text(encoding="utf-8")
        self.assertIn("download_engine_release_artifact.py quake4", workflow)
        self.assertIn("package_quake4_core.py", workflow)
        self.assertIn("workflow_dispatch", workflow)
        self.assertNotIn("build_quake4_android_arm64.sh", workflow)
        self.assertNotIn("build_one_android_arm64.sh", workflow)


if __name__ == "__main__":
    unittest.main()
