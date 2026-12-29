import json
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class FteqwAndroidSourcePatchTests(unittest.TestCase):
    def _create_supported_source(self, source: pathlib.Path) -> None:
        (source / "engine/gl").mkdir(parents=True)
        (source / "engine/common").mkdir(parents=True)
        (source / "engine/client").mkdir(parents=True)
        (source / "engine/sw").mkdir(parents=True)
        (source / "CMakeLists.txt").write_text(
            "IF(OpenGL_FOUND)\n\tSET(FTE_LIB_DEFINES ${FTE_LIB_DEFINES};GLQUAKE)\n"
            "ELSE()\n\tSET(FTE_LIB_DEFINES ${FTE_LIB_DEFINES};NO_OPENGL)\nENDIF()\n"
            "FIND_PATH(VULKAN_INCLUDE_DIR vulkan/vulkan.h)\n"
            "IF(VULKAN_INCLUDE_DIR)\n"
            "\tSET(FTE_DEFINES ${FTE_DEFINES};VKQUAKE)\n"
            "ENDIF()\n"
            "IF(ANDROID)\n"
            "\tSET(FTE_DEFINES ${FTE_DEFINES};ANDROID;VKQUAKE;MULTITHREAD)\n"
            "\tSET(FTE_LIBS ${FTE_LIBS} android log EGL ${SYS_LIBS} ${CMAKE_DL_LIBS})\n"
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
        fs_fixture = (
            '\telse if (!Q_strcasecmp(cmd, "bind") || !Q_strcasecmp(cmd, "set") || '
            '!Q_strcasecmp(cmd, "seta") || !Q_strcasecmp(cmd, "alias") || '
            '!Q_strncasecmp(cmd, "+", 1))\n'
            '\t{\n'
            '\t\tZ_StrCat(&man->defaultoverrides, va("%s %s\\n", Cmd_Argv(0), Cmd_Args()));\n'
            '\t}\n'
            '\t\tif (allowreloadconfigs)\n'
            '\t\t{\n'
            '\t\t\tif (reloadconfigs)\n'
            '\t\t\t{\n'
            '\t\t\t\t\tCL_ExecInitialConfigs(man->defaultexec?man->defaultexec:"", vidrestart==2);\n'
            '\t\t\t\t\tvidrestart = false;\n'
            '\t\t\t}\n'
            '\t\t\tif (fs_loadedcommand)\n'
            '\t\t\t{\n'
            '\t\t\t\tCbuf_AddText(fs_loadedcommand, RESTRICT_INSECURE);\n'
            '\t\t\t\tZ_Free(fs_loadedcommand);\n'
            '\t\t\t\tfs_loadedcommand = NULL;\n'
            '\t\t\t}\n'
            '\t\t}\n'
        )
        (source / "engine/common/fs.c").write_text(fs_fixture, encoding="utf-8")
        (source / "engine/client/r_2d.c").write_text(
            "// console size manipulation callbacks\n"
            "void R2D_Console_Resize(void)\n{\n"
            "\tang = (gl_screenangle.value>0?(gl_screenangle.value+45):(gl_screenangle.value-45))/90;\n"
            "}\n",
            encoding="utf-8",
        )
        (source / "engine/gl/gl_draw.c").write_text(
            "void GL_Set2D(void)\n{\n"
            "\textern cvar_t gl_screenangle;\n"
            "\tfloat rad, ang;\n"
            "\tang = (gl_screenangle.value>0?(gl_screenangle.value+45):(gl_screenangle.value-45))/90;\n"
            "}\n",
            encoding="utf-8",
        )
        (source / "engine/gl/gl_rmain.c").write_text(
            "extern cvar_t\tgl_screenangle;\n"
            "void R_SetupGL(void)\n{\n"
            "\t\tnewa[2] = r_refdef.viewangles[2] + gl_screenangle.value;\n"
            "}\n"
            "if (gl_screenangle.value)\n\t\tGL_Set2D (false);\n",
            encoding="utf-8",
        )
        (source / "engine/sw/sw_backend.c").write_text(
            "void SWBE_Set2D(void)\n{\n"
            "\textern cvar_t gl_screenangle;\n"
            "\tfloat ang, rad, w, h;\n"
            "\tang = (gl_screenangle.value>0?(gl_screenangle.value+45):(gl_screenangle.value-45))/90;\n"
            "}\n",
            encoding="utf-8",
        )
        (source / "engine/sw/sw_rast.c").write_text(
            "void SW_R_RenderView(void)\n{\n"
            "\textern cvar_t gl_screenangle;\n"
            "\textern cvar_t gl_mindist;\n"
            "\tnewa[2] = r_refdef.viewangles[2] + gl_screenangle.value;\n"
            "}\n"
            "qboolean SW_SCR_UpdateScreen(void)\n{\n"
            "\textern cvar_t gl_screenangle;\n"
            "\tfloat w = vid.width, h = vid.height;\n"
            "}\n",
            encoding="utf-8",
        )

    def test_patch_is_idempotent_and_updates_android_gl_vulkan_and_manifest_phases(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = pathlib.Path(temporary)
            self._create_supported_source(source)
            patcher = ROOT / "tools/patch_fteqw_android_source.py"
            for _ in range(2):
                result = subprocess.run(
                    ["python3", str(patcher), str(source)],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
            cmake = (source / "CMakeLists.txt").read_text(encoding="utf-8")
            gl = (source / "engine/gl/gl_viddroid.c").read_text(encoding="utf-8")
            fs = (source / "engine/common/fs.c").read_text(encoding="utf-8")
            r2d = (source / "engine/client/r_2d.c").read_text(encoding="utf-8")
            gl_draw = (source / "engine/gl/gl_draw.c").read_text(encoding="utf-8")
            gl_rmain = (source / "engine/gl/gl_rmain.c").read_text(encoding="utf-8")
            sw_backend = (source / "engine/sw/sw_backend.c").read_text(encoding="utf-8")
            sw_rast = (source / "engine/sw/sw_rast.c").read_text(encoding="utf-8")

        self.assertIn("IF(OpenGL_FOUND OR ANDROID)", cmake)
        self.assertIn("NO_GNUTLS", cmake)
        self.assertIn("list(REMOVE_ITEM FTE_DEFINES VKQUAKE)", cmake)
        self.assertIn("SET(FTE_DEFINES ${FTE_DEFINES};VKQUAKE)", cmake)
        self.assertNotIn("SET(FTE_DEFINES ${FTE_DEFINES};ANDROID;VKQUAKE;MULTITHREAD)", cmake)
        self.assertIn("SET(FTE_DEFINES ${FTE_DEFINES};ANDROID;MULTITHREAD)", cmake)
        detection_index = cmake.index("SET(FTE_DEFINES ${FTE_DEFINES};VKQUAKE)")
        removal_index = cmake.index("list(REMOVE_ITEM FTE_DEFINES VKQUAKE)")
        target_index = cmake.index("ADD_LIBRARY(ftedroid MODULE")
        self.assertLess(detection_index, removal_index)
        self.assertLess(removal_index, target_index)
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

        self.assertIn("const char *overridecmd = Cmd_Argv(0);", fs)
        self.assertIn("if (*overridecmd == '+')", fs)
        self.assertIn("overridecmd++;", fs)
        self.assertIn('va("%s %s\\n", overridecmd, Cmd_Args())', fs)
        self.assertNotIn('va("%s %s\\n", Cmd_Argv(0), Cmd_Args())', fs)
        self.assertEqual(fs.count("Cbuf_AddText(man->defaultoverrides, RESTRICT_LOCAL);"), 1)
        config_index = fs.index("CL_ExecInitialConfigs(")
        reload_gate_index = fs.index("if (reloadconfigs)")
        queued_command_index = fs.index("if (fs_loadedcommand)")
        reload_branch_end = fs.rfind("\n\t\t\t}\n", reload_gate_index, queued_command_index)
        override_index = fs.index("Cbuf_AddText(man->defaultoverrides, RESTRICT_LOCAL);")
        execute_index = fs.index("Cbuf_Execute();", override_index)
        self.assertLess(config_index, queued_command_index)
        self.assertLess(reload_gate_index, queued_command_index)
        self.assertGreater(reload_branch_end, reload_gate_index)
        self.assertLess(reload_branch_end, override_index)
        self.assertLess(queued_command_index, override_index)
        self.assertLess(override_index, execute_index)
        self.assertLess(fs.index("if (allowreloadconfigs)"), queued_command_index)
        self.assertIn('Cvar_VariableString("gl_screenangle")', fs)
        self.assertIn('Cvar_VariableString("sys_orientation")', fs)

        # The Android display and EGL Surface are landscape, so all renderer
        # projections and the world camera must ignore a persisted 90-degree CVar.
        self.assertEqual(1, r2d.count("float Oagin_FTE_ScreenAngle(void)"))
        self.assertIn("#if defined(__ANDROID__)", r2d)
        self.assertNotIn("#ifdef ANDROID", r2d)
        self.assertIn("return 0.0f;", r2d)
        self.assertEqual(1, r2d.count("gl_screenangle.value"))
        for source in (gl_draw, gl_rmain, sw_backend, sw_rast):
            with self.subTest(source=source[:60]):
                self.assertIn("Oagin_FTE_ScreenAngle()", source)
                self.assertNotIn("gl_screenangle.value", source)
                self.assertNotIn("extern cvar_t gl_screenangle;", source)
        self.assertEqual(2, gl_rmain.count("Oagin_FTE_ScreenAngle()"))
        self.assertNotIn("extern cvar_t gl_screenangle;", sw_rast)

        # Compile and execute the generated helper with both platform macro sets.
        # The Android NDK defines __ANDROID__, not the bare ANDROID macro.
        compiler = shutil.which("cc")
        self.assertIsNotNone(compiler, "A host C compiler is required for the macro regression test.")
        helper_start = r2d.index("float Oagin_FTE_ScreenAngle(void)")
        helper_end = r2d.index("\n}\n", helper_start) + 3
        helper = r2d[helper_start:helper_end]
        c_source = (
            "#include <stdbool.h>\n"
            "typedef int qboolean;\n"
            "typedef struct { float value; } cvar_t;\n"
            "static cvar_t gl_screenangle = {90.0f};\n"
            "static void Sys_Printf(const char *format, ...) { (void)format; }\n"
            + helper + "\n"
            "int main(void) {\n"
            "  float angle = Oagin_FTE_ScreenAngle();\n"
            "#if defined(__ANDROID__)\n"
            "  return angle == 0.0f ? 0 : 1;\n"
            "#else\n"
            "  return angle == 90.0f ? 0 : 2;\n"
            "#endif\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory() as temporary:
            source_file = pathlib.Path(temporary) / "screen_angle.c"
            source_file.write_text(c_source, encoding="utf-8")
            for label, defines in (("android", ["-D__ANDROID__"]), ("desktop", [])):
                output_file = pathlib.Path(temporary) / f"screen_angle_{label}"
                build = subprocess.run(
                    [compiler, "-std=c11", *defines, str(source_file), "-o", str(output_file)],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(build.returncode, 0, build.stderr)
                result = subprocess.run([str(output_file)], capture_output=True, text=True, check=False)
                self.assertEqual(result.returncode, 0, f"{label} helper returned {result.returncode}: {result.stderr}")

    def test_android_compile_commands_select_gles_and_reject_vulkan(self):
        verifier = ROOT / "tools/verify_fteqw_android_backend.py"
        with tempfile.TemporaryDirectory() as temporary:
            compile_commands = pathlib.Path(temporary) / "compile_commands.json"
            gl_source = str(pathlib.Path(temporary) / "engine/gl/gl_viddroid.c")
            good = [{
                "directory": temporary,
                "file": gl_source,
                "command": "clang -DANDROID -DGLQUAKE -DNO_GNUTLS -c engine/gl/gl_viddroid.c",
            }]
            compile_commands.write_text(json.dumps(good), encoding="utf-8")
            result = subprocess.run(
                ["python3", str(verifier), str(compile_commands)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            bad = [dict(good[0], command=good[0]["command"] + " -DVKQUAKE")]
            compile_commands.write_text(json.dumps(bad), encoding="utf-8")
            result = subprocess.run(
                ["python3", str(verifier), str(compile_commands)],
                capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("VKQUAKE", result.stderr)
    def test_fteqw_verifier_resolves_ndk_readelf_symlinks_and_host_fallback(self):
        verifier = (ROOT / "scripts/verify_fteqw_runtime.sh").read_text(encoding="utf-8")
        self.assertIn(r"\( -type f -o -type l \)", verifier)
        self.assertIn("command -v llvm-readelf || command -v readelf", verifier)
        self.assertIn("checked NDK and PATH", verifier)

    def test_unknown_upstream_layout_fails_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = pathlib.Path(temporary)
            (source / "engine/gl").mkdir(parents=True)
            (source / "engine/common").mkdir(parents=True)
            (source / "engine/client").mkdir(parents=True)
            (source / "engine/sw").mkdir(parents=True)
            for relative in (
                "engine/client/r_2d.c", "engine/gl/gl_draw.c", "engine/gl/gl_rmain.c",
                "engine/sw/sw_backend.c", "engine/sw/sw_rast.c",
            ):
                (source / relative).write_text("/* unknown upstream source */\n", encoding="utf-8")
            (source / "CMakeLists.txt").write_text(
                "cmake_minimum_required(VERSION 3.22)\n", encoding="utf-8"
            )
            (source / "engine/gl/gl_viddroid.c").write_text(
                "/* unknown upstream source */\n", encoding="utf-8"
            )
            (source / "engine/common/fs.c").write_text(
                "/* unknown upstream source */\n", encoding="utf-8"
            )
            result = subprocess.run(
                ["python3", str(ROOT / "tools/patch_fteqw_android_source.py"), str(source)],
                capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("patch anchor not found", result.stderr)


if __name__ == "__main__":
    unittest.main()
