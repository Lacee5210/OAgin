from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SelfHostedWorkflowResilienceTests(unittest.TestCase):
    def test_python_regression_workflow_uses_direct_git_and_lfs_checkout(self) -> None:
        workflow = (ROOT / ".github/workflows/python-regressions.yml").read_text(encoding="utf-8")
        self.assertIn("runs-on: [self-hosted, Linux, X64]", workflow)
        self.assertNotIn("actions/checkout@", workflow)
        self.assertNotIn("actions/setup-java@", workflow)
        self.assertIn("git fetch --prune --no-tags origin", workflow)
        self.assertIn('git lfs fetch origin "$fetch_ref"', workflow)
        self.assertIn('git checkout --force --detach "$GITHUB_SHA"', workflow)

    def test_python_regression_workflow_uses_cached_jdk_and_keeps_real_test_gates(self) -> None:
        workflow = (ROOT / ".github/workflows/python-regressions.yml").read_text(encoding="utf-8")
        self.assertIn("RUNNER_TOOL_CACHE", workflow)
        self.assertIn("Java_Temurin-Hotspot_jdk/21*/x64/bin/java", workflow)
        self.assertIn("python3 -m unittest discover -s tests -v", workflow)
        self.assertIn("find scripts tools -type f -name '*.sh'", workflow)

    def test_android_packaging_workflow_rebuilds_clean_git_metadata_and_fetches_exact_sha(self) -> None:
        workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        checkout = workflow.split(
            "name: Checkout source without downloading third-party GitHub Actions", 1
        )[1].split("\n      - name:", 1)[0]
        self.assertIn("rm -rf .git", checkout)
        self.assertIn('git init -q', checkout)
        self.assertIn('git fetch --no-tags origin "$GITHUB_SHA"', checkout)
        self.assertIn('git cat-file -e "$GITHUB_SHA^{tree}"', checkout)
        self.assertIn('git checkout --force --detach "$GITHUB_SHA"', checkout)
        self.assertIn("git clean -ffdx", checkout)

    def test_android_package_restores_checked_out_quake4_sdl_java_after_core_archives(self) -> None:
        workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        save = workflow.split(
            "name: Save current ioquake3 OpenArena support-pack provenance", 1
        )[1].split("\n      - name:", 1)[0]
        restore = workflow.split(
            "name: Restore checked-out OpenArena support metadata after native artifact extraction", 1
        )[1].split("\n      - name:", 1)[0]
        self.assertIn("quake4-runtime/src/main/java/com/oagin/quake4/sdl", save)
        self.assertIn('cp -a "$Q4_SDL_SOURCE" "$Q4_SDL_TARGET"', restore)
        self.assertIn("onSdlContentReady", restore)
        self.assertIn("onNativeActivityTitleChanged", restore)
        self.assertIn("scripts/attest_quake4_package_java.py", restore)
        self.assertIn('--source-commit "$GITHUB_SHA"', restore)
        self.assertLess(
            restore.index('cp -a "$Q4_SDL_SOURCE" "$Q4_SDL_TARGET"'),
            restore.index("scripts/attest_quake4_package_java.py"),
        )
        self.assertLess(
            workflow.index("name: Restore twelve independently built ARM64 engine artifacts"),
            workflow.index("name: Restore checked-out OpenArena support metadata after native artifact extraction"),
        )

    def test_startup_cache_branch_publishes_only_a_non_latest_prerelease(self) -> None:
        workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        candidate = workflow.split(
            "name: Publish OAgin 0.5.83 startup-cache candidate", 1
        )[1].split("\n      - name:", 1)[0]
        self.assertIn("feature/launch-data-cache-loading-ui", candidate)
        self.assertIn("steps.release_asset.outputs.version_name == '0.5.83'", candidate)
        self.assertIn("--prerelease --no-make-latest", candidate)
        self.assertNotIn("--make-latest", candidate)

    def test_android_packaging_sdk_resolver_checks_configured_and_system_roots(self) -> None:
        workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        sdk_step = workflow.split(
            "name: Install Android SDK packaging tools and NDK 28.2", 1
        )[1].split("\n      - name:", 1)[0]
        self.assertIn('"${ANDROID_SDK_ROOT:-}"', sdk_step)
        self.assertIn('"${ANDROID_HOME:-}"', sdk_step)
        self.assertIn('"$HOME/Android/Sdk"', sdk_step)
        self.assertIn('"/usr/local/lib/android/sdk"', sdk_step)
        self.assertIn('cmdline-tools/latest/bin/sdkmanager', sdk_step)
        self.assertIn('echo "Selected Android SDK root: $SDK_ROOT"', sdk_step)
        self.assertIn('No usable Android SDK found; bootstrapping pinned command-line tools', sdk_step)
        self.assertIn('commandlinetools-linux-15859902_latest.zip', sdk_step)
        self.assertIn('https://dl.google.com/android/repository/commandlinetools-linux-15859902_latest.zip', sdk_step)
        self.assertIn('4e4c464f145a7512b57d088ac6c278c03c9eea610886b35a5e0804e74eedf583', sdk_step)
        self.assertIn('sha256sum --check -', sdk_step)
        self.assertIn('curl --fail --location --retry 3', sdk_step)
        self.assertIn('unzip -q', sdk_step)
    def test_android_packaging_reclaims_only_package_scratch_and_disables_gradle_output_cache(self) -> None:
        workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        cleanup = (ROOT / "scripts/cleanup_arm64_packaging_workspace.py").read_text(encoding="utf-8")
        source_verify = workflow.index("bash scripts/import_gzdoom_assets_only.sh")
        cleanup_step = workflow.index("scripts/cleanup_arm64_packaging_workspace.py --minimum-free-gib 4")
        assemble = workflow.index("name: Assemble combined ARM64 debug APK")
        self.assertLess(source_verify, cleanup_step)
        self.assertLess(cleanup_step, assemble)
        self.assertIn("--no-build-cache", workflow)
        self.assertIn('Path("third_party/GZDoom-Android-2026")', cleanup)
        self.assertIn('Path(".cache/openjk")', cleanup)
        self.assertIn('Path("previous-engine-runtimes")', cleanup)
        # subprocess passes the Git subcommand as a separate argv token.
        self.assertIn('"ls-files"', cleanup)
        self.assertIn("at least {args.minimum_free_gib:.2f} GiB is required", cleanup)
        self.assertNotIn(".cache/doom3bfg-build", cleanup)
        self.assertNotIn(".cache/quake4-build", cleanup)
        self.assertNotIn("ANDROID_SDK_ROOT", cleanup)
        self.assertNotIn(".gradle/caches", cleanup)


    def test_linux_runner_cleanup_synchronizes_exact_commit_without_cleaning_engine_caches(self) -> None:
        workflow = (ROOT / ".github/workflows/linux-runner-cleanup.yml").read_text(encoding="utf-8")
        self.assertIn("GH_TOKEN: \u0024{{ secrets.GITHUB_TOKEN }}", workflow)
        self.assertIn('fetch --no-tags origin "$GITHUB_SHA"', workflow)
        self.assertIn('checkout --force --detach "$GITHUB_SHA"', workflow)
        self.assertIn('test "$(git -C "$root" rev-parse HEAD)" = "$GITHUB_SHA"', workflow)
        self.assertLess(
            workflow.index('checkout --force --detach "$GITHUB_SHA"'),
            workflow.index("ls-files --error-unmatch scripts/cleanup_arm64_packaging_workspace.py"),
        )
        self.assertNotIn("git clean -ffdx", workflow)

    def test_android_packaging_workflow_reuses_individual_engine_artifacts(self) -> None:
        workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        restore = workflow.split(
            "name: Restore twelve independently built ARM64 engine artifacts", 1
        )[1].split("\n      - name:", 1)[0]
        selector = workflow.split(
            "name: Validate twelve successful isolated engine run IDs", 1
        )[1].split("\n\n  package-arm64-apk:", 1)[0]
        self.assertIn("scripts/download_engine_release_artifact.py", restore)
        self.assertIn("for engine, key in engines.items()", restore)
        self.assertNotIn("scripts/build_one_android_arm64.sh", restore)
        # A combined engine workflow can fail in its later APK job even though
        # every isolated engine build job succeeded. Validate the matching job,
        # not the aggregate workflow conclusion.
        self.assertIn('expected_job = f"Build {engine} (ARM64)"', selector)
        self.assertIn('job.get("status") == "completed"', selector)
        self.assertIn('job.get("conclusion") == "success"', selector)
        self.assertIn("jobs_by_run = {}", selector)


if __name__ == "__main__":
    unittest.main()
