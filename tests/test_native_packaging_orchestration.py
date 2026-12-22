from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativePackagingOrchestrationTests(unittest.TestCase):
    def test_native_and_apk_release_jobs_accept_the_same_optional_release_token(self):
        per_engine = (ROOT / ".github/workflows/android-arm64-per-engine.yml").read_text(encoding="utf-8")
        package = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        self.assertIn("secrets.OAGIN_RELEASE_TOKEN || secrets.GITHUB_TOKEN", per_engine)
        self.assertIn("secrets.OAGIN_RELEASE_TOKEN || secrets.GITHUB_TOKEN", package)
        self.assertIn("GH_TOKEN: ${{ secrets.OAGIN_RELEASE_TOKEN || secrets.GITHUB_TOKEN }}", package)

    def test_package_workflow_waits_for_an_explicit_engine_artifact_handoff(self):
        package = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        engine = (ROOT / ".github/workflows/android-arm64-per-engine.yml").read_text(encoding="utf-8")
        self.assertIn('FETCH_HEAD:.oagin-build-engine-matrix', package)
        self.assertIn("      - '.oagin-build-engine-matrix'", package.split("permissions:", 1)[0])
        self.assertIn('marker_engine != "package"', package)
        self.assertIn('print("ready=false")', package)
        self.assertIn('elif choice == "package":', engine)
        self.assertIn('selected = []', engine)
        self.assertIn('package = "false"', engine)

    def test_engine_release_publishing_is_separate_and_retryable_without_rebuilding(self):
        workflow = (ROOT / ".github/workflows/android-arm64-per-engine.yml").read_text(encoding="utf-8")
        build = workflow.split("\n  build-engine:\n", 1)[1].split("\n  publish-engine-release:\n", 1)[0]
        publish = workflow.split("\n  publish-engine-release:\n", 1)[1].split("\n  package-arm64-apk:\n", 1)[0]
        self.assertNotIn("actions/upload-artifact@v4", build + publish)
        self.assertNotIn("actions/download-artifact@v4", build + publish)
        self.assertIn("RUNNER_WORKSPACE/oagin-native-release-assets/$GITHUB_RUN_ID", build)
        self.assertIn("build-runner-name", build)
        self.assertNotIn("softprops/action-gh-release", build)
        self.assertIn("needs: [select-engines, build-engine]", publish)
        self.assertIn("clean: false", publish)
        self.assertIn("RUNNER_WORKSPACE", publish)
        self.assertIn("RUNNER_NAME", publish)
        self.assertIn("permissions:\n      contents: write\n      actions: read", publish)
        self.assertIn("secrets.OAGIN_RELEASE_TOKEN || secrets.GITHUB_TOKEN", publish)
        self.assertIn("softprops/action-gh-release@v2", publish)
        self.assertIn("needs.publish-engine-release.result == 'success'", workflow)

    def test_gzdoom_import_defers_prebuilt_verification_until_rebuild(self):
        importer = (ROOT / "scripts/import_gzdoom_runtime.sh").read_text(encoding="utf-8")
        builder = (ROOT / "scripts/build_gzdoom_native.sh").read_text(encoding="utf-8")
        self.assertIn("Final verification is deferred", importer)
        self.assertNotIn('"$ROOT/scripts/verify_gzdoom_runtime.sh"', importer)
        self.assertIn('bash "$ROOT/scripts/prepare_gzdoom_native_build.sh"', builder)
        self.assertIn('bash "$ROOT/scripts/verify_gzdoom_runtime.sh"', builder)

    def test_gzdoom_manifest_declares_shared_cxx_runtime(self):
        manifest = (ROOT / "gzdoom-runtime/src/main/assets/oagin-gzdoom-runtime.json").read_text(encoding="utf-8")
        importer = (ROOT / "scripts/import_gzdoom_runtime.sh").read_text(encoding="utf-8")
        verifier = (ROOT / "scripts/verify_gzdoom_runtime.sh").read_text(encoding="utf-8")
        self.assertIn("libc++_shared.so", manifest)
        self.assertIn("libc++_shared.so", importer)
        self.assertIn("libc++_shared.so", verifier)

    def test_gzdoom_verifier_attests_each_library_hash_before_apk_assembly(self):
        verifier = (ROOT / "scripts/verify_gzdoom_runtime.sh").read_text(encoding="utf-8")
        workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        per_engine = (ROOT / ".github/workflows/android-arm64-per-engine.yml").read_text(encoding="utf-8")
        self.assertIn('data["nativeLibrarySha256"] = {}', verifier)
        self.assertIn("hashlib.sha256(item.read_bytes()).hexdigest()", verifier)
        self.assertIn('data["nativeLibrarySha256"] = hashes', verifier)
        self.assertIn("sorted(hashes) != expected", verifier)
        import_step = workflow.index("name: Prepare OpenJK and GZDoom Android host sources (no native compilation)")
        restore_step = workflow.index("name: Restore thirteen independently built ARM64 engine artifacts")
        matrix_step = workflow.index("name: Unify libc++ and verify full fourteen-engine matrix")
        attest_step = workflow.index("name: Attest complete ARM64 native-library SHA-256 inventories")
        assemble_step = workflow.index("name: Assemble combined ARM64 debug APK")
        self.assertLess(import_step, restore_step)
        self.assertLess(restore_step, matrix_step)
        self.assertLess(matrix_step, attest_step)
        self.assertLess(attest_step, assemble_step)
        self.assertIn("bash scripts/verify_gzdoom_runtime.sh", workflow[matrix_step:attest_step])
        # GZDoom is compiled in its own engine job, never in the package job.
        self.assertIn('{"id":"gzdoom","ndk":"27.2.12479018"', per_engine)
        self.assertIn("scripts/build_gzdoom_native.sh", (ROOT / "scripts/build_one_android_arm64.sh").read_text(encoding="utf-8"))

    def test_gzdoom_android_java_host_is_imported_with_the_pinned_upstream_commit(self):
        package_workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        per_engine = (ROOT / ".github/workflows/android-arm64-per-engine.yml").read_text(encoding="utf-8")
        builder = (ROOT / "scripts/build_one_android_arm64.sh").read_text(encoding="utf-8")
        self.assertIn("'ndk;27.2.12479018'", package_workflow)
        self.assertIn("OAGIN_GZDOOM_COMMIT=d207c89484b8b8a1a801073c82a5121d1a42a6b5", per_engine)
        self.assertIn("bash scripts/import_gzdoom_runtime.sh", per_engine)
        self.assertIn('gzdoom) EXPECTED_NDK="27.2.12479018"', builder)
        self.assertIn('ANDROID_NDK_HOME="$NDK" ANDROID_NDK_ROOT="$NDK"', builder)
        self.assertIn('bash "$ROOT/scripts/build_gzdoom_native.sh"', builder)

    def test_combined_apk_verifier_requires_gzdoom_game_and_sdl_host_dex_classes(self):
        verifier = (ROOT / "scripts/verify_oagin_arm64_apk.py").read_text(encoding="utf-8")
        for descriptor in (
            "Lcom/msa/freedoom/Game;",
            "Lcom/oagin/gzdoom/sdl2012/SDLActivity;",
            "Lcom/oagin/gzdoom/sdl/NativeLib;",
        ):
            with self.subTest(descriptor=descriptor):
                self.assertIn(descriptor, verifier)
        self.assertIn("APK contains no DEX bytecode", verifier)
        self.assertIn("APK is missing the imported GZDoom Android host class", verifier)
        self.assertIn("stale_gzdoom_sdl_references", verifier)
        self.assertIn("stale_gzdoom_sdl_strings", verifier)
        self.assertIn("string_ids", verifier)
        self.assertIn("Lorg/libsdl/app2012/SDLActivity;", verifier)
        native_verifier = (ROOT / "scripts/verify_gzdoom_runtime.sh").read_text(encoding="utf-8")
        self.assertIn("GZDoom native binaries still contain the upstream SDL Activity namespace", native_verifier)
        self.assertIn("org/libsdl/app2012", native_verifier)

    def test_gzdoom_importer_checks_relocated_game_superclass_and_shrinker_rules(self):
        importer = (ROOT / "scripts/import_gzdoom_runtime.sh").read_text(encoding="utf-8")
        rules = (ROOT / "gzdoom-runtime/consumer-rules.pro").read_text(encoding="utf-8")
        self.assertIn("com/oagin/gzdoom/sdl2012/SDLActivity.java", importer)
        self.assertIn("import com.oagin.gzdoom.sdl2012.SDLActivity", importer)
        self.assertIn("legacy GZDoom SDL namespace remains", importer)
        self.assertIn("com.oagin.gzdoom.sdl.NativeLib", rules)
        self.assertIn("com.oagin.gzdoom.sdl2012.**", rules)
        self.assertNotIn("org.libsdl.app2012", rules)

    def test_xash3d_helper_scripts_are_invoked_through_bash(self):
        builder = (ROOT / "scripts/build_xash3d_upstream_android.sh").read_text(encoding="utf-8")
        self.assertIn('bash "$ROOT/scripts/verify_xash3d_source.sh"', builder)
        self.assertIn('export ANDROID_NDK_ROOT="$SDK/ndk/$NDK_VERSION"', builder)
        self.assertLess(builder.index('export ANDROID_NDK_ROOT="$SDK/ndk/$NDK_VERSION"'), builder.index('bash "$ROOT/scripts/verify_xash3d_native.sh" "$DEST"'))
        self.assertNotIn('bash "$ROOT/scripts/verify_xash3d_native.sh" "$TMP"', builder)
        self.assertIn('cp "$TMP"/*.so "$DEST"/', builder)
        self.assertIn('bash "$ROOT/scripts/verify_xash3d_native.sh" "$DEST"', builder)
        self.assertLess(builder.index('cp "$TMP"/*.so "$DEST"/'), builder.index('bash "$ROOT/scripts/verify_xash3d_native.sh" "$DEST"'))
        self.assertIn('bash "$ROOT/scripts/import_xash3d_sdl_java.sh"', builder)

    def test_xash3d_provenance_invokes_verifiers_through_bash(self):
        provenance = (ROOT / "scripts/write_xash3d_provenance.py").read_text(encoding="utf-8")
        self.assertIn('subprocess.run(["bash", str(ROOT / "scripts/verify_xash3d_source.sh")]', provenance)
        self.assertIn('subprocess.run(["bash", str(ROOT / "scripts/verify_xash3d_native.sh"), str(libs)]', provenance)
        self.assertNotIn('subprocess.run([str(ROOT / "scripts/verify_xash3d_source.sh")]', provenance)
        self.assertNotIn('subprocess.run([str(ROOT / "scripts/verify_xash3d_native.sh")]', provenance)

    def test_verified_package_workflow_does_not_overlay_stale_runtime_manifests(self):
        workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        self.assertNotIn("cp -a previous-engine-runtimes/. .", workflow)
        restore_step = workflow.split(
            "name: Restore previous engine payloads and check all native modules", 1
        )[1].split("\n      - name:", 1)[0]
        self.assertIn('cp -f "$previous/$manifest" "$current/$manifest"', restore_step)
        self.assertIn(
            "restore_previous_runtime xash3d-runtime src/main/assets/xash/oagin-xash3d-runtime.json",
            restore_step,
        )
        for module in ("fteqw-runtime", "gzdoom-runtime", "openjk-runtime"):
            self.assertNotIn(f"restore_previous_runtime {module} ", restore_step)
        # Thirteen independently built engine payloads are restored from their own run IDs;
        # the previous diagnostic artifact is used only for Xash3D.
        restore_engines = workflow.split(
            "name: Restore thirteen independently built ARM64 engine artifacts", 1
        )[1].split("\n      - name:", 1)[0]
        self.assertIn("scripts/download_engine_release_artifact.py", restore_engines)
        for engine in ("chocolate-doom", "uhexen2", "serioussam", "quakespasm",
                       "ioquake3", "dhewm3", "yamagi", "fteqw", "gzdoom", "openjk", "quake4", "doom3bfg"):
            self.assertIn(f'"{engine}"', restore_engines)

    def test_packaging_helpers_pass_python_and_shell_syntax_checks(self):
        import subprocess
        import sys

        python_helper = ROOT / "tools/unify_android_cxx_runtime.py"
        result = subprocess.run(
            [sys.executable, "-m", "py_compile", str(python_helper)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        for shell_file in (
            "scripts/import_gzdoom_runtime.sh",
            "scripts/build_gzdoom_native.sh",
            "scripts/build_xash3d_upstream_android.sh",
            "scripts/build_all_arm64_runtimes.sh",
        ):
            result = subprocess.run(
                ["bash", "-n", str(ROOT / shell_file)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, f"{shell_file}: {result.stderr}")

    def test_shared_cxx_unifier_uses_one_pinned_runtime_and_checks_abi_imports(self):
        helper = (ROOT / "tools/unify_android_cxx_runtime.py").read_text(encoding="utf-8")
        self.assertIn("sysroot/usr/lib/aarch64-linux-android/libc++_shared.so", helper)
        self.assertIn("dynamic_symbols(library, readelf)", helper)
        self.assertIn("__cxa_thread_atexit_impl", helper)
        self.assertIn('hashes["libc++_shared.so"] = common_hash', helper)

    def test_shared_cxx_unification_runs_before_native_matrix_audit(self):
        builder = (ROOT / "scripts/build_all_arm64_runtimes.sh").read_text(encoding="utf-8")
        self.assertIn("python3 tools/unify_android_cxx_runtime.py --ndk", builder)
        self.assertLess(builder.index("tools/unify_android_cxx_runtime.py"), builder.index("verify_arm64_runtime_matrix.py --require-all"))


if __name__ == "__main__":
    unittest.main()
