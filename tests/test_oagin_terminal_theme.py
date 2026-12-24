from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "app/src/main/java/com/oagin/app/MainActivity.java"
STYLES = ROOT / "app/src/main/res/values/styles.xml"
GRADLE = ROOT / "app/build.gradle"


class OaginTerminalThemeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.main = MAIN.read_text(encoding="utf-8")
        self.styles = STYLES.read_text(encoding="utf-8")
        self.gradle = GRADLE.read_text(encoding="utf-8")

    def test_terminal_palette_uses_black_amber_cyan_and_copper(self) -> None:
        required = (
            "BG = 0xFF030303",
            "PANEL = 0xFF0A0908",
            "PANEL_ALT = 0xFF12100D",
            "TEXT = 0xFFFF9A22",
            "MUTED = 0xFF8A642F",
            "ORANGE = 0xFFFF9100",
            "CYAN = 0xFF00EAF5",
            "PANEL_EDGE = 0xFF604016",
        )
        for marker in required:
            with self.subTest(marker=marker):
                self.assertIn(marker, self.main)
        self.assertNotIn("0xFF070B14", self.main)
        self.assertNotIn("0xFF42E8F5", self.main)

    def test_terminal_header_and_shared_text_use_monospaced_type(self) -> None:
        self.assertIn('text("OAgin", 20, ORANGE, true)', self.main)
        self.assertIn('text("v" + BuildConfig.VERSION_NAME, 10, CYAN, true)', self.main)
        self.assertNotIn('text("OAGIN_TERMINAL_V" + BuildConfig.VERSION_NAME', self.main)
        self.assertNotIn('text("CORE_UPLINK_PROTOCOL  /  GAME_LIBRARY"', self.main)
        self.assertIn("t.setTypeface(Typeface.MONOSPACE, bold ? Typeface.BOLD : Typeface.NORMAL)", self.main)
        self.assertIn('<item name="android:fontFamily">monospace</item>', self.styles)
        self.assertIn('<item name="android:statusBarColor">#FF030303</item>', self.styles)
        self.assertIn('<item name="android:navigationBarColor">#FF030303</item>', self.styles)
        self.assertIn('<item name="android:alertDialogTheme">@style/OaginAlertDialogTheme</item>', self.styles)
        self.assertIn('<style name="OaginAlertDialogTheme"', self.styles)
        self.assertIn('android:buttonBarPositiveButtonStyle', self.styles)
        self.assertIn('android:buttonBarNegativeButtonStyle', self.styles)
        self.assertIn('@drawable/oagin_dialog_surface', self.styles)
        self.assertIn('@drawable/oagin_dialog_button_primary', self.styles)
        self.assertIn('@drawable/oagin_dialog_button_secondary', self.styles)

    def test_cards_buttons_and_navigation_use_chamfered_ripple_surfaces(self) -> None:
        self.assertIn("box.setBackground(angularBackground(PANEL, PANEL_EDGE, 1.0f, 13.0f));", self.main)
        self.assertIn("return new RippleDrawable(ColorStateList.valueOf(0x33FFFFFF)", self.main)
        self.assertIn("new AngularSurfaceDrawable(", self.main)
        self.assertIn("path.moveTo(left + cut, top);", self.main)
        self.assertIn("path.lineTo(right, top + cut);", self.main)
        self.assertIn("path.lineTo(left, bottom - cut);", self.main)
        self.assertIn("b.setBackground(angularBackground(selected ? ORANGE : PANEL,", self.main)
        self.assertIn("b.setBackground(angularBackground(primary ? ORANGE : PANEL_ALT,", self.main)

    def test_launch_progress_surface_uses_the_same_terminal_language(self) -> None:
        start = self.main.index("private void showLaunchLoadingScreen(")
        end = self.main.index("private void updateLaunchLoadingStatus(", start)
        loading = self.main[start:end]
        self.assertIn("angularBackground(PANEL, PANEL_EDGE", loading)
        self.assertIn('text("OAgin", 10, ORANGE, true)', loading)
        self.assertIn("text(gameTitle == null ? \"STARTING_GAME\" : gameTitle, 22, ORANGE, true)", loading)
        self.assertIn("ColorStateList.valueOf(CYAN)", loading)

    def test_current_app_version_retains_the_oagin_terminal_theme(self) -> None:
        code = re.search(r"(?m)^\s*versionCode\s+(\d+)", self.gradle)
        name = re.search(r"(?m)^\s*versionName\s+'([^']+)'", self.gradle)
        self.assertIsNotNone(code)
        self.assertIsNotNone(name)
        self.assertEqual("108", code.group(1))
        self.assertEqual("0.5.100", name.group(1))


if __name__ == "__main__":
    unittest.main()
