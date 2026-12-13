from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN_ACTIVITY = ROOT / "app/src/main/java/com/oagin/app/MainActivity.java"


class MainActivityRuntimeInfoTests(unittest.TestCase):
    def test_runtime_info_routes_every_integrated_engine_adapter(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        helper_start = source.index("private String runtimeStatusMessage(EngineAdapter engine)")
        helper_end = source.index("\n    private void showGameDetails", helper_start)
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
        ):
            with self.subTest(adapter=adapter):
                self.assertIn(f"instanceof {adapter}", helper)
                self.assertIn("status().summary()", helper)

    def test_catalogue_only_engines_are_not_reported_as_unintegrated_adapters(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        self.assertIn("engine instanceof EngineDescriptor", source)
        self.assertIn("Catalogued only; Android runtime is not integrated", source)
        self.assertIn("Engine adapter integrated; ARM64 runtime verification pending", source)
        self.assertIn("Catalogued only · Android runtime not integrated", source)
        self.assertIn("Native package verified · first device launch test not yet confirmed", source)
        self.assertIn("Catalogued only · this game mode has no integrated Android launch target", source)

    def test_game_details_and_runtime_diagnostics_share_the_same_status_source(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        self.assertIn('"\\nRuntime details: " + runtimeStatusMessage(engine)', source)
        self.assertIn('dialog.setPositiveButton("RUNTIME INFO", (d, w) -> showRuntimeDiagnostics(engine))', source)
        self.assertIn('private String runtimeDiagnosticsMessage(EngineAdapter engine)', source)
        self.assertIn('blockers = status.blockers;', source)
        self.assertIn('warnings = status.warnings;', source)

    def test_game_details_offer_play_only_when_the_engine_supports_the_game_and_runtime_is_ready(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        self.assertIn('boolean engineSupportsGame = engine != null && engine.supportsGame(game.id);', source)
        self.assertIn('if (engineSupportsGame && runtimeAvailable && dataLaunchable)', source)
        self.assertIn('dialog.setPositiveButton("PLAY", (d, w) -> launchGameFromDetails(game))', source)
        self.assertIn('if (!engine.supportsGame(game.id))', source)
        self.assertIn('if (!engine.isRuntimeBundled())', source)

    def test_library_never_labels_an_unsupported_game_mode_as_runtime_available(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        self.assertIn('!engineSupportsGame', source)
        self.assertIn('this game mode has no integrated Android launch target', source)
        self.assertIn('first device launch test not yet confirmed', source)

    def test_launch_failures_include_engine_details_and_success_toast_is_not_overclaimed(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        self.assertIn('Log.e("OAgin.Launch", "Game-data staging or Android Activity hand-off failed for " + gameId, e);', source)
        self.assertIn('private void showLaunchFailureDialog(String engineName, String message)', source)
        self.assertIn('native process may have crashed', source)
        self.assertIn('native gameplay has not yet been confirmed', source)


if __name__ == "__main__":
    unittest.main()
