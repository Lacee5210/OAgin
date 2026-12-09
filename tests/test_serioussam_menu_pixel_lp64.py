from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MENU_SOURCE = (
    "serioussam-runtime/src/main/jni/SeriousSam/"
    "Serious-Engine/Sources/SeriousSam/GUI/Menus/Menu.cpp"
)


class SeriousSamMenuPixelLP64Tests(unittest.TestCase):
    def test_cursor_clamps_use_pix_typed_bounds(self) -> None:
        source = (ROOT / MENU_SOURCE).read_text(encoding="utf-8")
        self.assertIn(
            "_pixCursorPosI = Clamp(_pixCursorPosI, PIX(0), dpMenu.GetWidth());",
            source,
        )
        self.assertIn(
            "_pixCursorPosJ = Clamp(_pixCursorPosJ, PIX(0), dpMenu.GetHeight());",
            source,
        )
        self.assertNotIn("_pixCursorPosI = Clamp(_pixCursorPosI, 0L,", source)
        self.assertNotIn("_pixCursorPosJ = Clamp(_pixCursorPosJ, 0L,", source)

    def test_audio_api_menu_selection_clamp_uses_index_bounds(self) -> None:
        source = (ROOT / (
            "serioussam-runtime/src/main/jni/SeriousSam/"
            "Serious-Engine/Sources/SeriousSam/GUI/Menus/MenuActions.cpp"
        )).read_text(encoding="utf-8")
        self.assertIn(
            'gmCurrent.gm_mgAudioAPITrigger.mg_iSelected = Clamp('
            '_pShell->GetINDEX("snd_iInterface"), INDEX(0), INDEX(2));',
            source,
        )
        self.assertNotIn(
            'gmCurrent.gm_mgAudioAPITrigger.mg_iSelected = Clamp('
            '_pShell->GetINDEX("snd_iInterface"), 0L, 2L);',
            source,
        )

    def test_network_start_menu_clamps_use_index_bounds(self) -> None:
        source = (ROOT / (
            "serioussam-runtime/src/main/jni/SeriousSam/"
            "Serious-Engine/Sources/SeriousSam/GUI/Menus/MNetworkStart.cpp"
        )).read_text(encoding="utf-8")
        self.assertIn(
            'gm_mgGameType.mg_iSelected = Clamp(_pShell->GetINDEX('
            '"gam_iStartMode"), INDEX(0), '
            'INDEX(ctGameTypeRadioTexts - INDEX(1)));',
            source,
        )
        self.assertIn(
            'gm_mgWaitAllPlayers.mg_iSelected = Clamp(_pShell->GetINDEX('
            '"gam_bWaitAllPlayers"), INDEX(0), INDEX(1));',
            source,
        )
        self.assertNotIn('"gam_iStartMode"), 0L, ctGameTypeRadioTexts - 1L', source)
        self.assertNotIn('"gam_bWaitAllPlayers"), 0L, 1L', source)

    def test_split_start_menu_clamps_use_index_bounds(self) -> None:
        source = (ROOT / (
            "serioussam-runtime/src/main/jni/SeriousSam/"
            "Serious-Engine/Sources/SeriousSam/GUI/Menus/MSplitStart.cpp"
        )).read_text(encoding="utf-8")
        self.assertIn(
            'gm_mgGameType.mg_iSelected = Clamp(_pShell->GetINDEX('
            '"gam_iStartMode"), INDEX(0), '
            'INDEX(ctGameTypeRadioTexts - INDEX(1)));',
            source,
        )
        self.assertIn(
            '_pShell->SetINDEX("gam_ctMaxPlayers", '
            'ClampDn(_pShell->GetINDEX("gam_ctMaxPlayers"), INDEX(4)));',
            source,
        )

    def test_video_setup_preference_clamp_uses_index_bounds(self) -> None:
        source = (ROOT / (
            "serioussam-runtime/src/main/jni/SeriousSam/"
            "Serious-Engine/Sources/SeriousSam/GLSettings.cpp"
        )).read_text(encoding="utf-8")
        self.assertIn(
            "sam_iVideoSetup = Clamp( sam_iVideoSetup, INDEX(0), INDEX(3));",
            source,
        )
        self.assertNotIn(
            "sam_iVideoSetup = Clamp( sam_iVideoSetup, 0L, 3L);",
            source,
        )

    def test_serioussam_fps_limits_use_index_bounds(self) -> None:
        source = (ROOT / (
            "serioussam-runtime/src/main/jni/SeriousSam/"
            "Serious-Engine/Sources/SeriousSam/SeriousSam.cpp"
        )).read_text(encoding="utf-8")
        self.assertIn(
            "sam_iMaxFPSActive   = ClampDn( sam_iMaxFPSActive, INDEX(1));",
            source,
        )
        self.assertIn(
            "sam_iMaxFPSInactive = ClampDn( sam_iMaxFPSInactive, INDEX(1));",
            source,
        )
        self.assertIn("iMaxFPS = ClampDn(iMaxFPS, INDEX(60));", source)

    def test_variable_list_clamp_uses_index_bounds(self) -> None:
        source = (ROOT / (
            "serioussam-runtime/src/main/jni/SeriousSam/"
            "Serious-Engine/Sources/SeriousSam/VarList.cpp"
        )).read_text(encoding="utf-8")
        self.assertIn(
            "vs_iValue = Clamp(vs_iValue, INDEX(0), INDEX(vs_ctValues-INDEX(1)));",
            source,
        )
        self.assertNotIn("vs_iValue = Clamp(vs_iValue, 0L, vs_ctValues-1L);", source)


if __name__ == "__main__":
    unittest.main()
