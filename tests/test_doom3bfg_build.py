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

    def test_workflow_preserves_only_the_bfg_build_workspace(self):
        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        selector = workflow.split("name: Checkout build matrix marker", 1)[1].split(
            "\n\n      - name:", 1
        )[0]
        engine = workflow.split(
            "name: Checkout complete source without implicit LFS smudging", 1
        )[1].split("\n      - name:", 1)[0]
        self.assertIn("clean: false", selector)
        self.assertIn("Keep ignored per-engine CMake/Ninja caches", selector)
        self.assertIn("clean: ${{ matrix.id != 'doom3bfg' }}", engine)

    def test_isolated_engine_release_does_not_depend_on_actions_artifact_quota(self):
        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        build_job = workflow.split("  build-engine:", 1)[1].split(
            "  package-arm64-apk:", 1
        )[0]
        self.assertNotIn("actions/upload-artifact@v4", build_job)
        self.assertIn("Pack verified native runtime for durable Release storage", build_job)
        self.assertIn("contents: write", workflow)
        self.assertIn(
            "success() && (matrix.id != 'doom3bfg' || github.ref == 'refs/heads/main')",
            build_job,
        )

    def test_bfg_runtime_adapter_is_registered_but_package_readiness_remains_fail_closed(self):
        import json
        app_gradle = self.read("app/build.gradle")
        registry = self.read("app/src/main/java/com/oagin/app/engine/EngineRegistry.java")
        adapter = self.read("app/src/main/java/com/oagin/app/engine/doom3bfg/Doom3BfgRuntimeAdapter.java")
        manifest = json.loads(self.read(
            "doom3bfg-runtime/src/main/assets/doom3bfg/oagin-doom3bfg-runtime.json"
        ))
        self.assertIn("implementation project(':doom3bfg-runtime')", app_gradle)
        self.assertIn("new Doom3BfgRuntimeAdapter()", registry)
        self.assertIn("Doom3BfgRuntimeStatus.inspect(applicationContext)", adapter)
        self.assertFalse(manifest["androidLaunchHostIntegrated"])
        self.assertFalse(manifest["androidTouchControlsIntegrated"])
        self.assertFalse(manifest["gameDataInspectorIntegrated"])
        self.assertFalse(manifest["androidDeviceSmokeTested"])

    def test_bfg_host_and_game_data_verifier_is_a_package_only_gate(self):
        workflow = self.read(".github/workflows/android-arm64-package-verified.yml")
        verifier = self.read("scripts/verify_doom3bfg_android_host.py")
        self.assertIn("scripts/verify_doom3bfg_android_host.py", workflow)
        self.assertIn("Doom3BfgGameDataStager.importBase", verifier)
        self.assertIn("androidLaunchHostIntegrated", verifier)
        self.assertIn("androidTouchControlsIntegrated", verifier)
        self.assertIn("gameDataInspectorIntegrated", verifier)
        self.assertIn("androidDeviceSmokeTested", verifier)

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
