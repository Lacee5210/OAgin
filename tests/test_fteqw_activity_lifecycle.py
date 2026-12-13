import pathlib
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]
ANDROID_NS = "{http://schemas.android.com/apk/res/android}"


class FteqwActivityLifecycleTests(unittest.TestCase):
    def test_upstream_activity_hardener_is_idempotent_and_safe(self):
        source = ROOT / "third_party/fteqw-master/engine/droid/src/com/fteqw/FTENativeActivity.java"
        patcher = ROOT / "tools/harden_fteqw_activity.py"
        with tempfile.TemporaryDirectory() as temp:
            target = pathlib.Path(temp) / "FTENativeActivity.java"
            shutil.copy2(source, target)
            for _ in range(2):
                result = subprocess.run(
                    ["python3", str(patcher), str(target)], capture_output=True, text=True, check=False
                )
                self.assertEqual(result.returncode, 0, result.stderr)
            text = target.read_text(encoding="utf-8")

        self.assertNotIn("System.exit(", text)
        self.assertIn("if (intent == null || intent.getDataString() == null)", text)
        self.assertIn("protected void onPause()", text)
        self.assertIn("protected void onResume()", text)
        self.assertIn("protected void onDestroy()", text)
        self.assertIn("try { shutdown(); }", text)
        self.assertIn("surfacechange(surfaceReady, true, holder, surface)", text)
        self.assertIn("surfacechange(true, false, null, null)", text)
        self.assertIn("runtimeRoot.getPath().startsWith(privatePrefix)", text)
        self.assertLess(text.index("super.onCreate(savedInstanceState);"), text.index("getWindow().takeSurface(this);"))

    def test_checked_in_fteqw_activity_is_hardened(self):
        text = (ROOT / "fteqw-runtime/src/main/java/com/fteqw/FTENativeActivity.java").read_text(encoding="utf-8")
        self.assertIn("OAgin FTEQW lifecycle hardening", text)
        self.assertNotIn("System.exit(", text)
        self.assertIn("protected void onPause()", text)
        self.assertIn("protected void onDestroy()", text)

    def test_fteqw_and_serious_sam_run_outside_host_process(self):
        for module, activity, process in (
            ("fteqw-runtime", "com.fteqw.FTENativeActivity", ":fteqw"),
            ("serioussam-runtime", "com.oagin.serioussam.SeriousSamActivity", ":serioussam"),
        ):
            manifest = ROOT / module / "src/main/AndroidManifest.xml"
            tree = ET.parse(manifest)
            node = next((item for item in tree.iter("activity")
                         if item.attrib.get(f"{ANDROID_NS}name") == activity), None)
            self.assertIsNotNone(node, f"Missing activity {activity} in {manifest}")
            self.assertEqual(node.attrib.get(f"{ANDROID_NS}process"), process)


if __name__ == "__main__":
    unittest.main()
