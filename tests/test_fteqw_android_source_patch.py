import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class FteqwAndroidSourcePatchTests(unittest.TestCase):
    def test_patch_is_idempotent_and_updates_android_gl_and_vulkan(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = pathlib.Path(temporary)
            (source / "engine/gl").mkdir(parents=True)
            (source / "CMakeLists.txt").write_text(
                "IF(OpenGL_FOUND)\n\tSET(FTE_LIB_DEFINES ${FTE_LIB_DEFINES};GLQUAKE)\n"
                "ELSE()\n\tSET(FTE_LIB_DEFINES ${FTE_LIB_DEFINES};NO_OPENGL)\nENDIF()\n"
                "IF(ANDROID)\n"
                "\t\tADD_LIBRARY(ftedroid MODULE\n"
                "\t\t\t${FTE_ARCH_FILES}\n"
                "\t\t\t${FTE_COMMON_FILES}\n"
                "\t\t\t${FTE_CLIENT_FILES}\n"
                "\t\t)\nENDIF()\n",
                encoding="utf-8",
            )
            (source / "engine/gl/gl_viddroid.c").write_text(
                "ANativeWindow *sys_nativewindow;\n"
                "return VK_Init(info, extnames, VKVID_CreateSurface, NULL);\n"
                "void GLVID_SetCaption(const const char *caption)\n",
                encoding="utf-8",
            )
            patcher = ROOT / "tools/patch_fteqw_android_source.py"
            for _ in range(2):
                result = subprocess.run(
                    ["python3", str(patcher), str(source)],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
            cmake = (source / "CMakeLists.txt").read_text(encoding="utf-8")
            gl = (source / "engine/gl/gl_viddroid.c").read_text(encoding="utf-8")
            self.assertIn("IF(OpenGL_FOUND OR ANDROID)", cmake)
            self.assertIn("NO_GNUTLS", cmake)
            android_target = cmake.split("ADD_LIBRARY(ftedroid MODULE", 1)[1].split(")", 1)[0]
            self.assertIn("${FTE_SERVER_FILES}", android_target)
            self.assertIn("return VK_Init(info, extnames, 1, VKVID_CreateSurface, NULL);", gl)
            declarations = [
                line.strip() for line in gl.splitlines()
                if line.strip().endswith("ANativeWindow *sys_nativewindow;")
            ]
            self.assertEqual(declarations, ["extern ANativeWindow *sys_nativewindow;"])
            self.assertIn("void GLVID_SetCaption(const char *caption)", gl)
            self.assertNotIn("return VK_Init(info, extnames, VKVID_CreateSurface, NULL);", gl)


    def test_fteqw_verifier_resolves_ndk_readelf_symlinks_and_host_fallback(self):
        verifier = (ROOT / "scripts/verify_fteqw_runtime.sh").read_text(encoding="utf-8")
        self.assertIn(r"\\( -type f -o -type l \\)", verifier)
        self.assertIn("command -v llvm-readelf || command -v readelf", verifier)
        self.assertIn("checked NDK and PATH", verifier)

    def test_unknown_upstream_layout_fails_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = pathlib.Path(temporary)
            (source / "engine/gl").mkdir(parents=True)
            (source / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.22)\n", encoding="utf-8")
            (source / "engine/gl/gl_viddroid.c").write_text("/* unknown upstream source */\n", encoding="utf-8")
            result = subprocess.run(
                ["python3", str(ROOT / "tools/patch_fteqw_android_source.py"), str(source)],
                capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("patch anchor not found", result.stderr)


if __name__ == "__main__":
    unittest.main()
