from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class OutlastLinuxCoreSourceTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_outlast_is_an_independent_engine_choice_with_its_own_ndk(self):
        dispatcher = self.read("scripts/build_one_android_arm64.sh")
        builder = self.read("scripts/build_outlast_android_arm64.sh")
        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        self.assertIn("outlast) EXPECTED_NDK=\"27.3.13750724\"", dispatcher)
        self.assertIn('outlast)\n    bash "$ROOT/scripts/build_outlast_android_arm64.sh"', dispatcher)
        self.assertIn('"id":"outlast","ndk":"27.3.13750724"', workflow)
        self.assertIn("UPSTREAM_COMMIT=\"92f2795cac9b265b83dd58441b2623380ec7436d\"", builder)
        self.assertIn("SDL_COMMIT=\"5d249570393f7a37e037abf22cd6012a4cc56a71\"", builder)
        self.assertIn('git clone --filter=blob:none --no-checkout "$SDL_REPOSITORY" "$SDL_ROOT"', builder)
        self.assertIn('--native-root "$SDL_ROOT/src"', builder)
        self.assertIn('cp "$SDL_ROOT/LICENSE.txt" "$OUTPUT_ROOT/licenses/SDL2-ZLIB-LICENSE.txt"', builder)
        self.assertIn('"sdlCommit": args.sdl_commit', self.read("scripts/write_outlast_runtime_manifest.py"))
        self.assertIn("SDL_ROOT", builder)
        cache_assignment = builder.index('CACHE_ROOT="${OAGIN_OUTLAST_CACHE:-$ROOT/.cache/outlast-android}"')
        sdl_root_assignment = builder.index('SDL_ROOT="$CACHE_ROOT/third_party/SDL2-2.32.10-src"')
        self.assertLess(cache_assignment, sdl_root_assignment)
        self.assertIn("grep -Fqx", builder)
        self.assertIn("SDL_MICRO_VERSION 10", builder)
        self.assertIn('"sdlVersion": "2.32.10"', self.read("scripts/write_outlast_runtime_manifest.py"))
        self.assertIn("CARGO_TARGET_AARCH64_LINUX_ANDROID_LINKER", builder)
        self.assertIn("CARGO_BUILD_JOBS", builder)
        self.assertIn('CMAKE_SHARED_LINKER_FLAGS="-Wl,-z,max-page-size=16384"', builder)
        self.assertNotIn("build_doom3bfg_android_arm64.sh", builder)
        self.assertNotIn("build_quake4_android_arm64.sh", builder)

    def test_public_core_bundle_never_contains_commercial_game_files(self):
        builder = self.read("scripts/build_outlast_android_arm64.sh")
        manifest_script = self.read("scripts/write_outlast_runtime_manifest.py")
        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        self.assertIn('"commercialGameDataBundled": False', manifest_script)
        self.assertIn('"Binaries/Linux/OLGame.x86_64"', manifest_script)
        self.assertIn("OUTLAST-ANDROID-MIT-LICENSE.txt", builder)
        self.assertIn("SDL2-ZLIB-LICENSE.txt", builder)
        self.assertIn('ENGINE_ID" == "outlast"', workflow)
        self.assertIn("outlast-core/licenses", workflow)
        package_workflow = self.read(".github/workflows/android-arm64-package-verified.yml")
        self.assertNotIn("outlast", package_workflow.lower())

    def test_runtime_manifest_hashes_the_exact_two_namespaced_libraries(self):
        generator = self.read("scripts/write_outlast_runtime_manifest.py")
        activity = self.read("app/src/main/java/com/oagin/app/engine/outlast/OutlastActivity.java")
        status = self.read("app/src/main/java/com/oagin/app/engine/outlast/OutlastRuntimeStatus.java")
        self.assertIn('EXPECTED = ("libOLSL.so", "liboutlast.so")', generator)
        self.assertIn('"nativeLibrariesPackaged": list(EXPECTED)', generator)
        self.assertIn('"nativeLibrarySha256": hashes', generator)
        self.assertIn('"nativeSonameInventoryVerified": True', generator)
        self.assertIn("EngineCoreLoader.load(", activity)
        self.assertIn('"liboutlast.so".equals(item.optString("name", ""))', activity)
        self.assertIn("REQUIRED_NATIVE_LIBRARIES", status)
        self.assertIn("native16kAligned", status)

    def test_sdl_java_sources_are_isolated_and_the_activity_is_non_exported(self):
        paths = (
            "SDL.java", "HIDDevice.java", "HIDDeviceManager.java", "HIDDeviceUSB.java",
            "HIDDeviceBLESteamController.java", "SDLSurface.java", "SDLAudioManager.java",
            "SDLControllerManager.java", "SDLActivity.java",
        )
        for name in paths:
            source = self.read("app/src/main/java/com/oagin/outlast/sdl/" + name)
            self.assertIn("package com.oagin.outlast.sdl;", source, name)
            self.assertNotIn("org.libsdl.app", source, name)
        activity = self.read("app/src/main/java/com/oagin/app/engine/outlast/OutlastActivity.java")
        manifest = self.read("app/src/main/AndroidManifest.xml")
        self.assertIn("package com.oagin.app.engine.outlast;", activity)
        self.assertIn("getMainSharedObject()", activity)
        self.assertIn('android:name=".engine.outlast.OutlastActivity"', manifest)
        self.assertIn('android:process=":outlast"', manifest)
        self.assertIn('android:exported="false"', manifest)
        self.assertIn("EngineCoreLoader.load(", activity)
        self.assertIn("protected String getMainSharedObject()", activity)
        self.assertIn("mainLibraryPath", activity)
        self.assertIn("nativeSetAssetManager(getAssets())", activity)

    def test_catalog_profile_and_linux_executable_validation_are_connected(self):
        catalog = self.read("app/src/main/java/com/oagin/app/catalog/GameCatalog.java")
        registry = self.read("app/src/main/java/com/oagin/app/engine/EngineRegistry.java")
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        plan = self.read("app/src/main/java/com/oagin/app/engine/outlast/OutlastLaunchPlan.java")
        inspector = self.read("app/src/main/java/com/oagin/app/engine/outlast/OutlastGameDataInspector.java")
        self.assertIn('game("outlast", "Outlast", "Unreal Engine 3", "outlast"', catalog)
        self.assertIn("new OutlastRuntimeAdapter()", registry)
        self.assertIn("OutlastRuntimeAdapter.initialize(getApplicationContext())", main)
        self.assertIn("launchOutlastProfile(game.id, profileId)", main)
        self.assertIn("detection.matchedFiles.size() != 1", main)
        self.assertIn("OutlastGameDataInspector.validateBase(incoming)", main)
        self.assertIn("Existing Outlast staging tree is incomplete; re-importing", main)
        self.assertIn('"Binaries/Linux/OLGame.x86_64"', catalog)
        self.assertIn("OutlastGameDataInspector.validateBase(requestedRoot)", plan)
        self.assertIn('relative.split("/")', inspector)
        self.assertIn('EXECUTABLE = "Binaries/Linux/OLGame.x86_64"', inspector)
        self.assertIn("verifyLinuxX86_64Executable(executable)", inspector)
        self.assertIn("machine != 62", inspector)
        self.assertIn("MAX_FILES = 50000", inspector)
        self.assertIn("MAX_TOTAL_BYTES = 8L * 1024L * 1024L * 1024L", inspector)
        self.assertIn("The Windows OLGame.exe cannot be used", inspector)

    def test_outlast_game_folder_is_provisioned_only_after_its_core_install(self):
        layout = self.read("app/src/main/java/com/oagin/app/storage/OAginStorageLayout.java")
        self.assertIn("Collections.emptyList()", layout)
        self.assertIn("Per-game folders are provisioned only after the matching Engine Core is installed", layout)
        self.assertIn("The Core installer then creates the game-data folder(s) required by that engine", layout)
        self.assertNotIn('"Outlast"', layout)

        provisioner = self.read("app/src/main/java/com/oagin/app/cores/CoreGameDirectoryProvisioner.java")
        self.assertIn('if ("outlast".equals(engineId) || engineId.startsWith("outlast-"))', provisioner)
        self.assertIn('return Collections.singletonList("Outlast");', provisioner)

        storage_docs = self.read("docs/SHARED_STORAGE_LAYOUT.md")
        self.assertIn("empty until an Engine Core provisions its game folders", storage_docs)
        java_test = self.read("app/src/test/java/com/oagin/app/cores/CoreGameDirectoryProvisionerTest.java")
        self.assertIn("legacyOutlastCoreReceivesItsGameFilesFolder", java_test)
        self.assertIn('assertEquals("Outlast", paths.get(0));', java_test)

    def test_mouse_overlay_button_uses_the_declared_label_parameter(self):
        activity = self.read("app/src/main/java/com/oagin/app/engine/outlast/OutlastActivity.java")
        start = activity.index("private TextView makeMouseBtn(")
        end = activity.index("    private TextView makeBtnView(", start)
        method = activity[start:end]
        self.assertIn("private TextView makeMouseBtn(String label, final int sdlButton)", method)
        self.assertIn("TextView tv = makeBtnView(label);", method)
        self.assertNotIn("labelRes", method)

    def test_device_validation_is_not_falsely_attested(self):
        generator = self.read("scripts/write_outlast_runtime_manifest.py")
        self.assertIn('"androidDeviceSmokeTested": False', generator)
        self.assertIn('"commercialGameDataBundled": False', generator)

    def test_app_packages_required_outlast_and_sdl_license_notices(self):
        for name in ("OUTLAST-ANDROID-MIT-LICENSE.txt", "SDL2-ZLIB-LICENSE.txt"):
            source = self.read("licenses/" + name)
            packaged = self.read("app/src/main/assets/licenses/" + name)
            self.assertEqual(source, packaged)

    def test_outlast_game_data_inspector_is_bounded_and_rejects_incomplete_trees(self):
        inspector = self.read("app/src/main/java/com/oagin/app/engine/outlast/OutlastGameDataInspector.java")
        java_test = self.read("app/src/test/java/com/oagin/app/engine/outlast/OutlastGameDataInspectorTest.java")
        self.assertIn("Files.isSymbolicLink", inspector)
        self.assertIn("Files.walk(root.toPath())", inspector)
        self.assertIn("engineFiles == 0 || gameFiles == 0", inspector)
        self.assertIn("rejectsWindowsOnlyInstall", java_test)
        self.assertIn("rejectsEmptyEngineOrGameTree", java_test)


    def test_windows_only_install_is_diagnosed_without_becoming_linux_launch_data(self):
        compatibility = self.read("app/src/main/java/com/oagin/app/engine/outlast/OutlastDataCompatibility.java")
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        catalog = self.read("app/src/main/java/com/oagin/app/catalog/GameCatalog.java")
        java_test = self.read("app/src/test/java/com/oagin/app/engine/outlast/OutlastDataCompatibilityTest.java")
        self.assertIn("binaries/win32/olgame.exe", compatibility)
        self.assertIn("binaries/win64/olgame.exe", compatibility)
        self.assertIn("hasWindowsOutlastExecutable()", main)
        self.assertIn("Windows game files detected; incompatible with the Linux ARM64 Core", main)
        self.assertIn("this installation contains the Windows OLGame.exe", main)
        self.assertIn("Windows OLGame.exe cannot be loaded", main)
        self.assertIn('arr("Binaries/Linux/OLGame.x86_64")', catalog)
        self.assertIn("Windows-only Binaries/Win32/OLGame.exe", catalog)
        self.assertIn("recognizesWindows32ExecutableAsDiagnosticOnly", java_test)
        self.assertIn("doesNotMistakeLinuxExecutableForWindows", java_test)


if __name__ == "__main__":
    unittest.main()
