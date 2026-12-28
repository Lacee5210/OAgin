from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
PATCHER_PATH = ROOT / "tools/patch_quake4_android_window_placement.py"
SPEC = importlib.util.spec_from_file_location("oagin_quake4_window_patcher", PATCHER_PATH)
assert SPEC is not None and SPEC.loader is not None
PATCHER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PATCHER)


class Quake4FullscreenStatePatcherTests(unittest.TestCase):
    def test_strict_window_harness_inserts_both_android_surface_test_definitions(self):
        source = PATCHER_PATH.read_text(encoding="utf-8")
        self.assertIn(
            "android_test + android_display_test + \"static void Failures() {\"",
            source,
        )
        self.assertIn(
            "Android Activity Surface and display-mode regressions",
            source,
        )
        self.assertIn(
            "AndroidActivitySurface();AndroidActivityDisplayModes();",
            source,
        )

    def test_patches_legacy_and_strict_call_sites_with_their_exact_spacing(self):
        upstream = "\n".join([
            "static void Legacy() {",
            "\twin32.cdsFullscreen = parms.fullScreen;",
            "\tSDL3_SetFullscreenState( parms.fullScreen );",
            "}",
            "static void Strict() {",
            "\twin32.cdsFullscreen = parms.fullScreen;",
            "\tSDL3_SetFullscreenState(parms.fullScreen);",
            "}",
        ]) + "\n"

        patched = PATCHER.patch_fullscreen_state_assignments(upstream)

        self.assertEqual(
            patched.count("SDL3_SetFullscreenState( parms.fullScreen || SDL3_IsAndroidActivityWindow() );"),
            1,
        )
        self.assertEqual(
            patched.count("SDL3_SetFullscreenState(parms.fullScreen || SDL3_IsAndroidActivityWindow());"),
            1,
        )
        self.assertEqual(patched.count("win32.cdsFullscreen = parms.fullScreen || SDL3_IsAndroidActivityWindow();"), 2)
        self.assertNotIn("SDL3_SetFullscreenState( parms.fullScreen );", patched)
        self.assertNotIn("SDL3_SetFullscreenState(parms.fullScreen);", patched)
        self.assertEqual(PATCHER.patch_fullscreen_state_assignments(patched), patched)



    def test_patches_all_clean_upstream_multidisplay_fullscreen_assertions(self):
        upstream = "\n".join([
            'require(screen_parms, "SDL_SetWindowFullscreenMode(s_sdlWindow, NULL)", "desktop fullscreen mode")',
            'require(screen_parms, "SDL_SetWindowFullscreen(s_sdlWindow, true)", "fullscreen transition")',
            'require(leave_fullscreen, "SDL_SetWindowFullscreen(s_sdlWindow, false)", "fullscreen exit")',
        ])

        patched = PATCHER.patch_multidisplay_fullscreen_assertions(upstream)

        self.assertIn('"SDL3_SetWindowFullscreenModeCompat( NULL)"', patched)
        self.assertIn('"SDL3_SetWindowFullscreenCompat( true)"', patched)
        self.assertIn('"SDL3_SetWindowFullscreenCompat( false)"', patched)
        self.assertNotIn('"SDL_SetWindowFullscreen(s_sdlWindow, true)"', patched)
        self.assertNotIn('"SDL_SetWindowFullscreen(s_sdlWindow, false)"', patched)
        self.assertNotIn('"SDL_SetWindowFullscreenMode(s_sdlWindow, NULL)"', patched)
        self.assertEqual(PATCHER.patch_multidisplay_fullscreen_assertions(patched), patched)

        with self.assertRaises(SystemExit):
            PATCHER.patch_multidisplay_fullscreen_assertions(upstream + "\n" + patched)

    def test_patches_clean_upstream_multidisplay_assertion_to_compatibility_wrappers(self):
        upstream = (
            'require_before(screen_parms, "SDL_SetWindowFullscreen(s_sdlWindow, true)", '
            '"SDL_ShowWindow(s_sdlWindow)", '
            '"fullscreen startup shows window only after mode transition")'
        )

        patched = PATCHER.patch_multidisplay_visibility_assertion(upstream)

        self.assertIn('"SDL3_SetWindowFullscreenCompat( true)"', patched)
        self.assertIn('"SDL3_SetWindowVisibilityCompat(true)"', patched)
        self.assertNotIn('"SDL_SetWindowFullscreen(s_sdlWindow, true)"', patched)
        self.assertEqual(PATCHER.patch_multidisplay_visibility_assertion(patched), patched)

        with self.assertRaises(SystemExit):
            PATCHER.patch_multidisplay_visibility_assertion(upstream + "\n" + patched)

    def test_refuses_partial_or_duplicate_upstream_call_site_shapes(self):
        legacy_only = "\n".join([
            "\twin32.cdsFullscreen = parms.fullScreen;",
            "\tSDL3_SetFullscreenState( parms.fullScreen );",
        ]) + "\n"
        with self.assertRaises(SystemExit):
            PATCHER.patch_fullscreen_state_assignments(legacy_only)

        duplicated = "\n".join([
            "\twin32.cdsFullscreen = parms.fullScreen;",
            "\tSDL3_SetFullscreenState( parms.fullScreen );",
            "\twin32.cdsFullscreen = parms.fullScreen;",
            "\tSDL3_SetFullscreenState(parms.fullScreen);",
            "\twin32.cdsFullscreen = parms.fullScreen;",
            "\tSDL3_SetFullscreenState(parms.fullScreen);",
        ]) + "\n"
        with self.assertRaises(SystemExit):
            PATCHER.patch_fullscreen_state_assignments(duplicated)


if __name__ == "__main__":
    unittest.main()
