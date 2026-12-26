from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "app/src/main/java/com/oagin/app/MainActivity.java"
INSTALLER = ROOT / "app/src/main/java/com/oagin/app/cores/EngineCoreInstaller.java"
UPDATES = ROOT / "app/src/main/java/com/oagin/app/updates/AppUpdateRepository.java"
GRADLE = ROOT / "app/build.gradle"
MATRIX = ROOT / ".oagin-build-engine-matrix"


class OaginStorageLifecycleTests(unittest.TestCase):
    def test_core_cleanup_preserves_active_and_loaded_versions(self) -> None:
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("removed += cleanupOldVersions(engineRoot, active.version", source)
        self.assertNotIn("cleanupOldVersions(engineRoot, release.version()", source)
        self.assertIn("hasAuxiliaryEngineProcess(context)", source)
        self.assertIn("activeVersion.equals(version)", source)
        self.assertIn("loadedVersion.equals(version)", source)
        self.assertIn("cleanupObsoleteInstallations(Context context)", source)

    def test_core_removal_is_confined_and_refuses_loaded_native_code(self) -> None:
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("public static boolean remove(Context context, String engineId)", source)
        self.assertIn("EngineCoreLoader.loadedVersion(engineId)", source)
        self.assertIn("hasAuxiliaryEngineProcess(context)", source)
        self.assertIn("removeCoreDirectory(rawRoot.getCanonicalFile(), engineId, loadedVersion)", source)
        self.assertIn("private static boolean deleteTreeSafely", source)
        main = MAIN.read_text(encoding="utf-8")
        self.assertIn('button(loaded ? "RESTART TO REMOVE CORE" : "REMOVE CORE", false)', main)
        self.assertIn("Your imported game files, profiles, configuration and saved games will be kept.", main)

    def test_app_update_cleanup_is_private_and_filename_scoped(self) -> None:
        source = UPDATES.read_text(encoding="utf-8")
        self.assertIn("cleanupDownloadedApks(Context context)", source)
        self.assertIn('new File(privateFiles, "app-updates")', source)
        self.assertIn("OAgin-v[0-9]+", source)
        self.assertIn("cleanupDownloadedApks(getApplicationContext())", MAIN.read_text(encoding="utf-8"))

    def test_release_matrix_marker_is_valid_for_isolated_engine_or_package_stage(self) -> None:
        marker = MATRIX.read_text(encoding="utf-8")
        selected = next((line.split("=", 1)[1] for line in marker.splitlines()
                         if line.startswith("engine=")), "")
        # This marker is changed per isolated workflow. Accept either the
        # package-only synchronization pass or a single supported engine build.
        self.assertIn(selected, (
            "package", "chocolate-doom", "uhexen2", "serioussam", "quakespasm",
            "ioquake3", "dhewm3", "yamagi", "fteqw", "gzdoom", "openjk",
            "quake4", "outlast", "rtcw", "doom3bfg", "nfsmw-xbox", "nfsmw-pc",
        ))
        gradle = GRADLE.read_text(encoding="utf-8")
        self.assertIn("versionCode 120", gradle)
        self.assertIn("versionName '0.5.112'", gradle)


if __name__ == "__main__":
    unittest.main()
