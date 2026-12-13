from __future__ import annotations
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class SeriousSamJavaHarnessTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("javac") and shutil.which("java"), "JDK is not installed")
    def test_real_java_gro_launch_plan_accepts_valid_data_and_rejects_invalid_archives(self):
        sources = [
            ROOT / "app/src/main/java/com/oagin/app/engine/EngineLaunchRequest.java",
            ROOT / "app/src/main/java/com/oagin/app/engine/serioussam/SeriousSamRuntimeSpec.java",
            ROOT / "app/src/main/java/com/oagin/app/engine/serioussam/SeriousSamLaunchPlan.java",
            ROOT / "tests/java/com/oagin/app/engine/serioussam/SeriousSamLaunchPlanHarness.java",
        ]
        with tempfile.TemporaryDirectory(prefix="oagin-serioussam-jvm-") as temp:
            output = pathlib.Path(temp) / "classes"
            output.mkdir()
            compile_result = subprocess.run(
                ["javac", "-d", str(output), *map(str, sources)],
                cwd=ROOT, text=True, capture_output=True, timeout=60,
            )
            self.assertEqual(compile_result.returncode, 0, compile_result.stdout + compile_result.stderr)
            run_result = subprocess.run(
                ["java", "-cp", str(output), "com.oagin.app.engine.serioussam.SeriousSamLaunchPlanHarness"],
                cwd=ROOT, text=True, capture_output=True, timeout=30,
            )
            self.assertEqual(run_result.returncode, 0, run_result.stdout + run_result.stderr)
            self.assertIn("PASS valid eight-GRO installation accepted", run_result.stdout)
            self.assertEqual(run_result.stdout.count("PASS "), 7, run_result.stdout)
