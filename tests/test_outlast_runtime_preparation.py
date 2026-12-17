from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class OutlastRuntimePreparationTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def json(self, relative: str) -> dict:
        return json.loads(self.read(relative))

    def test_outlast_has_an_isolated_arm64_module_and_oagin_owned_sdl_host(self):
        settings = self.read("settings.gradle")
        app = self.read("app/build.gradle")
        module = self.read("outlast-runtime/build.gradle")
        manifest = self.json("outlast-runtime/src/main/assets/outlast/oagin-outlast-runtime.json")

        self.assertIn("':outlast-runtime'", settings)
        self.assertIn("implementation project(':outlast-runtime')", app)
        self.assertIn("minSdk 29", module)
        self.assertIn("abiFilters 'arm64-v8a'", module)
        self.assertNotIn("ndkVersion", module)
        self.assertEqual(manifest["runtimeState"], "source-prepared")
        self.assertEqual(manifest["architecture"]["host"], "arm64-v8a")
        self.assertEqual(manifest["android"]["ndkVersionRequired"], "27.3.13750724")
        self.assertFalse(manifest["sourceTreeImported"])
        self.assertFalse(manifest["nativeBuildCompleted"])
        self.assertTrue(manifest["androidHostIntegrated"])
        self.assertTrue(manifest["gameDataInspectorIntegrated"])
        self.assertTrue(manifest["touchControlsIntegrated"])
        self.assertFalse(manifest["androidDeviceSmokeTested"])
        activity = self.read("outlast-runtime/src/main/java/com/oagin/outlast/OutlastActivity.java")
        self.assertIn("extends SDLActivity", activity)
        self.assertIn("nativeSetAssetManager", activity)
        self.assertIn("getArguments()", activity)
        self.assertIn("EXTRA_GAME_DIRECTORY", activity)
        self.assertIn("requireOutlastInstallation(gameDirectory)", activity)
        self.assertIn("OaginTouchControlsView", activity)
        self.assertIn("implementation project(':oagin-touchcontrols')", module)
        self.assertIn("assets.srcDirs = ['src/main/assets/licenses']", module)
        self.assertIn("jniLibs.srcDirs = []", module)
        apk_license = self.read("outlast-runtime/src/main/assets/licenses/SDL2-2.32.10-zlib-LICENSE.txt")
        self.assertIn("Copyright (C) 1997-2025 Sam Lantinga", apk_license)
        self.assertIn("Permission is granted", apk_license)
        self.assertIn("OutlastCoreLoader.load(this)", activity)
        self.assertTrue((ROOT / "outlast-runtime/src/main/java/com/oagin/outlast/OutlastCoreLoader.java").is_file())
        runtime_manifest = self.read("outlast-runtime/src/main/AndroidManifest.xml")
        self.assertIn('android:process=":outlast"', runtime_manifest)
        self.assertIn('android.hardware.usb.host', runtime_manifest)
        self.assertIn('android.permission.VIBRATE', runtime_manifest)
        self.assertNotIn("android.permission.INTERNET", runtime_manifest)
        self.assertEqual(manifest["nativeLibrariesExpected"], ["libmain.so", "libSDL2.so"])
        self.assertEqual(manifest["nativeLibrariesPackaged"], [])
        self.assertEqual(manifest["nativeLibrarySha256"], {})

    def test_registry_uses_fail_closed_outlast_adapter_for_both_catalogued_profiles(self):
        registry = self.read("app/src/main/java/com/oagin/app/engine/EngineRegistry.java")
        adapter = self.read("app/src/main/java/com/oagin/app/engine/outlast/OutlastRuntimeAdapter.java")
        self.assertIn("add(map, new OutlastRuntimeAdapter())", registry)
        self.assertNotIn('descriptor("outlast"', registry)
        spec = self.read("app/src/main/java/com/oagin/app/engine/outlast/OutlastRuntimeSpec.java")
        self.assertIn("OutlastRuntimeSpec.ENGINE_ID", adapter)
        self.assertIn("OutlastRuntimeSpec.GAME_ID", adapter)
        self.assertIn("OutlastRuntimeSpec.WHISTLEBLOWER_GAME_ID", adapter)
        self.assertIn('ENGINE_ID = "outlast"', spec)
        self.assertIn('GAME_ID = "outlast"', spec)
        self.assertIn('WHISTLEBLOWER_GAME_ID = "outlast-whistleblower"', spec)
        self.assertIn('Whistleblower campaign activation is not verified', adapter)
        self.assertIn("status().ready", adapter)

    def test_game_catalog_keeps_base_game_and_whistleblower_dlc_separate(self):
        catalog = self.read("app/src/main/java/com/oagin/app/catalog/GameCatalog.java")
        base = re.search(r'game\("outlast", "Outlast".*?\);', catalog, re.S)
        dlc = re.search(r'game\("outlast-whistleblower", "Outlast: Whistleblower".*?\);', catalog, re.S)
        self.assertIsNotNone(base)
        self.assertIsNotNone(dlc)
        self.assertIn('arr("Binaries/Linux/OLGame.x86_64")', base.group(0))
        self.assertIn('arr("OLGame/CookedLinuxDLC/GlobalPersistentCookerData.upk")', dlc.group(0))
        self.assertIn("complete Linux CookedLinuxDLC tree", dlc.group(0))
        self.assertIn("campaign activation is not yet verified", dlc.group(0))

    def test_source_lock_is_consistent_with_explicit_upstream_mit_license(self):
        lock = self.json("outlast-runtime/src/main/assets/outlast/source-lock.json")
        license_lock = lock["upstreamLicense"]
        self.assertEqual(lock["commit"], "92f2795cac9b265b83dd58441b2623380ec7436d")
        self.assertEqual(license_lock["text"], "MIT")
        self.assertEqual(license_lock["githubApiSpdx"], "NOASSERTION")
        self.assertFalse(license_lock["reviewRequired"])
        self.assertTrue(license_lock["licenseApprovedForVendoring"])
        self.assertFalse(lock["missingBuildInput"]["presentAtPinnedCommit"])
        self.assertEqual(lock["missingBuildInput"]["sha256"],
                         "5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165")
        self.assertEqual(lock["missingBuildInput"]["license"]["license"], "zlib")
        self.assertEqual(lock["buildContract"]["rustTarget"], "aarch64-linux-android")

    def test_whistleblower_uses_same_runtime_and_requires_complete_dlc_overlay(self):
        manifest = self.json("outlast-runtime/src/main/assets/outlast/oagin-outlast-runtime.json")
        base = manifest["gameDataProfiles"]["outlast"]
        dlc = manifest["gameDataProfiles"]["outlast-whistleblower"]
        self.assertIn("Binaries/Linux/OLGame.x86_64", base["requiredMarkers"])
        self.assertEqual(dlc["baseProfileRequired"], "outlast")
        self.assertEqual(dlc["dlcDepot"], 238325)
        self.assertEqual(dlc["dlcPath"], "OLGame/CookedLinuxDLC/")
        self.assertEqual(dlc["detectionMarker"],
                         "OLGame/CookedLinuxDLC/GlobalPersistentCookerData.upk")
        self.assertTrue(dlc["completeDlcTreeRequired"])
        self.assertFalse(dlc["launchActivationVerified"])
        self.assertFalse(manifest["commercialGameDataBundled"])
        self.assertFalse(manifest["multiplayerSupported"])

    def test_outlast_builder_is_isolated_and_uses_resolved_ndk_host_paths(self):
        dispatcher = self.read("scripts/build_one_android_arm64.sh")
        builder = self.read("scripts/build_outlast_android_arm64.sh")
        importer = self.read("scripts/import_outlast_runtime.sh")
        self.assertIn('outlast) EXPECTED_NDK="27.3.13750724"', dispatcher)
        self.assertIn('bash "$ROOT/scripts/build_outlast_android_arm64.sh"', dispatcher)
        self.assertIn("OAGIN_NDK_BIN", builder)
        self.assertIn("OAGIN_NDK_READELF", builder)
        self.assertIn("cargo build --locked --release --target aarch64-linux-android --lib", builder)
        self.assertIn('CARGO_HOME="${CARGO_HOME:-$HOME/.cargo}"', builder)
        self.assertIn('export PATH="$CARGO_HOME/bin:$PATH"', builder)
        self.assertIn('mktemp -d "$SOURCE_BASE/outlast-upstream.XXXXXX"', builder)
        import_step = builder.index('bash "$ROOT/scripts/import_outlast_runtime.sh"')
        output_dir_step = builder.index('mkdir -p "$SOURCE/android/app/src/main/jniLibs/arm64-v8a"')
        self.assertLess(import_step, output_dir_step)
        self.assertIn("The import must clone into an empty reserved directory", builder)
        self.assertIn("find \"$SOURCE\" -mindepth 1 -maxdepth 1", importer)
        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        self.assertIn('echo "$HOME/.cargo/bin" >> "$GITHUB_PATH"', workflow)
        self.assertIn('echo "CARGO_HOME=$HOME/.cargo" >> "$GITHUB_ENV"', workflow)
        self.assertNotIn("prebuilt/linux-x86_64", builder)
        self.assertIn('rm -rf "$LIBDIR"', builder)
        self.assertNotIn("build_all_arm64_runtimes.sh", builder)

    def test_import_pins_source_and_sdl_and_preserves_upstream_licenses(self):
        importer = self.read("scripts/import_outlast_runtime.sh")
        self.assertIn("92f2795cac9b265b83dd58441b2623380ec7436d", importer)
        self.assertIn("5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165", importer)
        self.assertIn("Outlast-MIT-LICENSE.txt", importer)
        self.assertIn("SDL2-2.32.10-zlib-LICENSE.txt", importer)
        self.assertIn("APK_LICENSES=", importer)
        self.assertIn("outlast-jit-Cargo.lock", importer)
        self.assertIn("SDL_JAVA_SOURCE", importer)
        self.assertIn("SDL_JAVA_DEST", importer)
        self.assertIn("The upstream Launcher.java and GameImporter.java are intentionally excluded", importer)

    def test_source_preparation_denies_guest_network_and_enforces_sdl_16k(self):
        prepare = self.read("tools/prepare_outlast_source.py")
        self.assertIn("OAGIN_OUTLAST_OFFLINE_NETWORK_STUBS_V1", prepare)
        self.assertIn("OAGIN_OUTLAST_OFFLINE=1", prepare)
        self.assertIn("OAGIN_OUTLAST_SDL_16K_LINK_OPTIONS_V1", prepare)
        self.assertIn("target_link_options(SDL2 PRIVATE", prepare)
        self.assertIn("patch_android_so_script", prepare)
        self.assertIn("OAGIN_NDK_BIN", prepare)
        self.assertIn("--extra-native-root", prepare)

    def test_sdl_relocator_checks_additional_native_source_trees(self):
        relocator = self.read("tools/relocate_sdl_java_package.py")
        self.assertIn('"--extra-native-root"', relocator)
        self.assertIn("source_roots = [*java_roots, *extra_native_roots, args.native_root]", relocator)

    def test_native_verifier_requires_two_aarch64_libraries_and_sets_verified_state(self):
        verifier = self.read("scripts/verify_outlast_native.py")
        self.assertIn("EXPECTED = {'libmain.so', 'libSDL2.so'}", verifier)
        self.assertIn("AArch64", verifier)
        self.assertIn("0x4000", verifier)
        self.assertIn("native-bundle-verified", verifier)
        self.assertIn("oaginNetworkPolicyCompiledOut", verifier)

    def test_workflow_builds_only_outlast_when_manually_selected(self):
        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        self.assertIn("- outlast", workflow)
        self.assertIn('elif choice == "outlast":', workflow)
        self.assertIn('"id": "outlast"', workflow)
        self.assertIn('"ndk": "27.3.13750724"', workflow)
        self.assertIn("'cmake;3.31.6'", workflow)
        sdk_step = workflow.split("Install only this engine's Android NDK", 1)[1].split("Set up isolated Rust/JIT toolchain", 1)[0]
        self.assertIn("ENGINE_ID: ${{ matrix.id }}", sdk_step)
        self.assertIn("ENGINE_NDK: ${{ matrix.ndk }}", sdk_step)
        self.assertIn("Set up isolated Rust/JIT toolchain for Outlast", workflow)
        self.assertIn('if [[ "$ENGINE_ID" == "outlast" ]]', workflow)
        engines_section = workflow.split("engines = [", 1)[1].split("private_nfsmw = [", 1)[0]
        self.assertNotIn('"id":"outlast"', engines_section)
        self.assertIn('selected = engines', workflow)

    def test_documentation_never_claims_outlast_or_whistleblower_playable(self):
        doc = self.read("docs/OUTLAST_ANDROID_RUNTIME.md")
        self.assertIn("OAgin SDL host, profile adapter and private game-data inspector integrated", doc)
        self.assertIn("not a source port of the proprietary Unreal Engine 3 engine", doc)
        self.assertIn("launchActivationVerified=false", doc)
        self.assertIn("both the process-scoped pointer-tagging review and the guest ELF loader address-space/W^X review are complete", doc)
        self.assertIn("Physical-device testing and Whistleblower activation remain unverified", doc)


    def test_outlast_game_data_inspector_enforces_linux_elf_and_bounded_private_tree(self):
        inspector = self.read("app/src/main/java/com/oagin/app/engine/outlast/OutlastGameDataInspector.java")
        self.assertIn('public static final String EXECUTABLE = "Binaries/Linux/OLGame.x86_64"', inspector)
        self.assertIn("ELF64 little-endian", inspector)
        self.assertIn("EM_X86_64", inspector)
        self.assertIn("Files.isSymbolicLink", inspector)
        self.assertIn("MAX_FILES = 50000", inspector)
        self.assertIn("MAX_TOTAL_BYTES = 8L * 1024L * 1024L * 1024L", inspector)
        self.assertIn("installationPrefixForMarker", inspector)
        self.assertIn("relativePathInsideInstall", inspector)
        self.assertIn("validateWhistleblowerOverlay", inspector)

    def test_outlast_main_activity_stages_only_selected_install_and_keeps_dlc_blocked(self):
        activity = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn("OutlastRuntimeAdapter.initialize(getApplicationContext())", activity)
        self.assertIn("launchOutlastProfile(launchGameId, launchProfileId)", activity)
        self.assertIn('if ("outlast-whistleblower".equals(game.id))', activity)
        self.assertIn('this, "outlast", game.id, profileId)', activity)
        self.assertIn("FileStager.stageEntries(this, stageEntries, session", activity)
        self.assertIn("OutlastGameDataInspector.validateBase(gameRoot)", activity)
        self.assertIn("outlastLaunchInProgress", activity)
        self.assertIn("Whistleblower campaign activation is not verified", activity)

    def test_outlast_runtime_status_fails_closed_for_pointer_tagging_and_native_attestation(self):
        status = self.read("app/src/main/java/com/oagin/app/engine/outlast/OutlastRuntimeStatus.java")
        app_manifest = self.read("app/src/main/AndroidManifest.xml")
        self.assertIn("nativeHeapPointerTaggingSecurityReviewRequired", status)
        self.assertIn("guestElfLoaderSecurityReviewRequired", status)
        self.assertIn("guest ELF loader address-space and W^X security review", status)
        self.assertIn("process-scoped", status)
        core_loader = self.read("outlast-runtime/src/main/java/com/oagin/outlast/OutlastCoreLoader.java")
        self.assertIn("OutlastCoreLoader", core_loader)
        self.assertIn("guestElfLoaderSecurityReviewRequired", core_loader)
        self.assertIn("native16kAligned", status)
        self.assertIn("nativeLibrarySha256", status)
        self.assertIn("NativeElfInspector.isAarch64Elf", status)
        self.assertNotIn("allowNativeHeapPointerTagging", app_manifest)

    def test_pinned_sdl_java_host_is_vendored_in_the_relocated_oagin_namespace(self):
        sdl_dir = ROOT / "outlast-runtime/src/main/java/com/oagin/outlast/sdl"
        expected = {"HIDDevice.java", "HIDDeviceBLESteamController.java", "HIDDeviceManager.java",
                    "HIDDeviceUSB.java", "SDL.java", "SDLActivity.java", "SDLAudioManager.java",
                    "SDLControllerManager.java", "SDLSurface.java"}
        self.assertTrue(expected.issubset({path.name for path in sdl_dir.glob("*.java")}))
        for path in sdl_dir.glob("*.java"):
            source = path.read_text(encoding="utf-8")
            self.assertIn("package com.oagin.outlast.sdl;", source)
            self.assertNotIn("org.libsdl.app", source)



if __name__ == "__main__":
    unittest.main()
