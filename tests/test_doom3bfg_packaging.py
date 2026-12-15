from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Doom3BfgPackagePreviewTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_bfg_has_a_concrete_adapter_but_source_manifest_remains_fail_closed(self):
        settings = self.read("settings.gradle")
        app = self.read("app/build.gradle")
        registry = self.read("app/src/main/java/com/oagin/app/engine/EngineRegistry.java")
        catalog = self.read("app/src/main/java/com/oagin/app/catalog/GameCatalog.java")
        manifest = json.loads(self.read(
            "doom3bfg-runtime/src/main/assets/doom3bfg/oagin-doom3bfg-runtime.json"
        ))
        adapter = self.read("app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgRuntimeAdapter.java")
        self.assertIn("':doom3bfg-runtime'", settings)
        self.assertIn("implementation project(':doom3bfg-runtime')", app)
        self.assertIn("new Doom3BfgRuntimeAdapter()", registry)
        self.assertIn('"doom3bfg", "DOOM 3: BFG Edition"', catalog)
        self.assertIn('arr("base/_common.resources")', catalog)
        self.assertIn("Doom3BfgRuntimeStatus.inspect(applicationContext)", adapter)
        self.assertFalse(manifest["androidLaunchHostIntegrated"])
        self.assertFalse(manifest["androidTouchControlsIntegrated"])
        self.assertFalse(manifest["gameDataInspectorIntegrated"])
        self.assertFalse(manifest["androidDeviceSmokeTested"])
        self.assertEqual(
            set(manifest["nativeLibrariesExpected"]),
            {"libRBDoom3BFG.so", "libq3eloader.so", "libc++_shared.so"},
        )

    def test_bfg_commercial_game_data_flag_is_allowed_when_false_and_rejected_when_true(self):
        status = self.read("app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgRuntimeStatus.java")
        manifest = json.loads(self.read(
            "doom3bfg-runtime/src/main/assets/doom3bfg/oagin-doom3bfg-runtime.json"
        ))
        self.assertFalse(manifest["commercialGameDataBundled"])
        self.assertIn("if (isCommercialGameDataBundled(manifest))", status)
        self.assertIn('manifest.optBoolean("commercialGameDataBundled", true)', status)
        self.assertNotIn('if (!manifest.optBoolean("commercialGameDataBundled", false))', status)

    def test_bfg_importer_copies_full_base_and_commits_only_after_validation(self):
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        stager = self.read("app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgGameDataStager.java")
        launch = self.read("app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgLaunchPlan.java")
        inspector = self.read("app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgResourceInspector.java")
        self.assertIn("launchDoom3BfgProfile", main)
        self.assertIn("game-incoming-next/", main)
        self.assertIn("Doom3BfgGameDataStager.importBase", main)
        self.assertIn("game-incoming-previous", stager)
        self.assertIn("recoverInterruptedImport(context, session)", stager)
        self.assertIn("Symbolic links are not allowed in BFG import transaction directories", stager)
        self.assertIn("Doom3BfgResourceInspector.validateBase(base)", stager)
        self.assertIn("Doom3BfgResourceInspector.validateBase(base)", launch)
        self.assertIn("RESOURCE_FILE_MAGIC = 0xD000000D", inspector)
        self.assertIn("MAX_BFG_TOTAL_BYTES", stager)

    def test_bfg_resource_table_accepts_duplicate_keys_but_keeps_path_safety(self):
        inspector = self.read(
            "app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgResourceInspector.java"
        )
        junit = self.read(
            "app/src/test/java/com/oagin/app/engine/doom3bfg/Doom3BfgLaunchPlanTest.java"
        )
        self.assertNotIn("Duplicate or case-colliding BFG resource path", inspector)
        self.assertIn("acceptsDuplicateResourcePathsKeptByThePinnedEngineIndex", junit)
        self.assertIn("acceptsCaseOnlyResourcePathCollisionsKeptByThePinnedEngineIndex", junit)
        self.assertIn("acceptsDotAndRepeatedSeparatorComponentsUsedAsEngineHashKeys", junit)
        self.assertIn("stillRejectsUnsafeResourcePathComponents", junit)
        self.assertIn("Invalid BFG resource record #", inspector)
        self.assertIn('part.contains("..")', inspector)
        self.assertIn('part.contains("::")', inspector)
        self.assertIn("String forbiddenMarker", inspector)
        self.assertIn("component #" , inspector)
        self.assertIn("Symbolic links are not allowed in BFG game data", inspector)
        self.assertIn("MAX_RESOURCE_ENTRIES", inspector)
        self.assertIn("MAX_TABLE_BYTES", inspector)

    def test_bfg_package_host_gate_runs_after_native_matrix_and_attestation(self):
        workflow = self.read(".github/workflows/android-arm64-package-verified.yml")
        verify = self.read("scripts/verify_doom3bfg_android_host.py")
        self.assertIn("python3 scripts/verify_doom3bfg_android_host.py", workflow)
        self.assertLess(workflow.index("python3 scripts/attest_arm64_native_hashes.py"),
                        workflow.index("python3 scripts/verify_doom3bfg_android_host.py"))
        self.assertIn("androidLaunchHostIntegrated", verify)
        self.assertIn("getWindowManager().getDefaultDisplay()", verify)
        self.assertIn("androidDeviceSmokeTested", verify)

    def test_bfg_host_source_provenance_uses_matching_nul_framing(self):
        host = self.read("scripts/verify_doom3bfg_android_host.py")
        apk = self.read("scripts/verify_oagin_arm64_apk.py")
        nul_separator = r'b"\0"'
        host_hash_lines = [line for line in host.splitlines()
                           if "digest.update(name.encode" in line or "digest.update(path.read_bytes" in line]
        apk_hash_lines = [line for line in apk.splitlines() if "host_digest.update(" in line]
        self.assertEqual(len(host_hash_lines), 2)
        self.assertEqual(len(apk_hash_lines), 2)
        self.assertTrue(all(nul_separator in line for line in host_hash_lines))
        self.assertTrue(all(nul_separator in line for line in apk_hash_lines))
        self.assertIn("androidHostJavaSha256", apk)
        self.assertIn("host_digest.hexdigest() != host_hash", apk)

    def test_package_restores_q4_and_bfg_releases_without_running_native_builders(self):
        runs = json.loads(self.read(".oagin-engine-artifact-runs.json"))
        workflow = self.read(".github/workflows/android-arm64-package-verified.yml")
        build_workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        downloader = self.read("scripts/download_engine_release_artifact.py")
        self.assertEqual(runs["quake4"], 49219816681)
        self.assertEqual(runs["doom3bfg"], 49367346653)  # Current license-complete immutable BFG Release from isolated build #130.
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
        self.assertIn("Lcom/oagin/doom3bfg/Doom3BfgDiagnostics;", verifier)
        host_verifier = self.read("scripts/verify_doom3bfg_android_host.py")
        self.assertIn("Doom3BfgDiagnostics.java", host_verifier)
        self.assertIn("BFG_NATIVE_THREAD_STARTED", host_verifier)
        self.assertIn("Lcom/oagin/doom3bfg/runtime/Q3EJNI;", verifier)
        self.assertIn("Lcom/oagin/doom3bfg/runtime/Q3E;", verifier)
        self.assertIn("Lcom/oagin/doom3bfg/runtime/sdl/Q3ESDL;", verifier)
        self.assertIn("Lcom/oagin/doom3bfg/runtime/sdl/SDL;", verifier)
        self.assertIn("Lcom/oagin/doom3bfg/runtime/sdl/SDLControllerManager;", verifier)
        self.assertIn("Lcom/oagin/doom3bfg/runtime/Q3ECallbackObj;", verifier)
        self.assertIn("Lcom/oagin/doom3bfg/runtime/sdl/SDLActivity;", verifier)
        self.assertIn('descriptor.startswith("Lcom/n0n3m4/q3e/")', verifier)

    def test_bfg_apk_verifier_requires_extracted_native_libraries(self):
        verifier = self.read("scripts/verify_oagin_arm64_apk.py")
        module = self.read("doom3bfg-runtime/build.gradle")
        self.assertIn("--require-doom3bfg", verifier)
        self.assertIn("DOOM3BFG_EXTRACTED_NATIVE_LIBRARIES", verifier)
        self.assertIn("zipfile.ZIP_DEFLATED", verifier)
        self.assertRegex(module, r"useLegacyPackaging\s*(?:=\s*)?true")


if __name__ == "__main__":
    unittest.main()
