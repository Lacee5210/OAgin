from __future__ import annotations

import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class YamagiJavaHarnessTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("javac") and shutil.which("java"), "JDK is not installed")
    def test_real_java_pak_plan_checks_base_and_both_mission_packs(self):
        sources = [
            ROOT / "app/src/main/java/com/oagin/app/engine/EngineLaunchRequest.java",
            ROOT / "app/src/main/java/com/oagin/app/engine/yamagi/YamagiRuntimeSpec.java",
            ROOT / "app/src/main/java/com/oagin/app/engine/yamagi/YamagiLaunchPlan.java",
            ROOT / "tests/java/YamagiLaunchPlanHarness.java",
        ]
        with tempfile.TemporaryDirectory(prefix="oagin-yamagi-jvm-") as temporary:
            output = pathlib.Path(temporary) / "classes"
            output.mkdir()
            compiled = subprocess.run(["javac", "-Xlint:all", "-d", str(output), *map(str, sources)],
                                      cwd=ROOT, text=True, capture_output=True, timeout=60)
            self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
            ran = subprocess.run(["java", "-cp", str(output), "YamagiLaunchPlanHarness"],
                                 cwd=ROOT, text=True, capture_output=True, timeout=30)
            self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
            self.assertIn("Yamagi Java launch-plan harness: 12/12 cases", ran.stdout)
