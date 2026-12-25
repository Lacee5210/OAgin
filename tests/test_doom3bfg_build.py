from __future__ import annotations

import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class Doom3BfgBuildRetryTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_build_reuses_matching_engine_only_cmake_cache(self):
        script = self.read("scripts/build_doom3bfg_android_arm64.sh")
        self.assertIn('SOURCE="${OAGIN_DOOM3BFG_SOURCE:-$ROOT/.cache/doom3bfg-upstream}"', script)
        self.assertIn('BUILD_DIR="${OAGIN_DOOM3BFG_BUILD_DIR:-$ROOT/.cache/doom3bfg-build/arm64-v8a}"', script)
        self.assertIn("cache_matches_expected_config()", script)
        self.assertIn("Adopted and reusing compatible DOOM 3 BFG cache from attempt #123", script)
        self.assertIn("Reusing persistent DOOM 3 BFG CMake/Ninja cache", script)
        self.assertNotIn('rm -rf "$BUILD_DIR" "$NATIVE_DIR"', script)
        self.assertIn('rm -rf "$BUILD_DIR"', script)

    def test_build_uses_the_symlink_safe_ndk_readelf_helper(self):
        script = self.read("scripts/build_doom3bfg_android_arm64.sh")
        self.assertIn('READELF="$("$ROOT/scripts/find_ndk_llvm_readelf.sh" "$NDK")"', script)
        self.assertNotIn('find "$NDK/toolchains/llvm/prebuilt" -type f -name llvm-readelf', script)
        self.assertTrue((ROOT / "scripts/find_ndk_llvm_readelf.sh").is_file())

    def test_sdl_jni_onload_returns_a_supported_android_version(self):
        prepare = self.read("scripts/prepare_doom3bfg_source.py")
        verifier = self.read("scripts/verify_doom3bfg_source.py")
        self.assertIn("SDL_android.c", prepare)
        self.assertIn("SDL JNI_OnLoad version contract", prepare)
        self.assertIn("return JNI_VERSION_1_6;", prepare)
        self.assertIn("JNI_OnLoad must return JNI_VERSION_1_6", verifier)
        self.assertIn("return 0;", verifier)
        self.assertIn("re.DOTALL", verifier)

    def test_q3e_redirects_bfg_output_before_native_initialization_can_abort(self):
        prepare = self.read("scripts/prepare_doom3bfg_source.py")
        verifier = self.read("scripts/verify_doom3bfg_source.py")
        self.assertIn("Q3E_RedirectOutputAt(const char *directory)", prepare)
        self.assertIn("freopen(stdoutPath, \"w\", stdout)", prepare)
        self.assertIn("freopen(stderrPath, \"w\", stderr)", prepare)
        self.assertIn("OAGIN_BFG_INIT_PHASE=EARLY_OUTPUT_REDIRECT", prepare)
        self.assertIn("OAGIN_BFG_INIT_PHASE=BACKTRACE_SETUP_BEGIN", prepare)
        self.assertIn("Q3E_RedirectOutputAt(game_data_dir)", prepare)
        self.assertIn("Q3E_RedirectOutputAt(const char *directory);", verifier)
        self.assertIn("early_redirect < env_init < backtrace_init < load_library", verifier)
        self.assertIn("stdout/stderr are redirected before backtrace setup and engine dlopen", verifier)

    def test_q3e_checks_getidtechapi_and_engine_interface_before_calling_them(self):
        prepare = self.read("scripts/prepare_doom3bfg_source.py")
        verifier = self.read("scripts/verify_doom3bfg_source.py")
        for marker in (
            "symbolError = dlerror();",
            "if (symbolError || !GetIDTechAPI)",
            "OAGIN_BFG_GETIDTECHAPI_BEGIN",
            "OAGIN_BFG_GETIDTECHAPI_COMPLETE",
            "OAGIN_BFG_INTERFACE_INVALID",
            "dlclose(libdl)",
        ):
            self.assertIn(marker, prepare)
        self.assertIn("if (symbolError || !GetIDTechAPI)", verifier)
        self.assertIn("!d3interface.setInitialContext", verifier)
        self.assertIn("!d3interface.requestThreadQuit", verifier)

    def test_q3e_mouse_event_callback_is_optional_for_the_pinned_android_target(self):
        prepare = self.read("scripts/prepare_doom3bfg_source.py")
        verifier = self.read("scripts/verify_doom3bfg_source.py")
        self.assertIn("OAGIN_BFG_OPTIONAL_MOUSE_EVENT", prepare)
        self.assertNotIn("!d3interface.mouseEvent", prepare)
        self.assertIn("ptr->mouseEvent = NULL;", verifier)
        self.assertIn("if(onMouseEvent)\\n    onMouseEvent(x, y, relativeMode);", verifier)
        self.assertIn("if(onMouseEvent)\\n    Q3E_PushMouseEvent(x, y, relativeMode);", verifier)
        self.assertIn("Treat Q3E mouseEvent as optional", prepare)
        self.assertIn("Treat Q3E mouseEvent as optional", verifier)
        self.assertIn('if "!d3interface.mouseEvent" in load_body:', verifier)
        required_guard = verifier.split('load_body = q3e_jni.split("static int loadLib", 1)[1]', 1)[1].split("):", 1)[0]
        self.assertNotIn("!d3interface.mouseEvent", required_guard)

    def test_q3e_sdl_init_uses_matching_void_jni_dispatch_and_reports_failures(self):
        prepare = self.read("scripts/prepare_doom3bfg_source.py")
        verifier = self.read("scripts/verify_doom3bfg_source.py")
        for marker in (
            "int Q3E_InitSDL(void)",
            "CallStaticVoidMethod(env, Q3ESDL, InitSDL)",
            "OAGIN_BFG_SDL_PHASE=API_EXPORT_RESOLVED",
            "OAGIN_BFG_SDL_PHASE=INTERFACE_TABLE_READY",
            "OAGIN_BFG_SDL_PHASE=CORE_JNI_READY",
            "OAGIN_BFG_SDL_PHASE=AUDIO_JNI_READY",
            "OAGIN_BFG_SDL_PHASE=CONTROLLER_JNI_READY",
            "OAGIN_BFG_SDL_PHASE=JAVA_VOID_CALL_BEGIN",
            "OAGIN_BFG_SDL_PHASE=JAVA_VOID_CALL_COMPLETE",
            "(*env)->ExceptionCheck(env)",
            "int sdlInitResult = INIT_SDL();",
            "if (sdlInitResult != 0)",
            "#define INIT_SDL() 0",
        ):
            self.assertIn(marker, prepare)
        # The old upstream call is retained only as the exact patch anchor;
        # the source verifier rejects it if it survives into the prepared checkout.
        self.assertEqual(
            prepare.count("(*env)->CallStaticObjectMethod(env, Q3ESDL, InitSDL);"),
            1,
        )
        self.assertIn(
            "CallStaticVoidMethod for its ()V signature",
            verifier,
        )
        self.assertIn("CallStaticObjectMethod(env, Q3ESDL, InitSDL)", verifier)
        self.assertIn("//Q3E_SDL_SetHint(SDL_HINT_EGL_Q3E_SPECIAL_CONFIG, \"1\");", prepare)
        self.assertIn("SDL initialization reports phase markers", verifier)

    def test_android_bfg_link_force_retains_the_q3e_sdl_dynamic_api(self):
        prep = self.read("scripts/prepare_doom3bfg_source.py")
        source_verifier = self.read("scripts/verify_doom3bfg_source.py")
        native_verifier = self.read("scripts/verify_doom3bfg_native.py")
        self.assertIn("Force-retain SDL_Android_GetAPI from SDL2-static", prep)
        self.assertIn('-Wl,-u,SDL_Android_GetAPI', prep)
        self.assertIn('dlsym(libdl, "SDL_Android_GetAPI")', source_verifier)
        self.assertIn('LINK_FLAGS " -Wl,-u,SDL_Android_GetAPI"', source_verifier)
        self.assertIn('"--dyn-syms", "-W"', native_verifier)
        self.assertIn('section_index != "UND"', native_verifier)
        self.assertIn('missing required dynamic export', native_verifier)

    def test_workflow_preserves_bfg_and_quake4_persistent_build_workspaces(self):
        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        selector = workflow.split("name: Checkout build matrix marker", 1)[1].split(
            "\n\n      - name:", 1
        )[0]
        engine = workflow.split(
            "name: Checkout complete source without implicit LFS smudging", 1
        )[1].split("\n      - name:", 1)[0]
        self.assertIn("clean: false", selector)
        self.assertIn("Keep ignored per-engine CMake/Ninja caches", selector)
        self.assertIn("clean: ${{ matrix.id != 'doom3bfg' && matrix.id != 'rtcw' && matrix.id != 'quake4' }}", engine)
        self.assertIn("Quake 4 keeps its ignored persistent Meson/Ninja cache", engine)
        self.assertIn("Restore Quake 4 tracked sources without deleting incremental caches", workflow)
        self.assertIn("fetch-depth: ${{ matrix.id == 'rtcw' && 1 || 0 }}", engine)

    def test_isolated_engine_release_does_not_depend_on_actions_artifact_quota(self):
        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        build_job = workflow.split("  build-engine:", 1)[1].split(
            "  publish-engine-release:", 1
        )[0]
        publish_job = workflow.split("  publish-engine-release:", 1)[1].split(
            "  package-arm64-apk:", 1
        )[0]
        self.assertNotIn("actions/upload-artifact@v4", build_job + publish_job)
        self.assertNotIn("actions/download-artifact@v4", build_job + publish_job)
        self.assertIn("Pack verified native runtime for durable Release storage", build_job)
        self.assertIn("RUNNER_WORKSPACE/oagin-native-release-assets", build_job)
        self.assertIn("contents: write", publish_job)
        self.assertIn(
            "matrix.id != 'doom3bfg' || github.ref == 'refs/heads/main'",
            publish_job,
        )
        self.assertIn("OAGIN_RELEASE_TOKEN", publish_job)

    def test_app_registers_bfg_adapter_but_source_manifest_waits_for_package_attestation(self):
        import json
        app_gradle = self.read("app/build.gradle")
        registry = self.read("app/src/main/java/com/oagin/app/engine/EngineRegistry.java")
        manifest = json.loads(self.read(
            "doom3bfg-runtime/src/main/assets/doom3bfg/oagin-doom3bfg-runtime.json"
        ))
        self.assertIn("implementation project(':doom3bfg-runtime')", app_gradle)
        self.assertIn("new Doom3BfgRuntimeAdapter()", registry)
        self.assertIn("Doom3BfgRuntimeAdapter.initialize(getApplicationContext())", self.read("app/src/main/java/com/oagin/app/MainActivity.java"))
        self.assertFalse(manifest["androidLaunchHostIntegrated"])  # promoted only after the package restores and verifies native #130
        self.assertFalse(manifest["androidDeviceSmokeTested"])

    def test_verified_package_workflow_restores_bfg_without_rebuilding_other_engines(self):
        workflow = self.read(".github/workflows/android-arm64-package-verified.yml")
        downloader = self.read("scripts/download_engine_release_artifact.py")
        self.assertIn('"doom3bfg": "doom3bfg"', workflow)
        self.assertIn('"doom3bfg": (', downloader)
        self.assertIn("DOOM 3 BFG (native bundle only)", self.read("scripts/verify_arm64_runtime_matrix.py"))
        self.assertIn("verify_doom3bfg_native.py", workflow)
        self.assertIn("--prerelease", workflow)
        self.assertIn("--no-make-latest", workflow)

    def test_ndk_readelf_helper_finds_regular_binary(self):
        with tempfile.TemporaryDirectory(prefix="oagin-bfg-ndk-") as temp:
            ndk = pathlib.Path(temp)
            tool = ndk / "toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-readelf"
            tool.parent.mkdir(parents=True)
            tool.write_text("#!/usr/bin/env bash\necho synthetic-readelf\n", encoding="utf-8")
            tool.chmod(0o755)
            helper = ROOT / "scripts/find_ndk_llvm_readelf.sh"
            self.assertTrue(os.access(helper, os.X_OK), "NDK tool resolver must be executable in the repository.")
            result = subprocess.run(
                [str(helper), str(ndk)],
                text=True, capture_output=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.strip(), str(tool))

    def test_ndk_readelf_helper_accepts_symlinked_llvm_tool(self):
        with tempfile.TemporaryDirectory(prefix="oagin-bfg-ndk-link-") as temp:
            ndk = pathlib.Path(temp)
            bin_dir = ndk / "toolchains/llvm/prebuilt/linux-x86_64/bin"
            bin_dir.mkdir(parents=True)
            real_tool = bin_dir / "llvm-readelf.real"
            real_tool.write_text("#!/usr/bin/env bash\necho synthetic-readelf\n", encoding="utf-8")
            real_tool.chmod(0o755)
            tool_link = bin_dir / "llvm-readelf"
            tool_link.symlink_to(real_tool.name)
            helper = ROOT / "scripts/find_ndk_llvm_readelf.sh"
            self.assertTrue(os.access(helper, os.X_OK), "NDK tool resolver must be executable in the repository.")
            result = subprocess.run(
                [str(helper), str(ndk)],
                text=True, capture_output=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.strip(), str(tool_link))
            self.assertTrue(os.access(tool_link, os.X_OK))


if __name__ == "__main__":
    unittest.main()
