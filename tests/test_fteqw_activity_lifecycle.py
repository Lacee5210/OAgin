import hashlib
import json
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

    def test_fteqw_orientation_is_locked_to_landscape_and_surface_geometry_is_logged(self):
        activity = (ROOT / "fteqw-runtime/src/main/java/com/fteqw/FTENativeActivity.java").read_text(encoding="utf-8")
        manifest = (ROOT / "fteqw-runtime/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
        config = (ROOT / "fteqw-runtime/src/main/assets/fte/fte.cfg").read_text(encoding="utf-8")
        self.assertIn('android:screenOrientation="landscape"', manifest)
        self.assertIn('sys_orientation "landscape"', config)
        orientation = activity.split("private void forceLandscapeOrientation", 1)[1].split(
            "private void handleJoystickAxis", 1
        )[0]
        self.assertIn("SCREEN_ORIENTATION_LANDSCAPE", orientation)
        self.assertIn('FTEQW_ORIENTATION_ENFORCED', orientation)
        self.assertIn('source=" + source', orientation)
        self.assertIn('forceLandscapeOrientation(requested, "native-sys_orientation")', orientation)
        self.assertIn("displayRotation=", activity)
        self.assertIn("configOrientation=", activity)
        self.assertIn("frame=", activity)

    def test_fteqw_config_hash_matches_manifest_and_importer_preserves_landscape(self):
        config_path = ROOT / "fteqw-runtime/src/main/assets/fte/fte.cfg"
        manifest_path = ROOT / "fteqw-runtime/src/main/assets/fte/oagin-fteqw-runtime.json"
        importer = (ROOT / "scripts/import_fteqw_runtime.sh").read_text(encoding="utf-8")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        actual_hash = hashlib.sha256(config_path.read_bytes()).hexdigest()
        self.assertEqual(actual_hash, manifest["engineAssetSha256"]["fte/fte.cfg"])\n        self.assertEqual(len(actual_hash), 64, "FTEQW asset SHA-256 must be a full lowercase hex digest")

        policy = importer.split("# OAgin Android orientation policy", 1)[1].split(
            'cp "$SOURCE_DIR/engine/droid/configs/touch.cfg"', 1
        )[0]
        self.assertIn('sys_orientation "landscape"', policy)
        self.assertIn(r'rb"^\s*sys_orientation', policy)
        self.assertIn(r"EGL surface stay landscape\n'", policy)
        self.assertIn("path.write_bytes(prefix + b\"\".join(lines))", policy)
        self.assertLess(importer.index("# OAgin Android orientation policy"), importer.index("ARCHIVE_SHA256="))

    def test_fteqw_hud_never_calls_jni_before_native_startup(self):
        activity = (ROOT / "fteqw-runtime/src/main/java/com/fteqw/FTENativeActivity.java").read_text(encoding="utf-8")
        sink = activity.split("private OaginTouchControlsView createTouchControls()", 1)[1].split(
            "private static int unicodeForKeyCode", 1
        )[0]
        self.assertIn("touchControls.setGameplayMode(false);", activity)
        self.assertIn("System.loadLibrary(\"ftedroid\");", activity)
        self.assertIn("if (!nativeStarted || nativeShutdown) return;", sink)
        self.assertIn("if (!nativeStarted || nativeShutdown) return false;", activity.split(
            "private boolean motionEvent(MotionEvent event)", 1
        )[1])
        self.assertIn("if (!nativeStarted || nativeShutdown) return super.dispatchKeyEvent(event);", activity)
        self.assertLess(
            sink.index("if (!nativeStarted || nativeShutdown) return;"),
            sink.index("boolean gameplay = wantrelative();"),
        )
        self.assertLess(
            sink.index("if (!nativeStarted || nativeShutdown) return;"),
            sink.index("axis(0, 0, x);"),
        )

    def test_legacy_quake_profile_upgrades_only_when_enhanced_data_is_detected(self):
        main = (ROOT / "app/src/main/java/com/oagin/app/MainActivity.java").read_text(encoding="utf-8")
        method = main.split("private void launchFteqwProfile", 1)[1].split(
            "private void launchOpenJkProfile", 1
        )[0]
        self.assertIn('if ("quake1".equals(gameId))', method)
        self.assertIn('detectionResults.get("quake1-enhanced")', method)
        self.assertIn('launchGameId = "quake1-enhanced";', method)
        self.assertIn("FTEQW_PROFILE_AUTO_UPGRADED", method)
        self.assertIn("FteqwLaunchPlan.forGame(launchGameId)", method)
        self.assertIn('new EngineLaunchRequest("fteqw", selectedLaunchGameId', method)
        self.assertIn('plan.additionalRootFiles', method)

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
