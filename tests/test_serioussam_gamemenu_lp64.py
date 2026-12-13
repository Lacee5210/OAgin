from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME_MENU = (
    "serioussam-runtime/src/main/jni/SeriousSam/"
    "Serious-Engine/Sources/SeriousSam/GUI/Menus/GameMenu.cpp"
)


class SeriousSamGameMenuLP64Tests(unittest.TestCase):
    def test_start_menu_clamp_uses_matching_index_types(self) -> None:
        source = (ROOT / GAME_MENU).read_text(encoding="utf-8")
        self.assertIn(
            "gm_iListOffset = Clamp(gm_iListOffset, INDEX(0), "
            "Max(INDEX(0), gm_ctListTotal - gm_ctListVisible));",
            source,
        )
        self.assertNotIn(
            "gm_iListOffset = Clamp(gm_iListOffset, 0L, "
            "Max(0L, gm_ctListTotal - gm_ctListVisible));",
            source,
        )

    def test_scroll_list_and_start_menu_use_index_sized_bounds(self) -> None:
        source = (ROOT / GAME_MENU).read_text(encoding="utf-8")
        self.assertIn(
            "gm_iListOffset = Clamp(gm_iListOffset, INDEX(0), "
            "INDEX(gm_ctListTotal - gm_ctListVisible));",
            source,
        )


if __name__ == "__main__":
    unittest.main()
