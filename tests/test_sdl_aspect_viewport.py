from __future__ import annotations

import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class SdlAspectViewportTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_viewport_geometry_preserves_the_full_measured_display_aspect(self):
        javac = shutil.which("javac")
        java = shutil.which("java")
        if not javac or not java:
            self.skipTest("JDK is required to exercise the pure Java viewport geometry.")
        source = ROOT / "oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginViewportGeometry.java"
        harness = """package com.oagin.touchcontrols;\n\npublic final class ViewportGeometryHarness {
            private static void expect(int width, int height, int expectedWidth, int expectedHeight) {
                OaginViewportGeometry.Size size = OaginViewportGeometry.fitToDisplay(width, height);
                if (size.width != expectedWidth || size.height != expectedHeight) {
                    throw new AssertionError(width + "x" + height + " -> " +
                        size.width + "x" + size.height + ", expected " +
                        expectedWidth + "x" + expectedHeight);
                }
                if (size.width > width || size.height > height) {
                    throw new AssertionError("Viewport exceeded available bounds.");
                }
            }

            private static void expectCentered16By9(int width, int height, int expectedWidth, int expectedHeight) {
                OaginViewportGeometry.Size size = OaginViewportGeometry.fit(width, height);
                if (size.width != expectedWidth || size.height != expectedHeight) {
                    throw new AssertionError(width + "x" + height + " -> " +
                        size.width + "x" + size.height + ", expected centered 16:9 " +
                        expectedWidth + "x" + expectedHeight);
                }
            }

            public static void main(String[] args) {
                expect(1536, 695, 1536, 695);
                expect(2388, 1080, 2388, 1080);
                expect(1920, 1080, 1920, 1080);
                expect(1440, 900, 1440, 900);
                expect(800, 600, 800, 600);
                expect(695, 1536, 695, 1536);
                expect(0, 695, 0, 0);

                OaginViewportGeometry.Size legacy = OaginViewportGeometry.fit(1536, 695);
                if (legacy.width != 1236 || legacy.height != 695) {
                    throw new AssertionError("Explicit legacy contain helper changed.");
                }
                expectCentered16By9(2388, 1080, 1920, 1080);
                expectCentered16By9(1920, 1080, 1920, 1080);

                boolean rejected = false;
                try {
                    OaginViewportGeometry.fit(1536, 695, Float.NaN);
                } catch (IllegalArgumentException expected) {
                    rejected = true;
                }
                if (!rejected) throw new AssertionError("Invalid aspect ratio was accepted.");
                System.out.println("PASS: 7 full-display geometries, 2 centered 16:9 layouts, legacy contain helper and invalid-ratio rejection.");
            }
        }"""
        with tempfile.TemporaryDirectory(prefix="oagin-viewport-") as temporary:
            output = pathlib.Path(temporary)
            harness_path = output / "ViewportGeometryHarness.java"
            harness_path.write_text(harness, encoding="utf-8")
            compiled = subprocess.run(
                [javac, "-Xlint:all", "-d", str(output), str(source), str(harness_path)],
                text=True, capture_output=True,
            )
            self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
            executed = subprocess.run(
                [java, "-cp", str(output), "com.oagin.touchcontrols.ViewportGeometryHarness"],
                text=True, capture_output=True,
            )
            self.assertEqual(executed.returncode, 0, executed.stdout + executed.stderr)
            self.assertIn("7 full-display geometries, 2 centered 16:9 layouts", executed.stdout)

    def test_android_viewport_keeps_legacy_16_by_9_default_and_native_aspect_opt_in(self):
        source = self.read(
            "oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginGameViewport.java"
        )
        self.assertIn("setBackgroundColor(Color.BLACK)", source)
        self.assertIn("OaginViewportGeometry.fit(availableWidth, availableHeight)", source)
        self.assertIn("OaginViewportGeometry.fitToDisplay(availableWidth, availableHeight)", source)
        self.assertIn("OaginViewportGeometry.Size size = useDisplayAspect", source)
        self.assertIn("? OaginViewportGeometry.fitToDisplay", source)
        self.assertIn(": OaginViewportGeometry.fit(availableWidth, availableHeight)", source)
        self.assertIn("(availableWidth - viewportWidth) / 2", source)
        self.assertIn("(availableHeight - viewportHeight) / 2", source)
        self.assertIn("this(context, content, false)", source)

    def test_sdl_aspect_viewport_patcher_is_idempotent_and_fails_closed(self):
        script = ROOT / "tools/patch_sdl_aspect_viewport.py"
        with tempfile.TemporaryDirectory(prefix="oagin-sdl-viewport-patch-") as temporary:
            activity = pathlib.Path(temporary) / "SDLActivity.java"
            activity.write_text(
                "package com.oagin.openjk.sdl;\n"
                "import android.widget.RelativeLayout;\n"
                "class SDLActivity {\n"
                "  void create() {\n"
                "    mLayout.addView(mSurface, new RelativeLayout.LayoutParams("
                "RelativeLayout.LayoutParams.MATCH_PARENT, RelativeLayout.LayoutParams.MATCH_PARENT));\n"
                "    setContentView(mLayout);\n"
                "  }\n"
                "}\n",
                encoding="utf-8",
            )
            command = [sys.executable, str(script), "--activity", str(activity)]
            for _ in range(2):
                result = subprocess.run(command, text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

            patched = activity.read_text(encoding="utf-8")
            self.assertEqual(patched.count("import com.oagin.touchcontrols.OaginGameViewport;"), 1)
            self.assertEqual(patched.count("new OaginGameViewport(this, mLayout)"), 1)
            self.assertNotIn("setContentView(mLayout);", patched)

            native_command = command + ["--native-aspect"]
            upgraded = subprocess.run(native_command, text=True, capture_output=True)
            self.assertEqual(upgraded.returncode, 0, upgraded.stdout + upgraded.stderr)
            native_patched = activity.read_text(encoding="utf-8")
            self.assertEqual(native_patched.count("new OaginGameViewport(this, mLayout, true)"), 1)
            repeated = subprocess.run(native_command, text=True, capture_output=True)
            self.assertEqual(repeated.returncode, 0, repeated.stdout + repeated.stderr)
            self.assertEqual(activity.read_text(encoding="utf-8"), native_patched)

            legacy_again = subprocess.run(command, text=True, capture_output=True)
            self.assertEqual(legacy_again.returncode, 0, legacy_again.stdout + legacy_again.stderr)
            self.assertIn("new OaginGameViewport(this, mLayout)", activity.read_text(encoding="utf-8"))

            unexpected = pathlib.Path(temporary) / "UnexpectedActivity.java"
            unexpected.write_text(
                "package example;\nclass UnexpectedActivity { void create() { setContentView(other); } }",
                encoding="utf-8",
            )
            rejected = subprocess.run(
                [sys.executable, str(script), "--activity", str(unexpected)],
                text=True, capture_output=True,
            )
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn("Unexpected SDL root content view", rejected.stderr)


if __name__ == "__main__":
    unittest.main()
