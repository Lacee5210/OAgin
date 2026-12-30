import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


SDL_HOSTS = (
    (
        "openjk-runtime/src/main/java/com/oagin/openjk/sdl/SDLActivity.java",
        "openjk-runtime/src/main/java/com/oagin/openjk/OpenJkSdlActivity.java",
        None,
    ),
    (
        "ioquake3-runtime/src/main/java/com/oagin/ioquake3/sdl/SDLActivity.java",
        "ioquake3-runtime/src/main/java/com/oagin/ioquake3/Ioquake3Activity.java",
        "scripts/prepare_ioquake3_source.py",
    ),
    (
        "dhewm3-runtime/src/main/java/com/oagin/dhewm3/sdl/SDLActivity.java",
        "dhewm3-runtime/src/main/java/com/oagin/dhewm3/Dhewm3Activity.java",
        "scripts/prepare_dhewm3_source.py",
    ),
    (
        "yamagi-runtime/src/main/java/com/oagin/yamagi/sdl/SDLActivity.java",
        "yamagi-runtime/src/main/java/com/oagin/yamagi/YamagiActivity.java",
        "tools/prepare_yamagi_android.py",
    ),
    (
        "uhexen2-runtime/src/main/java/com/oagin/uhexen2/sdl/SDLActivity.java",
        "uhexen2-runtime/src/main/java/com/oagin/uhexen2/UHexen2Activity.java",
        None,
    ),
    (
        "quakespasm-runtime/src/main/java/com/oagin/quakespasm/sdl/SDLActivity.java",
        "quakespasm-runtime/src/main/java/com/oagin/quakespasm/QuakeSpasmActivity.java",
        None,
    ),
    (
        "chocolate-doom-runtime/src/main/java/com/oagin/chocdoom/sdl/SDLActivity.java",
        "chocolate-doom-runtime/src/main/java/com/oagin/chocdoom/ChocolateDoomActivity.java",
        None,
    ),
)


