from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class LaunchStageCacheTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_stage_cache_uses_source_identity_and_change_metadata(self) -> None:
        source = self.read("app/src/main/java/com/oagin/app/storage/FileStager.java")
        for contract in (
            "stageEntriesCached(",
            "sourceUri",
            "lastModified",
            "DocumentsContract.Document.COLUMN_LAST_MODIFIED",
            "OpenableColumns.SIZE",
            "FILE_STAGING_CACHE_HIT",
            "FILE_STAGING_CACHE_MISS",
            "FILE_STAGING_CACHE_BYPASS",
            "MAX_LAUNCH_CACHE_BYTES",
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, source)

    def test_staged_cache_rejects_missing_or_unsafe_private_files(self) -> None:
        source = self.read("app/src/main/java/com/oagin/app/storage/FileStager.java")
        self.assertIn("destination.isFile()", source)
        self.assertIn("destination.canRead()", source)
        self.assertIn("destination.length() != stagedSize", source)
        self.assertIn("hasSymbolicLinkComponent", source)
        self.assertIn("Files.isSymbolicLink", source)

    def test_launch_paths_use_common_cache_without_disabling_final_adapter_launch(self) -> None:
        activity = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertEqual(14, activity.count("FileStager.stageEntriesCached(this, stageEntries, session,"))
        # OpenJK keeps its existing one-time base-directory import; Outlast keeps its
        # whole-tree validation/reuse path. Every other persistent stage path is shared.
        self.assertEqual(1, activity.count("FileStager.stageEntries(this, stageEntries, session,"))
        self.assertEqual(1, activity.count("FileStager.stageEntries(this, importEntries, session,"))
        self.assertGreaterEqual(activity.count("adapter.launch("), 10)

    def test_cache_miss_manages_only_known_staging_roots(self) -> None:
        source = self.read("app/src/main/java/com/oagin/app/storage/FileStager.java")
        self.assertIn("Only the explicitly listed top-level staging directories are managed.", source)
        self.assertIn("clearStagingSubdirectory(context, sessionRoot, safe)", source)
        self.assertIn("user_files and engine-owned data outside those directories are kept.", source)

    def test_launch_cache_behavior_is_documented(self) -> None:
        docs = self.read("docs/GAME_LIBRARY_INDEX_CACHE.md")
        self.assertIn("Shared engine/game launch-stage cache", docs)
        self.assertIn("provider does not expose a trustworthy", docs)


if __name__ == "__main__":
    unittest.main()
