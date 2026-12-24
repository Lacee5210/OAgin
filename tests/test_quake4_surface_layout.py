from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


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


if __name__ == "__main__":
    unittest.main()
