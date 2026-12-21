#!/usr/bin/env python3
"""Apply fail-closed Android build compatibility fixes to the pinned FTEQW tree.

The retained upstream archive is never modified. The patch is applied only to the
temporary extracted build tree and is idempotent.
"""
from __future__ import annotations

import argparse
from pathlib import Path


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if new in text:
        return
    if old not in text:
        raise SystemExit(f"FTEQW Android patch anchor not found ({label}): {path}")
    if text.count(old) != 1:
        raise SystemExit(f"FTEQW Android patch anchor is not unique ({label}): {path}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    root = parser.parse_args().source.resolve()
    cmake = root / "CMakeLists.txt"
    android_gl = root / "engine/gl/gl_viddroid.c"
    android_fs = root / "engine/common/fs.c"
    if not cmake.is_file() or not android_gl.is_file() or not android_fs.is_file():
        raise SystemExit(
            "Not a supported FTEQW source tree: missing CMakeLists.txt, "
            "engine/gl/gl_viddroid.c or engine/common/fs.c"
        )

    # Android has GLES headers and a native GLES context, but no desktop OpenGL
    # package for FindOpenGL. Still define GLQUAKE so glquake.h includes GLES
    # declarations and exposes GL_Init/GL_ForgetPointers.
    replace_once(
        cmake,
        "IF(OpenGL_FOUND)\n\tSET(FTE_LIB_DEFINES ${FTE_LIB_DEFINES};GLQUAKE)",
        "IF(OpenGL_FOUND OR ANDROID)\n\tSET(FTE_LIB_DEFINES ${FTE_LIB_DEFINES};GLQUAKE)\nIF(ANDROID)\n\tSET(FTE_LIB_DEFINES ${FTE_LIB_DEFINES};NO_GNUTLS)\nENDIF()",
        "enable GLQUAKE for Android GLES",
    )

    # The upstream desktop fteqw target links both client and server sources.
    # Android ftedroid omitted FTE_SERVER_FILES, leaving local-server symbols unresolved.
    replace_once(
        cmake,
        "\t\tADD_LIBRARY(ftedroid MODULE\n\t\t\t${FTE_ARCH_FILES}\n\t\t\t${FTE_COMMON_FILES}\n\t\t\t${FTE_CLIENT_FILES}\n\t\t)",
        "\t\tADD_LIBRARY(ftedroid MODULE\n\t\t\t${FTE_ARCH_FILES}\n\t\t\t${FTE_COMMON_FILES}\n\t\t\t${FTE_CLIENT_FILES}\n\t\t\t${FTE_SERVER_FILES}\n\t\t)",
        "include integrated FTEQW server sources in Android shared engine",
    )

    # Current vkrenderer.h requires an explicit count of system instance
    # extensions. FTEQW's Android surface creates exactly one extension.
    replace_once(
        android_gl,
        "return VK_Init(info, extnames, VKVID_CreateSurface, NULL);",
        "return VK_Init(info, extnames, 1, VKVID_CreateSurface, NULL);",
        "pass Android Vulkan system extension count",
    )
    # sys_droid.c owns this ANativeWindow global and updates/acquires/releases it
    # as Java surfaces change. gl_viddroid.c must only consume that shared symbol.
    replace_once(
        android_gl,
        "ANativeWindow *sys_nativewindow;",
        "extern ANativeWindow *sys_nativewindow;",
        "avoid duplicate Android native-window global definition",
    )
    replace_once(
        android_gl,
        "void GLVID_SetCaption(const const char *caption)",
        "void GLVID_SetCaption(const char *caption)",
        "remove duplicate const qualifier",
    )

    # FTE stores post-config manifest commands in defaultoverrides. Keep the
    # command itself free of the leading '+' marker: FS_Manifest_Print adds that
    # phase marker back when serializing the manifest. This mirrors defaultexec,
    # whose parser strips its leading '-' marker.
    replace_once(
        android_fs,
        '\telse if (!Q_strcasecmp(cmd, "bind") || !Q_strcasecmp(cmd, "set") || !Q_strcasecmp(cmd, "seta") || !Q_strcasecmp(cmd, "alias") || !Q_strncasecmp(cmd, "+", 1))\n'
        '\t{\n'
        '\t\tZ_StrCat(&man->defaultoverrides, va("%s %s\\n", Cmd_Argv(0), Cmd_Args()));\n'
        '\t}',
        '\telse if (!Q_strcasecmp(cmd, "bind") || !Q_strcasecmp(cmd, "set") || !Q_strcasecmp(cmd, "seta") || !Q_strcasecmp(cmd, "alias") || !Q_strncasecmp(cmd, "+", 1))\n'
        '\t{\n'
        '\t\tconst char *overridecmd = Cmd_Argv(0);\n'
        '\t\tif (*overridecmd == \'+\')\n'
        '\t\t\toverridecmd++;\n'
        '\t\tZ_StrCat(&man->defaultoverrides, va("%s %s\\n", overridecmd, Cmd_Args()));\n'
        '\t}',
        "store post-config manifest command without its '+' phase marker",
    )

    # FTE reloads user configs only when reloadconfigs is true. Manifest
    # post-config directives must also run when switching between profiles that
    # reuse the same config search paths. Apply them after config loading and any
    # queued fs_loadedcommand, before FS_ChangeGame returns to the renderer.
    replace_once(
        android_fs,
        '\t\t\tif (fs_loadedcommand)\n'
        '\t\t\t{\n'
        '\t\t\t\tCbuf_AddText(fs_loadedcommand, RESTRICT_INSECURE);\n'
        '\t\t\t\tZ_Free(fs_loadedcommand);\n'
        '\t\t\t\tfs_loadedcommand = NULL;\n'
        '\t\t\t}',
        '\t\t\tif (fs_loadedcommand)\n'
        '\t\t\t{\n'
        '\t\t\t\tCbuf_AddText(fs_loadedcommand, RESTRICT_INSECURE);\n'
        '\t\t\t\tZ_Free(fs_loadedcommand);\n'
        '\t\t\t\tfs_loadedcommand = NULL;\n'
        '\t\t\t}\n'
        '\n'
        '\t\t\t// Run manifest post-config directives even when config paths did not change.\n'
        '\t\t\tif (man->defaultoverrides && *man->defaultoverrides)\n'
        '\t\t\t{\n'
        '\t\t\t\tCbuf_AddText(man->defaultoverrides, RESTRICT_LOCAL);\n'
        '\t\t\t\tCbuf_Execute();\n'
        '\t\t\t\tCon_Printf("OAgin FTE post-config overrides: gl_screenangle=%s sys_orientation=%s\\n",\n'
        '\t\t\t\t\tCvar_VariableString("gl_screenangle"), Cvar_VariableString("sys_orientation"));\n'
        '\t\t\t}',
        "execute post-config manifest overrides after every allowed config/profile reload",
    )

    cmake_text = cmake.read_text(encoding="utf-8")
    gl_text = android_gl.read_text(encoding="utf-8")
    fs_text = android_fs.read_text(encoding="utf-8")
    if "IF(OpenGL_FOUND OR ANDROID)" not in cmake_text:
        raise SystemExit("FTEQW Android GLQUAKE patch did not persist.")
    if "SET(FTE_LIB_DEFINES ${FTE_LIB_DEFINES};NO_GNUTLS)" not in cmake_text:
        raise SystemExit("FTEQW Android NO_GNUTLS definition is missing.")
    android_target = cmake_text.split("ADD_LIBRARY(ftedroid MODULE", 1)[1].split(")", 1)[0]
    if "${FTE_SERVER_FILES}" not in android_target:
        raise SystemExit("FTEQW Android target still omits FTE_SERVER_FILES.")
    if "return VK_Init(info, extnames, 1, VKVID_CreateSurface, NULL);" not in gl_text:
        raise SystemExit("FTEQW Android Vulkan extension-count patch did not persist.")
    window_declarations = [
        line.strip() for line in gl_text.splitlines()
        if line.strip().endswith("ANativeWindow *sys_nativewindow;")
    ]
    if window_declarations != ["extern ANativeWindow *sys_nativewindow;"]:
        raise SystemExit("FTEQW Android renderer must contain exactly one extern sys_nativewindow declaration.")
    if "return VK_Init(info, extnames, VKVID_CreateSurface, NULL);" in gl_text:
        raise SystemExit("Old FTEQW Android Vulkan initializer remains.")
    if "if (*overridecmd == '+')" not in fs_text or "overridecmd++;" not in fs_text:
        raise SystemExit("FTEQW manifest parser still retains the leading '+' phase marker.")
    if fs_text.count("Cbuf_AddText(man->defaultoverrides, RESTRICT_LOCAL);") != 1:
        raise SystemExit("FTEQW post-config manifest overrides are missing or duplicated.")
    config_exec = fs_text.index('CL_ExecInitialConfigs(man->defaultexec?man->defaultexec:"", vidrestart==2);')
    queued_command = fs_text.index("if (fs_loadedcommand)", config_exec)
    override_exec = fs_text.index("Cbuf_AddText(man->defaultoverrides, RESTRICT_LOCAL);")
    execute_index = fs_text.index("Cbuf_Execute();", override_exec)
    diagnostic_index = fs_text.index('Cvar_VariableString("gl_screenangle")', execute_index)
    if not (config_exec < queued_command < override_exec < execute_index < diagnostic_index):
        raise SystemExit("FTEQW post-config overrides are not executed after config and queued startup commands.")
    allow_reload = fs_text.rfind("if (allowreloadconfigs)", 0, queued_command)
    reload_configs = fs_text.find("if (reloadconfigs)", allow_reload, queued_command)
    reload_branch_end = fs_text.rfind("\n\t\t\t}\n", reload_configs, queued_command)
    if allow_reload < 0 or reload_configs < 0 or reload_branch_end < 0:
        raise SystemExit("FTEQW post-config override block is not inside the allowed manifest reload path.")
    if reload_branch_end >= override_exec:
        raise SystemExit("FTEQW post-config overrides still depend on the reloadconfigs branch.")
    if 'Con_Printf("OAgin FTE post-config overrides:' not in fs_text:
        raise SystemExit("FTEQW renderer orientation diagnostic is missing.")
    print("PASS: FTEQW Android GLES/Vulkan patches and post-config manifest overrides verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
