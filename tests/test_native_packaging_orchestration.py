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

        source_step = workflow.index("name: Verify source-branch GZDoom ARM64 runtime and host")
        matrix_step = workflow.index("name: Unify libc++ and verify all twelve runtime modules")
        attest_step = workflow.index("name: Attest complete ARM64 native-library SHA-256 inventories")
        assets_step = workflow.index("name: Re-verify pinned GZDoom engine-only assets after native build")
        assemble_step = workflow.index("name: Assemble combined ARM64 debug APK")
        self.assertLess(source_step, matrix_step)
        self.assertLess(matrix_step, attest_step)
        self.assertLess(attest_step, assets_step)
        self.assertLess(assets_step, assemble_step)
        self.assertIn("bash scripts/verify_gzdoom_runtime.sh", workflow[matrix_step:attest_step])
        self.assertIn("python3 scripts/verify_arm64_runtime_matrix.py --require-all", workflow[matrix_step:attest_step])
        self.assertNotIn("name: Restore verified GZDoom runtime", workflow)
        # GZDoom is committed with its imported Android host, native output and assets before this package job.
    def test_gzdoom_android_java_host_is_imported_with_the_pinned_upstream_commit(self):
        package_workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        engine_workflow = (ROOT / ".github/workflows/android-arm64-per-engine.yml").read_text(encoding="utf-8")
        build_script = (ROOT / "scripts/build_one_android_arm64.sh").read_text(encoding="utf-8")
        self.assertIn("27.2.12479018", build_script)
        self.assertIn('bash "$ROOT/scripts/import_gzdoom_runtime.sh"', build_script)
        self.assertIn("name: Persist verified GZDoom runtime and Android host in the source branch", engine_workflow)
        self.assertIn("git add --sparse -f gzdoom-runtime/src/main", engine_workflow)
        self.assertIn("git add --sparse -f gzdoom-touchcontrols/src/main", engine_workflow)
        self.assertIn('git rebase --autostash "origin/${GITHUB_REF_NAME}"', engine_workflow)
        self.assertIn("name: Verify source-branch GZDoom ARM64 runtime and host", package_workflow)
        self.assertIn("name: Re-verify pinned GZDoom engine-only assets after native build", package_workflow)
        self.assertIn("bash scripts/import_gzdoom_assets_only.sh", package_workflow)
        self.assertNotIn("Import pinned GZDoom Android host, SDL Java sources and engine assets", package_workflow)
        self.assertNotIn("bash scripts/import_gzdoom_runtime.sh", package_workflow)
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
        # Only FTEQW and Xash3D still use the legacy diagnostics bundle.
        for module, manifest in (
            ("fteqw-runtime", "src/main/assets/fte/oagin-fteqw-runtime.json"),
            ("xash3d-runtime", "src/main/assets/xash/oagin-xash3d-runtime.json"),
        ):
            self.assertIn(f"restore_previous_runtime {module} {manifest}", restore_step)
        for module, manifest in (
            ("gzdoom-runtime", "src/main/assets/oagin-gzdoom-runtime.json"),
            ("openjk-runtime", "src/main/assets/openjk/oagin-openjk-runtime.json"),
        ):
            self.assertNotIn(f"restore_previous_runtime {module} {manifest}", restore_step)
        self.assertIn("name: Verify source-branch GZDoom ARM64 runtime and host", workflow)
        self.assertNotIn("name: Restore verified GZDoom runtime", workflow)
        self.assertNotIn("name: Restore verified OpenJK Jedi Academy runtime", workflow)
        self.assertIn("name: Verify source-branch OpenJK and JK2MV runtimes", workflow)
        keys_line = workflow.split('keys =', 1)[1].split('\n', 1)[0]
        self.assertNotIn('"openjk"', keys_line)
        self.assertNotIn('"gzdoom"', keys_line)

        self.assertIn("Save current ioquake3 OpenArena support-pack provenance", workflow)
        self.assertIn("Restore checked-out OpenArena support metadata after native artifact extraction", workflow)
        self.assertIn("androidSupportPackSha256", workflow)
        self.assertIn("pak7-android.pk3", workflow)
    def test_openjk_payload_is_committed_before_quota_limited_artifact_upload(self):
        workflow = (ROOT / ".github/workflows/android-arm64-per-engine.yml").read_text(encoding="utf-8")
        persist = workflow.index("name: Persist verified OpenJK runtime in the source branch")
        persist_gzdoom = workflow.index("name: Persist verified GZDoom runtime and Android host in the source branch")
        upload = workflow.index("name: Upload this engine's native libraries, provenance and build log")
        self.assertLess(persist, upload)
        self.assertLess(persist_gzdoom, upload)
        self.assertIn('git fetch origin "${GITHUB_REF_NAME}"', workflow)
        self.assertIn('git rebase --autostash "origin/${GITHUB_REF_NAME}"', workflow)
        self.assertIn("continue-on-error: ${{ matrix.id == 'openjk' || matrix.id == 'gzdoom' }}", workflow)
        self.assertIn("if: success() && matrix.id != 'openjk' && matrix.id != 'gzdoom'", workflow)
        self.assertIn("openjk_source_payload_is_verified()", workflow)
        self.assertIn("gzdoom_source_payload_is_verified()", workflow)
        self.assertIn("engineAssetSha256", workflow)
    def test_per_engine_pipeline_defers_final_apk_to_verified_source_aware_workflow(self):
        workflow = (ROOT / ".github/workflows/android-arm64-per-engine.yml").read_text(encoding="utf-8")
        self.assertIn("name: Legacy package path disabled; use verified package workflow", workflow)
        self.assertIn("if: ${{ false }}", workflow)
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
