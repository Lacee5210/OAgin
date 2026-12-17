from __future__ import annotations

import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PublicEngineCoreRepositoryTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def completed_core_inventory(self):
        source = self.read("scripts/publish_public_engine_cores.py")
        tree = ast.parse(source)
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == "COMPLETED_CORES"
                for target in node.targets
            ):
                return ast.literal_eval(node.value)
        self.fail("COMPLETED_CORES inventory is missing.")

    def test_only_the_five_independently_verified_latest_core_builds_are_pinned(self):
        inventory = self.completed_core_inventory()
        self.assertEqual(
            [
                {"engine": "gzdoom", "build": 49753493713},
                {"engine": "quake4", "build": 49219816681},
                {"engine": "doom3bfg", "build": 49367346653},
                {"engine": "openjk", "build": 49140667702},
                {"engine": "fteqw", "build": 49090407738},
            ],
            list(inventory),
        )
        self.assertEqual(len(inventory), len({item["engine"] for item in inventory}))

    def test_migration_rechecks_successful_individual_build_jobs(self):
        source = self.read("scripts/publish_public_engine_cores.py")
        self.assertIn("OAgin Android ARM64 — isolated engine builds", source)
        self.assertIn('expected_job = f"Build {engine} (ARM64)"', source)
        self.assertIn('run.get("conclusion") != "success"', source)
        self.assertIn('item.get("conclusion") == "success"', source)

    def test_archive_sha_manifest_abi_alignment_and_commercial_data_are_verified(self):
        source = self.read("scripts/publish_public_engine_cores.py")
        self.assertIn("hashlib.sha256()", source)
        self.assertIn("actual_hash != expected_hash", source)
        self.assertIn('manifest.get("nativeBuildCompleted") is not True', source)
        self.assertIn('abi != "arm64-v8a"', source)
        self.assertIn('manifest.get("native16kAligned") is not True', source)
        self.assertIn('manifest.get("commercialGameDataBundled") is not False', source)
        self.assertIn('"nativeLibrariesExpected"', source)
        self.assertIn('"nativeLibrariesPackaged"', source)
        self.assertIn('"nativeLibrarySha256"', source)

    def test_public_repository_rejects_non_core_files_and_unapproved_release_tags(self):
        source = self.read("scripts/publish_public_engine_cores.py")
        self.assertIn('item.get("name") != "README.md"', source)
        self.assertIn("unexpected_tags", source)
        self.assertIn("allowed_tags", source)
        self.assertIn("refusing to overwrite an immutable Core", source)

    def test_public_releases_are_final_and_assets_are_verified_after_upload(self):
        source = self.read("scripts/publish_public_engine_cores.py")
        self.assertIn('"draft": False', source)
        self.assertIn('"prerelease": False', source)
        self.assertIn("Public release asset verification failed", source)
        self.assertIn("does not contain exactly the archive and checksum", source)

    def test_transfer_never_runs_engine_builders_or_embeds_a_github_token(self):
        source = self.read("scripts/publish_public_engine_cores.py")
        workflow = self.read(".github/workflows/publish-public-engine-cores.yml")
        self.assertNotIn("./gradlew", source)
        self.assertNotIn("cmake --build", source)
        self.assertNotIn("ndk-build", source)
        self.assertIn("secrets.OAGIN_ENGINE_CORES_PUBLISH_TOKEN", workflow)
        self.assertIn("GH_SOURCE_TOKEN: ${{ github.token }}", workflow)
        self.assertNotIn("\\${{", workflow)
        self.assertIn("workflow_dispatch", workflow)
        self.assertIn("push:\n    branches:", workflow)

    def test_core_store_defaults_to_the_public_core_feed_without_a_token(self):
        client = self.read("app/src/main/java/com/oagin/app/cores/GitHubCoreRepository.java")
        self.assertIn(
            'DEFAULT_REPOSITORY = "Lacee5210/OAgin-Core-Store"',
            client,
        )
        self.assertNotIn(
            'DEFAULT_REPOSITORY = "Lacee5210/OAgin";',
            client,
        )

    def test_destination_is_the_dedicated_public_repository(self):
        source = self.read("scripts/publish_public_engine_cores.py")
        workflow = self.read(".github/workflows/publish-public-engine-cores.yml")
        docs = self.read("docs/PUBLIC_ENGINE_CORE_REPOSITORY.md")
        self.assertIn("Lacee5210/OAgin-Core-Store", source)
        self.assertIn("Lacee5210/OAgin-Core-Store", workflow)
        self.assertIn("Lacee5210/OAgin-Core-Store", docs)
        self.assertIn("Core Release assets only", docs)


if __name__ == "__main__":
    unittest.main()
