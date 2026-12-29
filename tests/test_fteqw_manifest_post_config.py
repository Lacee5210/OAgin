import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class FteqwPostConfigManifestPatchTests(unittest.TestCase):
    def test_android_source_patch_applies_manifest_overrides_after_user_configs(self):
        patcher = ROOT / "tools/patch_fteqw_android_source.py"
        with tempfile.TemporaryDirectory() as temp:
            source = pathlib.Path(temp)
            (source / "engine/gl").mkdir(parents=True)
            (source / "engine/common").mkdir(parents=True)
            (source / "engine/client").mkdir(parents=True)
            (source / "engine/sw").mkdir(parents=True)

            (source / "CMakeLists.txt").write_text(
                "IF(OpenGL_FOUND)\n"
                "\tSET(FTE_LIB_DEFINES ${FTE_LIB_DEFINES};GLQUAKE)\n"
                "ELSE()\n"
                "\tSET(FTE_LIB_DEFINES ${FTE_LIB_DEFINES};NO_OPENGL)\n"
                "ENDIF()\n"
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
                "\t\t)\n"
                "ENDIF()\n",
                encoding="utf-8",
            )
            (source / "engine/gl/gl_viddroid.c").write_text(
                "ANativeWindow *sys_nativewindow;\n"
                "return VK_Init(info, extnames, VKVID_CreateSurface, NULL);\n"
                "void GLVID_SetCaption(const const char *caption)\n",
                encoding="utf-8",
            )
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

            (source / "engine/common/fs.c").write_text(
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
                '\t\t}\n',
                encoding="utf-8",
            )

            for _ in range(2):
                result = subprocess.run(
                    ["python3", str(patcher), str(source)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)

            fs_source = (source / "engine/common/fs.c").read_text(encoding="utf-8")

        self.assertIn("const char *overridecmd = Cmd_Argv(0);", fs_source)
        self.assertIn("if (*overridecmd == '+')", fs_source)
        self.assertIn("overridecmd++;", fs_source)
        self.assertNotIn(
            'va("%s %s\\n", Cmd_Argv(0), Cmd_Args())',
            fs_source,
        )
        self.assertEqual(
            fs_source.count("Cbuf_AddText(man->defaultoverrides, RESTRICT_LOCAL);"),
            1,
        )
        config_index = fs_source.index("CL_ExecInitialConfigs(")
        reload_gate_index = fs_source.index("if (reloadconfigs)")
        queued_command_index = fs_source.index("if (fs_loadedcommand)")
        reload_branch_end = fs_source.rfind("\n\t\t\t}\n", reload_gate_index, queued_command_index)
        override_index = fs_source.index("Cbuf_AddText(man->defaultoverrides, RESTRICT_LOCAL);")
        execute_index = fs_source.index("Cbuf_Execute();", override_index)
        self.assertLess(config_index, queued_command_index)
        self.assertLess(reload_gate_index, queued_command_index)
        self.assertGreater(reload_branch_end, reload_gate_index)
        self.assertLess(reload_branch_end, override_index)
        self.assertLess(queued_command_index, override_index)
        self.assertLess(override_index, execute_index)
        self.assertLess(fs_source.index("if (allowreloadconfigs)"), queued_command_index)
        self.assertIn('Cvar_VariableString("gl_screenangle")', fs_source)
        self.assertIn('Cvar_VariableString("sys_orientation")', fs_source)

    def test_source_drift_fails_closed_instead_of_silently_skipping_fix(self):
        patcher = ROOT / "tools/patch_fteqw_android_source.py"
        with tempfile.TemporaryDirectory() as temp:
            source = pathlib.Path(temp)
            (source / "engine/gl").mkdir(parents=True)
            (source / "engine/common").mkdir(parents=True)
            (source / "engine/client").mkdir(parents=True)
            (source / "engine/sw").mkdir(parents=True)
            for relative in (
                "engine/client/r_2d.c", "engine/gl/gl_draw.c", "engine/gl/gl_rmain.c",
                "engine/sw/sw_backend.c", "engine/sw/sw_rast.c",
            ):
                (source / relative).write_text("/* unknown upstream source */\n", encoding="utf-8")
            (source / "CMakeLists.txt").write_text("unrecognized cmake source\n", encoding="utf-8")
            (source / "engine/gl/gl_viddroid.c").write_text("", encoding="utf-8")
            (source / "engine/common/fs.c").write_text("", encoding="utf-8")
            result = subprocess.run(
                ["python3", str(patcher), str(source)],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("patch anchor not found", result.stderr)


if __name__ == "__main__":
    unittest.main()
