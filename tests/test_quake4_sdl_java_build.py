from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Quake4SdlJavaBuildPatchTests(unittest.TestCase):
    def test_sdl_java_jar_patch_compiles_diagnostics_without_extending_sdl_sources(self):
        path = ROOT / "tools/patch_quake4_sdl_viewport_java_build.py"
        spec = importlib.util.spec_from_file_location("oagin_quake4_sdl_java_build", path)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        cmake = (
            "add_jar(SDL3-jar\n  SOURCES "
            + "$" + "{SDL_JAVA_SOURCES}"
            + "\n  OUTPUT_DIR ignored\n)\n"
        )
        patched = module._patch_cmake(cmake)
        self.assertIn("OAGIN_QUAKE4_ANDROID_JAVA_SOURCES", patched)
        self.assertIn("oagin-touchcontrols/OaginGameViewport.java", patched)
        self.assertIn("oagin-touchcontrols/OaginViewportGeometry.java", patched)
        self.assertIn("oagin-quake4/Quake4ProcessDiagnostics.java", patched)
        self.assertIn("SOURCES " + "$" + "{SDL_JAVA_SOURCES} " + "$" + "{OAGIN_QUAKE4_ANDROID_JAVA_SOURCES}", patched)
        self.assertNotIn("list(APPEND SDL_JAVA_SOURCES", patched)
        self.assertEqual(module._patch_cmake(patched), patched)


if __name__ == "__main__":
    unittest.main()
