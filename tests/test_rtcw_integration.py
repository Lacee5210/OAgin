from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class RtcwIntegrationToolTests(unittest.TestCase):
    def test_android_source_patch_is_idempotent_and_private(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "iortcw"
            vm = source / "SP/code/qcommon/vm.c"
            sys_main = source / "SP/code/sys/sys_main.c"
            vm.parent.mkdir(parents=True)
            sys_main.parent.mkdir(parents=True)
            vm.write_text('void VM_Create(void) { Com_sprintf(filename, sizeof(filename), "lib%s.so", module); }\n', encoding="utf-8")
            sys_main.write_text('void init(void) { const char *dir = SDL_AndroidGetExternalStoragePath( ); }\n', encoding="utf-8")
            patcher = ROOT / "tools/patch_rtcw_android.py"
            for _ in range(2):
                subprocess.run([sys.executable, str(patcher), "--source", str(source)], check=True)
            vm_text = vm.read_text(encoding="utf-8")
            main_text = sys_main.read_text(encoding="utf-8")
            for name in ("libRTCWCG.so", "libRTCWQG.so", "libRTCWUI.so"):
                self.assertIn(name, vm_text)
            self.assertEqual(vm_text.count("OAGIN_RTCW_ANDROID_GAME_MODULE_SONAMES"), 1)
            self.assertIn("SDL_AndroidGetInternalStoragePath( )", main_text)
            self.assertNotIn("SDL_AndroidGetExternalStoragePath", main_text)
            self.assertEqual(main_text.count("OAGIN_RTCW_ANDROID_PRIVATE_STORAGE"), 1)

    def test_sdl_java_import_relocates_every_bridge_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "upstream"
            destination = root / "generated/com/oagin/rtcw/sdl"
            source.mkdir(parents=True)
            required = {"SDL.java", "SDLActivity.java", "SDLAudioManager.java", "SDLControllerManager.java", "SDLSurface.java"}
            for name in required:
                body = "package org.libsdl.app;\n"
                if name == "SDLActivity.java":
                    body += "public class SDLActivity { nativeSetenv(); onNativeMouse(); getLibraries(); getMainSharedObject(); }\n"
                else:
                    body += "public class " + name[:-5] + " {}\n"
                (source / name).write_text(body, encoding="utf-8")
            (source / "PakCheckActivity.java").write_text("package org.libsdl.app; public class PakCheckActivity {}", encoding="utf-8")
            importer = ROOT / "tools/import_rtcw_sdl_java.py"
            subprocess.run([sys.executable, str(importer), "--source", str(source), "--destination", str(destination)], check=True)
            self.assertTrue((destination / "SDLActivity.java").is_file())
            self.assertFalse((destination / "PakCheckActivity.java").exists())
            for file in destination.glob("*.java"):
                text = file.read_text(encoding="utf-8")
                self.assertIn("package com.oagin.rtcw.sdl;", text)
                self.assertNotIn("org.libsdl.app", text)

    def test_cmake_and_runtime_are_engine_isolated(self) -> None:
        cmake = (ROOT / "rtcw-runtime/src/main/jni/CMakeLists.txt").read_text(encoding="utf-8")
        manifest = json.loads((ROOT / "rtcw-runtime/src/main/assets/rtcw/oagin-rtcw-runtime.json").read_text(encoding="utf-8"))
        builder = (ROOT / "scripts/build_rtcw_android_arm64.sh").read_text(encoding="utf-8")
        self.assertIn("libRTCWMain.so", cmake)
        self.assertIn("libRTCWCG.so", cmake)
        self.assertIn("libRTCWQG.so", cmake)
        self.assertIn("libRTCWUI.so", cmake)
        self.assertIn("-Wl,-z,max-page-size=16384", cmake)
        self.assertEqual(manifest["commercialGameDataBundled"], False)
        self.assertEqual(manifest["nativeBuildCompleted"], False)
        self.assertIn(".cache/rtcw-build/arm64-v8a", builder)
        self.assertIn("scripts/bootstrap_rtcw_android_dependencies.sh", builder)
        bootstrap = (ROOT / "scripts/bootstrap_rtcw_android_dependencies.sh").read_text(encoding="utf-8")
        manifest_line = next(line for line in bootstrap.splitlines() if "manifest_path.write_text" in line)
        self.assertIn("+ '" + chr(92) + "n'", manifest_line)
        self.assertNotIn("+ '" + chr(92) * 2 + "n'", manifest_line)
        self.assertNotIn("build_one_android_arm64.sh all-pending", builder)

    def test_android_shell_scripts_have_valid_syntax(self) -> None:
        for relative in ("scripts/bootstrap_rtcw_android_dependencies.sh", "scripts/build_rtcw_android_arm64.sh"):
            subprocess.run(["bash", "-n", str(ROOT / relative)], check=True)


if __name__ == "__main__":
    unittest.main()
