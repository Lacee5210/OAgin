from __future__ import annotations

import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
import stat
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def load_script(name: str):
    path = ROOT / "scripts" / name
    spec = importlib.util.spec_from_file_location(path.stem, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


xash = load_script("restore_legacy_xash3d_artifact.py")
publisher = load_script("publish_github_release.py")


class ActionlessPackagingTests(unittest.TestCase):
    def make_xash_archive(self, *, bad_hash: bool = False, traversal: bool = False) -> bytes:
        libraries = {"libxash.so": b"xash-engine", "libXSH2.so": b"xash-sdl"}
        hashes = {name: hashlib.sha256(data).hexdigest() for name, data in libraries.items()}
        if bad_hash:
            hashes["libxash.so"] = "0" * 64
        manifest = {
            "nativeBuildCompleted": True,
            "native16kAligned": True,
            "nativeBuildAbi": "arm64-v8a",
            "nativeLibrariesExpected": sorted(libraries),
            "nativeLibrariesPackaged": sorted(libraries),
            "nativeLibrarySha256": hashes,
        }
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(xash.MANIFEST, json.dumps(manifest))
            for name, payload in libraries.items():
                archive.writestr(f"{xash.LIB_DIR}/{name}", payload)
            if traversal:
                archive.writestr(f"{xash.LIB_DIR}/../escape.so", b"bad")
            # Unrelated historical engine files are intentionally ignored.
            archive.writestr("openjk-runtime/src/main/jniLibs/arm64-v8a/libopenjk_sp.so", b"other")
        return output.getvalue()

    def test_legacy_xash_artifact_extracts_only_verified_native_payload(self):
        raw = self.make_xash_archive()
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary)
            count = xash.extract_xash_payload(raw, destination)
            self.assertEqual(count, 2)
            root = destination / xash.MODULE
            self.assertEqual((root / "src/main/jniLibs/arm64-v8a/libxash.so").read_bytes(), b"xash-engine")
            self.assertTrue((root / "src/main/assets/xash/oagin-xash3d-runtime.json").is_file())
            self.assertFalse((destination / "openjk-runtime").exists())

    def test_legacy_xash_artifact_rejects_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                xash.extract_xash_payload(self.make_xash_archive(bad_hash=True), Path(temporary))

    def test_legacy_xash_artifact_rejects_traversal_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "Unsafe ZIP member path"):
                xash.extract_xash_payload(self.make_xash_archive(traversal=True), Path(temporary))

    def test_release_publisher_validates_apk_checksum_before_network_upload(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            apk = root / "OAgin-v0.5.42-Android-ARM64-debug.apk"
            sidecar = root / (apk.name + ".sha256")
            apk.write_bytes(b"test apk bytes")
            digest = hashlib.sha256(apk.read_bytes()).hexdigest()
            sidecar.write_text(f"{digest}  {apk.name}\n", encoding="ascii")
            self.assertEqual(publisher.validate_assets(apk, sidecar), digest)
            sidecar.write_text("0" * 64 + "  " + apk.name + "\n", encoding="ascii")
            with self.assertRaisesRegex(ValueError, "sidecar mismatch"):
                publisher.validate_assets(apk, sidecar)

    def test_package_workflow_does_not_download_any_third_party_actions(self):
        workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"(?m)^\s+uses\s*:", workflow))
        self.assertIn("rm -rf .git", workflow)
        self.assertIn("git init -q", workflow)
        self.assertIn('git fetch --no-tags origin "$GITHUB_SHA"', workflow)
        self.assertIn('git cat-file -e "$GITHUB_SHA^{tree}"', workflow)
        self.assertIn("Select cached JDK 21 without setup-java action", workflow)
        self.assertIn("restore_legacy_xash3d_artifact.py", workflow)
        self.assertIn("scripts/download_engine_release_artifact.py", workflow)
        self.assertIn("scripts/publish_github_release.py", workflow)
        self.assertNotIn("actions/checkout@", workflow)
        self.assertNotIn("actions/setup-java@", workflow)
        self.assertNotIn("actions/download-artifact@", workflow)
        self.assertNotIn("softprops/action-gh-release@", workflow)

    def test_package_workflow_never_invokes_an_engine_build_script(self):
        workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        # Engine build script names may appear in trigger path filters; they must never
        # be invoked by a package-only workflow run.
        self.assertNotRegex(
            workflow,
            r"(?m)^\\s+(?:bash )?scripts/build_(?:one_android_arm64|all_arm64_runtimes)\\.sh",
        )
        self.assertIn("Restoring {engine} from workflow run {run_id}", workflow)
        self.assertIn("scripts/verify_arm64_runtime_matrix.py --require-all", workflow)


if __name__ == "__main__":
    unittest.main()
