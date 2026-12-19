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

    def test_fteqw_enhanced_kpf_is_allowlisted_and_native_startup_is_logged(self):
        main = (ROOT / "app/src/main/java/com/oagin/app/MainActivity.java").read_text(encoding="utf-8")
        installer = (ROOT / "app/src/main/java/com/oagin/app/engine/fteqw/FteqwRuntimeInstaller.java").read_text(encoding="utf-8")
        plan = (ROOT / "app/src/main/java/com/oagin/app/engine/fteqw/FteqwLaunchPlan.java").read_text(encoding="utf-8")
        activity = (ROOT / "fteqw-runtime/src/main/java/com/fteqw/FTENativeActivity.java").read_text(encoding="utf-8")
        self.assertIn("remapFteqwGamePath(suffix, plan.dataDirectories, plan.additionalRootFiles)", main)
        self.assertIn('allowed.equalsIgnoreCase(suffix)', main)
        self.assertIn('plan.additionalRootFiles.contains(relative)', installer)
        self.assertIn('name.endsWith(".kpf")', installer)
        self.assertIn('Collections.singletonList("QuakeEX.kpf")', plan)
        for marker in (
            "OAGIN_FTEQW_ACTIVITY_START",
            "OAGIN_FTEQW_LIBRARY_LOADED",
            "OAGIN_FTEQW_NATIVE_START_BEGIN",
            "OAGIN_FTEQW_NATIVE_START_RESULT",
            "OAGIN_FTEQW_NATIVE_READY",
        ):
            self.assertIn(marker, activity)

    def test_fteqw_isolated_activity_writes_native_startup_diagnostics_to_oagin_log(self):
        activity = (ROOT / "fteqw-runtime/src/main/java/com/fteqw/FTENativeActivity.java").read_text(encoding="utf-8")
        bridge = (ROOT / "fteqw-runtime/src/main/java/com/fteqw/FteqwDiagnostics.java").read_text(encoding="utf-8")
        self.assertIn('Class.forName("com.oagin.app.storage.OAginLogger"', bridge)
        self.assertIn('logger.getMethod("initialize", Context.class)', bridge)
        self.assertIn('FteqwDiagnostics.error(this, "FTEQW_STARTUP_FAILED"', activity)
        for marker in (
            "FTEQW_ACTIVITY_CREATE_BEGIN",
            "OAGIN_FTEQW_ACTIVITY_START",
            "OAGIN_FTEQW_LIBRARY_LOAD_BEGIN",
            "OAGIN_FTEQW_LIBRARY_LOADED",
            "OAGIN_FTEQW_NATIVE_START_BEGIN",
            "OAGIN_FTEQW_NATIVE_START_RESULT",
            "OAGIN_FTEQW_NATIVE_READY",
            "FTEQW_SURFACE_CHANGED",
            "FTEQW_ACTIVITY_PAUSED",
            "FTEQW_ACTIVITY_DESTROYED",
        ):
            self.assertIn(marker, activity + bridge)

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
