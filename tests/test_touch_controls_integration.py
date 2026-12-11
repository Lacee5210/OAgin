import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOUCH = (ROOT / "oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java").read_text()
SDL = (ROOT / "ioquake3-runtime/src/main/java/com/oagin/ioquake3/sdl/SDLActivity.java").read_text()
IOQ3_INPUT = (ROOT / "ioquake3-runtime/src/main/java/com/oagin/ioquake3/Ioquake3TouchControls.java").read_text()


class TouchControlsRegressionTests(unittest.TestCase):
    def test_release_all_clears_the_look_pointer_owner(self):
        release_all = TOUCH.split("public void releaseAll()", 1)[1]
        self.assertIn("sink.lookTouch(MotionEvent.ACTION_CANCEL", release_all)
        self.assertIn("lookPointerId = -1;", release_all)
        self.assertLess(release_all.index("pointers.clear()"), release_all.index("lookPointerId = -1;"))

    def test_look_owner_is_unique_and_released_on_pointer_up(self):
        self.assertIn("lookPointerId == -1", TOUCH)
        self.assertIn("lookPointerId = id;", TOUCH)
        self.assertIn("sink.lookTouch(MotionEvent.ACTION_UP, x, y, 0f, 0f);", TOUCH)
        self.assertIn("if (lookPointerId == id) lookPointerId = -1;", TOUCH)

    def test_second_pointer_in_occupied_stick_zone_is_ignored(self):
        self.assertIn("else if (isInStickZone(x, y))", TOUCH)
        self.assertIn("role = ROLE_IGNORED;", TOUCH)
        self.assertIn("Extra free-area fingers are", TOUCH)

    def test_cancel_and_pause_release_all_owned_inputs(self):
        self.assertIn("if (action == MotionEvent.ACTION_CANCEL)", TOUCH)
        self.assertIn("releaseAll();", TOUCH)
        self.assertIn("if (touchControls != null) touchControls.releaseAll();", 
                      (ROOT / "ioquake3-runtime/src/main/java/com/oagin/ioquake3/Ioquake3Activity.java").read_text())

    def test_composite_physical_mouse_sources_are_recognized(self):
        expected_mouse_mask = "(source & InputDevice.SOURCE_MOUSE) == InputDevice.SOURCE_MOUSE"
        expected_relative_mask = "(source & InputDevice.SOURCE_MOUSE_RELATIVE) == InputDevice.SOURCE_MOUSE_RELATIVE"
        self.assertIn(expected_mouse_mask, TOUCH)
        self.assertIn(expected_relative_mask, TOUCH)
        self.assertIn(expected_mouse_mask, SDL)
        self.assertIn(expected_relative_mask, SDL)
        self.assertIn("if (!isPhysicalMouseSource(source)) return false;", SDL)

    def test_openarena_overlay_forwards_mouse_and_generic_motion_to_sdl(self):
        self.assertIn("SDLActivity.onNativeGenericMotionEvent(view, event)", IOQ3_INPUT)
        self.assertIn("SDLActivity.onNativeMouseTouchEvent(event)", IOQ3_INPUT)
        self.assertIn("getMotionListener().onGenericMotion(view, event)", SDL)
        self.assertIn("onNativeMouse(event.getButtonState(), action", SDL)

    def test_physical_mouse_buttons_keep_sdl_down_up_and_button_mask_semantics(self):
        self.assertIn("if (action == MotionEvent.ACTION_BUTTON_PRESS)", SDL)
        self.assertIn("action = MotionEvent.ACTION_DOWN;", SDL)
        self.assertIn("action = MotionEvent.ACTION_UP;", SDL)
        self.assertIn("onNativeMouse(event.getButtonState(), action,", SDL)
        self.assertIn("listener.getEventX(event)", SDL)
        self.assertIn("listener.getEventY(event)", SDL)
        self.assertIn("listener.inRelativeMode()", SDL)

    def test_physical_mouse_is_forwarded_before_touch_gesture_classification(self):
        handoff = "if (isPhysicalMouseSource(event.getSource()) && sink.mouseTouch(this, event))"
        self.assertIn(handoff, TOUCH)
        self.assertLess(TOUCH.index(handoff), TOUCH.index("int action = event.getActionMasked();"))

    def test_openarena_generic_motion_is_consumed_by_the_sdl_listener(self):
        self.assertIn("return SDLActivity.onNativeGenericMotionEvent(view, event);", IOQ3_INPUT)
        self.assertIn("return getMotionListener().onGenericMotion(view, event);", SDL)
        self.assertIn("if (sink.genericMotion(this, event)) return true;", TOUCH)


if __name__ == "__main__":
    unittest.main()
