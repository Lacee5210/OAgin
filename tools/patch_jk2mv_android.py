#!/usr/bin/env python3
"""Idempotently adapt the pinned JK2MV client and menu module for OAgin Android."""
import argparse
import pathlib
import re


def replace_once(path, old, new, marker):
    text = path.read_text(encoding="utf-8")
    if marker in text:
        return
    if old not in text:
        raise RuntimeError(f"{path}: upstream anchor changed for {marker}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=pathlib.Path)
    source = parser.parse_args().source.resolve()
    root = source / "CMakeLists.txt"
    client = source / "src/CMakeLists.txt"
    platform = source / "src/sys/sys_unix.cpp"
    entry = source / "src/sys/sys_main.cpp"
    glheader = source / "src/renderer/qgl.h"
    snd_local = source / "src/client/snd_local.h"
    mvsdk_root = source / "src/mvsdk/CMakeLists.txt"
    mvsdk_game = source / "src/mvsdk/code/game/CMakeLists.txt"
    mvsdk_cgame = source / "src/mvsdk/code/cgame/CMakeLists.txt"
    mvsdk_ui = source / "src/mvsdk/code/ui/CMakeLists.txt"
    required = [root, client, platform, entry, glheader, snd_local, mvsdk_root,
                mvsdk_game, mvsdk_cgame, mvsdk_ui]
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        raise SystemExit("JK2MV checkout or pinned MVSdk submodule incomplete: " + ", ".join(missing))

    # JK2MV is embedded as a CMake subproject below OpenJK. Keep its own root
    # stable; CMAKE_SOURCE_DIR otherwise points at OpenJK's top-level folder.
    root_text = root.read_text(encoding="utf-8")
    if "set(JK2MV_ROOT" not in root_text:
        anchor = "cmake_minimum_required(VERSION 3.1...3.31)\n"
        if anchor not in root_text:
            raise RuntimeError("JK2MV top-level CMake minimum-version anchor changed")
        root_text = root_text.replace(anchor, anchor + 'set(JK2MV_ROOT "${CMAKE_CURRENT_SOURCE_DIR}")\n', 1)
        root.write_text(root_text, encoding="utf-8")
    for cmake_file in source.rglob("CMakeLists.txt"):
        try:
            current = cmake_file.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            continue
        updated = current.replace("${CMAKE_SOURCE_DIR}", "${JK2MV_ROOT}")
        if updated != current:
            cmake_file.write_text(updated, encoding="utf-8")

    replace_once(root,
        'option(BuildMVSDK "Whether to build and integrate the mvsdk modules" ON)\n',
        '''option(BuildMVSDK "Whether to build and integrate the mvsdk modules" ON)

# OAGIN_ANDROID_JK2MV_OPTIONS
if(ANDROID)
  set(BuildPortableVersion ON CACHE BOOL "" FORCE)
  set(BuildMVMP ON CACHE BOOL "" FORCE)
  # This is the Android multiplayer client runtime. Do not build a detached
  # dedicated server binary into the phone APK.
  set(BuildMVDED OFF CACHE BOOL "" FORCE)
  set(BuildMVSDK ON CACHE BOOL "" FORCE)
  set(UseInternalSDL2 OFF CACHE BOOL "" FORCE)
  set(UseInternalOpenAL OFF CACHE BOOL "" FORCE)
  set(UseInternalPNG OFF CACHE BOOL "" FORCE)
  set(UseInternalJPEG OFF CACHE BOOL "" FORCE)
  set(UseInternalZLIB OFF CACHE BOOL "" FORCE)
  set(UseInternalMiniZip OFF CACHE BOOL "" FORCE)
endif()
''', "OAGIN_ANDROID_JK2MV_OPTIONS")

    text = root.read_text(encoding="utf-8")
    if "OAGIN_ANDROID_JK2MV_LIBRARIES" not in text:
        pattern = re.compile(r"# Libraries\nif\(UseInternalZLIB\).*?add_subdirectory\(libs/mongoose\)\n", re.S)
        replacement = '''# OAGIN_ANDROID_JK2MV_LIBRARIES
if(ANDROID)
  # Reuse the already-configured OpenJK static dependency targets.
  set(ZLIB_FOUND TRUE)
  set(ZLIB_LIBRARIES bundled_zlib)
  set(ZLIB_INCLUDE_DIRS "${OAGIN_OPENJK_SOURCE_DIR}/lib/zlib/include")
  set(MINIZIP_FOUND TRUE)
  set(MINIZIP_LIBRARIES bundled_minizip)
  set(MINIZIP_INCLUDE_DIRS "${OAGIN_OPENJK_SOURCE_DIR}/lib/minizip/include" "${OAGIN_OPENJK_SOURCE_DIR}/lib/minizip/include/minizip")
  set(JPEG_FOUND TRUE)
  set(JPEG_LIBRARIES bundled_libjpeg)
  set(JPEG_INCLUDE_DIR "${OAGIN_OPENJK_SOURCE_DIR}/lib/jpeg-9a/include")
  set(PNG_FOUND TRUE)
  set(PNG_LIBRARIES bundled_libpng)
  set(PNG_INCLUDE_DIRS "${OAGIN_OPENJK_SOURCE_DIR}/lib/libpng/include")
  set(GlobalDefines ${GlobalDefines} "INTERNAL_ZLIB" "INTERNAL_MINIZIP" "INTERNAL_JPEG" "INTERNAL_PNG")
  include_directories(
    "${OAGIN_OPENJK_SOURCE_DIR}/lib/zlib/include"
    "${OAGIN_OPENJK_SOURCE_DIR}/lib/minizip/include"
    "${OAGIN_OPENJK_SOURCE_DIR}/lib/minizip/include/minizip"
    "${OAGIN_OPENJK_SOURCE_DIR}/lib/jpeg-9a/include"
    "${OAGIN_OPENJK_SOURCE_DIR}/lib/libpng/include")
else()
  # Libraries
  if(UseInternalZLIB)
    set(GlobalDefines ${GlobalDefines} "INTERNAL_ZLIB")
    add_subdirectory(libs/zlib)
  else()
    find_package(ZLIB)
    if(NOT ZLIB_FOUND)
      message(FATAL_ERROR "zlib dev files not found!")
    endif()
  endif()
  if(UseInternalMiniZip)
    set(GlobalDefines ${GlobalDefines} "INTERNAL_MINIZIP")
    add_subdirectory(libs/minizip)
  else()
    find_package(MiniZip)
    if(NOT MINIZIP_FOUND)
      message(FATAL_ERROR "minizip dev files not found!")
    endif()
  endif()
  if(BuildMVMP)
    if(UseInternalJPEG)
      set(GlobalDefines ${GlobalDefines} "INTERNAL_JPEG")
      add_subdirectory(libs/jpeg-9a)
    else()
      find_package(JPEG)
      if(NOT JPEG_FOUND)
        message(FATAL_ERROR "libjpeg dev files not found!")
      endif()
    endif()
    if(UseInternalPNG)
      set(GlobalDefines ${GlobalDefines} "INTERNAL_PNG")
      add_subdirectory(libs/libpng)
    else()
      find_package(PNG)
      if(NOT PNG_FOUND)
        message(FATAL_ERROR "libpng dev files not found!")
      endif()
    endif()
  endif()
endif()
add_subdirectory(libs/mongoose)
'''
        text, count = pattern.subn(replacement, text, count=1)
        if count != 1:
            raise RuntimeError("JK2MV dependency section changed; refusing unsafe Android patch")
        root.write_text(text, encoding="utf-8")

    root_text = root.read_text(encoding="utf-8-sig")
    if "OAGIN_ANDROID_JK2MV_MENU_NAME" not in root_text:
        menu_anchor = 'set(MVMENU "jk2mvmenu_${Architecture}")'
        if menu_anchor not in root_text:
            raise RuntimeError(f"{root}: upstream JK2MV menu target anchor changed")
        menu_block = """# OAGIN_ANDROID_JK2MV_MENU_NAME
if(ANDROID)
  set(MVMENU "jk2mvmenu")
else()
  set(MVMENU "jk2mvmenu_${Architecture}")
endif()"""
        root_text = root_text.replace(menu_anchor, menu_block, 1)
        root.write_text(root_text, encoding="utf-8")
    replace_once(root, "# Compiler defines / settings\n",
        '''# OAGIN_ANDROID_JK2MV_LINK_FLAGS
if(ANDROID)
  set(CMAKE_POSITION_INDEPENDENT_CODE ON)
  set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/oagin-native-libs")
  set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/oagin-native-libs")
  set(CMAKE_SHARED_LINKER_FLAGS "${CMAKE_SHARED_LINKER_FLAGS} -Wl,-z,max-page-size=16384")
endif()

# Compiler defines / settings
''', "OAGIN_ANDROID_JK2MV_LINK_FLAGS")

    replace_once(client,
        '''\t# OpenGL
\tset(OpenGL_GL_PREFERENCE GLVND)
\tfind_package(OpenGL)
\tif(NOT OPENGL_FOUND)
\t\tmessage(FATAL_ERROR "OpenGL dev files not found!")
\tendif()
\tset(MVMPIncludeDirs ${MVMPIncludeDirs} ${OPENGL_INCLUDE_DIR})
\tset(MVMPLibraries ${MVMPLibraries} ${OPENGL_LIBRARIES})
''',
        '''\t# OAGIN_ANDROID_JK2MV_GLES
\tif(ANDROID)
\t\tif(NOT TARGET GL OR NOT TARGET SDL2)
\t\t\tmessage(FATAL_ERROR "OpenJK GL4ES and SDL2 targets must be configured first.")
\t\tendif()
\t\tset(MVMPIncludeDirs ${MVMPIncludeDirs} "${OAGIN_GL4ES_SOURCE_DIR}/include" "${OAGIN_SDL2_SOURCE_DIR}/include")
\t\tset(MVMPLibraries ${MVMPLibraries} GL SDL2 GLESv1_CM GLESv2 EGL android log dl m)
\telse()
\t\tset(OpenGL_GL_PREFERENCE GLVND)
\t\tfind_package(OpenGL)
\t\tif(NOT OPENGL_FOUND)
\t\t\tmessage(FATAL_ERROR "OpenGL dev files not found!")
\t\tendif()
\t\tset(MVMPIncludeDirs ${MVMPIncludeDirs} ${OPENGL_INCLUDE_DIR})
\t\tset(MVMPLibraries ${MVMPLibraries} ${OPENGL_LIBRARIES})
\tendif()
''', "OAGIN_ANDROID_JK2MV_GLES")

    replace_once(client,
        '''\tif(UseInternalOpenAL)
\t\t# OpenAL
\t\tset(MVMPLibraries ${MVMPLibraries}
\t\t\t${LIBDir}/OpenAL/lib/${Architecture}/OpenAL32.lib
\t\t)
\t\t
\t\tset(MVMPIncludeDirs ${MVMPIncludeDirs} "${LIBDir}/OpenAL/include")
\telse()
\t\t# OpenAL
\t\tfind_package(OpenAL)
\t\tif(NOT OPENAL_FOUND)
\t\t\tmessage(FATAL_ERROR "OpenAL dev files not found!")
\t\tendif()
\t\tset(MVMPIncludeDirs ${MVMPIncludeDirs} ${OPENAL_INCLUDE_DIR})
\t\tset(MVMPLibraries ${MVMPLibraries} ${OPENAL_LIBRARY})
\tendif()
''',
        '''\t# OAGIN_ANDROID_JK2MV_SDL2_DEPENDENCY_AUDIO
\tif(NOT ANDROID)
\t\tif(UseInternalOpenAL)
\t\t\tset(MVMPLibraries ${MVMPLibraries} ${LIBDir}/OpenAL/lib/${Architecture}/OpenAL32.lib)
\t\t\tset(MVMPIncludeDirs ${MVMPIncludeDirs} "${LIBDir}/OpenAL/include")
\t\telse()
\t\t\tfind_package(OpenAL)
\t\t\tif(NOT OPENAL_FOUND)
\t\t\t\tmessage(FATAL_ERROR "OpenAL dev files not found!")
\t\t\tendif()
\t\t\tset(MVMPIncludeDirs ${MVMPIncludeDirs} ${OPENAL_INCLUDE_DIR})
\t\t\tset(MVMPLibraries ${MVMPLibraries} ${OPENAL_LIBRARY})
\t\tendif()
\tendif()
''', "OAGIN_ANDROID_JK2MV_SDL2_DEPENDENCY_AUDIO")

    replace_once(client,
        '''\t# SDL2
\tif(UseInternalSDL2)
\t\tset(MVMPLibraries ${MVMPLibraries}
\t\t\t${LIBDir}/SDL2/lib/${Architecture}/SDL2main.lib
\t\t\t${LIBDir}/SDL2/lib/${Architecture}/SDL2.lib
\t\t)
\t\t
\t\tset(MVMPIncludeDirs ${MVMPIncludeDirs} "${LIBDir}/SDL2/include")
\telse()
\t\tfind_package(SDL2)
\t\tif(NOT SDL2_FOUND)
\t\t\tmessage(FATAL_ERROR "libsdl2 dev files not found!")
\t\tendif()
\t\tset(MVMPIncludeDirs ${MVMPIncludeDirs} ${SDL2_INCLUDE_DIR})
\t\tset(MVMPLibraries ${MVMPLibraries} ${SDL2_LIBRARY})
\tendif()
''',
        '''\t# OAGIN_ANDROID_JK2MV_SDL_LINK
\t# SDL2 is already supplied by OpenJK for Android.
\tif(NOT ANDROID)
\t\tif(UseInternalSDL2)
\t\t\tset(MVMPLibraries ${MVMPLibraries} ${LIBDir}/SDL2/lib/${Architecture}/SDL2main.lib ${LIBDir}/SDL2/lib/${Architecture}/SDL2.lib)
\t\t\tset(MVMPIncludeDirs ${MVMPIncludeDirs} "${LIBDir}/SDL2/include")
\t\telse()
\t\t\tfind_package(SDL2)
\t\t\tif(NOT SDL2_FOUND)
\t\t\t\tmessage(FATAL_ERROR "libsdl2 dev files not found!")
\t\t\tendif()
\t\t\tset(MVMPIncludeDirs ${MVMPIncludeDirs} ${SDL2_INCLUDE_DIR})
\t\t\tset(MVMPLibraries ${MVMPLibraries} ${SDL2_LIBRARY})
\t\tendif()
\tendif()
''', "OAGIN_ANDROID_JK2MV_SDL_LINK")

    replace_once(client,
        '\t# Project\n\tif(WIN32)\n\t\tadd_executable(${MVMP} WIN32 ${MVMPFiles})\n',
        '\t# Project\n\t# OAGIN_ANDROID_JK2MV_SHARED_CLIENT\n\tif(ANDROID)\n\t\tadd_library(${MVMP} SHARED ${MVMPFiles})\n\telseif(WIN32)\n\t\tadd_executable(${MVMP} WIN32 ${MVMPFiles})\n',
        "OAGIN_ANDROID_JK2MV_SHARED_CLIENT")

    replace_once(client,
        '\tset_target_properties(${MVMP} PROPERTIES PROJECT_LABEL "jk2mvmp")\n',
        '''\t# OAGIN_ANDROID_JK2MV_CLIENT_OUTPUT
\tset_target_properties(${MVMP} PROPERTIES PROJECT_LABEL "jk2mvmp")
\tif(ANDROID)
\t\tset_target_properties(${MVMP} PROPERTIES OUTPUT_NAME "jk2mvmp" PREFIX "lib" SUFFIX ".so"
\t\t\tLIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/oagin-native-libs")
\tendif()
''', "OAGIN_ANDROID_JK2MV_CLIENT_OUTPUT")

    replace_once(client,
        '\tset_target_properties(${MVMENU} PROPERTIES PREFIX "") # remove "lib" prefix for library files\n',
        '''\t# OAGIN_ANDROID_JK2MV_MENU_OUTPUT
\tif(ANDROID)
\t\tset_target_properties(${MVMENU} PROPERTIES OUTPUT_NAME "jk2mvmenu" PREFIX "lib" SUFFIX ".so"
\t\t\tLIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/oagin-native-libs")
\telse()
\t\tset_target_properties(${MVMENU} PROPERTIES PREFIX "") # remove "lib" prefix for library files
\tendif()
''', "OAGIN_ANDROID_JK2MV_MENU_OUTPUT")

    # ARM64 uses native MVSdk modules; do not cross-compile host QVM tools for Android.
    # Upstream uses tabs for these option lines; match the block independent of indentation.
    mvsdk_text = mvsdk_root.read_text(encoding="utf-8-sig")
    if "OAGIN_ANDROID_JK2MV_DISABLE_CROSS_QVM_TOOLS" not in mvsdk_text:
        qvm_block = re.compile(
            r'if\(NOT InMV\)\s+option\(BuildQVMs[^\n]*\)\s+else\(\)\s+'
            r'set\(BuildQVMs ON\)\s+endif\(\)'
        )
        qvm_replacement = """if(NOT InMV)
    option(BuildQVMs "Whether to create targets for building QVM files" ON)
else()
    if(ANDROID)
        set(BuildQVMs OFF)
    else()
        set(BuildQVMs ON)
    endif()
endif()
# OAGIN_ANDROID_JK2MV_DISABLE_CROSS_QVM_TOOLS
"""
        mvsdk_text, qvm_count = qvm_block.subn(qvm_replacement, mvsdk_text, count=1)
        if qvm_count != 1:
            raise RuntimeError(f"{mvsdk_root}: upstream BuildQVMs block changed")
        mvsdk_root.write_text(mvsdk_text, encoding="utf-8")

    replace_once(mvsdk_root, "# Compiler defines / settings\n",
        '''# OAGIN_ANDROID_JK2MV_OUTPUT_DIRS
if(ANDROID)
    set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/oagin-native-libs")
    set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/oagin-native-libs")
    set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/oagin-native-libs")
endif()

# Compiler defines / settings
''', "OAGIN_ANDROID_JK2MV_OUTPUT_DIRS")

    # Separate JK2MV module SONAMEs from the existing Jedi Academy modules.
    for module_path, target, output, label in [
        (mvsdk_game, "${MVGAME}", "jk2mv_game", "OAGIN_ANDROID_JK2MV_GAME_SONAME"),
        (mvsdk_cgame, "${MVCGAME}", "jk2mv_cgame", "OAGIN_ANDROID_JK2MV_CGAME_SONAME"),
        (mvsdk_ui, "${MVUI}", "jk2mv_ui", "OAGIN_ANDROID_JK2MV_UI_SONAME"),
    ]:
        old_target_line = f'set_target_properties({target} PROPERTIES PREFIX "") # remove "lib" prefix for .so/.dylib files\n'
        new_target_block = f'''# {label}
if(ANDROID)
    set_target_properties({target} PROPERTIES OUTPUT_NAME "{output}" PREFIX "lib" SUFFIX ".so"
        LIBRARY_OUTPUT_DIRECTORY "${{CMAKE_BINARY_DIR}}/oagin-native-libs")
else()
    set_target_properties({target} PROPERTIES PREFIX "") # remove "lib" prefix for .so/.dylib files
endif()
'''
        replace_once(module_path, old_target_line, new_target_block, label)

    replace_once(client,
        '''\tif(BuildMVSDK)
\t\tadd_dependencies(${MVMP} assetsmv2)
\tendif()
''',
        '''\t# OAGIN_ANDROID_JK2MV_NO_HOST_QVM_ASSETS
\tif(BuildMVSDK AND NOT ANDROID)
\t\tadd_dependencies(${MVMP} assetsmv2)
\tendif()
''', "OAGIN_ANDROID_JK2MV_NO_HOST_QVM_ASSETS")

    replace_once(entry, '#ifndef DEDICATED\n#include "SDL.h"\n#endif\n',
        '''#ifndef DEDICATED
#include "SDL.h"
#if defined(__ANDROID__)
/* OAGIN_ANDROID_JK2MV_SDL2_DEPENDENCY_MAIN */
#include <SDL_main.h>
#endif
#endif
''', "OAGIN_ANDROID_JK2MV_SDL2_DEPENDENCY_MAIN")

    # Android uses JK2MV's SDL2 software/mixer audio backend. Do not compile
    # the desktop-only OpenAL/EAX implementation or import its headers.
    replace_once(snd_local, '#define USE_OPENAL\\n',
        '''#if !defined(__ANDROID__)
#define USE_OPENAL
#endif
// OAGIN_ANDROID_JK2MV_SDL_AUDIO_BACKEND
''', "OAGIN_ANDROID_JK2MV_SDL_AUDIO_BACKEND")

    replace_once(glheader, '#elif defined( __linux__ )\n#\tinclude <GL/gl.h>\n',
        '#elif defined(__ANDROID__)\n/* OAGIN_ANDROID_JK2MV_GL_HEADERS */\n#\tinclude <GL/gl.h>\n#elif defined( __linux__ )\n#\tinclude <GL/gl.h>\n',
        "OAGIN_ANDROID_JK2MV_GL_HEADERS")

    replace_once(platform,
        'void Sys_PlatformInit( int argc, char *argv[] )\n{\n\tint\t\tcrashfd[2];\n',
        'void Sys_PlatformInit( int argc, char *argv[] )\n{\n#if !defined(__ANDROID__)\n/* OAGIN_ANDROID_JK2MV_NO_FORK */\n\tint\t\tcrashfd[2];\n',
        "OAGIN_ANDROID_JK2MV_NO_FORK")
    replace_once(platform, 'skip_crash:\n\tstruct sigaction act;\n',
        'skip_crash:\n#else\n/* OAGIN_ANDROID_JK2MV_NO_FORK_END */\n\tcrashlogfd = -1;\n#endif\n\tstruct sigaction act;\n',
        "OAGIN_ANDROID_JK2MV_NO_FORK_END")
    replace_once(platform,
        '\tCom_sprintf(filename, sizeof(filename), "%s_" ARCH_STRING "." LIBRARY_EXTENSION, name);\n',
        '''#if defined(__ANDROID__)
\t// OAGIN_ANDROID_JK2MV_MODULE_SONAME
\t// Keep JK2MV module SONAMEs separate from Jedi Academy's libcgame/libui.
\tif (!Q_stricmp(name, "jk2mpgame"))
\t\tCom_sprintf(filename, sizeof(filename), "libjk2mv_game.so");
\telse if (!Q_stricmp(name, "cgame"))
\t\tCom_sprintf(filename, sizeof(filename), "libjk2mv_cgame.so");
\telse if (!Q_stricmp(name, "ui"))
\t\tCom_sprintf(filename, sizeof(filename), "libjk2mv_ui.so");
\telse if (!Q_stricmp(name, "jk2mvmenu"))
\t\tCom_sprintf(filename, sizeof(filename), "libjk2mvmenu.so");
\telse
\t\treturn NULL;
#else
\tCom_sprintf(filename, sizeof(filename), "%s_" ARCH_STRING "." LIBRARY_EXTENSION, name);
#endif
''', "OAGIN_ANDROID_JK2MV_MODULE_SONAME")
    replace_once(platform,
        '\tif (!mvOverride) {\n\t\tpath = Cvar_VariableString("fs_basepath");\n',
        '''#if defined(__ANDROID__)
\t// OAGIN_ANDROID_JK2MV_MODULE_LOAD
\t// SDL host preloads each native VM module before entering SDL_main.
\tlibHandle = dlopen(filename, RTLD_NOW);
\tif (!libHandle) {
\t\tCom_DPrintf("Loading module %s failed: %s\\n", filename, dlerror());
\t\treturn NULL;
\t}
#else
\tif (!mvOverride) {
\t\tpath = Cvar_VariableString("fs_basepath");
''', "OAGIN_ANDROID_JK2MV_MODULE_LOAD")
    replace_once(platform,
        '\t}\n\n\tdllEntry = (void (*)(intptr_t (*)(intptr_t,...))) dlsym(libHandle, "dllEntry");\n',
        '\t}\n#endif // OAGIN_ANDROID_JK2MV_MODULE_LOAD_END\n\n\tdllEntry = (void (*)(intptr_t (*)(intptr_t,...))) dlsym(libHandle, "dllEntry");\n',
        "OAGIN_ANDROID_JK2MV_MODULE_LOAD_END")

    markers = [
        (root, ["OAGIN_ANDROID_JK2MV_OPTIONS", "OAGIN_ANDROID_JK2MV_LIBRARIES", "OAGIN_ANDROID_JK2MV_MENU_NAME", "OAGIN_ANDROID_JK2MV_LINK_FLAGS"]),
        (client, ["OAGIN_ANDROID_JK2MV_GLES", "OAGIN_ANDROID_JK2MV_SDL2_DEPENDENCY_AUDIO", "OAGIN_ANDROID_JK2MV_SDL_LINK", "OAGIN_ANDROID_JK2MV_SHARED_CLIENT", "OAGIN_ANDROID_JK2MV_CLIENT_OUTPUT", "OAGIN_ANDROID_JK2MV_MENU_OUTPUT"]),
        (entry, ["OAGIN_ANDROID_JK2MV_SDL2_DEPENDENCY_MAIN"]),
        (platform, ["OAGIN_ANDROID_JK2MV_NO_FORK", "OAGIN_ANDROID_JK2MV_MODULE_SONAME", "OAGIN_ANDROID_JK2MV_MODULE_LOAD"]),
        (mvsdk_root, ["OAGIN_ANDROID_JK2MV_DISABLE_CROSS_QVM_TOOLS", "OAGIN_ANDROID_JK2MV_OUTPUT_DIRS"]),
        (mvsdk_game, ["OAGIN_ANDROID_JK2MV_GAME_SONAME"]),
        (mvsdk_cgame, ["OAGIN_ANDROID_JK2MV_CGAME_SONAME"]),
        (mvsdk_ui, ["OAGIN_ANDROID_JK2MV_UI_SONAME"]),
        (glheader, ["OAGIN_ANDROID_JK2MV_GL_HEADERS"]),
        (snd_local, ["OAGIN_ANDROID_JK2MV_SDL_AUDIO_BACKEND"]),
    ]
    for path, expected in markers:
        text = path.read_text(encoding="utf-8")
        for marker in expected:
            if marker not in text:
                raise RuntimeError(f"post-patch check failed: {path} lacks {marker}")
    print("PASS: pinned JK2MV Android/ARM64 integration patches applied.")


if __name__ == "__main__":
    main()
