from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tarfile
import tempfile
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
        self.assertIn("new YamagiRuntimeAdapter()", self.read("app/src/main/java/com/oagin/app/engine/EngineRegistry.java"))

    def test_source_archives_are_pinned_and_manifest_is_fail_closed(self):
        manifest = json.loads(self.read("yamagi-runtime/src/main/assets/yamagi/oagin-yamagi-runtime.json"))
        archive = ROOT / "third_party/sources/quake2-8.70.zip"
        self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(), manifest["sourceArchiveSha256"])
        self.assertTrue(manifest["sourceCmakePatched"])
        self.assertTrue(manifest["androidGles3RendererConfigured"])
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

    def test_yamagi_core_is_loaded_from_core_store_not_embedded_in_apk(self):
        module = self.read("yamagi-runtime/build.gradle")
        activity = self.read("yamagi-runtime/src/main/java/com/oagin/yamagi/YamagiActivity.java")
        loader = self.read("yamagi-runtime/src/main/java/com/oagin/yamagi/YamagiCoreLoader.java")
        status = self.read("app/src/main/java/com/oagin/app/engine/yamagi/YamagiRuntimeStatus.java")
        verifier = self.read("scripts/verify_oagin_arm64_apk.py")
        self.assertIn("jniLibs.srcDirs = []", module)
        self.assertIn("assets.srcDirs = []", module)
        self.assertIn("src/main/assets/yamagi/oagin-yamagi-runtime.json", self.read("scripts/package_yamagi_core.py"))
        self.assertIn("YamagiCoreLoader.load(getApplicationContext())", activity)
        self.assertIn("engineCore.engineLibrary.getAbsolutePath()", activity)
        self.assertIn("engineCore.nativeLibraryDirectory.getAbsolutePath()", activity)
        self.assertIn("EngineCoreInstaller.readInstalled", status)
        self.assertIn("active-core.json", loader)
        self.assertIn("installed-core.json", loader)
        self.assertIn('System.load(libraries.get(name).getAbsolutePath())', loader)
        self.assertIn("verifyArm64And16k", loader)
        self.assertIn("YAMAGI_CORE_ONLY_LIBRARIES", verifier)
        self.assertIn("forbidden_yamagi_native", verifier)
        self.assertIn("forbidden_yamagi_payload", verifier)
        self.assertIn("verify_yamagi_dex_hierarchy(dex_blobs)", verifier)
        matrix_fixture = self.read("tests/test_arm64_runtime_matrix.py")
        self.assertIn("if engine != 'Yamagi Quake II':", matrix_fixture)
        self.assertIn("Yamagi is a Core-only native payload", matrix_fixture)

    def test_yamagi_core_packager_reuses_native_artifact_without_compiling(self):
        packager = self.read("scripts/package_yamagi_core.py")
        workflow = self.read(".github/workflows/publish-yamagi-core.yml")
        self.assertIn("verify_yamagi_native.py", packager)
        self.assertIn("nativeBuildWorkflowRun", packager)
        self.assertIn("YAMAGI-LICENSE", packager)
        self.assertIn("SDL2-LICENSE.txt", packager)
        self.assertIn('--sdl-source-dir', packager)
        self.assertIn('source_root / "LICENSE.txt"', packager)
        self.assertIn("SDL_LICENSE_SHA256", packager)
        self.assertIn("provided 'as-is'", packager)
        self.assertIn('--sdl-source-dir "$RUNNER_TEMP/yamagi-sdl2-license-source"', workflow)
        self.assertIn("commercialGameDataBundled", packager)
        self.assertIn("download_engine_release_artifact.py", workflow)
        self.assertIn("--prefer-actions-artifact", workflow)
        self.assertIn("source_build_run", workflow)
        self.assertIn("oagin-engine-yamagi-", workflow)
        self.assertIn("make_latest: false", workflow)
        self.assertNotIn("build_yamagi_android_arm64.sh", workflow)
        self.assertNotIn("cmake --build", workflow)

    def test_yamagi_core_archive_uses_strict_android_compatible_ustar(self):
        packager_source = self.read("scripts/package_yamagi_core.py")
        self.assertIn("tarfile.USTAR_FORMAT", packager_source)
        self.assertIn("info.pax_headers = {}", packager_source)
        packager_path = ROOT / "scripts/package_yamagi_core.py"
        spec = importlib.util.spec_from_file_location("yamagi_core_packager_fixture", packager_path)
        self.assertIsNotNone(spec)
        packager = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(packager)
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            native = root / "arm64-v8a"
            native.mkdir()
            (native / "libyquake2.so").write_bytes(b"native")
            manifest = root / "oagin-yamagi-runtime.json"
            manifest.write_text("{}", encoding="utf-8")
            licenses = root / "licenses"
            licenses.mkdir()
            (licenses / "YAMAGI-LICENSE").write_text("GPL-2.0", encoding="utf-8")
            archive_path = root / "core.tar.gz"
            packager.write_core_archive(archive_path, [
                (native, "yamagi-runtime/src/main/jniLibs/arm64-v8a"),
                (manifest, "yamagi-runtime/src/main/assets/yamagi/oagin-yamagi-runtime.json"),
                (licenses, "yamagi-runtime/src/main/assets/yamagi/licenses"),
            ])
            with tarfile.open(archive_path, "r:gz") as archive:
                members = archive.getmembers()
            self.assertTrue(members)
            for member in members:
                self.assertFalse(member.pax_headers, member.name)
                self.assertTrue(member.isfile() or member.isdir(), member.name)
                self.assertNotIn(".", member.name.rstrip("/").split("/"))
                self.assertNotIn("..", member.name.rstrip("/").split("/"))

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

    def test_build_matrix_registers_yamagi_as_eleventh_runtime(self):
        audit = self.read("scripts/verify_arm64_runtime_matrix.py")
        build = self.read("scripts/build_all_arm64_runtimes.sh")
        apk = self.read("scripts/verify_oagin_arm64_apk.py")
        self.assertIn('"Yamagi Quake II"', audit)
        self.assertIn('("libYQ2S.so", "YQ2S", "com.oagin.yamagi.sdl")', audit)
        self.assertIn("build_yamagi_android_arm64.sh", build)
        self.assertIn("eleven runtime manifests", build)
        self.assertIn('"Yamagi Quake II": "yamagi-runtime/src/main/assets/yamagi/oagin-yamagi-runtime.json"', apk)

    def test_full_matrix_reports_pending_native_yamagi_not_playable(self):
        result = subprocess.run([sys.executable, str(ROOT / "scripts/verify_arm64_runtime_matrix.py")],
                                cwd=ROOT, text=True, capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        require_native = os.environ.get("OAGIN_REQUIRE_OPENJK_NATIVE") == "1"
        self.assertIn(("PASS Yamagi Quake II:" if require_native else "PENDING Yamagi Quake II:"), result.stdout)
        expected = 11 if require_native else 0
        runtime_rows = [
            line for line in result.stdout.splitlines()
            if line.startswith(("PASS ", "PENDING ")) and not line.startswith("PASS:")
        ]
        verified_rows = sum(1 for line in runtime_rows if line.startswith("PASS "))
        self.assertIn(
            "Runtime matrix: {}/{} native runtimes verified".format(verified_rows, len(runtime_rows)),
            result.stdout,
        )

    def test_device_launch_diagnostics_cover_preflight_staging_adapter_and_sdl(self):
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        adapter = self.read("app/src/main/java/com/oagin/app/engine/yamagi/YamagiRuntimeAdapter.java")
        activity = self.read("yamagi-runtime/src/main/java/com/oagin/yamagi/YamagiActivity.java")
        for marker in (
            "YAMAGI_LAUNCH_PREFLIGHT_START",
            "YAMAGI_LAUNCH_BLOCKED",
            "YAMAGI_REQUIRED_PACKAGES_MISSING",
            "YAMAGI_SOURCE_PACKAGES_READY",
            "YAMAGI_LAUNCH_QUEUE_SUBMIT",
            "YAMAGI_LAUNCH_STAGE_START",
            "YAMAGI_LAUNCH_STAGE_COMPLETE",
            "YAMAGI_LAUNCH_ADAPTER_CALL",
            "YAMAGI_LAUNCH_FAILED",
            "YAMAGI_LAUNCH_REQUEST_ACCEPTED",
        ):
            self.assertIn(marker, main)
        for marker in (
            "YAMAGI_ADAPTER_LAUNCH_BEGIN",
            "YAMAGI_LAUNCH_PLAN_READY",
            "YAMAGI_ACTIVITY_START_REQUEST",
            "YAMAGI_ACTIVITY_START_RETURNED",
            "YAMAGI_ADAPTER_LAUNCH_FAILED",
        ):
            self.assertIn(marker, adapter)
        for marker in (
            "YAMAGI_CORE_LOAD_BEGIN",
            "YAMAGI_CORE_LOAD_COMPLETE",
            "YAMAGI_CORE_LOAD_FAILED",
            "YAMAGI_CORE_LINKAGE_FAILED",
            "YAMAGI_SDL_INITIALIZATION_FAILED",
            "YAMAGI_NATIVE_MAIN_LIBRARY_SELECTED",
            "YAMAGI_NATIVE_MAIN_ARGUMENTS_READY",
        ):
            self.assertIn(marker, activity)
        self.assertIn('Class.forName("com.oagin.app.storage.OAginLogger"', activity)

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
        self.assertIn("is not supported by the classic Yamagi Core.", catalog)
        self.assertIn('game("quake2-enhanced", "Quake II Enhanced"', catalog)
        self.assertIn('"q2repro"', catalog)

