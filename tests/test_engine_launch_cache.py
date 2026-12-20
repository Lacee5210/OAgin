from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class EngineLaunchCacheTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_every_standard_engine_stager_uses_the_profile_launch_cache(self):
        activity = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        cache_calls = activity.count("FileStager.stageEntriesCached(this,")
        self.assertGreaterEqual(cache_calls, 14)
        # OpenJK deliberately retains its custom base/ reuse contract.
        self.assertIn("OpenJkProfileDataStore.resolve(session)", activity)
        self.assertIn("FileStager.stageEntries(this, stageEntries, session", activity)

    def test_launch_cache_invalidates_for_library_revision_and_source_metadata(self):
        stager = self.read("app/src/main/java/com/oagin/app/storage/FileStager.java")
        self.assertIn("stageEntriesCached(", stager)
        self.assertIn("buildSourceCacheKey(", stager)
        self.assertIn("sourceRevision", stager)
        self.assertIn("sourceUri", stager)
        self.assertIn("sourceSize", stager)
        self.assertIn("sourceLastModified", stager)
        self.assertIn("ENGINE_LAUNCH_CACHE_HIT", stager)
        self.assertIn("ENGINE_LAUNCH_CACHE_MISS", stager)

    def test_launch_cache_replacement_is_transactional_and_preserves_previous_payload(self):
        stager = self.read("app/src/main/java/com/oagin/app/storage/FileStager.java")
        self.assertIn(".oagin-stage-build-", stager)
        self.assertIn("rollbackFileSwaps", stager)
        self.assertIn("activateCachedFile", stager)
        self.assertIn("removeObsoleteCachedFiles", stager)
        self.assertIn("backupMoved", stager)
        self.assertIn("writeLaunchCacheManifest(cacheFile, manifest)", stager)
        self.assertIn("Unknown files written by the engine", stager)
        self.assertIn("ENGINE_LAUNCH_CACHE_PRESERVE", stager)
        self.assertNotIn("RootSwap", stager)

    def test_engine_library_loader_reuses_loaded_core_inside_the_process(self):
        loader = self.read("app/src/main/java/com/oagin/app/cores/EngineCoreLoader.java")
        self.assertIn("LOADED_CORES", loader)
        self.assertIn("LOADED_LIBRARY_HASHES", loader)
        self.assertIn("if (core.version.equals(previousVersion)) return core;", loader)

    def test_game_library_visibility_requires_detected_data_and_a_ready_engine(self):
        catalog = self.read("app/src/main/java/com/oagin/app/catalog/GameCatalog.java")
        activity = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn("visibleInstalledGames(", catalog)
        self.assertIn("detectedGames.containsKey(game.id)", catalog)
        self.assertIn("Boolean.TRUE.equals(readyEngines.get(engineId))", catalog)
        self.assertIn("engine.supportsGame(game.id)", activity)
        self.assertIn("readyEngineFor(game) != null", activity)
        self.assertIn("visibleLibraryGames()", activity)
        self.assertIn("List<GameDefinition> games = visibleLibraryGames();", activity)

    def test_cyberpunk_theme_uses_dark_surfaces_and_ion_cyan_accent(self):
        styles = self.read("app/src/main/res/values/styles.xml")
        activity = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn("#35E6D0", styles)
        self.assertIn("0xFF35E6D0", activity)
        self.assertIn("roundStroke(", activity)
        self.assertIn("NEON ENGINE DECK", activity)


if __name__ == "__main__":
    unittest.main()