class TouchControlsIntegrationTests(unittest.TestCase):
    def read(self, relative):
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_shared_hud_has_a_transparent_menu_cursor_mode(self):
        source = self.read(
            "oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java"
        )
        self.assertIn("public void setGameplayMode(boolean enabled)", source)
        self.assertIn("relativeMouseMode && !cursorVisible", source)
        self.assertIn("setRelativeMouseModeForActiveView(boolean enabled)", source)
        self.assertIn("setCursorVisibleForActiveView(boolean visible)", source)
        self.assertIn("public static void releaseActiveView()", source)
        self.assertIn("if (!gameplayMode) return;", source)
        self.assertIn("role = ROLE_LOOK;", source)
        self.assertIn(
            "sink.mouse(mouseButtons.getButtonState(), MotionEvent.ACTION_MOVE,",
            source,
        )
        self.assertIn("mapped[0], mapped[1], false);", source)
        self.assertIn("state.role == ROLE_LOOK", source)
        self.assertIn("!gameplayMode && config.tapToClickMenus", source)
        self.assertIn("sink.mouse(mouseButtons.getButtonState(), MotionEvent.ACTION_MOVE, absoluteX, absoluteY, false);", source)
        self.assertIn("if (gameplayMode || (mouseButtons.getButtonState() & 1) != 0) return;", source)
        self.assertIn("clickAt(x, y);", source)
        self.assertIn("setGameplayModeForActiveView(boolean enabled)", source)

    def test_gameplay_fire_and_aim_edges_do_not_warp_the_relative_camera(self):
        source = self.read(
            "oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java"
        )
        transition = source.split(
            "private void sendMouseButtonTransition", 1
        )[1].split("private void setPointerMouse", 1)[0]
        self.assertIn("boolean relative = gameplayMode;", transition)
        self.assertIn("float eventX = relative ? 0f : x;", transition)
        self.assertIn("float eventY = relative ? 0f : y;", transition)
        self.assertIn(
            "sink.mouse(buttonState, action, eventX, eventY, relative);",
            transition,
        )
        self.assertIn("mouseButtons.setPointerButton(pointerId, mask, down", source)
        self.assertIn("mouseButtons.releaseAll(", source)
        self.assertNotIn("mouseOwners", source)
        self.assertNotIn("mouseButtonState", source)

        tracker = self.read(
            "oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/MouseButtonTracker.java"
        )
        self.assertIn("newlyReleased", tracker)
        self.assertIn("newlyPressed", tracker)
        self.assertIn("pointerOwners", tracker)

        tracker_tests = self.read(
            "oagin-touchcontrols/src/test/java/com/oagin/touchcontrols/MouseButtonTrackerTest.java"
        )
        self.assertIn("fireTapEmitsDownThenUp", tracker_tests)
        self.assertIn("fireAndAimStayIndependentAcrossPointers", tracker_tests)
        self.assertIn("releaseAllReleasesEveryHeldButton", tracker_tests)


        hit_test = self.read(
            "oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/TouchButtonHitTest.java"
        )
        self.assertIn("TouchButtonHitTest.shouldSelect(", source)
        self.assertIn("distanceSquared", hit_test)
        self.assertIn("hitRadiusSquared", hit_test)
        self.assertIn("distanceSquared < bestDistanceSquared", hit_test)
        hit_test_tests = self.read(
            "oagin-touchcontrols/src/test/java/com/oagin/touchcontrols/TouchButtonHitTestTest.java"
        )
        self.assertIn("overlappingFireAndAimHitZonesChooseNearestButton", hit_test_tests)

        # The independent look pointer continues to send relative deltas while
        # FIRE/AIM are held, and menu clicks retain absolute surface coordinates.
        self.assertIn(
            "sink.mouse(mouseButtons.getButtonState(), MotionEvent.ACTION_MOVE,",
            source,
        )
        self.assertIn("mapped[3] * config.sensitivity, true);", source)
        self.assertIn("OaginTouchMotionRouter.shouldDispatchRelativeLook(", source)
        self.assertIn("boolean mouseButtonPointer = state.role == ROLE_BUTTON", source)
        self.assertIn("state.button.mouseMask != 0", source)
        self.assertIn("float[] mapped = mapTouchToSurface(x, y, dx, dy);", source)
        self.assertIn("resolveTargetSurface()", source)
        self.assertIn("findTargetSurface(getRootView(), overlayBounds, candidate)", source)

        motion_router = self.read(
            "oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchMotionRouter.java"
        )
        self.assertIn("mouseButtonPointer && mouseButtonMask != 0", motion_router)
        self.assertIn("return Math.abs(dx) + Math.abs(dy) >", motion_router)

        router_tests = self.read(
            "oagin-touchcontrols/src/test/java/com/oagin/touchcontrols/OaginTouchMotionRouterTest.java"
        )
        self.assertIn("heldFirePointerCanMoveTheCamera", router_tests)
        self.assertIn("heldAimPointerCanMoveTheCamera", router_tests)
        self.assertIn("keyboardOnlyButtonDragDoesNotMoveTheCamera", router_tests)

        coordinate_mapper = self.read(
            "oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchCoordinateMapper.java"
        )
        self.assertIn("mapAbsolute(", coordinate_mapper)
        self.assertIn("mapRelativeDelta(", coordinate_mapper)
        mapper_tests = self.read(
            "oagin-touchcontrols/src/test/java/com/oagin/touchcontrols/OaginTouchCoordinateMapperTest.java"
        )
        self.assertIn("mapsOverlayPointIntoOffsetDoubleResolutionSurface", mapper_tests)
        self.assertIn("mapsRelativeDeltaThroughScaleAndSurfaceBufferRatio", mapper_tests)

        click_at = source.split("private void clickAt", 1)[1].split(
            "public void releaseAll", 1
        )[0]
        self.assertIn(
            "sink.mouse(mouseButtons.getButtonState(), MotionEvent.ACTION_MOVE, absoluteX, absoluteY, false);",
            click_at,
        )

    def test_optional_press_and_hold_weapon_wheel_button_is_profile_gated_and_copied(self):
        source = self.read(
            "oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java"
        )
        self.assertIn("public int weaponWheelKey = 0;", source)
        self.assertIn("c.weaponWheelKey = weaponWheelKey;", source)
        self.assertIn("c.weaponWheelX = weaponWheelX; c.weaponWheelY = weaponWheelY;", source)
        self.assertIn(
            'addButton("WEAPON_WHEEL", "WHEEL", config.weaponWheelKey, 0,',
            source,
        )
        self.assertIn("if (button.keyCode != 0) setPointerKey(pointerId, button.keyCode, true);", source)
        self.assertIn("if (button.keyCode != 0) setPointerKey(pointerId, button.keyCode, false);", source)
        self.assertIn("private void setPointerKey(int pointerId, int keyCode, boolean down)", source)

    def test_every_sdl_surface_is_full_size_and_hud_tracks_relative_mouse(self):
        for sdl_path, activity_path, generated_by in SDL_HOSTS:
            with self.subTest(module=sdl_path.split("/", 1)[0]):
                sdl = self.read(sdl_path)
                activity = self.read(activity_path)
                self.assertIn("RelativeLayout.LayoutParams.MATCH_PARENT", sdl)
                if sdl_path.startswith(("openjk-runtime/", "ioquake3-runtime/")):
                    self.assertIn("new OaginGameViewport(this, mLayout)", sdl)
                self.assertIn(
                    "OaginTouchControlsView.setRelativeMouseModeForActiveView(enabled)",
                    sdl,
                )
                if generated_by is not None:
                    importer = self.read(generated_by)
                    self.assertIn("tools/patch_sdl_android_activity.py", importer)
                    self.assertIn("SDLActivity.java", importer)
                self.assertIn("touchControls.setGameplayMode(false);", activity)

    def test_every_upstream_sdl_import_reapplies_the_oagin_patch(self):
        importers = (
            "scripts/prepare_ioquake3_source.py",
            "scripts/prepare_dhewm3_source.py",
            "tools/prepare_yamagi_android.py",
            "tools/import_openjk_sdl_java.py",
        )
        for path in importers:
            with self.subTest(importer=path):
                source = self.read(path)
                self.assertIn("patch_sdl_android_activity.py", source)
                self.assertIn("SDLActivity.java", source)

    def test_only_openjk_and_ioquake3_use_the_letterboxed_16_by_9_viewport(self):
        for path in (
            "openjk-runtime/src/main/java/com/oagin/openjk/sdl/SDLActivity.java",
            "ioquake3-runtime/src/main/java/com/oagin/ioquake3/sdl/SDLActivity.java",
        ):
            with self.subTest(path=path):
                source = self.read(path)
                self.assertIn("new OaginGameViewport(this, mLayout)", source)

        for path in (
            "dhewm3-runtime/src/main/java/com/oagin/dhewm3/sdl/SDLActivity.java",
            "yamagi-runtime/src/main/java/com/oagin/yamagi/sdl/SDLActivity.java",
            "uhexen2-runtime/src/main/java/com/oagin/uhexen2/sdl/SDLActivity.java",
            "quakespasm-runtime/src/main/java/com/oagin/quakespasm/sdl/SDLActivity.java",
            "chocolate-doom-runtime/src/main/java/com/oagin/chocdoom/sdl/SDLActivity.java",
        ):
            with self.subTest(path=path):
                self.assertNotIn("OaginGameViewport", self.read(path))

        geometry = self.read(
            "oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginViewportGeometry.java"
        )
        self.assertIn("DEFAULT_GAME_ASPECT_RATIO = 16.0f / 9.0f", geometry)
        self.assertIn("OaginViewportGeometry.fit(availableWidth, availableHeight)", self.read(
            "oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginGameViewport.java"
        ))

    def test_clean_openjk_and_ioquake3_sdl_imports_reapply_the_aspect_viewport(self):
        openjk_bootstrap = self.read("scripts/bootstrap_openjk_android_dependencies.sh")
        ioquake3_prepare = self.read("scripts/prepare_ioquake3_source.py")
        self.assertIn("tools/patch_sdl_aspect_viewport.py", openjk_bootstrap)
        self.assertIn("tools/patch_sdl_aspect_viewport.py", ioquake3_prepare)
        self.assertIn('"tools/patch_sdl_aspect_viewport.py"', ioquake3_prepare)

    def test_serious_sam_and_fteqw_use_native_gameplay_state(self):
        serious = self.read(
            "serioussam-runtime/src/main/java/com/oagin/serioussam/SeriousSamActivity.java"
        )
        self.assertIn("touchControls.setGameplayMode(false);", serious)
        self.assertIn("touchControls.setGameplayMode(state == 6);", serious)

        fte = self.read("fteqw-runtime/src/main/java/com/fteqw/FTENativeActivity.java")
        self.assertIn("touchControls.setGameplayMode(false);", fte)
        self.assertIn("boolean gameplay = wantrelative();", fte)
        self.assertIn("touchControls.setGameplayMode(gameplay);", fte)
        self.assertIn("FTEQW_TOUCH_HUD_MODE", fte)
        self.assertIn("touchModeHandler.postDelayed(this, 150L);", fte)
        self.assertIn("NativeContentView extends android.view.SurfaceView", fte)
        self.assertNotIn("getWindow().takeSurface(this)", fte)
        self.assertIn("mNativeContentView.getHolder().addCallback(this);", fte)
        self.assertIn("touchControls.bringToFront();", fte)
        self.assertIn("FTEQW_TOUCH_HUD_DRAWN", fte)
        self.assertIn('startTouchModeSync("native-start-success");', fte)
        self.assertIn('startTouchModeSync("activity-resume");', fte)
        self.assertIn("FTEQW_TOUCH_HUD_SYNC_STARTED", fte)
        self.assertIn("motion(0, 0, x, y, 0, 0);", fte)
        self.assertIn("motion(0, 2, x, y, 0, 0);", fte)
        self.assertIn("motion(0, 3, x, y, 0, 0);", fte)

        bfg = self.read("doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/runtime/Q3ECallbackObj.java")
        self.assertIn("setGameplayModeForActiveView((value & 2) != 0)", bfg)
        self.assertIn("setGameplayModeForActiveView(enabled)", bfg)

    def test_xash3d_and_gzdoom_clean_imports_keep_the_render_and_hud_fixes(self):
        xash = self.read("scripts/import_xash3d_sdl_java.sh")
        self.assertIn("RelativeLayout.LayoutParams.MATCH_PARENT", xash)
        self.assertIn("setRelativeMouseModeForActiveView(enabled)", xash)
        self.assertIn(
            "OaginTouchControlsView.setRelativeMouseModeForActiveView(enabled)",
            xash,
        )
        self.assertIn("touchControls.setGameplayMode(false);", self.read(
            "xash3d-runtime/src/main/java/su/xash/engine/XashActivity.java"
        ))

        gzdoom = self.read("scripts/import_gzdoom_runtime.sh")
        self.assertIn("SDLActivity.java", gzdoom)
        self.assertIn("OaginTouchControlsView.setRelativeMouseModeForActiveView(enabled)", gzdoom)
        self.assertIn("controls.setGameplayMode(false)", gzdoom)

    def test_rtcw_generated_sdl_host_reapplies_the_shared_cursor_patch(self):
        source = self.read("tools/prepare_rtcw_android.py")
        self.assertIn("tools/patch_sdl_android_activity.py", source)
        self.assertIn("com/oagin/rtcw/sdl/SDLActivity.java", source)

    def test_outlast_custom_overlay_tracks_sdl_menu_cursor_state(self):
        activity = self.read("app/src/main/java/com/oagin/app/engine/outlast/OutlastActivity.java")
        sdl = self.read("app/src/main/java/com/oagin/outlast/sdl/SDLActivity.java")
        self.assertIn("sdlRelativeMouseMode && !sdlCursorVisible", activity)
        self.assertIn("setSdlRelativeMouseMode(boolean enabled)", activity)
        self.assertIn("setSdlCursorVisible(boolean visible)", activity)
        self.assertIn("pressedOverlayKeys.add(scancode)", activity)
        self.assertIn("pressedOverlayMouseButtons.add(sdlButton)", activity)
        self.assertIn("pressedOverlayKeys.clear()", activity)
        self.assertIn("pressedOverlayMouseButtons.clear()", activity)
        self.assertIn("sdlRelativeMouseMode && !sdlCursorVisible", activity.split("dispatchTouchEvent(MotionEvent ev)", 1)[1])
        self.assertIn("OutlastActivity.setSdlRelativeMouseMode(enabled)", sdl)
        self.assertIn("OutlastActivity.setSdlCursorVisible(true)", sdl)
        self.assertIn("OutlastActivity.setSdlCursorVisible(!OAGIN_HIDDEN_CURSOR_IDS.contains(cursorID))", sdl)

    def test_outlast_overlay_hides_for_standard_right_stick_and_gamepad_motion_sources(self):
        activity = self.read("app/src/main/java/com/oagin/app/engine/outlast/OutlastActivity.java")
        policy = self.read("app/src/main/java/com/oagin/app/engine/outlast/OutlastControllerInputPolicy.java")
        dispatch = activity.split("@Override public boolean dispatchGenericMotionEvent", 1)[1].split(
            "    @Override public boolean dispatchTouchEvent", 1
        )[0]

        self.assertIn("OutlastControllerInputPolicy.hasActiveAxes(", activity)
        self.assertIn("MotionEvent.AXIS_RX", activity)
        self.assertIn("MotionEvent.AXIS_RY", activity)
        self.assertIn("MotionEvent.AXIS_Z", activity)
        self.assertIn("MotionEvent.AXIS_RZ", activity)
        self.assertIn("OutlastControllerInputPolicy.isControllerSource(", activity)
        self.assertIn("InputDevice.SOURCE_CLASS_JOYSTICK", activity)
        self.assertIn("InputDevice.SOURCE_GAMEPAD", activity)
        self.assertIn("isControllerMotionEvent(event)", dispatch)
        self.assertIn("hasActiveJoystickAxis(event)", dispatch)
        self.assertIn("setTouchOverlayVisible(false)", dispatch)
        self.assertIn("AXIS_DEAD_ZONE = 0.25f", policy)
        self.assertIn("Float.isFinite(axis)", policy)


    def test_sdl_patcher_supports_cursor_only_open_touch_hosts(self):
        import textwrap

        script = ROOT / "tools/patch_sdl_android_activity.py"
        fixture = textwrap.dedent("""\\
            package com.oagin.test.open_touch;
            class SDLActivity {
                protected static int mLastCursorID;
                public static int createCustomCursor(int[] colors, int width, int height, int hotSpotX, int hotSpotY) {
                    ++mLastCursorID;
                    return mLastCursorID;
                }
                public static void destroyCustomCursor(int cursorID) { }
                public static boolean setCustomCursor(int cursorID) {
                    return true;
                }
                public static boolean setSystemCursor(int cursorID) {
                    return true;
                }
            }
        """)
        with tempfile.TemporaryDirectory(prefix="oagin-sdl-open-touch-") as temporary:
            activity = pathlib.Path(temporary) / "SDLActivity.java"
            activity.write_text(fixture, encoding="utf-8")
            command = [sys.executable, str(script), "--cursor-only", "--activity", str(activity)]
            for _ in range(2):
                result = subprocess.run(command, text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            patched = activity.read_text(encoding="utf-8")
            self.assertIn("setCursorVisibleForActiveView(true)", patched)
            self.assertIn("setCursorVisibleForActiveView(!OAGIN_HIDDEN_CURSOR_IDS.contains(cursorID))", patched)
            self.assertEqual(patched.count("OAGIN_HIDDEN_CURSOR_IDS ="), 1)

    def test_sdl_patcher_installs_separate_relative_mode_and_cursor_visibility_hooks(self):
        import textwrap

        script = ROOT / "tools/patch_sdl_android_activity.py"
        fixture = textwrap.dedent("""\\
            package com.oagin.test.sdl;
            class SDLActivity {
                protected static int mLastCursorID;
                void create() {
                    mLayout.addView(mSurface);
                }
                static MotionListener getMotionListener() { return null; }
                public static boolean setRelativeMouseEnabled(boolean enabled) {
                    return SDLActivity.getMotionListener().setRelativeMouseEnabled(enabled);
                }
                public static int createCustomCursor(int[] colors, int width, int height, int hotSpotX, int hotSpotY) {
                    ++mLastCursorID;
                    return mLastCursorID;
                }
                public static void destroyCustomCursor(int cursorID) { }
                public static boolean setCustomCursor(int cursorID) {
                    return true;
                }
                public static boolean setSystemCursor(int cursorID) {
                    return true;
                }
            }
        """)
        with tempfile.TemporaryDirectory(prefix="oagin-sdl-cursor-patch-") as temporary:
            activity = pathlib.Path(temporary) / "SDLActivity.java"
            activity.write_text(fixture, encoding="utf-8")
            command = [sys.executable, str(script), "--activity", str(activity)]
            for _ in range(2):
                result = subprocess.run(command, text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

            patched = activity.read_text(encoding="utf-8")
            self.assertIn("setRelativeMouseModeForActiveView(enabled)", patched)
            self.assertIn("setCursorVisibleForActiveView(!OAGIN_HIDDEN_CURSOR_IDS.contains(cursorID))", patched)
            self.assertIn("setCursorVisibleForActiveView(true)", patched)
            self.assertIn("width == 1 && height == 1 && colors != null", patched)
            self.assertEqual(patched.count("OAGIN_HIDDEN_CURSOR_IDS ="), 1)
            self.assertEqual(patched.count("setCursorVisibleForActiveView(true)"), 1)


    def test_doom3bfg_menu_cursor_uses_supported_q3e_motion_callback(self):
        activity = self.read("doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/Doom3BfgActivity.java")
        callback = self.read("doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/runtime/Q3ECallbackObj.java")
        self.assertIn("Q3EJNI.PushMotionEvent(x, y);", activity)
        self.assertIn("Q3EJNI.PushMotionEvent(deltaX, deltaY);", activity)
        self.assertIn("menuPointerX", activity)
        self.assertIn("KeyCodesD3BFG.K_MOUSE1", activity)
        self.assertIn("KeyCodesD3BFG.K_MOUSE2", activity)
        self.assertNotIn("Q3EJNI.PushMouseEvent(x, y, relative ? 1 : 0);", activity)
        # Native RBDoom3BFG's GetIDTechAPI leaves mouseEvent unset. Gameplay
        # state and mouse capture are separate callbacks and remain supported.
        self.assertIn("setGameplayModeForActiveView((value & 2) != 0)", callback)
        self.assertIn("setGameplayModeForActiveView(enabled)", callback)

if __name__ == "__main__":
    unittest.main()
