from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN_ACTIVITY = ROOT / "app/src/main/java/com/oagin/app/MainActivity.java"


class MainActivityRuntimeInfoTests(unittest.TestCase):
    def test_runtime_info_routes_every_integrated_engine_adapter(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        helper_start = source.index("private RuntimeUiStatus inspectRuntimeUiStatus(EngineAdapter engine)")
        helper_end = source.index("\n    private String runtimeStatusMessage", helper_start)
        helper = source[helper_start:helper_end]
        for adapter in (
            "GzdoomRuntimeAdapter",
            "FteqwRuntimeAdapter",
            "Xash3dRuntimeAdapter",
            "OpenJkRuntimeAdapter",
            "ChocolateDoomRuntimeAdapter",
            "UHexen2RuntimeAdapter",
            "SeriousSamRuntimeAdapter",
            "QuakeSpasmRuntimeAdapter",
            "Ioquake3RuntimeAdapter",
            "Dhewm3RuntimeAdapter",
            "YamagiRuntimeAdapter",
            "Quake4RuntimeAdapter",
            "Doom3BfgRuntimeAdapter",
            "OutlastRuntimeAdapter",
        ):
            with self.subTest(adapter=adapter):
                self.assertIn(f"instanceof {adapter}", helper)
                self.assertIn(f"(({adapter}) engine).status()", helper)
        self.assertIn("s.summary()", helper)

    def test_runtime_readiness_is_inspected_once_on_a_background_executor(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        start = source.index("private void requestRuntimeStatusRefresh(boolean force)")
        end = source.index("\n    private RuntimeUiStatus inspectRuntimeUiStatus", start)
        helper = source[start:end]
        self.assertIn("runtimeStatusExecutor.execute", helper)
        self.assertIn("THREAD_PRIORITY_BACKGROUND", helper)
        self.assertIn("engineRuntimeStatusCache.putAll(refreshed)", helper)
        self.assertIn("runtimeStatusesLoaded = true", helper)
        self.assertIn('if ("library".equals(currentTab) || "mods".equals(currentTab)) renderTab();', helper)

    def test_successful_core_install_invalidates_and_rechecks_runtime_readiness(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        install_start = source.index("private void installCoreRelease(CoreRelease release)")
        install_end = source.index("\n    private void renderSettings", install_start)
        install = source[install_start:install_end]
        self.assertIn("ENGINE_CORE_INSTALL_COMPLETE", install)
        self.assertIn("invalidateRuntimeStatusAfterCoreInstall(release.engineId)", install)
        self.assertIn("ENGINE_CORE_INSTALL_FAILED", install)

        invalidation_start = source.index("private void invalidateRuntimeStatusAfterCoreInstall(String engineId)")
        invalidation_end = source.index("\n    private RuntimeUiStatus cachedRuntimeStatus", invalidation_start)
        invalidation = source[invalidation_start:invalidation_end]
        self.assertIn("runtimeStatusGeneration++;", invalidation)
        self.assertIn("engineRuntimeStatusCache.clear();", invalidation)
        self.assertIn("runtimeStatusesLoaded = false;", invalidation)
        self.assertIn("requestRuntimeStatusRefresh(true);", invalidation)

    def test_runtime_scan_cannot_overwrite_a_core_install_that_finishes_mid_scan(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        start = source.index("private void requestRuntimeStatusRefresh(boolean force)")
        end = source.index("\n    private RuntimeUiStatus inspectRuntimeUiStatus", start)
        helper = source[start:end]
        self.assertIn("final long requestedGeneration = runtimeStatusGeneration;", helper)
        self.assertIn("if (requestedGeneration != runtimeStatusGeneration)", helper)
        self.assertIn("ENGINE_RUNTIME_STATUS_REFRESH_SUPERSEDED", helper)
        self.assertIn("requestRuntimeStatusRefresh(true);", helper)
        self.assertLess(
            helper.index("runtimeStatusScanInProgress = false;"),
            helper.index("if (requestedGeneration != runtimeStatusGeneration)"),
        )

    def test_library_and_mods_rendering_do_not_inspect_native_runtime_directly(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        library_start = source.index("private void renderLibrary()")
        mods_start = source.index("private void renderMods()")
        mods_end = source.index("\n    private void addEngineCompatibilityCard", mods_start)
        library = source[library_start:mods_start]
        mods = source[mods_start:mods_end]
        self.assertIn("cachedRuntimeStatus(engine)", library)
        self.assertIn("cachedRuntimeStatus(profileEngine)", mods)
        self.assertNotIn(".status()", library)
        self.assertNotIn(".status()", mods)
        self.assertNotIn(".isRuntimeBundled()", library)
        self.assertNotIn(".isRuntimeBundled()", mods)
        self.assertEqual(mods.count("if (runtimeStatus == null || !runtimeStatus.ready)"), 13)

    def test_catalogue_only_engines_are_not_reported_as_unintegrated_adapters(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        self.assertIn("engine instanceof EngineDescriptor", source)
        self.assertIn("Catalogued only; Android runtime is not integrated", source)
        self.assertIn("Native package verified; device launch is not yet confirmed", source)
        self.assertIn("Catalogued only · Android runtime not integrated", source)
        self.assertIn("Native package verified · first device launch test not yet confirmed", source)
        self.assertIn("Catalogued only · this game mode has no integrated Android launch target", source)

    def test_game_details_and_runtime_diagnostics_share_the_same_status_source(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        self.assertIn('"\\nRuntime details: " + runtimeStatusMessage(engine)', source)
        self.assertIn("final EngineAdapter diagnosticEngine = engine;", source)
        self.assertIn(
            'dialog.setPositiveButton("RUNTIME INFO", (d, w) -> showRuntimeDiagnostics(diagnosticEngine))',
            source,
        )
        self.assertIn(
            'dialog.setPositiveButton("NOT AVAILABLE", (d, w) -> showRuntimeDiagnostics(diagnosticEngine))',
            source,
        )
        self.assertNotIn(
            'dialog.setPositiveButton("RUNTIME INFO", (d, w) -> showRuntimeDiagnostics(engine))',
            source,
        )
        self.assertIn('private String runtimeDiagnosticsMessage(EngineAdapter engine)', source)
        self.assertIn('blockers = status.blockers;', source)
        self.assertIn('warnings = status.warnings;', source)

    def test_game_details_offer_play_only_when_the_engine_supports_the_game_and_runtime_is_ready(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        self.assertIn('boolean engineSupportsGame = engine != null && engine.supportsGame(game.id);', source)
        self.assertIn('boolean campaignLaunchVerified = !"outlast-whistleblower".equals(game.id);', source)
        self.assertIn('if (engineSupportsGame && campaignLaunchVerified && runtimeAvailable && dataLaunchable)', source)
        self.assertIn('dialog.setPositiveButton("PLAY", (d, w) -> launchGameFromDetails(game))', source)
        self.assertIn('if (!engine.supportsGame(game.id))', source)
        self.assertIn("RuntimeUiStatus runtimeUiStatus = engine == null ? null : cachedRuntimeStatus(engine);", source)
        self.assertIn("boolean runtimeAvailable = engineSupportsGame && campaignLaunchVerified", source)

    def test_library_surfaces_installed_outlast_core_without_faking_game_data(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        library_start = source.index("private void renderLibrary()")
        mods_start = source.index("private void renderMods()")
        library = source[library_start:mods_start]
        self.assertIn("renderInstalledOutlastCoreCard();", library)
        helper_start = source.index("private void renderInstalledOutlastCoreCard()")
        helper_end = source.index("\n    private void renderMods()", helper_start)
        helper = source[helper_start:helper_end]
        self.assertIn('EngineCoreInstaller.readInstalled(this, "outlast")', helper)
        self.assertIn('"OUTLAST ENGINE CORE · INSTALLED"', helper)
        self.assertIn("installed.buildNumber", helper)
        self.assertIn("detectedGames.containsKey", helper)
        self.assertIn('boolean dataFound = detection != null && detectedGames.containsKey(game.id)', helper)
        self.assertIn('&& detection.isDetected() && !detection.matchedFiles.isEmpty();', helper)
        self.assertIn('"GAME DATA NOT IMPORTED · copy the Linux x86-64 installation', helper)
        self.assertIn('"GAME DATA SIGNATURE FOUND · full Linux installation is checked again before staging.', helper)
        self.assertIn("cachedRuntimeStatus(engine)", helper)
        self.assertIn('showGameDetails(game)', helper)

    def test_library_never_labels_an_unsupported_game_mode_as_runtime_available(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        self.assertIn('!engineSupportsGame', source)
        self.assertIn('this game mode has no integrated Android launch target', source)
        self.assertIn('first device launch test not yet confirmed', source)


    def test_outlast_game_details_dispatch_base_campaign_and_block_whistleblower(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        self.assertIn('else if (engine instanceof OutlastRuntimeAdapter) launchOutlastProfile(game.id, profileId);', source)
        self.assertIn('if ("outlast-whistleblower".equals(game.id))', source)
        self.assertIn('Whistleblower campaign activation is not verified; launch remains blocked', source)

    def test_launch_failures_include_engine_details_and_success_toast_is_not_overclaimed(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        self.assertIn('Log.e("OAgin.Launch", "Game-data staging or Android Activity hand-off failed for " + gameId, e);', source)
        self.assertIn('private void showLaunchFailureDialog(String engineName, String message)', source)
        self.assertIn('native process may have crashed', source)
        self.assertIn('native gameplay has not yet been confirmed', source)


if __name__ == "__main__":
    unittest.main()
