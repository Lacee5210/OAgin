from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class FteqwCoreProvenanceTests(unittest.TestCase):
    def test_native_verifier_records_and_invalidates_library_hashes(self):
        verifier = (ROOT / "scripts/verify_fteqw_runtime.sh").read_text(encoding="utf-8")
        self.assertIn("nativeLibrarySha256={'libftedroid.so': hashlib.sha256(library_path.read_bytes()).hexdigest()}", verifier)
        self.assertIn("nativeLibrarySha256={}", verifier)

    def test_core_repair_revalidates_elf_assets_and_writes_ustar_inventory(self):
        script = (ROOT / "scripts/repair_fteqw_core_manifest.py").read_text(encoding="utf-8")
        self.assertIn('metadata["nativeLibrarySha256"] = {"libftedroid.so": sha256(library)}', script)
        self.assertIn("nativeArtifactSourceRunId", script)
        self.assertIn("--source-build-run-id", script)
        self.assertIn("verify_elf(library, readelf)", script)
        self.assertIn("asset_hashes = metadata.get(\"engineAssetSha256\")", script)
        self.assertIn("tarfile.USTAR_FORMAT", script)
        self.assertIn("member.pax_headers", script)

    def test_repair_workflow_restores_original_build_and_never_compiles_engine(self):
        workflow = (ROOT / ".github/workflows/repair-fteqw-core.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("download_engine_release_artifact.py fteqw", workflow)
        self.assertIn("repair_fteqw_core_manifest.py", workflow)
        self.assertIn("github.run_id", workflow)
        self.assertIn("--source-build-run-id", workflow)
        self.assertIn("overwrite_files: true", workflow)
        self.assertNotIn("build_fteqw_native.sh", workflow)
        self.assertNotIn("build_one_android_arm64.sh", workflow)


if __name__ == "__main__":
    unittest.main()
