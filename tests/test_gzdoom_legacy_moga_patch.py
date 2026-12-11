from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCHER = ROOT / "scripts" / "patch_gzdoom_legacy_moga.py"


class GzdoomLegacyMogaPatchTests(unittest.TestCase):
    def make_upstream_fixture(self, root: Path) -> Path:
        package = root / "com" / "beloko" / "touchcontrols"
        package.mkdir(parents=True)
        (package / "ControlInterpreter.kt").write_text(
            """package com.beloko.touchcontrols
import android.view.KeyEvent
import android.view.MotionEvent
import com.bda.controller.Controller

class ControlInterpreter {
    fun onTouchEvent(event: MotionEvent): Boolean = true

    fun onMogaKeyEvent(event: com.bda.controller.KeyEvent, pad_version: Int) {
        val keycode = event.keyCode
        if (pad_version == Controller.ACTION_VERSION_MOGA) {
            return
        }
        if (event.action == com.bda.controller.KeyEvent.ACTION_DOWN) {
            onKeyDown(keycode, null)
        }
    }

    // event is kept for call-site compatibility
    fun onKeyDown(keyCode: Int, event: KeyEvent?): Boolean = false
    fun onKeyUp(keyCode: Int, event: KeyEvent?): Boolean = false

    fun onGenericMotionEvent(event: MotionEvent): Boolean = true

    // This is for Moga event
    fun onGenericMotionEvent(event: com.bda.controller.MotionEvent): Boolean {
        genericAxisValues.setMogaValues(event)
        return onGenericMotionEvent(genericAxisValues)
    }

    fun onGenericMotionEvent(event: GenericAxisValues): Boolean = true
}
""",
            encoding="utf-8",
        )
        (package / "GenericAxisValues.kt").write_text(
            """package com.beloko.touchcontrols
import android.view.MotionEvent

class GenericAxisValues {
    fun setAndroidValues(event: MotionEvent) { }

    fun setMogaValues(event: com.bda.controller.MotionEvent) {
        values[MotionEvent.AXIS_X] = event.getAxisValue(MotionEvent.AXIS_X)
    }
}
""",
            encoding="utf-8",
        )
        (package / "GamePadFragment.kt").write_text(
            "package com.beloko.touchcontrols\nimport com.bda.controller.Controller\n",
            encoding="utf-8",
        )
        (package / "MogaHack.kt").write_text(
            "package com.beloko.touchcontrols\nimport com.bda.controller.IControllerService\n",
            encoding="utf-8",
        )
        return root

    def run_patcher(self, root: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(PATCHER), str(root)],
            check=False,
            capture_output=True,
            text=True,
        )

    def test_removes_moga_only_sources_but_preserves_android_input_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self.make_upstream_fixture(Path(temporary))
            result = self.run_patcher(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            package = root / "com" / "beloko" / "touchcontrols"
            self.assertFalse((package / "GamePadFragment.kt").exists())
            self.assertFalse((package / "MogaHack.kt").exists())

            control = (package / "ControlInterpreter.kt").read_text(encoding="utf-8")
            axes = (package / "GenericAxisValues.kt").read_text(encoding="utf-8")
            self.assertNotIn("com.bda.controller", control)
            self.assertNotIn("onMogaKeyEvent", control)
            self.assertNotIn("setMogaValues", axes)
            self.assertIn("fun onTouchEvent(event: MotionEvent)", control)
            self.assertIn("fun onKeyDown(keyCode: Int, event: KeyEvent?)", control)
            self.assertIn("fun onKeyUp(keyCode: Int, event: KeyEvent?)", control)
            self.assertIn("fun onGenericMotionEvent(event: MotionEvent)", control)
            self.assertIn("fun setAndroidValues(event: MotionEvent)", axes)

    def test_fails_closed_when_an_unexpected_moga_source_remains(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self.make_upstream_fixture(Path(temporary))
            package = root / "com" / "beloko" / "touchcontrols"
            (package / "UnexpectedLegacy.kt").write_text(
                "package com.beloko.touchcontrols\nimport com.bda.controller.Controller\n",
                encoding="utf-8",
            )
            result = self.run_patcher(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Legacy MOGA references remain", result.stderr)


if __name__ == "__main__":
    unittest.main()
