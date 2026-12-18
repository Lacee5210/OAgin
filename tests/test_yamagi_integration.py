from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
from version_assertions import assert_app_version_contract


class YamagiIntegrationTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_gradle_module_and_adapter_are_registered(self):
        assert_app_version_contract(self, (ROOT / 'app/build.gradle').read_text())
        self.assertIn(":yamagi-runtime", self.read("settings.gradle"))
        self.assertIn("implementation project(':yamagi-runtime')", self.read("app/build.gradle"))
        gradle = self.read("yamagi-runtime/build.gradle")
        self.assertIn("assets.srcDirs = []", gradle)
        self.assertIn("jniLibs.srcDirs = []", gradle)
        self.assertIn("new YamagiRuntimeAdapter()", self.read("app/src/main/java/com/oagin/app/engine/EngineRegistry.java"))

    def test_source_archives_are_pinned_and_manifest_is_fail_closed(self):
        manifest = json.loads(self.read("yamagi-runtime/src/main/assets/yamagi/oagin-yamagi-runtime.json"))
        archive = ROOT / "third_party/sources/quake2-8.70.zip"
        self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(), manifest["sourceArchiveSha256"])
        self.assertTrue(manifest["sourceCmakePatched"])
        self.assertTrue(manifest["androidGles3RendererConfigured"])
        self.assertEqual(manifest["engineId"], "yamagi")
        self.assertEqual(manifest["gameDataDirectories"],
                         ["Quake II/baseq2", "Quake II/xatrix", "Quake II/rogue"])
        self.assertFalse(manifest["nativeBuildCompleted"])
        self.assertFalse(manifest["native16kAligned"])
        self.assertFalse(manifest["androidApi29BuildVerified"])
        self.assertFalse(manifest["nativeLibrariesPackagedVerified"])
        self.assertEqual(manifest["nativeLibrariesExpected"],
                         ["libYQ2S.so", "libyquake2.so", "libref_gles3.so", "libgame.so"])
        self.assertEqual(manifest["nativeLibrariesPackaged"], [])
        self.assertFalse(manifest["commercialGameDataBundled"])
        self.assertFalse(manifest["externalModsEnabled"])

    def test_activity_uses_shared_android_touch_hud(self):
        activity = self.read("yamagi-runtime/src/main/java/com/oagin/yamagi/YamagiActivity.java")
        shared = self.read("oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java")
        self.assertIn("import com.oagin.touchcontrols.OaginTouchControlsView;", activity)
        self.assertIn("touchControls = new OaginTouchControlsView(this, config", activity)
        self.assertIn("config.forwardKey = KeyEvent.KEYCODE_W;", activity)
        self.assertIn("config.leftKey = KeyEvent.KEYCODE_A;", activity)
        self.assertIn("OaginTouchControlsView extends", shared)
        self.assertIn("ROLE_LOOK", shared)
        self.assertIn("MotionEvent.ACTION_POINTER_DOWN", shared)
        self.assertIn("if (touchControls != null) touchControls.releaseAll();", activity)

    def test_sdl_java_package_and_native_jni_prefix_are_engine_specific(self):
        java_root = ROOT / "yamagi-runtime/src/main/java/com/oagin/yamagi/sdl"
        self.assertTrue((java_root / "SDLActivity.java").is_file())
        self.assertTrue((java_root / "SDL.java").is_file())
        self.assertFalse((ROOT / "yamagi-runtime/src/main/java/org/libsdl/app").exists())
        java_sources = list(java_root.rglob("*.java"))
        self.assertTrue(java_sources)
        self.assertTrue(all("package com.oagin.yamagi.sdl" in p.read_text(encoding="utf-8", errors="ignore")
                            for p in java_sources))
        activity = self.read("yamagi-runtime/src/main/java/com/oagin/yamagi/YamagiActivity.java")
        self.assertIn('{"YQ2S", "ref_gles3", "game", "yquake2"}', activity)
        self.assertIn("onNativeMouse(buttonState, action, x, y, relative)", activity)
        self.assertIn("config.fireMouseMask = 1;", activity)
        self.assertIn("config.aimMouseMask = 2;", activity)
        self.assertIn("OaginTouchControlsView.InputSink()", activity)
        self.assertIn("@Override public void loadLibraries()", activity)
        self.assertIn("System.load(library.getAbsolutePath());", activity)
        self.assertIn("EXTRA_NATIVE_ORDER", activity)
        self.assertIn("oagin/engine-cores/yamagi", activity)
        self.assertIn("coreNativeLibraryDirectory", activity)
        self.assertIn("result[supplied.length + 1] = coreNativeLibraryDirectory;", activity)
        relocator = self.read("tools/prepare_yamagi_android.py")
        self.assertIn("com.oagin.yamagi.sdl", relocator)

    def test_native_cmake_build_and_runtime_load_paths_are_consistent(self):
        cmake = self.read("yamagi-runtime/src/main/cpp/vendor/quake2-8.70/CMakeLists.txt")
        main = self.read("yamagi-runtime/src/main/cpp/vendor/quake2-8.70/src/backends/android/oagin_android_main.c")
        system = self.read("yamagi-runtime/src/main/cpp/vendor/quake2-8.70/src/backends/unix/system.c")
        video = self.read("yamagi-runtime/src/main/cpp/vendor/quake2-8.70/src/client/vid/vid.c")
        relocator = self.read("tools/prepare_yamagi_android.py")
        self.assertIn("OAGIN_YAMAGI_ANDROID_BEGIN", cmake)
        self.assertIn("add_subdirectory(\"${OAGIN_SDL2_SOURCE_DIR}\"", cmake)
        self.assertIn("set_target_properties(SDL2 PROPERTIES OUTPUT_NAME YQ2S", cmake)
        self.assertIn("OUTPUT_NAME yquake2", cmake)
        self.assertIn("LIBRARY_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/release", cmake)
        self.assertIn('"-Wl,-z,max-page-size=16384"', cmake)
        self.assertIn('target_link_options(game PRIVATE "-Wl,-soname,libgame.so"', relocator)
        self.assertIn('target_link_options(ref_gles3 PRIVATE "-Wl,-soname,libref_gles3.so"', relocator)
        self.assertIn('if "OAGIN_YAMAGI_ANDROID_BEGIN" in text:', relocator)
        self.assertIn('if new not in text:', relocator)
        self.assertIn('"-Wl,-soname,libgame.so"', relocator)
        self.assertIn('"-Wl,-soname,libref_gles3.so"', relocator)
        self.assertIn("GLESv3", cmake)
        self.assertIn('setenv("HOME", home_dir, 1)', main)
        self.assertIn('setenv("OAGIN_YQ2_BINDIR", binary_dir, 1)', main)
        self.assertIn('dlopen(name, RTLD_NOW)', system)
        self.assertIn('snprintf(name, sizeof(name), "%slibgame.so"', system)
        self.assertIn('"%slibref_%s.%s"', video)
        server_block = cmake.split("if(NOT ANDROID)", 1)[1].split("endif() # NOT ANDROID", 1)[0]
        self.assertIn("add_executable(q2ded", server_block)

    def test_native_builder_requires_android_toolchain_before_cmake(self):
        script = self.read("tools/build_yamagi_android_arm64.sh")
        self.assertIn("ANDROID_SDK_ROOT", script)
        self.assertIn("28.2.13676358", script)
        self.assertIn('ANDROID_PLATFORM="android-$API"', script)
        self.assertIn("ANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON", script)
        self.assertIn("verify_yamagi_native.py", script)
        self.assertIn("nativeLibrariesPackagedVerified': True", script)

    def test_native_verifier_requires_aarch64_16k_elf_and_exports(self):
        verifier = self.read("tools/verify_yamagi_native.py")
        self.assertIn("EM_AARCH64 = 183", verifier)
        self.assertIn("ET_DYN = 3", verifier)
        self.assertIn('"libGLESv1_CM.so"', verifier)
        self.assertIn('"libGLESv2.so"', verifier)
        self.assertIn("value < 16384 or value % 16384", verifier)
        self.assertIn('"libyquake2.so": "SDL_main"', verifier)
        self.assertIn('"libref_gles3.so": "GetRefAPI"', verifier)
        self.assertIn('"libgame.so": "GetGameAPI"', verifier)


    def test_native_core_is_verified_and_loaded_from_app_private_storage(self):
        status = self.read("app/src/main/java/com/oagin/app/engine/yamagi/YamagiRuntimeStatus.java")
        adapter = self.read("app/src/main/java/com/oagin/app/engine/yamagi/YamagiRuntimeAdapter.java")
        activity = self.read("yamagi-runtime/src/main/java/com/oagin/yamagi/YamagiActivity.java")
        spec = self.read("app/src/main/java/com/oagin/app/engine/yamagi/YamagiRuntimeSpec.java")
        self.assertIn("EngineCoreInstaller.readInstalled(context, YamagiRuntimeSpec.ENGINE_ID)", status)
        self.assertIn('installed.metadata.optString("runtimeManifest", "")', status)
        self.assertIn('installed.metadata.optJSONArray("libraries")', status)
        self.assertIn("NativeElfInspector.isAarch64Elf(library)", status)
        self.assertIn("manifestHash.equalsIgnoreCase(sha256(library))", status)
        self.assertIn("runtime.nativeLibraryDirectory", adapter)
        self.assertIn("runtime.libraryLoadOrder", adapter)
        self.assertIn("REQUIRED_NATIVE_LOAD_ORDER", status)
        self.assertIn("SDL_SONAME, RENDERER_SONAME, GAME_SONAME, ENGINE_SONAME", self.read("app/src/main/java/com/oagin/app/engine/yamagi/YamagiRuntimeSpec.java"))
        self.assertIn("expectedLoadOrder", activity)
        self.assertIn("The Yamagi Core native-library order does not match", activity)
        self.assertIn("EXTRA_NATIVE_LIBRARY_DIRECTORY", spec)
        self.assertIn("EXTRA_NATIVE_LIBRARY_ORDER", spec)
        self.assertIn("System.load(library.getAbsolutePath());", activity)
        self.assertIn("getMainSharedObject()", activity)
        self.assertIn("coreNativeLibraryDirectory", activity)

    def test_yamagi_native_payload_is_excluded_from_base_apk(self):
        gradle = self.read("yamagi-runtime/build.gradle")
        verifier = self.read("scripts/verify_oagin_arm64_apk.py")
        for library in ("libYQ2S.so", "libyquake2.so", "libref_gles3.so", "libgame.so"):
            self.assertIn('"' + library + '"', verifier)
        self.assertIn("assets.srcDirs = []", gradle)
        self.assertIn("jniLibs.srcDirs = []", gradle)
        self.assertIn("forbidden_yamagi_payload", verifier)
        self.assertIn('name.startswith("assets/yamagi/")', verifier)
        self.assertIn("verify_yamagi_dex_hierarchy(dex_blobs)", verifier)

    def test_build_matrix_registers_yamagi_as_eleventh_runtime(self):
        audit = self.read("scripts/verify_arm64_runtime_matrix.py")
        build = self.read("scripts/build_all_arm64_runtimes.sh")
        apk = self.read("scripts/verify_oagin_arm64_apk.py")
        self.assertIn('"Yamagi Quake II"', audit)
        self.assertIn('("libYQ2S.so", "YQ2S", "com.oagin.yamagi.sdl")', audit)
        self.assertIn("build_yamagi_android_arm64.sh", build)
        self.assertIn("eleven runtime manifests", build)
        self.assertIn("YAMAGI_CORE_ONLY_LIBRARIES", apk)
        self.assertIn("verify_yamagi_dex_hierarchy", apk)
        self.assertNotIn('"Yamagi Quake II": "yamagi-runtime/src/main/assets/yamagi/oagin-yamagi-runtime.json"', apk)

    def test_full_matrix_reports_pending_native_yamagi_not_playable(self):
        result = subprocess.run([sys.executable, str(ROOT / "scripts/verify_arm64_runtime_matrix.py")],
                                cwd=ROOT, text=True, capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        require_native = os.environ.get("OAGIN_REQUIRE_OPENJK_NATIVE") == "1"
        self.assertIn(("PASS Yamagi Quake II:" if require_native else "PENDING Yamagi Quake II:"), result.stdout)
        expected = 11 if require_native else 0
        self.assertIn("Runtime matrix: {}/11".format(expected), result.stdout)

    def test_quake2_game_catalog_supports_yamagi_for_all_three_profiles(self):
        catalog = self.read("app/src/main/java/com/oagin/app/catalog/GameCatalog.java")
        spec = self.read("app/src/main/java/com/oagin/app/engine/yamagi/YamagiRuntimeSpec.java")
        launch = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        for game in ("quake2", "quake2-xatrix", "quake2-rogue"):
            self.assertIn('"' + game + '"', catalog)
            self.assertIn('"' + game + '"', spec)
        self.assertIn("launchYamagiProfile", launch)
        self.assertIn("baseq2", launch)
        self.assertIn("pak2.pak", launch)

