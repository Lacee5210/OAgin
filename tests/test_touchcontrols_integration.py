import pathlib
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
        self.assertIn("if (!gameplayMode) return;", source)
        self.assertIn("role = ROLE_LOOK;", source)
        self.assertIn(
            "sink.mouse(mouseButtonState, MotionEvent.ACTION_MOVE, x, y, false);",
            source,
        )
        self.assertIn("clickAt(x, y);", source)
        self.assertIn("setGameplayModeForActiveView(boolean enabled)", source)

    def test_shared_hud_tracks_relative_mouse_and_cursor_visibility_independently(self):
        source = self.read(
            "oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java"
        )
        self.assertIn("private boolean relativeMouseMode = true;", source)
        self.assertIn("private boolean cursorVisible;", source)
        self.assertIn("boolean enabled = relativeMouseMode && !cursorVisible;", source)
        self.assertIn("public static void setRelativeMouseModeForActiveView(boolean enabled)", source)
        self.assertIn("public static void setCursorVisibleForActiveView(boolean visible)", source)
        self.assertIn("private void setRelativeMouseMode(boolean enabled)", source)
        self.assertIn("private void setCursorVisible(boolean visible)", source)
        self.assertIn(
            "setRelativeMouseModeForActiveView(enabled);",
            source.split("public static void setGameplayModeForActiveView", 1)[1],
        )
        # The GZDoom SDL2_OpenTouch bridge invokes the separate relative-mode
        # and cursor-visibility callbacks; both must be available in the shared ABI.
        gzdoom_import = self.read("scripts/import_gzdoom_runtime.sh")
        self.assertIn("OaginTouchControlsView.setGameplayModeForActiveView(enabled)", gzdoom_import)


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

    def test_every_sdl_surface_is_full_size_and_hud_tracks_relative_mouse(self):
        for sdl_path, activity_path, generated_by in SDL_HOSTS:
            with self.subTest(module=sdl_path.split("/", 1)[0]):
                sdl = self.read(sdl_path)
                activity = self.read(activity_path)
                self.assertIn("RelativeLayout.LayoutParams.MATCH_PARENT", sdl)
                if sdl_path.startswith(("openjk-runtime/", "ioquake3-runtime/")):
                    self.assertIn("new OaginGameViewport(this, mLayout)", sdl)
                self.assertIn(
                    "OaginTouchControlsView.setGameplayModeForActiveView(enabled)",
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
        self.assertIn("touchControls.setGameplayMode(wantrelative());", fte)
        self.assertIn("touchModeHandler.postDelayed(this, 150L);", fte)
        self.assertIn("motion(0, 0, x, y, 0, 0);", fte)
        self.assertIn("motion(0, 2, x, y, 0, 0);", fte)
        self.assertIn("motion(0, 3, x, y, 0, 0);", fte)

    def test_xash3d_and_gzdoom_clean_imports_keep_the_render_and_hud_fixes(self):
        xash = self.read("scripts/import_xash3d_sdl_java.sh")
        self.assertIn("RelativeLayout.LayoutParams.MATCH_PARENT", xash)
        self.assertIn(
            "OaginTouchControlsView.setGameplayModeForActiveView(enabled)",
            xash,
        )
        self.assertIn("touchControls.setGameplayMode(false);", self.read(
            "xash3d-runtime/src/main/java/su/xash/engine/XashActivity.java"
        ))

        gzdoom = self.read("scripts/import_gzdoom_runtime.sh")
        self.assertIn("SDLActivity.java", gzdoom)
        self.assertIn("OaginTouchControlsView.setGameplayModeForActiveView(enabled)", gzdoom)
        self.assertIn("controls.setGameplayMode(false)", gzdoom)


if __name__ == "__main__":
    unittest.main()
