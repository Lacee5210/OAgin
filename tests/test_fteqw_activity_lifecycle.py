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
        self.assertLess(text.index("super.onCreate(savedInstanceState);"), text.index("setContentView(mNativeContentView);"))
        self.assertNotIn("getWindow().takeSurface(this)", text)
        self.assertNotIn("getWindow().setFormat(", text)
        self.assertIn("NativeContentView extends android.view.SurfaceView", text)
        self.assertIn("mNativeContentView.setZOrderOnTop(false);", text)
        self.assertIn("mNativeContentView.getHolder().setFormat(android.graphics.PixelFormat.RGB_565);", text)
        self.assertIn("mNativeContentView.getHolder().addCallback(this);", text)
        on_create = text.split("protected void onCreate", 1)[1].split("private void maybeStartNativeOnLandscapeSurface", 1)[0]
        self.assertNotIn('System.loadLibrary("ftedroid")', on_create)
        self.assertNotIn("startup(pendingRuntimeDirectory", on_create)
        self.assertIn("width <= height", text)
        self.assertIn("Configuration.ORIENTATION_LANDSCAPE", text)
        self.assertIn("FTEQW_NATIVE_START_DEFERRED", text)
        self.assertIn("FTEQW_LANDSCAPE_SURFACE_READY", text)

    def test_fteqw_game_surface_allows_touch_hud_view_composition(self):
        activity = (ROOT / "fteqw-runtime/src/main/java/com/fteqw/FTENativeActivity.java").read_text(encoding="utf-8")
        on_create = activity.split("protected void onCreate", 1)[1].split(
            "private void maybeStartNativeOnLandscapeSurface", 1
        )[0]
        self.assertIn("NativeContentView extends android.view.SurfaceView", activity)
        self.assertNotIn("getWindow().takeSurface(this)", on_create)
        self.assertIn("mNativeContentView.setZOrderOnTop(false);", on_create)
        self.assertIn("mNativeContentView.getHolder().addCallback(this);", on_create)
        self.assertLess(on_create.index("contentRoot.addView(mNativeContentView"),
                        on_create.index("contentRoot.addView(touchControls"))
        self.assertIn("touchControls.setVisibility(android.view.View.VISIBLE);", on_create)
        self.assertIn("touchControls.bringToFront();", on_create)
        self.assertIn("FTEQW_RENDER_SURFACE_HOST", on_create)
        self.assertIn("FTEQW_TOUCH_HUD_LAYOUT", on_create)

        hud = activity.split("private OaginTouchControlsView createTouchControls()", 1)[1].split(
            "private static int unicodeForKeyCode", 1
        )[0]
        self.assertIn("FTEQW_TOUCH_HUD_DRAWN", hud)
        self.assertIn("super.onDraw(canvas);", hud)
        self.assertIn("if (gameplayVisible && !gameplayDrawLogged", hud)

    def test_checked_in_fteqw_activity_is_hardened(self):
        text = (ROOT / "fteqw-runtime/src/main/java/com/fteqw/FTENativeActivity.java").read_text(encoding="utf-8")
        self.assertIn("OAgin FTEQW lifecycle hardening", text)
        self.assertNotIn("System.exit(", text)
        self.assertIn("protected void onPause()", text)
        self.assertIn("protected void onDestroy()", text)
        self.assertIn("NativeContentView extends android.view.SurfaceView", text)
        self.assertNotIn("getWindow().takeSurface(this)", text)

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

    # Covers the late Surface callback that follows Activity onResume on Android.
    def test_fteqw_touch_hud_poll_starts_after_deferred_native_surface_start(self):
        activity = (ROOT / "fteqw-runtime/src/main/java/com/fteqw/FTENativeActivity.java").read_text(encoding="utf-8")
        startup = activity.split("private void maybeStartNativeOnLandscapeSurface", 1)[1].split(
            "private void attachSurfaceIfReady", 1
        )[0]
        resume = activity.split("protected void onResume", 1)[1].split(
            "protected void onPause", 1
        )[0]
        start_sync = activity.split("private void startTouchModeSync", 1)[1].split(
            "private void attachSurfaceIfReady", 1
        )[0]
        poll = activity.split("private final Runnable touchModeSync", 1)[1].split(
            "private void startTouchModeSync", 1
        )[0]

        self.assertIn('startTouchModeSync("native-start-success");', startup)
        self.assertLess(
            startup.index("nativeStarted = true;"),
            startup.index('startTouchModeSync("native-start-success");'),
        )
        self.assertIn('startTouchModeSync("activity-resume");', resume)
        self.assertIn("touchModeHandler.removeCallbacks(touchModeSync);", start_sync)
        self.assertIn("touchModeHandler.post(touchModeSync);", start_sync)
        self.assertIn("FTEQW_TOUCH_HUD_SYNC_STARTED", start_sync)
        self.assertIn("boolean gameplay = wantrelative();", poll)
        self.assertIn("touchControls.setGameplayMode(gameplay);", poll)
        self.assertIn("FTEQW_TOUCH_HUD_MODE", poll)
        self.assertIn("touchModeHandler.postDelayed(this, 150L);", poll)

    def test_fteqw_native_start_waits_for_the_final_landscape_surface(self):
        activity = (ROOT / "fteqw-runtime/src/main/java/com/fteqw/FTENativeActivity.java").read_text(encoding="utf-8")
        on_create = activity.split("protected void onCreate", 1)[1].split(
            "private void maybeStartNativeOnLandscapeSurface", 1
        )[0]
        surface_changed = activity.split("public void surfaceChanged", 1)[1].split(
            "public void surfaceDestroyed", 1
        )[0]
        resume = activity.split("protected void onResume", 1)[1].split(
            "protected void onPause", 1
        )[0]
        helper = activity.split("private void maybeStartNativeOnLandscapeSurface", 1)[1].split(
            "private void attachSurfaceIfReady", 1
        )[0]

        self.assertNotIn('System.loadLibrary("ftedroid")', on_create)
        self.assertNotIn("startup(pendingRuntimeDirectory", on_create)
        self.assertIn("FTEQW_NATIVE_START_DEFERRED", on_create)
        self.assertIn('maybeStartNativeOnLandscapeSurface(holder, width, height, "surface-changed")', surface_changed)
        self.assertIn('maybeStartNativeOnLandscapeSurface(currentSurfaceHolder, currentSurfaceWidth, currentSurfaceHeight, "activity-resume")', resume)
        self.assertIn("width <= height", helper)
        self.assertIn("Configuration.ORIENTATION_LANDSCAPE", helper)
        self.assertIn("nativeStartupAttempted = true", helper)
        self.assertIn('System.loadLibrary("ftedroid")', helper)
        self.assertIn("startup(pendingRuntimeDirectory, pendingNativeLibraryDirectory)", helper)
        self.assertLess(helper.index("Configuration.ORIENTATION_LANDSCAPE"), helper.index('System.loadLibrary("ftedroid")'))
        self.assertLess(helper.index('System.loadLibrary("ftedroid")'), helper.index("startup(pendingRuntimeDirectory"))
        self.assertIn("FTEQW_LANDSCAPE_SURFACE_READY", helper)
        self.assertIn("initialSurface=", activity)

    def test_fteqw_landscape_start_helper_catches_only_runtime_and_linkage_errors(self):
        activity = (ROOT / "fteqw-runtime/src/main/java/com/fteqw/FTENativeActivity.java").read_text(encoding="utf-8")
        helper = activity.split("private void maybeStartNativeOnLandscapeSurface", 1)[1].split(
            "private void attachSurfaceIfReady", 1
        )[0]
        self.assertIn("catch (RuntimeException | LinkageError failure)", helper)
        self.assertNotIn("catch (java.io.IOException", helper)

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
            "FTEQW_TOUCH_HUD_SYNC_STARTED",
            "FTEQW_TOUCH_HUD_MODE",
            "FTEQW_RENDER_SURFACE_HOST",
            "FTEQW_TOUCH_HUD_LAYOUT",
            "FTEQW_TOUCH_HUD_DRAWN",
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

    def test_fteqw_manifest_forces_landscape_renderer_after_game_config(self):
        plan = (ROOT / "app/src/main/java/com/oagin/app/engine/fteqw/FteqwLaunchPlan.java").read_text(encoding="utf-8")
        manifest = plan.split("public String toManifest()", 1)[1]
        self.assertIn('out.append("+set gl_screenangle 0\\n");', manifest)
        self.assertIn('out.append("+set sys_orientation landscape\\n");', manifest)
        self.assertNotIn('out.append("-set gl_screenangle 0\\n");', manifest)
        self.assertLess(manifest.index("-set vid_fullscreen 1"), manifest.index("+set gl_screenangle 0"))
        self.assertLess(manifest.index("+set gl_screenangle 0"), manifest.index("+set sys_orientation landscape"))

    def test_fteqw_config_hash_matches_manifest_and_importer_preserves_landscape(self):
        config_path = ROOT / "fteqw-runtime/src/main/assets/fte/fte.cfg"
        manifest_path = ROOT / "fteqw-runtime/src/main/assets/fte/oagin-fteqw-runtime.json"
        importer = (ROOT / "scripts/import_fteqw_runtime.sh").read_text(encoding="utf-8")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        actual_hash = hashlib.sha256(config_path.read_bytes()).hexdigest()
        self.assertEqual(actual_hash, manifest["engineAssetSha256"]["fte/fte.cfg"])
        self.assertEqual(len(actual_hash), 64, "FTEQW asset SHA-256 must be a full lowercase hex digest")

        policy = importer.split("# OAgin Android orientation policy", 1)[1].split(
            'cp "$SOURCE_DIR/engine/droid/configs/touch.cfg"', 1
        )[0]
        self.assertIn('sys_orientation "landscape"', policy)
        self.assertIn(r'rb"^\s*sys_orientation', policy)
        self.assertIn(r"EGL surface stay landscape\n'", policy)
        self.assertIn("path.write_bytes(prefix + b\"\".join(lines))", policy)
        self.assertLess(importer.index("# OAgin Android orientation policy"), importer.index("ARCHIVE_SHA256="))

    def test_package_workflow_merges_current_fteqw_asset_metadata_after_core_restore(self):
        workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        save_marker = "Save current ioquake3 OpenArena support-pack provenance"
        restore_marker = "Restore thirteen independently built ARM64 engine artifacts"
        merge_marker = "Restore current FTEQW support-asset metadata over native Core attestation"
        verifier_marker = "Verify APK, engine manifests and 16 KB alignment"

        self.assertIn("oagin-fteqw-runtime.json", workflow)
        self.assertIn(merge_marker, workflow)
        self.assertLess(workflow.index(save_marker), workflow.index(restore_marker))
        self.assertLess(workflow.index(restore_marker), workflow.index(merge_marker))
        self.assertLess(workflow.index(merge_marker), workflow.index(verifier_marker))
        self.assertIn("scripts/merge_fteqw_runtime_provenance.py", workflow)

    def test_fteqw_manifest_merge_keeps_source_asset_hashes_and_native_attestation(self):
        import_manifest = json.loads(
            (ROOT / "fteqw-runtime/src/main/assets/fte/oagin-fteqw-runtime.json").read_text(encoding="utf-8")
        )
        helper = ROOT / "scripts/merge_fteqw_runtime_provenance.py"
        with tempfile.TemporaryDirectory() as temp:
            temp_root = pathlib.Path(temp)
            source_manifest = temp_root / "source.json"
            native_manifest = temp_root / "native.json"
            source_manifest.write_text(json.dumps(import_manifest), encoding="utf-8")
            native = {
                "schemaVersion": 1,
                "runtime": "historical FTEQW native artifact",
                "engineAssets": ["fte/fte.cfg"],
                "engineAssetSha256": {"fte/fte.cfg": "0" * 64},
                "nativeBuildCompleted": True,
                "nativeBuildAbi": "arm64-v8a",
                "nativeBuildMethod": "oagin-cmake-ndk-r27",
                "native16kAligned": True,
                "nativeLibrariesExpected": ["libftedroid.so"],
                "nativeLibrariesPackaged": ["libftedroid.so"],
            }
            native_manifest.write_text(json.dumps(native), encoding="utf-8")
            result = subprocess.run(
                [
                    "python3", str(helper),
                    "--source-manifest", str(source_manifest),
                    "--native-manifest", str(native_manifest),
                    "--assets-root", str(ROOT / "fteqw-runtime/src/main/assets"),
                ],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            merged = json.loads(native_manifest.read_text(encoding="utf-8"))

        self.assertEqual(merged["engineAssetSha256"], import_manifest["engineAssetSha256"])
        self.assertEqual(merged["engineAssets"], import_manifest["engineAssets"])
        # The original immutable FTEQW Core predates per-library hashes.
        # The later package attestation step fills this exact-byte inventory.
        self.assertNotIn("nativeLibrarySha256", merged)
        self.assertTrue(merged["nativeBuildCompleted"])
        self.assertTrue(merged["native16kAligned"])
        self.assertEqual(merged["nativeBuildAbi"], "arm64-v8a")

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
