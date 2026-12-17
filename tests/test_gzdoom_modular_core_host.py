from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCHER = ROOT / "scripts" / "patch_gzdoom_engine_core_host.py"
BRIDGE = ROOT / "gzdoom-runtime/src/main/java/com/oagin/gzdoom/runtime/OAginEngineCoreBridge.java"
IMPORTER = ROOT / "scripts/import_gzdoom_runtime.sh"


class GzdoomModularCoreHostTests(unittest.TestCase):
    def run_patcher(self, path):
        return subprocess.run(
            [sys.executable, str(PATCHER), str(path)],
            check=False,
            text=True,
            capture_output=True,
        )

    def test_patcher_adds_core_load_and_main_library_overrides_idempotently(self):
        source = """package com.msa.freedoom

import android.os.Bundle
import org.libsdl.app2012.SDLActivity

class Game : SDLActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
    }
}
"""
        with tempfile.TemporaryDirectory() as temporary:
            game = Path(temporary) / "Game.kt"
            game.write_text(source, encoding="utf-8")

            first = self.run_patcher(game)
            self.assertEqual(0, first.returncode, first.stderr)
            patched_once = game.read_text(encoding="utf-8")
            self.assertIn("import com.oagin.gzdoom.runtime.OAginEngineCoreBridge", patched_once)
            self.assertIn("override fun loadLibraries()", patched_once)
            self.assertIn("OAginEngineCoreBridge.loadInstalledCoreLibraries(this)", patched_once)
            self.assertIn("override fun getMainSharedObject(): String", patched_once)
            self.assertIn("OAginEngineCoreBridge.mainSharedObject(this)", patched_once)

            second = self.run_patcher(game)
            self.assertEqual(0, second.returncode, second.stderr)
            patched_twice = game.read_text(encoding="utf-8")
            self.assertEqual(patched_once, patched_twice)
            self.assertEqual(1, patched_twice.count("// OAGIN_ENGINE_CORE_HOST_V1"))

    def test_patcher_fails_closed_when_upstream_activity_contract_changes(self):
        with tempfile.TemporaryDirectory() as temporary:
            game = Path(temporary) / "Game.kt"
            game.write_text(
                "package com.msa.freedoom\nclass Game : SomeOtherActivity()\n",
                encoding="utf-8",
            )
            result = self.run_patcher(game)
            self.assertNotEqual(0, result.returncode)
            self.assertIn("unexpected upstream Game.kt class declaration", result.stderr)

    def test_core_bridge_revalidates_private_core_before_mapping_any_library(self):
        source = BRIDGE.read_text(encoding="utf-8")
        self.assertIn('new File(context.getFilesDir(), "oagin/engine-cores")', source)
        self.assertIn("active-core.json", source)
        self.assertIn("nativeBuildCompleted", source)
        self.assertIn("native16kAligned", source)
        self.assertIn("commercialGameDataBundled", source)
        self.assertIn("sha256(library.file)", source)
        self.assertIn("verifyArm64Elf(library.file)", source)
        self.assertIn("System.load(library.file.getAbsolutePath())", source)
        self.assertIn('"libuzdoom.so".equals(library.name)', source)

        preflight = source.split("// Complete every path, hash and ELF check", 1)[1]
        first_mapping = preflight.index("System.load(library.file.getAbsolutePath())")
        last_preflight = preflight.index("verifyLibrary(core.payloadDirectory, library)")
        self.assertLess(last_preflight, first_mapping)

    def test_clean_import_runs_the_core_host_patch_before_sdl_package_relocation(self):
        source = IMPORTER.read_text(encoding="utf-8")
        patch = source.index('python3 "$ROOT/scripts/patch_gzdoom_engine_core_host.py" "$GAME_KT"')
        relocate = source.index('python3 "$ROOT/tools/relocate_sdl_java_package.py"')
        self.assertLess(patch, relocate)


if __name__ == "__main__":
    unittest.main()
