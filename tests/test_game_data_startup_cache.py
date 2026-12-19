from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class GameDataStartupCacheTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_persistent_cache_keys_sources_by_engine_path_uri_size_and_modification_time(self):
        cache = self.read("app/src/main/java/com/oagin/app/storage/PersistentGameDataCache.java")
        self.assertIn("OpenableColumns.SIZE", cache)
        self.assertIn("DocumentsContract.Document.COLUMN_LAST_MODIFIED", cache)
        self.assertIn('if (!"content".equalsIgnoreCase(uri.getScheme()))', cache)
        self.assertIn("source.entry.uri.toString()", cache)
        self.assertIn("source.sourceSize", cache)
        self.assertIn("source.sourceModified", cache)
        self.assertIn("MessageDigest.getInstance(\"SHA-256\")", cache)
        self.assertIn("metadataKnown", cache)

    def test_cache_stages_without_repeating_the_game_incoming_root_and_rejects_traversal(self):
        cache = self.read("app/src/main/java/com/oagin/app/storage/PersistentGameDataCache.java")
        normalize = cache.split("private static String normalizeIncomingPath", 1)[1].split(
            "private static long[] querySourceMetadata", 1
        )[0]
        self.assertIn('normalized.startsWith(DATA_DIRECTORY + "/")', normalize)
        self.assertIn("normalized.substring(DATA_DIRECTORY.length() + 1)", normalize)
        self.assertIn('".."', normalize)
        self.assertIn("FileStager.stageEntries(", cache)
        self.assertIn("source.relativePath, source.entry.uri, false", cache)
        self.assertIn("writeSynced(temporaryManifest, manifest.toString())", cache)
        self.assertNotIn("manifest.toString(2)", cache)

    def test_cache_refresh_is_transactional_and_restores_the_previous_profile_on_failure(self):
        cache = self.read("app/src/main/java/com/oagin/app/storage/PersistentGameDataCache.java")
        staged = cache.index("FileStager.stageEntries(")
        backup = cache.index("target.renameTo(backup)")
        activate = cache.index("staging.renameTo(target)")
        manifest = cache.index("temporaryManifest.renameTo(currentManifest)")
        rollback = cache.index("if (movedOldData && backup.exists()")
        self.assertLess(staged, backup)
        self.assertLess(backup, activate)
        self.assertLess(activate, manifest)
        self.assertGreater(rollback, manifest)
        self.assertIn("GAME_DATA_CACHE_REFRESH_FAILED", cache)
        self.assertIn("Could not restore the previous game-data directory.", cache)

    def test_cache_hit_requires_current_file_inventory_and_safe_non_symlink_paths(self):
        cache = self.read("app/src/main/java/com/oagin/app/storage/PersistentGameDataCache.java")
        reusable = cache.split("private static boolean isReusable", 1)[1].split(
            "private static JSONObject createManifest", 1
        )[0]
        self.assertIn("sourceFingerprint", reusable)
        self.assertIn("isManifestContentCurrent", reusable)
        inventory = cache.split("private static boolean isManifestContentCurrent", 1)[1].split(
            "private static String normalizeRelativeFile", 1
        )[0]
        self.assertIn("staged.length()", inventory)
        self.assertIn("staged.lastModified()", inventory)
        self.assertIn("Files.isSymbolicLink", inventory)
        self.assertIn("collectFiles(root, root, actual, allowedExtra)", inventory)
        self.assertIn("return actual.equals(expected)", inventory)

    def test_expensive_engine_validations_are_stamped_only_for_verified_cached_data(self):
        cache = self.read("app/src/main/java/com/oagin/app/storage/PersistentGameDataCache.java")
        self.assertIn("public static boolean isValidationCached", cache)
        self.assertIn("public static void markValidationCached", cache)
        self.assertIn("isManifestContentCurrent(manifest, data, allowedExtraRelativePaths)", cache)
        self.assertIn("GAME_DATA_VALIDATION_CACHED", cache)
        q4 = self.read("app/src/main/java/com/oagin/app/engine/quake4/Quake4LaunchPlan.java")
        bfg = self.read("app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgLaunchPlan.java")
        self.assertIn('if (!pk4ValidationCached) validatePk4(archive)', q4)
        self.assertIn("QUAKE4_PK4_VALIDATION_CACHE_HIT", q4)
        self.assertIn('PersistentGameDataCache.isValidationCached(data, "bfg-resource-container", 1,', bfg)
        self.assertIn("BFG_RESOURCE_VALIDATION_CACHE_HIT", bfg)

        q4_status = self.read("app/src/main/java/com/oagin/app/engine/quake4/Quake4RuntimeStatus.java")
        bfg_status = self.read("app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgRuntimeStatus.java")
        bfg_loader = self.read("doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/Doom3BfgCoreLoader.java")
        self.assertIn('NativeArtifactHashCache.verify(context, "quake4", file, expected)', q4_status)
        self.assertIn('NativeArtifactHashCache.verify(context, "doom3bfg", library, expectedHash)', bfg_status)
        self.assertIn("verifyCachedLibraryHash(context, library, expectedHash)", bfg_loader)
        self.assertIn("BFG_CORE_HASH_CACHE_HIT", bfg_loader)
        q4_storage = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4PackageStorage.java")
        self.assertIn("QUAKE4_OVERLAY_VALIDATION_CACHE_HIT", q4_storage)
        self.assertIn("!overlayVerified && !matches(asset, entry)", q4_storage)

    def test_quake4_and_bfg_use_persistent_per_profile_cache_and_visible_progress(self):
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertEqual(2, main.count("PersistentGameDataCache.stageOrReuse("))
        self.assertIn("getOrCreatePersistentSessionDirectory(", main)
        self.assertIn("GAME_DATA_CACHE_HIT", self.read(
            "app/src/main/java/com/oagin/app/storage/PersistentGameDataCache.java"
        ))
        self.assertIn("showGameLaunchProgress(", main)
        self.assertIn("updateGameLaunchProgress(", main)
        self.assertIn("dismissGameLaunchProgress()", main)
        self.assertIn("gameLaunchInProgress", main)
        self.assertIn("gameLaunchProgressDialog.setIndeterminate(true)", main)

    def test_app_package_reuses_all_native_cores_without_selecting_engine_builds(self):
        marker = self.read(".oagin-build-engine-matrix")
        self.assertIn("engine=package", marker)
        workflow = self.read(".github/workflows/android-arm64-package-verified.yml")
        self.assertIn("Restore twelve independently built ARM64 engine artifacts", workflow)
        restore = workflow.split(
            "name: Restore twelve independently built ARM64 engine artifacts", 1
        )[1].split("\n      - name:", 1)[0]
        self.assertNotIn("build_quake4_android_arm64.sh", restore)
        self.assertNotIn("build_doom3bfg_android_arm64.sh", restore)


if __name__ == "__main__":
    unittest.main()
