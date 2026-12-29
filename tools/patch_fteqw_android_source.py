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
    android_r2d = root / "engine/client/r_2d.c"
    android_gl_draw = root / "engine/gl/gl_draw.c"
    android_gl_rmain = root / "engine/gl/gl_rmain.c"
    android_sw_backend = root / "engine/sw/sw_backend.c"
    android_sw_rast = root / "engine/sw/sw_rast.c"
    required_sources = (
        cmake, android_gl, android_fs, android_r2d, android_gl_draw,
        android_gl_rmain, android_sw_backend, android_sw_rast,
    )
    missing_sources = [str(path.relative_to(root)) for path in required_sources if not path.is_file()]
    if missing_sources:
        raise SystemExit(
            "Not a supported FTEQW source tree: missing " + ", ".join(missing_sources)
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

    # Upstream adds VKQUAKE globally when Vulkan headers are present, and again
    # in its Android branch. The Android Vulkan renderer has priority 3 while
    # GLES2 has priority 2. OAgin's landscape fix is implemented on GLES, so
    # remove VKQUAKE after upstream feature detection to force the patched GLES path.
    replace_once(
        cmake,
        "\tSET(FTE_DEFINES ${FTE_DEFINES};ANDROID;VKQUAKE;MULTITHREAD)\n"
        "\tSET(FTE_LIBS ${FTE_LIBS} android log EGL ${SYS_LIBS} ${CMAKE_DL_LIBS})",
        "\tSET(FTE_DEFINES ${FTE_DEFINES};ANDROID;MULTITHREAD)\n"
        "\tSET(FTE_LIBS ${FTE_LIBS} android log EGL ${SYS_LIBS} ${CMAKE_DL_LIBS})\n"
        "\t# OAgin Android uses EGL/GLES; Vulkan bypasses the patched landscape renderer.\n"
        "\tlist(REMOVE_ITEM FTE_DEFINES VKQUAKE)",
        "select patched GLES backend and disable higher-priority Android Vulkan backend",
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

    # OAgin Android Activities and EGL surfaces are fixed to landscape. FTE's
    # gl_screenangle CVar otherwise rotates BOTH the 2D HUD/console projection
    # and the 3D world camera. A saved game config can change it after the
    # manifest is parsed, so the Android renderer must use one central,
    # compile-time platform policy instead of trusting a user-editable CVar.
    replace_once(
        android_r2d,
        "// console size manipulation callbacks\nvoid R2D_Console_Resize(void)",
        "// OAgin Android uses a landscape-only Activity and EGL Surface. Never rotate\n"
        "// the renderer independently of Android's actual display orientation.\n"
        "float Oagin_FTE_ScreenAngle(void)\n"
        "{\n"
        "#if defined(__ANDROID__)\n"
        "\tstatic qboolean reported;\n"
        "\tif (!reported)\n"
        "\t{\n"
        "\t\tSys_Printf(\"OAgin Android landscape renderer: effective gl_screenangle=0; user CVar is ignored.\\n\");\n"
        "\t\treported = true;\n"
        "\t}\n"
        "\treturn 0.0f;\n"
        "#else\n"
        "\treturn gl_screenangle.value;\n"
        "#endif\n"
        "}\n"
        "\n"
        "// console size manipulation callbacks\n"
        "void R2D_Console_Resize(void)",
        "enforce one Android landscape screen-angle policy in the shared 2D renderer",
    )
    replace_once(
        android_r2d,
        "ang = (gl_screenangle.value>0?(gl_screenangle.value+45):(gl_screenangle.value-45))/90;",
        "ang = (Oagin_FTE_ScreenAngle()>0?(Oagin_FTE_ScreenAngle()+45):(Oagin_FTE_ScreenAngle()-45))/90;",
        "use effective platform screen angle for console geometry",
    )

    replace_once(
        android_gl_draw,
        "\textern cvar_t gl_screenangle;\n\tfloat rad, ang;",
        "\textern float Oagin_FTE_ScreenAngle(void);\n\tfloat rad, ang;",
        "route OpenGL 2D projection through effective screen angle",
    )
    replace_once(
        android_gl_draw,
        "ang = (gl_screenangle.value>0?(gl_screenangle.value+45):(gl_screenangle.value-45))/90;",
        "ang = (Oagin_FTE_ScreenAngle()>0?(Oagin_FTE_ScreenAngle()+45):(Oagin_FTE_ScreenAngle()-45))/90;",
        "force OpenGL 2D projection to Android landscape axes",
    )

    replace_once(
        android_gl_rmain,
        "extern cvar_t\tgl_screenangle;",
        "extern float Oagin_FTE_ScreenAngle(void);",
        "route OpenGL world camera through effective screen angle",
    )
    replace_once(
        android_gl_rmain,
        "newa[2] = r_refdef.viewangles[2] + gl_screenangle.value;",
        "newa[2] = r_refdef.viewangles[2] + Oagin_FTE_ScreenAngle();",
        "force OpenGL 3D world camera to Android landscape axes",
    )
    replace_once(
        android_gl_rmain,
        "if (gl_screenangle.value)\n\t\tGL_Set2D (false);",
        "if (Oagin_FTE_ScreenAngle())\n\t\tGL_Set2D (false);",
        "use effective screen angle for OpenGL HUD refresh",
    )

    replace_once(
        android_sw_backend,
        "\textern cvar_t gl_screenangle;\n\tfloat ang, rad, w, h;",
        "\textern float Oagin_FTE_ScreenAngle(void);\n\tfloat ang, rad, w, h;",
        "route software 2D projection through effective screen angle",
    )
    replace_once(
        android_sw_backend,
        "ang = (gl_screenangle.value>0?(gl_screenangle.value+45):(gl_screenangle.value-45))/90;",
        "ang = (Oagin_FTE_ScreenAngle()>0?(Oagin_FTE_ScreenAngle()+45):(Oagin_FTE_ScreenAngle()-45))/90;",
        "force software 2D projection to Android landscape axes",
    )

    replace_once(
        android_sw_rast,
        "\textern cvar_t gl_screenangle;\n\textern cvar_t gl_mindist;",
        "\textern float Oagin_FTE_ScreenAngle(void);\n\textern cvar_t gl_mindist;",
        "route software world camera through effective screen angle",
    )
    replace_once(
        android_sw_rast,
        "newa[2] = r_refdef.viewangles[2] + gl_screenangle.value;",
        "newa[2] = r_refdef.viewangles[2] + Oagin_FTE_ScreenAngle();",
        "force software 3D world camera to Android landscape axes",
    )
    replace_once(
        android_sw_rast,
        "\textern cvar_t gl_screenangle;\n\tfloat w = vid.width, h = vid.height;",
        "\t// OAgin landscape renderer uses the physical Surface dimensions directly.\\n"
        "\tfloat w = vid.width, h = vid.height;",
        "remove unused direct software renderer CVar dependency",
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
    r2d_text = android_r2d.read_text(encoding="utf-8")
    gl_draw_text = android_gl_draw.read_text(encoding="utf-8")
    gl_rmain_text = android_gl_rmain.read_text(encoding="utf-8")
    sw_backend_text = android_sw_backend.read_text(encoding="utf-8")
    sw_rast_text = android_sw_rast.read_text(encoding="utf-8")
    helper = "float Oagin_FTE_ScreenAngle(void)"
    if r2d_text.count(helper) != 1:
        raise SystemExit("FTEQW Android effective screen-angle helper is missing or duplicated.")
    if "#if defined(__ANDROID__)" not in r2d_text or "return 0.0f;" not in r2d_text:
        raise SystemExit("FTEQW Android effective screen angle is not fixed to zero.")
    if r2d_text.count("gl_screenangle.value") != 1:
        raise SystemExit("FTEQW CVar must only be read by the central non-Android fallback.")
    renderer_sources = {
        "engine/gl/gl_draw.c": gl_draw_text,
        "engine/gl/gl_rmain.c": gl_rmain_text,
        "engine/sw/sw_backend.c": sw_backend_text,
        "engine/sw/sw_rast.c": sw_rast_text,
    }
    for source_name, source_text in renderer_sources.items():
        if "Oagin_FTE_ScreenAngle()" not in source_text:
            raise SystemExit(f"FTEQW renderer does not use the Android screen-angle policy: {source_name}")
        if "gl_screenangle.value" in source_text or "extern cvar_t gl_screenangle;" in source_text:
            raise SystemExit(f"FTEQW renderer still reads the user-controlled screen-angle CVar directly: {source_name}")
    if gl_rmain_text.count("Oagin_FTE_ScreenAngle()") != 2:
        raise SystemExit("FTEQW OpenGL world/HUD paths do not both use the effective screen angle.")
    if "IF(OpenGL_FOUND OR ANDROID)" not in cmake_text:
        raise SystemExit("FTEQW Android GLQUAKE patch did not persist.")
    if "SET(FTE_DEFINES ${FTE_DEFINES};ANDROID;VKQUAKE;MULTITHREAD)" in cmake_text:
        raise SystemExit("FTEQW Android still explicitly enables the Vulkan renderer.")
    if "list(REMOVE_ITEM FTE_DEFINES VKQUAKE)" not in cmake_text:
        raise SystemExit("FTEQW Android Vulkan backend was not disabled.")
    vulkan_detection = cmake_text.find("SET(FTE_DEFINES ${FTE_DEFINES};VKQUAKE)")
    vulkan_removal = cmake_text.find("list(REMOVE_ITEM FTE_DEFINES VKQUAKE)")
    android_target_start = cmake_text.find("ADD_LIBRARY(ftedroid MODULE")
    if min(vulkan_detection, vulkan_removal, android_target_start) < 0 or not (vulkan_detection < vulkan_removal < android_target_start):
        raise SystemExit("FTEQW Android Vulkan removal must follow upstream feature detection and precede the native target.")
    if "SET(FTE_DEFINES ${FTE_DEFINES};ANDROID;MULTITHREAD)" not in cmake_text:
        raise SystemExit("FTEQW Android target is missing its non-Vulkan platform definitions.")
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
    print("PASS: FTEQW Android GLES-only backend, Vulkan disable and post-config manifest overrides verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
