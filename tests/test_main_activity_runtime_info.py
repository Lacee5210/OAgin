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
        self.assertIn("Android runtime verified and available", source)

    def test_game_details_and_runtime_diagnostics_share_the_same_status_source(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        self.assertIn('"\\nRuntime details: " + runtimeStatusMessage(game, engine)', source)
        self.assertIn('dialog.setPositiveButton("RUNTIME INFO", (d, w) -> showRuntimeDiagnostics(game, engine))', source)
        self.assertIn('private String runtimeDiagnosticsMessage(GameDefinition game, EngineAdapter engine)', source)
        self.assertIn('private String runtimeStatusMessage(GameDefinition game, EngineAdapter engine)', source)
        self.assertIn('runtimeStatusForGame(game.id)', source)
        self.assertIn('private String runtimeDiagnosticsMessage(EngineAdapter engine)', source)
        self.assertIn('blockers = status.blockers;', source)
        self.assertIn('warnings = status.warnings;', source)

    def test_game_details_offer_play_only_when_data_and_runtime_are_ready(self) -> None:
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        self.assertIn('if (runtimeAvailable && dataLaunchable)', source)
        self.assertIn('dialog.setPositiveButton("PLAY", (d, w) -> launchGameFromDetails(game))', source)
        self.assertIn('if (!isRuntimeReadyForGame(game, engine))', source)


if __name__ == "__main__":
    unittest.main()
