from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PublicOaginStorageTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_android_manifest_declares_special_shared_storage_permission(self) -> None:
        manifest = self.read("app/src/main/AndroidManifest.xml")
        self.assertIn("android.permission.MANAGE_EXTERNAL_STORAGE", manifest)

    def test_shared_storage_layout_is_idempotent_and_includes_games_and_logs(self) -> None:
        source = self.read("app/src/main/java/com/oagin/app/storage/OAginStorageLayout.java")
        for required in ('ROOT_NAME = "OAgin"', 'GAMES_NAME = "Games"',
                        'LOGS_NAME = "Logs"', 'LOG_FILE_NAME = "oagin.log"',
                        'ensureStructure(File sharedStorageRoot)', 'createReadmeIfMissing',
                        'Files.isSymbolicLink', '"Jedi Knight II/GameData/base"',
                        '"Jedi Academy/GameData/base"', '"Quake II/rogue"'):
            with self.subTest(required=required):
                self.assertIn(required, source)

    def test_game_folders_are_created_only_by_verified_core_provisioning(self) -> None:
        layout = self.read("app/src/main/java/com/oagin/app/storage/OAginStorageLayout.java")
        provisioner = self.read("app/src/main/java/com/oagin/app/cores/CoreGameDirectoryProvisioner.java")
        self.assertNotIn("ensureNestedDirectory(games, relative, root)", layout)
        self.assertIn("CoreGameDirectoryProvisioner.provision", self.read("app/src/main/java/com/oagin/app/cores/EngineCoreInstaller.java"))
        self.assertIn("ensureDirectories(gamesRoot, directories)", provisioner)
        self.assertIn("Core install", provisioner)

    def test_public_storage_requires_user_granted_android_11_access(self) -> None:
        source = self.read("app/src/main/java/com/oagin/app/storage/OAginPublicStorage.java")
        self.assertIn("Environment.isExternalStorageManager()", source)
        self.assertIn("Build.VERSION_CODES.R", source)
        self.assertIn("OAginStorageLayout.ensureStructure", source)

    def test_main_activity_requests_permission_and_scans_shared_games(self) -> None:
        source = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn("promptForOaginSharedStorageAccess()", source)
        self.assertIn("Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION", source)
        self.assertIn("Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION", source)
        self.assertIn("OAginPublicStorage.hasAccess(this)", source)
        self.assertIn("storage.scanOaginGamesDirectory()", source)
        self.assertIn("SAF_GAME_FOLDER_PICKER_OPENED", source)

    def test_library_status_reports_automatic_public_game_folder_without_saf_tree(self) -> None:
        source = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn('folderHeadline = sharedGamesScanFailed ? "OAGIN/GAMES ACCESS ERROR"', source)
        self.assertIn('"OAGIN/GAMES CONNECTED"', source)
        self.assertIn('"OAGIN/GAMES + SAF CONNECTED"', source)
        self.assertIn('Automatic game library: /storage/emulated/0/OAgin/Games', source)
        self.assertIn('no game files detected yet; copy your legally obtained files here.', source)
        self.assertIn('additional SAF scan warning:', source)

    def test_shared_directory_scanner_returns_guarded_file_uris(self) -> None:
        source = self.read("app/src/main/java/com/oagin/app/storage/StorageRepository.java")
        self.assertIn("scanOaginGamesDirectory()", source)
        self.assertIn("Uri.fromFile(canonical)", source)
        self.assertIn("Files.isSymbolicLink", source)
        self.assertIn("MAX_DEPTH", source)
        self.assertIn("MAX_FILES", source)

    def test_app_and_staging_events_are_written_to_file_logger(self) -> None:
        logger = self.read("app/src/main/java/com/oagin/app/storage/OAginLogger.java")
        stager = self.read("app/src/main/java/com/oagin/app/storage/FileStager.java")
        activity = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn("OAginStorageLayout.LOGS_NAME", logger)
        self.assertIn("migrateFallbackLog", logger)
        self.assertIn("UNCAUGHT_JAVA_EXCEPTION", logger)
        self.assertIn("FILE_STAGING_START", stager)
        self.assertIn("FILE_STAGING_COMPLETE", stager)
        self.assertIn("FILE_STAGING_FAILED", stager)
        self.assertIn("GAME_LAUNCH_REQUEST", activity)
        self.assertIn("GAME_LAUNCH_FAILURE", activity)

    def test_app_release_version_is_incremented_for_the_feature(self) -> None:
        gradle = self.read("app/build.gradle")
        code = re.search(r"(?m)^\s*versionCode\s+(\d+)", gradle)
        name = re.search(r"(?m)^\s*versionName\s+'([^']+)'", gradle)
        self.assertIsNotNone(code)
        self.assertIsNotNone(name)
        self.assertGreaterEqual(int(code.group(1)), 93)
        self.assertEqual("0.5.85", name.group(1))


if __name__ == "__main__":
    unittest.main()
