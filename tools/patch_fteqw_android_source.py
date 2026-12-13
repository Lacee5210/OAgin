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
    if not cmake.is_file() or not android_gl.is_file():
        raise SystemExit("Not a supported FTEQW source tree: missing CMakeLists.txt or engine/gl/gl_viddroid.c")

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

    cmake_text = cmake.read_text(encoding="utf-8")
    gl_text = android_gl.read_text(encoding="utf-8")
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
    print("PASS: FTEQW Android GLES declarations and Vulkan API call patched.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
