from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

LAUNCH_METHODS = (
    "launchGzdoomProfile",
    "launchChocolateDoomProfile",
    "launchUHexen2Profile",
    "launchSeriousSamProfile",
    "launchFteqwProfile",
    "launchOpenJkProfile",
    "launchIoquake3Profile",
    "launchOutlastProfile",
    "launchDoom3BfgProfile",
    "launchDhewm3Profile",
    "launchQuakeSpasmProfile",
    "launchQuake4Profile",
    "launchYamagiProfile",
    "launchQ2ReproProfile",
    "launchXash3dProfile",
    "launchCorePluginProfile",
)


class UniversalCoreLaunchProgressTests(unittest.TestCase):
    def setUp(self) -> None:
        self.activity = (ROOT / "app/src/main/java/com/oagin/app/MainActivity.java").read_text(
            encoding="utf-8"
        )

    def method_prefix_to_executor(self, method_name: str) -> str:
        marker = f"private void {method_name}("
        start = self.activity.find(marker)
        self.assertGreaterEqual(start, 0, f"Missing launch method: {method_name}")
        executor = self.activity.find("executor.execute(() -> {", start)
        self.assertGreater(executor, start, f"{method_name} has no async launch executor")
        return self.activity[start:executor]

    def test_every_launchable_core_route_shows_the_shared_loading_screen(self) -> None:
        self.assertEqual(16, len(LAUNCH_METHODS))
        for method in LAUNCH_METHODS:
            with self.subTest(method=method):
                prefix = self.method_prefix_to_executor(method)
                self.assertIn(
                    "showLaunchLoadingScreen(game.title, adapter.displayName());",
                    prefix,
                )

    def test_every_launchable_core_route_reports_copy_progress_and_closes_overlay(self) -> None:
        for method in LAUNCH_METHODS:
            with self.subTest(method=method):
                prefix = self.method_prefix_to_executor(method)
                executor = self.activity.find("executor.execute(() -> {", self.activity.find(
                    f"private void {method}("
                ))
                completion = self.activity.find("final String launchFailure = failure;", executor)
                self.assertGreater(completion, executor, f"{method} has no completion path")
                launch_body = self.activity[executor:completion]
                self.assertIn("launchStageProgressListener()", launch_body)
                self.assertIn("updateLaunchLoadingStatus(\"Game files are ready", launch_body)
                completion_callback = self.activity[completion:completion + 260]
                self.assertIn("dismissLaunchLoadingScreen();", completion_callback)

    def test_common_cache_and_special_core_reuse_paths_all_report_progress(self) -> None:
        self.assertEqual(
            15,
            self.activity.count("FileStager.stageEntriesCached(this, stageEntries, session,"),
        )
        self.assertIn(
            "FileStager.stageEntries(this, stageEntries, session,\n"
            "                            com.oagin.app.storage.FileStager.DEFAULT_MAX_FILE_BYTES,\n"
            "                            com.oagin.app.storage.FileStager.DEFAULT_MAX_TOTAL_BYTES, launchStageProgressListener());",
            self.activity,
        )
        self.assertIn(
            "FileStager.stageEntries(this, importEntries, session,\n"
            "                                com.oagin.app.storage.FileStager.DEFAULT_MAX_FILE_BYTES,\n"
            "                                com.oagin.app.storage.FileStager.DEFAULT_MAX_TOTAL_BYTES, launchStageProgressListener());",
            self.activity,
        )
        self.assertEqual(18, self.activity.count("launchStageProgressListener()"))

    def test_loading_screen_is_fullscreen_non_cancelable_and_auditable(self) -> None:
        for contract in (
            "new Dialog(this)",
            "dialog.requestWindowFeature(Window.FEATURE_NO_TITLE)",
            "dialog.setCancelable(false)",
            "dialog.setCanceledOnTouchOutside(false)",
            "WindowManager.LayoutParams.MATCH_PARENT",
            "ProgressBar spinner = new ProgressBar(this)",
            "spinner.setIndeterminate(true)",
            "GAME_LAUNCH_LOADING_SCREEN_SHOWN",
            "GAME_LAUNCH_LOADING_SCREEN_DISMISSED",
            "gameLaunchInProgress",
            "formatLaunchBytes(totalBytesCopied)",
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, self.activity)

    def test_catalogue_only_engine_descriptors_are_not_counted_as_launchable_routes(self) -> None:
        registry = (ROOT / "app/src/main/java/com/oagin/app/engine/EngineRegistry.java").read_text(
            encoding="utf-8"
        )
        self.assertIn('descriptor("zandronum"', registry)
        self.assertIn('descriptor("darkplaces"', registry)
        self.assertIn("add(map, new OpenJkRuntimeAdapter());", registry)
        self.assertNotIn('descriptor("openjk-jko-mp"', registry)
        spec = (ROOT / "app/src/main/java/com/oagin/app/engine/openjk/OpenJkRuntimeSpec.java").read_text(encoding="utf-8")
        self.assertIn('Arrays.asList("jko", "jka", "jka-mp", "jko-mp")', spec)
        self.assertEqual(17, self.activity.count("showLaunchLoadingScreen(game.title, adapter.displayName());"))


if __name__ == "__main__":
    unittest.main()
