from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PATCHER_PATH = ROOT / "tools/patch_quake4_sdl_surface_contract.py"
PATCHER_SPEC = importlib.util.spec_from_file_location("oagin_quake4_surface_patcher", PATCHER_PATH)
assert PATCHER_SPEC is not None and PATCHER_SPEC.loader is not None
PATCHER = importlib.util.module_from_spec(PATCHER_SPEC)
PATCHER_SPEC.loader.exec_module(PATCHER)


class Quake4SurfaceLayoutPatcherTests(unittest.TestCase):
    def test_patcher_adds_exact_surface_bounds_and_is_idempotent(self):
        source = (
            "package com.oagin.quake4.sdl;\n"
            "import android.widget.RelativeLayout;\n"
            "class SDLActivity {\n"
            "    void create() {\n"
            "        mLayout = new RelativeLayout(this);\n"
            "        mLayout.addView(mSurface);\n"
            "        setContentView(new OaginGameViewport(this, mLayout));\n"
            "    }\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory(prefix="oagin-quake4-surface-") as directory:
            activity = Path(directory) / "SDLActivity.java"
            activity.write_text(source, encoding="utf-8")
            patcher = ROOT / "tools/patch_quake4_sdl_surface_layout.py"
            command = [sys.executable, str(patcher), "--activity", str(activity)]

            first = subprocess.run(command, text=True, capture_output=True)
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            patched_once = activity.read_text(encoding="utf-8")

            second = subprocess.run(command, text=True, capture_output=True)
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            patched_twice = activity.read_text(encoding="utf-8")

            self.assertEqual(patched_once, patched_twice)
            self.assertNotIn("mLayout.addView(mSurface);", patched_twice)
            self.assertEqual(patched_twice.count("mLayout.addView(mSurface, surfaceLayoutParams);"), 1)
            self.assertEqual(patched_twice.count("RelativeLayout.LayoutParams.MATCH_PARENT"), 2)
            self.assertIn("RelativeLayout.ALIGN_PARENT_START", patched_twice)
            self.assertIn("RelativeLayout.ALIGN_PARENT_TOP", patched_twice)

    def test_patcher_fails_closed_when_surface_add_contract_is_unknown(self):
        source = (
            "package com.oagin.quake4.sdl;\n"
            "import android.widget.RelativeLayout;\n"
            "class SDLActivity { void create() { setContentView(mLayout); } }\n"
        )
        with tempfile.TemporaryDirectory(prefix="oagin-quake4-surface-invalid-") as directory:
            activity = Path(directory) / "SDLActivity.java"
            activity.write_text(source, encoding="utf-8")
            patcher = ROOT / "tools/patch_quake4_sdl_surface_layout.py"
            result = subprocess.run(
                [sys.executable, str(patcher), "--activity", str(activity)],
                text=True, capture_output=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Unexpected Quake 4 SDL SurfaceView insertion", result.stderr)


    def test_quake4_surface_contract_patcher_transforms_clean_sdl_surface_and_is_idempotent(self):
        clean_source = """package org.libsdl.app;
class SDLSurface {
    int mWidth;
    int mHeight;
    boolean mIsSurfaceReady;

    // Called when the surface is resized
    void surfaceChanged(SurfaceHolder holder, int format, int width, int height) {
        mWidth = width;
        mHeight = height;
        Log.v("SDL", "Device size: " + nDeviceWidth + "x" + nDeviceHeight);
        SDLActivity.nativeSetScreenResolution(width, height, nDeviceWidth, nDeviceHeight, density, mDisplay.getRefreshRate());
        SDLActivity.onNativeResize();

        if (mWidth > mHeight) {
            skip = true;
        }
        if (mWidth < mHeight) {
            skip = true;
        }
        double min = Math.min(mWidth, mHeight);
        double max = Math.max(mWidth, mHeight);

        // Don't skip if we might be multi-window or have popup dialogs
        if (skip) {
            if (Build.VERSION.SDK_INT >= 24 /* Android 7.0 (N) */) {
                skip = false;
            }
        }

        if (skip) {
           Log.v("SDL", "Skip .. Surface is not ready.");
           mIsSurfaceReady = false;
           return;
        }

        /* If the surface has been previously destroyed by onNativeSurfaceDestroyed, recreate it here */
        SDLActivity.onNativeSurfaceChanged();
        mIsSurfaceReady = true;
    }
}
"""
        with tempfile.TemporaryDirectory(prefix="oagin-quake4-surface-contract-") as directory:
            surface = Path(directory) / "SDLSurface.java"
            surface.write_text(clean_source, encoding="utf-8")
            patcher = ROOT / "tools/patch_quake4_sdl_surface_contract.py"
            command = [sys.executable, str(patcher), "--surface", str(surface)]
            first = subprocess.run(command, text=True, capture_output=True)
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            patched_once = surface.read_text(encoding="utf-8")

            second = subprocess.run(command, text=True, capture_output=True)
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            patched_twice = surface.read_text(encoding="utf-8")
            self.assertEqual(patched_once, patched_twice)

            self.assertIn("isInMultiWindowMode()", patched_twice)
            self.assertIn("QUAKE4_SURFACE_ORIENTATION_REJECTED", patched_twice)
            self.assertIn("QUAKE4_SURFACE_GEOMETRY_REJECTED", patched_twice)
            self.assertIn("QUAKE4_SURFACE_GEOMETRY_ACCEPTED", patched_twice)
            self.assertIn("hasValidOaginGameDimensions(width, height)", patched_twice)
            self.assertIn("width != viewWidth", patched_twice)
            self.assertIn("height != viewHeight", patched_twice)
            self.assertNotIn("16.0 / 9.0", patched_twice)
            self.assertNotIn("getOaginViewportGeometry()", patched_twice)
            accepted = patched_twice.index("QUAKE4_SURFACE_GEOMETRY_ACCEPTED")
            self.assertLess(accepted, patched_twice.index("SDLActivity.nativeSetScreenResolution("))
            self.assertLess(accepted, patched_twice.index("SDLActivity.onNativeResize();"))
            self.assertEqual(patched_twice.count("SDLActivity.nativeSetScreenResolution("), 1)
            self.assertEqual(patched_twice.count("SDLActivity.onNativeResize();"), 1)
            self.assertIn("if (width > height)", patched_twice)
            self.assertIn("if (width < height)", patched_twice)
            self.assertIn("Math.min(width, height)", patched_twice)
            self.assertIn("Math.max(width, height)", patched_twice)
            self.assertNotIn("mWidth = width;", patched_twice.split("QUAKE4_SURFACE_GEOMETRY_ACCEPTED")[0])

            invalid = Path(directory) / "InvalidSurface.java"
            invalid.write_text("package sample;\nclass InvalidSurface {}\n", encoding="utf-8")
            rejected = subprocess.run(
                [sys.executable, str(patcher), "--surface", str(invalid)],
                text=True, capture_output=True,
            )
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn("surfaceChanged insertion point", rejected.stderr)

    def test_cached_v1_surface_contract_migrates_to_native_aspect_v2_idempotently(self):
        source = (
            ROOT / "quake4-runtime/src/main/java/com/oagin/quake4/sdl/SDLSurface.java"
        ).read_text(encoding="utf-8")
        legacy = source.replace(PATCHER.MARKER, PATCHER.LEGACY_MARKER, 1)
        legacy = legacy.replace(PATCHER.NATIVE_HELPER, PATCHER.LEGACY_HELPER, 1)
        legacy = legacy.replace(PATCHER.NATIVE_GUARD, PATCHER.LEGACY_GUARD, 1)
        legacy = legacy.replace(
            "// Do not publish invalid or mismatched surface geometry to openQ4.",
            "// Do not publish a transient fullscreen, portrait or stretched buffer to openQ4.",
            1,
        )
        self.assertIn(PATCHER.LEGACY_MARKER, legacy)
        self.assertIn(PATCHER.LEGACY_HELPER, legacy)
        self.assertIn(PATCHER.LEGACY_GUARD, legacy)

        migrated = PATCHER.patch(legacy)
        self.assertIn(PATCHER.MARKER, migrated)
        self.assertNotIn(PATCHER.LEGACY_MARKER, migrated)
        self.assertIn(PATCHER.NATIVE_HELPER, migrated)
        self.assertIn(PATCHER.NATIVE_GUARD, migrated)
        self.assertNotIn("16.0 / 9.0", migrated)
        self.assertEqual(PATCHER.patch(migrated), migrated)

    def test_quake4_surface_contract_accepts_ultrawide_landscape_geometry(self):
        source = (
            ROOT / "quake4-runtime/src/main/java/com/oagin/quake4/sdl/SDLSurface.java"
        ).read_text(encoding="utf-8")
        self.assertIn("width >= 320 && height >= 240", source)
        self.assertIn("width >= height", source)
        self.assertIn("width != viewWidth", source)
        self.assertIn("height != viewHeight", source)
        self.assertNotIn("16.0 / 9.0", source)
        self.assertIn("QUAKE4_SURFACE_GEOMETRY_ACCEPTED", source)


if __name__ == "__main__":
    unittest.main()
