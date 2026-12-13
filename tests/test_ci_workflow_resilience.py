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

    def test_android_packaging_workflow_reuses_individual_engine_artifacts(self) -> None:
        workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        restore = workflow.split(
            "name: Restore eleven independently built ARM64 engine artifacts", 1
        )[1].split("\n      - name:", 1)[0]
        selector = workflow.split(
            "name: Validate eleven successful isolated engine run IDs", 1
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
        self.assertIn("record-engine-run:", workflow)
        self.assertIn("needs: [select-engines, build-engine]", workflow)
        self.assertIn("Record the successful per-engine Release asset", workflow)
        self.assertIn("actions: write", workflow)
        self.assertIn("/actions/workflows/android-arm64-package-verified.yml/dispatches", workflow)
        self.assertIn('"openq4": "openq4"', selector)
        updater = (ROOT / "scripts/update_engine_artifact_run.py").read_text(encoding="utf-8")
        self.assertIn("data[key] = args.run_id", updater)


if __name__ == "__main__":
    unittest.main()
