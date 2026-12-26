from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATCHER = ROOT / "tools/patch_quake4_sdl_viewport_java_build.py"
TOUCHCONTROLS = ROOT / "oagin-touchcontrols/src/main/java/com/oagin/touchcontrols"
DIAGNOSTICS_SOURCE = ROOT / "quake4-runtime/src/main/java/com/oagin/quake4/Quake4ProcessDiagnostics.java"
TOUCH_COORDINATES_SOURCE = ROOT / "quake4-runtime/src/main/java/com/oagin/quake4/Quake4TouchCoordinates.java"


class Quake4SdlViewportJavaBuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="oagin-quake4-sdl-java-")
        self.addCleanup(self.temp.cleanup)
        self.sdl_root = Path(self.temp.name) / "SDL3"
        self.sdl_root.mkdir()
        (self.sdl_root / "CMakeLists.txt").write_text(
            """
      set(android_java_sources_root "${SDL3_SOURCE_DIR}/android-project/app/src/main/java")
      file(GLOB SDL_JAVA_SOURCES "${android_java_sources_root}/org/libsdl/app/*.java")
      add_jar(SDL3-jar
        SOURCES ${SDL_JAVA_SOURCES}
        INCLUDE_JARS "${path_android_jar}"
        OUTPUT_NAME "SDL3"
      )
      add_custom_target(SDL3-javasources ALL DEPENDS "${javasourcesjar}")
""".lstrip(),
            encoding="utf-8",
        )

    def run_patcher(self, touchcontrols: Path = TOUCHCONTROLS):
        return subprocess.run(
            [
                sys.executable,
                str(PATCHER),
                "--sdl-source",
                str(self.sdl_root),
                "--touchcontrols-source",
                str(touchcontrols),
                "--diagnostics-source",
                str(DIAGNOSTICS_SOURCE),
                "--touch-coordinates-source",
                str(TOUCH_COORDINATES_SOURCE),
            ],
            check=False,
            capture_output=True,
            text=True,
        )

    def test_viewport_sources_are_added_only_to_sdl3_jar_compile_and_are_idempotent(self):
        result = self.run_patcher()
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

        cmake = (self.sdl_root / "CMakeLists.txt").read_text(encoding="utf-8")
        self.assertIn("# OAgin Quake 4: compile the shared viewport and diagnostics bridge with the SDL3 Android host.", cmake)
        self.assertIn("SOURCES ${SDL_JAVA_SOURCES} ${OAGIN_QUAKE4_ANDROID_JAVA_SOURCES}", cmake)
        self.assertIn('file(GLOB SDL_JAVA_SOURCES "${android_java_sources_root}/org/libsdl/app/*.java")', cmake)
        self.assertNotIn("list(APPEND SDL_JAVA_SOURCES", cmake)

        staged = self.sdl_root / "android-project/oagin-touchcontrols"
        for name in ("OaginGameViewport.java", "OaginViewportGeometry.java"):
            self.assertEqual(
                (TOUCHCONTROLS / name).read_bytes(),
                (staged / name).read_bytes(),
            )

        diagnostics_staged = self.sdl_root / "android-project/oagin-quake4/Quake4ProcessDiagnostics.java"
        self.assertEqual(DIAGNOSTICS_SOURCE.read_bytes(), diagnostics_staged.read_bytes())
        coordinates_staged = self.sdl_root / "android-project/oagin-quake4/Quake4TouchCoordinates.java"
        self.assertEqual(TOUCH_COORDINATES_SOURCE.read_bytes(), coordinates_staged.read_bytes())
        self.assertIn("Quake4TouchCoordinates.java", cmake)

        before = cmake
        second = self.run_patcher()
        self.assertEqual(0, second.returncode, second.stdout + second.stderr)
        self.assertEqual(before, (self.sdl_root / "CMakeLists.txt").read_text(encoding="utf-8"))

    def test_patcher_fails_closed_when_one_viewport_source_is_missing(self):
        partial = Path(self.temp.name) / "partial-touchcontrols"
        partial.mkdir()
        (partial / "OaginGameViewport.java").write_bytes(
            (TOUCHCONTROLS / "OaginGameViewport.java").read_bytes()
        )

        result = self.run_patcher(partial)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("OaginViewportGeometry.java", result.stdout + result.stderr)
        self.assertNotIn("# OAgin Quake 4:", (self.sdl_root / "CMakeLists.txt").read_text(encoding="utf-8"))

    def test_patcher_rejects_an_ambiguous_sdl3_jar_anchor(self):
        cmake_path = self.sdl_root / "CMakeLists.txt"
        cmake = cmake_path.read_text(encoding="utf-8")
        duplicate = """
      add_jar(SDL3-jar
        SOURCES ${SDL_JAVA_SOURCES}
      )
"""
        cmake_path.write_text(cmake + duplicate, encoding="utf-8")

        result = self.run_patcher()
        self.assertNotEqual(0, result.returncode)
        self.assertIn("expected one add_jar(SDL3-jar command", result.stdout + result.stderr)
        self.assertNotIn("# OAgin Quake 4:", cmake_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
