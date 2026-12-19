from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Doom3BfgPackagePreviewTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_bfg_bundle_is_registered_and_has_a_private_playable_launch_path(self):
        settings = self.read("settings.gradle")
        app = self.read("app/build.gradle")
        registry = self.read("app/src/main/java/com/oagin/app/engine/EngineRegistry.java")
        catalog = self.read("app/src/main/java/com/oagin/app/catalog/GameCatalog.java")
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        manifest = json.loads(self.read(
            "doom3bfg-runtime/src/main/assets/doom3bfg/oagin-doom3bfg-runtime.json"
        ))
        self.assertIn("':doom3bfg-runtime'", settings)
        self.assertIn("implementation project(':doom3bfg-runtime')", app)
        self.assertIn("new Doom3BfgRuntimeAdapter()", registry)
        self.assertIn('games.add(game("doom3bfg", "DOOM 3 BFG Edition"', catalog)
        self.assertIn("Doom3BfgRuntimeAdapter.initialize(getApplicationContext())", main)
        self.assertIn("import com.oagin.app.engine.doom3bfg.Doom3BfgRuntimeStatus;", main)
        self.assertIn("Doom3BfgRuntimeStatus s = ((Doom3BfgRuntimeAdapter) engine).status();", main)
        self.assertIn("RuntimeUiStatus runtimeStatus = cachedRuntimeStatus(profileEngine);", main)
        mods = main.split("private void renderMods()", 1)[1].split(
            "private void addEngineCompatibilityCard", 1
        )[0]
        self.assertIn("if (runtimeStatus == null || !runtimeStatus.ready)", mods)
        self.assertIn("launchDoom3BfgProfile(launchGameId, launchProfileId)", main)
        self.assertIn("adapter.launch(request)", main)
        # Source manifests remain device-unverified; the package workflow promotes
        # only the host/source attestations after restoring the immutable native bundle.
        self.assertFalse(manifest["androidDeviceSmokeTested"])
        self.assertEqual(
            set(manifest["nativeLibrariesExpected"]),
            {"libRBDoom3BFG.so", "libq3eloader.so", "libc++_shared.so"},
        )


    def test_package_restores_q4_and_bfg_releases_without_running_native_builders(self):
        runs = json.loads(self.read(".oagin-engine-artifact-runs.json"))
        workflow = self.read(".github/workflows/android-arm64-package-verified.yml")
        build_workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        downloader = self.read("scripts/download_engine_release_artifact.py")
        self.assertEqual(runs["quake4"], 49219816681)
        self.assertEqual(runs["doom3bfg"], 50529736283)  # Current BFG ARM64 Core with the optional Android mouse callback guard.
        self.assertIn('"quake4": "quake4"', workflow)
        self.assertIn('"doom3bfg": "doom3bfg"', workflow)
        self.assertIn('"quake4": (', downloader)
        self.assertIn('"doom3bfg": (', downloader)
        self.assertIn("verify_doom3bfg_native.py", workflow)
        self.assertIn("actions/upload-artifact@v4", build_workflow)
        self.assertIn("matrix.id != 'doom3bfg' || github.ref == 'refs/heads/main'", build_workflow)
        native_verifier = self.read("scripts/verify_doom3bfg_native.py")
        self.assertIn("expected_license_assets", native_verifier)
        self.assertIn("engineAssetSha256", native_verifier)
        self.assertIn("BFG license asset SHA-256 mismatch", native_verifier)
        self.assertIn("--require-quake4 --require-doom3bfg", workflow)
        restore = workflow.split(
            "name: Restore twelve independently built ARM64 engine artifacts", 1
        )[1].split("\n      - name:", 1)[0]
        self.assertNotIn("build_one_android_arm64.sh", restore)
        self.assertNotIn("build_quake4_android_arm64.sh", restore)
        self.assertNotIn("build_doom3bfg_android_arm64.sh", restore)
        self.assertIn("--prerelease --no-make-latest", workflow)
        self.assertIn("Quake 4 plus DOOM 3 BFG native-bundle preview", workflow)

    def test_bfg_native_output_is_forwarded_from_the_isolated_process(self):
        diagnostics = self.read(
            "doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/BfgDiagnostics.java"
        )
        activity = self.read(
            "doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/Doom3BfgActivity.java"
        )
        callback = self.read(
            "doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/runtime/Q3ECallbackObj.java"
        )
        self.assertIn("BfgDiagnostics.NativeOutputMonitor", activity)
        self.assertIn("public synchronized void init(int bufferBytes)", callback)
        self.assertIn('"stdout.txt"', diagnostics)
        self.assertIn('"stderr.txt"', diagnostics)
        self.assertIn('"BFG_NATIVE_STDOUT"', diagnostics)
        self.assertIn('"BFG_NATIVE_STDERR"', diagnostics)
        self.assertIn('new File(context.getFilesDir(), "oagin/runtime-staging")', diagnostics)
        self.assertIn('new File(context.getCacheDir(), "oagin/runtime-staging")', diagnostics)
        self.assertIn("HandlerThread", diagnostics)
        self.assertIn("BFG_NATIVE_INITIALIZATION_RESULT", activity)
        self.assertIn("BFG_NATIVE_THREAD_STARTED", activity)
        self.assertIn("BFG_NATIVE_ACTIVITY_HEARTBEAT", activity)
        self.assertIn("BFG_WINDOW_FOCUS_CHANGED", activity)
        self.assertIn("BFG_NATIVE_OUTPUT_HEARTBEAT", diagnostics)
        self.assertIn("HEARTBEAT_INTERVAL_MS", diagnostics)
        self.assertIn("BFG_NATIVE_GAME_STATE", callback)
        self.assertIn("BFG_AUDIO_INITIALIZATION_FAILED", callback)
        self.assertIn("BFG_NATIVE_BACKTRACE", callback)
        self.assertIn("prepareNativeOutputFiles(Context context, File baseDirectory)", diagnostics)
        self.assertIn("BFG_NATIVE_OUTPUT_TARGET_READY", diagnostics)
        self.assertIn("BFG_NATIVE_OUTPUT_REDIRECT_READY", activity)
        self.assertLess(activity.index("nativeOutputMonitor.start()"), activity.index("Q3EJNI.init("))

    def test_bfg_adapter_logs_every_java_side_launch_phase(self):
        adapter = self.read("app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgRuntimeAdapter.java")
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn("BFG_ADAPTER_LAUNCH_BEGIN", adapter)
        self.assertIn("BFG_ADAPTER_PLAN_READY", adapter)
        self.assertIn("BFG_RUNTIME_INSTALL_BEGIN", adapter)
        self.assertIn("BFG_RUNTIME_INSTALL_COMPLETE", adapter)
        self.assertIn("BFG_ACTIVITY_START_REQUEST", adapter)
        self.assertIn("BFG_ACTIVITY_START_RETURNED", adapter)
        self.assertIn("BFG_ADAPTER_LAUNCH_FAILED", adapter)
        self.assertIn("BFG_STAGING_COMPLETE", main)
        self.assertIn("BFG_ADAPTER_HANDOFF_BEGIN", main)
        self.assertIn("BFG_LAUNCH_EXECUTOR_FAILED", main)

    def test_bfg_exit_reporter_recovers_native_stdout_and_stderr_after_process_death(self):
        reporter = self.read(
            "app/src/main/java/com/oagin/app/engine/doom3bfg/BfgProcessExitReporter.java"
        )
        self.assertIn("captureNativeOutput(context, exit, reason)", reporter)
        self.assertIn('"doom3bfg_doom3bfg"', reporter)
        self.assertIn('"stdout.txt"', reporter)
        self.assertIn('"stderr.txt"', reporter)
        self.assertIn('"BFG_POST_EXIT_NATIVE_STDOUT"', reporter)
        self.assertIn('"BFG_POST_EXIT_NATIVE_STDERR"', reporter)
        self.assertIn("MAX_NATIVE_OUTPUT_BYTES", reporter)
        self.assertIn("MAX_NATIVE_OUTPUT_LINES", reporter)
        self.assertIn("getTimestamp()", reporter)
        self.assertIn("Files.isSymbolicLink", reporter)
        self.assertIn("safeChildDirectory", reporter)
        self.assertIn("safeChildFile", reporter)
        self.assertIn("BFG_POST_EXIT_NATIVE_OUTPUT_CANDIDATE", reporter)
        self.assertIn("isRecentNativeOutput", reporter)
        self.assertIn("captureNativeOutputFile(exit.getPid(), exit.getTimestamp()", reporter)
        self.assertIn("stdoutRecent=", reporter)
        self.assertIn("stderrRecent=", reporter)

    def test_bfg_exit_reporter_captures_process_reason_and_available_tombstone(self):
        reporter = self.read(
            "app/src/main/java/com/oagin/app/engine/doom3bfg/BfgProcessExitReporter.java"
        )
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn("getHistoricalProcessExitReasons", reporter)
        self.assertIn('PROCESS_SUFFIX = ":doom3bfg"', reporter)
        self.assertIn("ApplicationExitInfo.REASON_CRASH_NATIVE", reporter)
        self.assertIn("ApplicationExitInfo.REASON_ANR", reporter)
        self.assertNotIn("REASON_MEMORY_LIMITER", reporter)  # API 37.2; compileSdk is 36.
        self.assertIn("getTraceInputStream()", reporter)
        self.assertIn("BFG_PROCESS_EXIT_CAPTURED", reporter)
        self.assertIn("BFG_PROCESS_STATE_SNAPSHOT", reporter)
        self.assertIn("BFG_NATIVE_TOMBSTONE_SAVED", reporter)
        self.assertIn("MAX_TRACE_BYTES", reporter)
        self.assertIn("BfgProcessExitReporter.capture(this)", main)

    def test_bfg_launch_stages_the_complete_base_tree_without_mixing_installations(self):
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        plan = self.read("app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgLaunchPlan.java")
        activity = self.read(
            "doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/Doom3BfgActivity.java"
        )
        self.assertIn('prefixBeforeDirectory(sourcePath, "base")', main)
        self.assertIn('lowerSuffix.startsWith("base/")', main)
        self.assertIn("detection.matchedFiles.size() != 1", main)
        self.assertIn('"game-incoming/" + suffix', main)
        self.assertIn('getOrCreatePersistentSessionDirectory(\n                        this, "doom3bfg"', main)
        self.assertIn('Doom3BfgResourceInspector.validateBase(base)', plan)
        self.assertIn('" +set fs_game base"', activity)
        self.assertIn('new File(gameRoot, "base")', activity)

    def test_bfg_launcher_rejects_duplicate_taps_before_reusing_profile_staging(self):
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        method = main.split("private void launchDoom3BfgProfile", 1)[1].split(
            "private void launchDhewm3Profile", 1
        )[0]
        self.assertIn("private boolean doom3BfgLaunchInProgress;", main)
        self.assertIn("if (gameLaunchInProgress || doom3BfgLaunchInProgress || quake4LaunchInProgress)", method)
        self.assertIn("doom3BfgLaunchInProgress = true;", method)
        self.assertIn("gameLaunchInProgress = true;", method)
        self.assertIn("gameLaunchInProgress = false;", method)
        self.assertIn("PersistentGameDataCache.stageOrReuse(", method)
        self.assertNotIn("clearStagingSubdirectory", method)
        self.assertLess(
            method.index("doom3BfgLaunchInProgress = true;"),
            method.index("executor.execute(() ->"),
        )

    def test_bfg_resource_table_keys_follow_pinned_virtual_filesystem_semantics(self):
        inspector = self.read(
            "app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgResourceInspector.java"
        )
        validator = self.read("tools/doom3bfg_resources.py")
        self.assertIn("This is an in-memory VFS key, not an OS output path", inspector)
        self.assertNotIn("normalizeResourcePath", inspector)
        self.assertIn("pathLength < 0 || pathLength > MAX_RESOURCE_PATH_BYTES", inspector)
        self.assertIn("def _canonical_resource_key(raw: bytes)", validator)
        self.assertIn("Resource table names are never extracted", validator)
        self.assertNotIn("_safe_resource_path", validator)
        self.assertNotIn("unsafe resource path component", validator)
        self.assertNotIn("seen_paths", validator)
        self.assertNotIn("duplicate resource path", validator)
        self.assertIn("path_length < 0 or path_length > MAX_RESOURCE_PATH_BYTES", validator)

    def test_bfg_manifest_promotion_runs_after_native_verification_before_gradle(self):
        workflow = self.read(".github/workflows/android-arm64-package-verified.yml")
        manifest_script = self.read("scripts/prepare_doom3bfg_runtime_manifest.py")
        status = self.read("app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgRuntimeStatus.java")
        verifier = self.read("scripts/verify_oagin_arm64_apk.py")
        native_gate = workflow.index("python3 scripts/verify_doom3bfg_native.py")
        promotion = workflow.index("python3 scripts/prepare_doom3bfg_runtime_manifest.py")
        gradle = workflow.index("Assemble combined ARM64 debug APK")
        self.assertLess(native_gate, promotion)
        self.assertLess(promotion, gradle)
        self.assertIn("androidLaunchHostIntegrated", manifest_script)
        self.assertIn('data["touchControlsIntegrated"] = True', manifest_script)
        self.assertIn('data["gameDataInspectorIntegrated"] = True', manifest_script)
        self.assertIn('data["androidDeviceSmokeTested"] = False', manifest_script)
        self.assertIn(
            'if (manifest.optBoolean("commercialGameDataBundled", true))',
            status,
        )
        self.assertNotIn("context.getAssets().open", status)
        self.assertIn('("androidLaunchHostIntegrated", "touchControlsIntegrated",', verifier)
        self.assertIn('manifest.get("commercialGameDataBundled") is not False', verifier)


    def test_bfg_launch_uses_a_profile_cache_and_waits_for_the_first_native_game_state(self):
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        activity = self.read(
            "doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/Doom3BfgActivity.java"
        )
        callback = self.read(
            "doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/runtime/Q3ECallbackObj.java"
        )
        self.assertIn('PersistentGameDataCache.stageOrReuse(', main)
        self.assertIn('"base/stdout.txt", "base/stderr.txt"', main)
        self.assertIn("GAME_DATA_CACHE_HIT", self.read(
            "app/src/main/java/com/oagin/app/storage/PersistentGameDataCache.java"
        ))
        self.assertIn("BFG_RESOURCE_VALIDATION_CACHE_HIT", self.read(
            "app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgLaunchPlan.java"
        ))
        self.assertLess(activity.index("createStartupOverlay()"), activity.index("Doom3BfgCoreLoader.load(this)"))
        self.assertIn("startupOverlay.bringToFront()", activity)
        self.assertIn("nativeGameStateObserved", activity)
        self.assertIn("activity.onNativeGameStateChanged(value)", callback)
        self.assertIn("BFG_STARTUP_OVERLAY_DISMISSED", activity)

    def test_bfg_native_signal_handler_is_enabled_and_backtrace_arguments_are_labelled(self):
        activity = self.read(
            "doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/Doom3BfgActivity.java"
        )
        callback = self.read(
            "doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/runtime/Q3ECallbackObj.java"
        )
        init_call = activity.split("boolean ready = Q3EJNI.init(", 1)[1].split(");", 1)[0]
        self.assertIn("private static final int SIGNAL_HANDLER_BACKTRACE = 2;", activity)
        self.assertRegex(
            init_call,
            r"true,\s*SIGNAL_HANDLER_BACKTRACE,\s*false,\s*refreshRate",
        )
        self.assertIn('" signalHandler=" + SIGNAL_HANDLER_BACKTRACE', activity)
        self.assertIn("public boolean Backtrace(int signalNumber, int processId, int threadId,", callback)
        self.assertIn('" pid=").append(processId)', callback)
        self.assertIn('" tid=").append(threadId)', callback)
        self.assertIn('" solutionMask=0x").append(Integer.toHexString(solutionMask))', callback)
        self.assertNotIn("address=0x", callback)

    def test_bfg_java_host_uses_resolvable_keycode_and_android_api_types(self):
        activity = self.read(
            "doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/Doom3BfgActivity.java"
        )
        callback = self.read(
            "doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/runtime/Q3ECallbackObj.java"
        )
        keycodes = self.read(
            "doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/runtime/KeyCodesD3BFG.java"
        )
        self.assertIn("package com.oagin.doom3bfg.runtime.keycode;", keycodes)
        self.assertIn(
            "import com.oagin.doom3bfg.runtime.keycode.KeyCodesD3BFG;",
            activity,
        )
        self.assertIn("private int mouseButtons;", activity.split(
            "private final class EngineInputSink", 1
        )[1])
        self.assertIn("import com.oagin.doom3bfg.Doom3BfgActivity;", callback)
        self.assertIn(
            "import android.view.inputmethod.InputMethodManager;",
            callback,
        )
        self.assertNotIn("import android.view.InputMethodManager;", callback)
        self.assertIn("import android.media.AudioManager;", callback)
        self.assertIn("AudioManager.AUDIO_SESSION_ID_GENERATE", callback)

    def test_bfg_apk_verifier_checks_the_oagin_dex_host_hierarchy(self):
        verifier = self.read("scripts/verify_oagin_arm64_apk.py")
        self.assertIn("verify_doom3bfg_dex_hierarchy(dex_blobs)", verifier)
        self.assertIn("Lcom/oagin/doom3bfg/Doom3BfgActivity;", verifier)
        self.assertIn("Lcom/oagin/doom3bfg/runtime/Q3EJNI;", verifier)
        self.assertIn("Lcom/oagin/doom3bfg/runtime/Q3E;", verifier)
        self.assertIn("Lcom/oagin/doom3bfg/runtime/sdl/Q3ESDL;", verifier)
        self.assertIn("Lcom/oagin/doom3bfg/runtime/sdl/SDL;", verifier)
        self.assertIn("Lcom/oagin/doom3bfg/runtime/sdl/SDLControllerManager;", verifier)
        self.assertIn("Lcom/oagin/doom3bfg/runtime/Q3ECallbackObj;", verifier)
        self.assertIn("Lcom/oagin/doom3bfg/runtime/sdl/SDLActivity;", verifier)
        self.assertIn('descriptor.startswith("Lcom/n0n3m4/q3e/")', verifier)

    def test_bfg_apk_verifier_requires_host_but_rejects_bundled_engine_libraries(self):
        verifier = self.read("scripts/verify_oagin_arm64_apk.py")
        module = self.read("doom3bfg-runtime/build.gradle")
        self.assertIn("--require-doom3bfg", verifier)
        self.assertIn("DOOM3BFG_CORE_ONLY_LIBRARIES", verifier)
        self.assertIn('"libRBDoom3BFG.so"', verifier)
        self.assertIn('"libq3eloader.so"', verifier)
        self.assertIn('"lib/arm64-v8a/" + library for library in DOOM3BFG_CORE_ONLY_LIBRARIES', verifier)
        self.assertIn("name in forbidden_bfg_native", verifier)
        self.assertIn('name.startswith("assets/doom3bfg/")', verifier)
        self.assertIn("verify_doom3bfg_dex_hierarchy(dex_blobs)", verifier)
        self.assertIn("assets.srcDirs = []", module)
        self.assertIn("jniLibs.srcDirs = []", module)
        self.assertNotIn("useLegacyPackaging", module)

    def test_bfg_native_core_is_loaded_only_from_private_core_store_storage(self):
        activity = self.read(
            "doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/Doom3BfgActivity.java"
        )
        loader = self.read(
            "doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/Doom3BfgCoreLoader.java"
        )
        jni = self.read(
            "doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/runtime/Q3EJNI.java"
        )
        status = self.read(
            "app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgRuntimeStatus.java"
        )
        self.assertIn("Doom3BfgCoreLoader.load(this)", activity)
        self.assertIn("engineCore.engineLibrary", activity)
        self.assertIn("engineCore.nativeLibraryDirectory.getAbsolutePath()", activity)
        self.assertIn("active-core.json", loader)
        self.assertIn("installed-core.json", loader)
        self.assertIn('System.load(library.getAbsolutePath())', loader)
        self.assertIn("EngineCoreInstaller.readInstalled", status)
        self.assertNotIn("context.getAssets().open", status)
        self.assertNotIn("ZipFile", status)
        self.assertNotIn('System.loadLibrary("q3eloader")', jni)

    def test_bfg_command_line_supplies_q3e_program_name_before_startup_cvars(self):
        activity = self.read(
            "doom3bfg-runtime/src/main/java/com/oagin/doom3bfg/Doom3BfgActivity.java"
        )
        command = activity.split("private String commandLine()", 1)[1].split(
            "private static String quote", 1
        )[0]
        # Q3E ParseCommandLine copies tokens verbatim; BFG's Android main drops argv[0].
        # The dummy executable token therefore preserves the first +set fs_basepath pair.
        self.assertIn('return "doom3bfg +set fs_basepath "', command)
        self.assertIn('" +set fs_savepath "', command)
        self.assertIn('" +set fs_cdpath "', command)
        self.assertIn('" +set fs_game base"', command)
        self.assertLess(
            command.index('return "doom3bfg +set fs_basepath "'),
            command.index('" +set fs_savepath "'),
        )


    def test_bfg_embedded_shader_generator_tracks_hlsl_manifest_and_is_idempotent(self):
        generator = ROOT / "scripts/embed_doom3bfg_renderprogs.py"
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary)
            bfg = source / "Q3E/src/main/jni/doom3bfg"
            manifest = bfg / "base/renderprogs/_manifest.lua"
            shader = bfg / "base/renderprogs/builtin/lighting/ambient_lightgrid_IBL.ps.hlsl"
            header = bfg / "neo/renderer/RenderProgs_embedded.h"
            shader.parent.mkdir(parents=True)
            manifest.parent.mkdir(parents=True, exist_ok=True)
            header.parent.mkdir(parents=True)
            manifest.write_text(
                'return\n{\n  -- keep the authoritative HLSL source\n'
                '  "builtin/lighting/ambient_lightgrid_IBL.ps.hlsl",\n}\n',
                encoding="utf-8",
            )
            shader.write_text(
                "float invXZ = ( 1.0 / float(lightGridBounds[0] * lightGridBounds[2]) );\n",
                encoding="utf-8",
            )

            command = [sys.executable, str(generator), "--source", str(source)]
            subprocess.run(command, check=True, capture_output=True, text=True)
            embedded = header.read_text(encoding="utf-8")
            self.assertIn(
                "renderprogs/builtin/lighting/ambient_lightgrid_IBL.ps.hlsl",
                embedded,
            )
            self.assertIn(
                "float invXZ = ( 1.0 / float(lightGridBounds[0] * lightGridBounds[2]) );\\n",
                embedded,
            )

            # Repeated source preparation must not rewrite a current generated header.
            first_generation = header.read_bytes()
            subprocess.run(command, check=True, capture_output=True, text=True)
            self.assertEqual(header.read_bytes(), first_generation)

            shader.write_text(
                "float invXZ = ( 1.0 / float(lightGridBounds[0] * lightGridBounds[2] + 1) );\n",
                encoding="utf-8",
            )
            subprocess.run(command, check=True, capture_output=True, text=True)
            self.assertNotEqual(header.read_bytes(), first_generation)
            self.assertIn(
                "float invXZ = ( 1.0 / float(lightGridBounds[0] * lightGridBounds[2] + 1) );\\n",
                header.read_text(encoding="utf-8"),
            )

    def test_bfg_embedded_shader_generator_replaces_legacy_header_without_decoding_it(self):
        generator = ROOT / "scripts/embed_doom3bfg_renderprogs.py"
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary)
            bfg = source / "Q3E/src/main/jni/doom3bfg"
            manifest = bfg / "base/renderprogs/_manifest.lua"
            shader = bfg / "base/renderprogs/legacy-comment.ps.hlsl"
            header = bfg / "neo/renderer/RenderProgs_embedded.h"
            shader.parent.mkdir(parents=True)
            manifest.parent.mkdir(parents=True, exist_ok=True)
            header.parent.mkdir(parents=True)
            manifest.write_text(
                'return\n{\n  "legacy-comment.ps.hlsl",\n}\n',
                encoding="utf-8",
            )
            # Existing generated upstream header can also contain a raw 0xB7 byte.
            header.write_bytes(b"// previous embedded header: \xb7\n")
            shader.write_bytes(b"// legacy shader comment: \xb7\nfloat4 main() { return float4(1.0); }\n")

            completed = subprocess.run(
                [sys.executable, str(generator), "--source", str(source)],
                check=True,
                capture_output=True,
                text=True,
            )
            generated = header.read_bytes()
            embedded = generated.decode("utf-8")
            self.assertIn("legacy shader comment: ·", embedded)
            self.assertIn("float4 main() { return float4(1.0); }", embedded)
            self.assertIn("Windows-1252", completed.stderr)
            self.assertNotIn(b"previous embedded header", generated)
            self.assertIn(bytes([0xC2, 0xB7]), generated)

    def test_bfg_source_preparation_and_verifier_gate_the_embedded_shader_sync(self):
        preparation = self.read("scripts/prepare_doom3bfg_source.py")
        verifier = self.read("scripts/verify_doom3bfg_source.py")
        self.assertIn("scripts/embed_doom3bfg_renderprogs.py", preparation)
        self.assertIn("embeddedRenderProgsSha256", preparation)
        self.assertIn("embeddedRenderProgsGenerated", verifier)
        self.assertIn("ambient_lightgrid_IBL.ps.hlsl", verifier)
        self.assertIn("float(lightGridBounds[0] * lightGridBounds[2])", verifier)
        self.assertIn("embedded BFG render-prog header SHA-256", verifier)

if __name__ == "__main__":
    unittest.main()
