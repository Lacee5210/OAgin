import pathlib
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class AndroidBuilderEnvironmentTests(unittest.TestCase):
    def test_bootstrap_pins_engine_specific_sdk_and_ndk_packages(self):
        text = (ROOT / "scripts/bootstrap_android_builder_linux.sh").read_text(encoding="utf-8")
        for package in (
            "platforms;android-35",
            "platforms;android-36",
            "build-tools;36.0.0",
            "platform-tools",
            "cmake;3.22.1",
            "ndk;27.2.12479018",
            "ndk;28.2.13676358",
            "ndk;29.0.14206865",
        ):
            self.assertIn(package, text)

    def test_environment_verifier_checks_both_exact_ndks_and_apis(self):
        text = (ROOT / "scripts/verify_android_builder_env.sh").read_text(encoding="utf-8")
        for required in (
            "android-35/android.jar",
            "android-36/android.jar",
            "ndk/27.2.12479018",
            "ndk/28.2.13676358",
            "ndk/29.0.14206865",
            "Pkg.Revision",
            "sources/android/cpufeatures/cpu-features.c",
            "JDK 21",
            "3.31.0",
        ):
            self.assertIn(required, text)

    def test_full_builder_validates_git_pins_before_aggregate_build(self):
        text = (ROOT / "scripts/build_oagin_all_arm64.sh").read_text(encoding="utf-8")
        self.assertIn("verify_android_builder_env.sh", text)
        self.assertIn("XASH3D_SOURCE_DIR", text)
        self.assertIn("GL4ES_EXPECTED_COMMIT", text)
        self.assertIn("OAGIN_GZDOOM_COMMIT", text)
        self.assertIn("build_all_arm64_runtimes.sh", text)

    def test_ci_limits_openjk_parallelism_and_restores_matrix_parallelism(self):
        workflow = (ROOT / ".github/workflows/android-arm64-full-build.yml").read_text(encoding="utf-8")
        aggregate = (ROOT / "scripts/build_all_arm64_runtimes.sh").read_text(encoding="utf-8")
        openjk = (ROOT / "scripts/build_openjk_android.sh").read_text(encoding="utf-8")
        for required in (
            "CMAKE_BUILD_PARALLEL_LEVEL: 4",
            "MAKEFLAGS: -j4",
            "JOBS: 4",
            "OAGIN_BUILD_JOBS: 4",
            "OAGIN_GRADLE_MAX_WORKERS: 4",
            "-Dorg.gradle.workers.max=4",
        ):
            self.assertIn(required, workflow)
        openjk_block = aggregate.split("[4/11] OpenJK ARM64 build", 1)[1].split("[5/11]", 1)[0]
        for required in (
            "CMAKE_BUILD_PARALLEL_LEVEL=2",
            "MAKEFLAGS=-j2",
            "JOBS=2",
            "OAGIN_BUILD_JOBS=2",
            "OAGIN_GRADLE_MAX_WORKERS=2",
            "CMAKE_BUILD_PARALLEL_LEVEL=4",
            "OAGIN_GRADLE_MAX_WORKERS=4",
        ):
            self.assertIn(required, openjk_block)
        self.assertIn('GRADLE_WORKERS="${OAGIN_GRADLE_MAX_WORKERS:-2}"', openjk)
        self.assertIn('--max-workers="$GRADLE_WORKERS"', openjk)

    def test_openjk_build_log_is_preserved_and_failure_tail_is_reported(self):
        openjk = (ROOT / "scripts/build_openjk_android.sh").read_text(encoding="utf-8")
        self.assertIn('OPENJK_BUILD_LOG="${OAGIN_OPENJK_BUILD_LOG:-$ROOT/openjk-native-build.log}"', openjk)
        self.assertIn('>"$OPENJK_BUILD_LOG" 2>&1', openjk)
        self.assertIn('tail -n 160 "$OPENJK_BUILD_LOG"', openjk)
        self.assertIn('grep -nE', openjk)

    def test_bootstrap_dry_run_is_non_destructive_and_lists_required_packages(self):
        result = subprocess.run(
            ["bash", str(ROOT / "scripts/bootstrap_android_builder_linux.sh"), "--dry-run"],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ndk;27.2.12479018", result.stdout)
        self.assertIn("ndk;28.2.13676358", result.stdout)
        self.assertIn("ndk;29.0.14206865", result.stdout)
        self.assertIn("No files were changed", result.stdout)

    def test_builder_scripts_have_valid_bash_syntax(self):
        for relative in (
            "scripts/bootstrap_android_builder_linux.sh",
            "scripts/verify_android_builder_env.sh",
            "scripts/build_oagin_all_arm64.sh",
        ):
            result = subprocess.run(
                ["bash", "-n", str(ROOT / relative)],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(result.returncode, 0, f"{relative}: {result.stderr}")


if __name__ == "__main__":
    unittest.main()
