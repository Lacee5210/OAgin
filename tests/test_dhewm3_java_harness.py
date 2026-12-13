from __future__ import annotations
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class Dhewm3JavaHarnessTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("javac") and shutil.which("java"), "JDK is not installed")
    def test_real_java_pk4_plan_validates_doom3_and_roe_packages(self):
        sources = [
            ROOT / "app/src/main/java/com/oagin/app/engine/EngineLaunchRequest.java",
            ROOT / "app/src/main/java/com/oagin/app/engine/dhewm3/Dhewm3RuntimeSpec.java",
            ROOT / "app/src/main/java/com/oagin/app/engine/dhewm3/Dhewm3LaunchPlan.java",
            ROOT / "tests/java/com/oagin/app/engine/dhewm3/Dhewm3LaunchPlanHarness.java",
        ]
        with tempfile.TemporaryDirectory(prefix="oagin-dhewm3-jvm-") as temporary:
            output = pathlib.Path(temporary) / "classes"
            output.mkdir()
            compiled = subprocess.run(["javac", "-Xlint:all", "-d", str(output), *map(str, sources)],
                                      cwd=ROOT, text=True, capture_output=True, timeout=60)
            self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
            ran = subprocess.run(["java", "-cp", str(output),
                                  "com.oagin.app.engine.dhewm3.Dhewm3LaunchPlanHarness"],
                                 cwd=ROOT, text=True, capture_output=True, timeout=30)
            self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
            self.assertIn("dhewm3 JVM launch-plan harness: 13/13 cases passed", ran.stdout)
