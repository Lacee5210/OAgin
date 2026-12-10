import hashlib
import importlib.util
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/attest_arm64_native_hashes.py"
SPEC = importlib.util.spec_from_file_location("attest_arm64_native_hashes", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class AttestArm64NativeHashesTests(unittest.TestCase):
    def make_fixture(self, prior_hashes=None):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = pathlib.Path(temporary.name)
        library_dir = root / "jniLibs/arm64-v8a"
        library_dir.mkdir(parents=True)
        library = library_dir / "libfixture.so"
        library.write_bytes(b"fixture arm64 native library")
        manifest_path = root / "oagin-runtime.json"
        manifest_path.write_text(json.dumps({
            "nativeBuildCompleted": True,
            "native16kAligned": True,
            "nativeBuildAbi": "arm64-v8a",
            "nativeLibrariesExpected": ["libfixture.so"],
            "nativeLibrariesPackaged": ["libfixture.so"],
            "nativeLibrarySha256": prior_hashes or {},
            "engineAssets": ["fixture.dat"],
            "commercialGameDataBundled": False,
        }), encoding="utf-8")
        return manifest_path, library_dir, library

    def test_attestation_fills_missing_hash_and_preserves_other_provenance(self):
        manifest_path, library_dir, library = self.make_fixture()
        hashes = MODULE.attest_engine(manifest_path, library_dir)
        expected = hashlib.sha256(library.read_bytes()).hexdigest()
        self.assertEqual(hashes, {"libfixture.so": expected})
        saved = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["nativeLibrarySha256"], {"libfixture.so": expected})
        self.assertEqual(saved["engineAssets"], ["fixture.dat"])
        self.assertFalse(saved["commercialGameDataBundled"])

    def test_attestation_rejects_a_stale_existing_hash(self):
        manifest_path, library_dir, _ = self.make_fixture({"libfixture.so": "0" * 64})
        with self.assertRaisesRegex(RuntimeError, "prior SHA-256 mismatch"):
            MODULE.attest_engine(manifest_path, library_dir)
        saved = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["nativeLibrarySha256"]["libfixture.so"], "0" * 64)

    def test_attestation_rejects_missing_or_extra_native_files(self):
        manifest_path, library_dir, library = self.make_fixture()
        library.unlink()
        with self.assertRaisesRegex(RuntimeError, "actual native files differ"):
            MODULE.attest_engine(manifest_path, library_dir)
        (library_dir / "libunexpected.so").write_bytes(b"unexpected")
        with self.assertRaisesRegex(RuntimeError, "actual native files differ"):
            MODULE.attest_engine(manifest_path, library_dir)

    def test_gradle_preserves_the_attested_common_libcxx_bytes(self):
        app_gradle = (ROOT / "app/build.gradle").read_text(encoding="utf-8")
        self.assertIn("pickFirsts += ['**/libc++_shared.so']", app_gradle)
        self.assertIn("keepDebugSymbols += ['**/libc++_shared.so']", app_gradle)

    def test_package_workflow_attests_all_native_hashes_before_assets_and_apk(self):
        workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        matrix = workflow.index("python3 scripts/verify_arm64_runtime_matrix.py --require-all")
        hashes = workflow.index("python3 scripts/attest_arm64_native_hashes.py")
        assets = workflow.index("bash scripts/import_gzdoom_assets_only.sh")
        package = workflow.index(":app:assembleDebug")
        self.assertLess(matrix, hashes)
        self.assertLess(hashes, assets)
        self.assertLess(assets, package)


if __name__ == "__main__":
    unittest.main()
