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


if __name__ == "__main__":
    unittest.main()
