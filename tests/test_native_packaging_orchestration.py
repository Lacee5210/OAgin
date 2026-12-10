from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativePackagingOrchestrationTests(unittest.TestCase):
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
        self.assertIn('data["nativeLibrarySha256"] = {}', verifier)
        self.assertIn("hashlib.sha256(item.read_bytes()).hexdigest()", verifier)
        self.assertIn('data["nativeLibrarySha256"] = hashes', verifier)
        self.assertIn("sorted(hashes) != expected", verifier)
        gzdoom_job_start = workflow.index("  build-gzdoom-arm64:")
        package_job_start = workflow.index("  package-arm64-apk:")
        gzdoom_job = workflow[gzdoom_job_start:package_job_start]
        package_job = workflow[package_job_start:]
        import_step = gzdoom_job.index("name: Import pinned GZDoom Android host, SDL Java sources and engine assets")
        cache_step = gzdoom_job.index("name: Restore verified GZDoom ARM64 native build cache")
        native_step = gzdoom_job.index("name: Build GZDoom only on a cache miss")
        verify_step = gzdoom_job.index("name: Verify cached or newly built GZDoom ARM64 runtime")
        save_step = gzdoom_job.index("name: Save verified GZDoom native build cache")
        upload_step = gzdoom_job.index("name: Upload GZDoom runtime package inputs")
        matrix_step = package_job.index("name: Unify libc++ and verify full twelve-runtime matrix")
        attest_step = package_job.index("name: Attest complete ARM64 native-library SHA-256 inventories")
        assemble_step = package_job.index("name: Assemble combined ARM64 debug APK")
        self.assertLess(import_step, cache_step)
        self.assertLess(cache_step, native_step)
        self.assertLess(native_step, verify_step)
        self.assertLess(verify_step, save_step)
        self.assertLess(save_step, upload_step)
        self.assertLess(upload_step, matrix_step)
        self.assertLess(matrix_step, attest_step)
        self.assertLess(attest_step, assemble_step)
        self.assertIn("actions/cache/restore@v4", gzdoom_job)
        self.assertIn("actions/cache/save@v4", gzdoom_job)
        self.assertIn("bash scripts/verify_gzdoom_runtime.sh", gzdoom_job[verify_step:save_step])
        self.assertNotIn("scripts/build_gzdoom_native.sh", package_job)
        self.assertNotIn("scripts/build_openjk_android.sh", package_job)

    def test_gzdoom_android_java_host_is_imported_with_the_pinned_upstream_commit(self):
        workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        self.assertIn("'ndk;27.2.12479018'", workflow)
        self.assertIn("OAGIN_GZDOOM_COMMIT=d207c89484b8b8a1a801073c82a5121d1a42a6b5", workflow)
        self.assertIn("bash scripts/import_gzdoom_runtime.sh", workflow)
        self.assertIn("ANDROID_NDK_HOME=\"$GZDOOM_NDK\"", workflow)
        self.assertIn("bash scripts/build_gzdoom_native.sh", workflow)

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
        self.assertIn("restore_previous_runtime fteqw-runtime src/main/assets/fte/oagin-fteqw-runtime.json", restore_step)
        self.assertIn("restore_previous_runtime xash3d-runtime src/main/assets/xash/oagin-xash3d-runtime.json", restore_step)
        self.assertNotIn("restore_previous_runtime gzdoom-runtime", restore_step)
        self.assertNotIn("restore_previous_runtime openjk-runtime", restore_step)
        self.assertIn("Never overlay them with older payloads", restore_step)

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

    def test_shared_cxx_unifier_handles_external_jk2mv_runtime_inputs(self):
        helper = (ROOT / "tools/unify_android_cxx_runtime.py").read_text(encoding="utf-8")
        self.assertIn('"Jedi Outcast MP": (', helper)
        self.assertIn('"libOJK2.so", "libGL.so", "libc++_shared.so"', helper)
        self.assertIn('combined_actual_set = actual_set | external_set', helper)
        self.assertIn('for library in files + external_paths:', helper)
        self.assertIn('if "libc++_shared.so" in external_set:', helper)

    def test_shared_cxx_unification_runs_before_native_matrix_audit(self):
        builder = (ROOT / "scripts/build_all_arm64_runtimes.sh").read_text(encoding="utf-8")
        self.assertIn("python3 tools/unify_android_cxx_runtime.py --ndk", builder)
        self.assertLess(builder.index("tools/unify_android_cxx_runtime.py"), builder.index("verify_arm64_runtime_matrix.py --require-all"))


if __name__ == "__main__":
    unittest.main()
