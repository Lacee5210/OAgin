import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SHARED = ROOT / "oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java"
IOQUAKE = ROOT / "ioquake3-runtime/src/main/java/com/oagin/ioquake3/Ioquake3TouchControls.java"


class TouchControlsIntegrationTests(unittest.TestCase):
    def test_look_touch_positions_absolute_pointer_before_relative_drag(self):
        source = SHARED.read_text(encoding="utf-8")
        self.assertIn("public boolean absolutePointerOnLookStart = true;", source)
        self.assertIn("c.absolutePointerOnLookStart = absolutePointerOnLookStart;", source)
        absolute = "sink.mouse(mouseButtonState, MotionEvent.ACTION_MOVE, x, y, false);"
        relative = "dx * config.sensitivity, dy * config.sensitivity, true);"
        self.assertIn(absolute, source)
        self.assertIn(relative, source)
        self.assertLess(source.index(absolute),
                        source.index("sink.lookTouch(MotionEvent.ACTION_DOWN, x, y, 0f, 0f);"))
        self.assertIn("clickAt(x, y);", source)

    def test_openarena_uses_the_shared_pointer_enabled_touch_profile(self):
        source = IOQUAKE.read_text(encoding="utf-8")
        self.assertIn("extends OaginTouchControlsView", source)
        self.assertIn('c.profileId = "ioquake3-openarena";', source)
        self.assertIn("c.absolutePointerOnLookStart = true;", source)
        self.assertIn("c.fireMouseMask = 1;", source)
        self.assertIn("c.aimMouseMask = 2;", source)

    def test_touch_cancel_and_activity_pause_release_pressed_inputs(self):
        source = SHARED.read_text(encoding="utf-8")
        activity = (ROOT / "ioquake3-runtime/src/main/java/com/oagin/ioquake3/Ioquake3Activity.java").read_text(
            encoding="utf-8")
        self.assertIn("if (action == MotionEvent.ACTION_CANCEL)", source)
        self.assertIn("releaseAll();", source)
        self.assertIn("if (touchControls != null) touchControls.releaseAll();", activity)


if __name__ == "__main__":
    unittest.main()
