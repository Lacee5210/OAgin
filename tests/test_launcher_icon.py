from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANDROID = "{http://schemas.android.com/apk/res/android}"


class LauncherIconTests(unittest.TestCase):
    def test_application_uses_adaptive_oagin_launcher_icon(self) -> None:
        manifest = ET.parse(ROOT / "app/src/main/AndroidManifest.xml").getroot()
        application = manifest.find("application")
        self.assertIsNotNone(application)
        self.assertEqual(application.attrib.get(ANDROID + "icon"), "@mipmap/ic_launcher")
        self.assertEqual(application.attrib.get(ANDROID + "roundIcon"), "@mipmap/ic_launcher")

        icon_path = ROOT / "app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml"
        icon = ET.parse(icon_path).getroot()
        self.assertEqual(icon.tag, "adaptive-icon")
        background = icon.find("background")
        foreground = icon.find("foreground")
        self.assertIsNotNone(background)
        self.assertIsNotNone(foreground)
        self.assertEqual(background.attrib.get(ANDROID + "drawable"), "@android:color/black")
        self.assertEqual(foreground.attrib.get(ANDROID + "drawable"), "@drawable/oagin_launcher_foreground")

    def test_foreground_is_the_supplied_oagin_artwork_in_webp_format(self) -> None:
        artwork = ROOT / "app/src/main/res/drawable-nodpi/oagin_launcher_foreground.webp"
        data = artwork.read_bytes()
        self.assertGreater(len(data), 1000)
        self.assertEqual(data[:4], b"RIFF")
        self.assertEqual(data[8:12], b"WEBP")

    def test_adaptive_icon_resource_is_valid_for_the_minimum_android_version(self) -> None:
        gradle = (ROOT / "app/build.gradle").read_text(encoding="utf-8")
        self.assertIn("minSdk 29", gradle)
        self.assertTrue((ROOT / "app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml").is_file())


if __name__ == "__main__":
    unittest.main()
