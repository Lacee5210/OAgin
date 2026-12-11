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


def replace_section(path, start_anchor, end_anchor, replacement, marker):
    text = path.read_text(encoding="utf-8")
    if marker in text:
        return
    start = text.find(start_anchor)
    end = text.find(end_anchor, start + len(start_anchor))
    if start < 0 or end < 0:
        raise RuntimeError(f"{path}: upstream section changed; cannot replace {marker}")
    path.write_text(text[:start] + replacement + text[end:], encoding="utf-8")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=pathlib.Path)
    source = parser.parse_args().source.resolve()
    root = source / "CMakeLists.txt"
    client = source / "src/CMakeLists.txt"
    platform = source / "src/sys/sys_unix.cpp"
    entry = source / "src/sys/sys_main.cpp"
    glheader = source / "src/renderer/qgl.h"
    assets_cmake = source / "assets/CMakeLists.txt"
    sound_header = source / "src/client/snd_local.h"
    required = [root, client, platform, entry, glheader, assets_cmake,
                source / "src/mvsdk/code/ui/CMakeLists.txt",
                source / "src/mvsdk/CMakeLists.txt",
                source / "libs/mongoose/CMakeLists.txt",
                source / "libs/mongoose/include/mongoose.h", sound_header]
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        raise SystemExit("JK2MV checkout or pinned MVSdk submodule incomplete: " + ", ".join(missing))
    # Android reuses OpenJK's bundled Minizip target. JK2MV's source includes
    # <unzip.h>, while OpenJK stores that header under lib/minizip/include/minizip.
    openjk_minizip_header = source.parent / "OpenJK/lib/minizip/include/minizip/unzip.h"
    if not openjk_minizip_header.is_file():
        raise SystemExit(
            "OpenJK bundled Minizip header is missing: " + str(openjk_minizip_header)
        )
    # JK2MV reuses OpenJK's bundled libjpeg target on Android. Its public
    # headers live in the nested include directory, not beside the library sources.
    openjk_jpeg_header = source.parent / "OpenJK/lib/jpeg-9a/include/jpeglib.h"
    if not openjk_jpeg_header.is_file():
        raise SystemExit(
            "OpenJK bundled JPEG header is missing: " + str(openjk_jpeg_header)
        )
    # JK2MV also reuses OpenJK's bundled libpng target. Resolve png.h from
    # OpenJK's public include directory rather than the unused JK2MV copy.
    openjk_png_header = source.parent / "OpenJK/lib/libpng/include/png.h"
    if not openjk_png_header.is_file():
        raise SystemExit(
            "OpenJK bundled PNG header is missing: " + str(openjk_png_header)
        )

    # JK2MV ships an unconditional OpenAL backend define. Android uses the
    # SDL2 audio callback (sdl/sdl_sound.cpp), so keep OpenAL enabled only on
    # desktop; this avoids introducing an unbuilt OpenAL shared library.
    replace_once(sound_header,
        "#define USE_OPENAL" + chr(10),
        """// OAGIN_ANDROID_JK2MV_SDL_AUDIO_BACKEND
#if !defined(ANDROID) && !defined(__ANDROID__)
#define USE_OPENAL
#endif
""",
        "OAGIN_ANDROID_JK2MV_SDL_AUDIO_BACKEND")
    # Mongoose is a JK2MV-local dependency. Its upstream CMake file uses
    # CMAKE_SOURCE_DIR, which points to the outer OpenJK root when nested.
    # Use this directory's own include path so net_http.cpp finds mongoose.h.
    mongoose_cmake = source / "libs/mongoose/CMakeLists.txt"
    replace_once(mongoose_cmake,
        'set(MONGOOSE_INCLUDE_DIRS ${CMAKE_SOURCE_DIR}/libs/mongoose/include/ PARENT_SCOPE)',
        '# OAGIN_ANDROID_JK2MV_MONGOOSE_INCLUDE\nset(MONGOOSE_INCLUDE_DIRS ${CMAKE_CURRENT_SOURCE_DIR}/include/ PARENT_SCOPE)',
        "OAGIN_ANDROID_JK2MV_MONGOOSE_INCLUDE")

    # This project is nested under OpenJK: root-relative paths must refer to JK2MV itself.
    root_text = root.read_text(encoding="utf-8")
    if "OAGIN_ANDROID_JK2MV_CHILD_SOURCE_PATHS" not in root_text:
        root_text = root_text.replace("${CMAKE_SOURCE_DIR}", "${CMAKE_CURRENT_SOURCE_DIR}")
        root_text = "# OAGIN_ANDROID_JK2MV_CHILD_SOURCE_PATHS\n" + root_text
        root.write_text(root_text, encoding="utf-8")

    replace_once(assets_cmake,
        'DIR "${CMAKE_SOURCE_DIR}/assets"',
        '# OAGIN_ANDROID_JK2MV_ASSETS_ROOT\nDIR "${CMAKE_CURRENT_SOURCE_DIR}"',
        "OAGIN_ANDROID_JK2MV_ASSETS_ROOT")

    replace_once(root,
        'option(BuildMVSDK "Whether to build and integrate the mvsdk modules" ON)\n',
        '''option(BuildMVSDK "Whether to build and integrate the mvsdk modules" ON)

# OAGIN_ANDROID_JK2MV_OPTIONS
# The JK2MV project() call creates a nested CMake project. This bootstrap is
# used only by OAgin's Android native build, so persist the platform mode here.
set(OAGIN_ANDROID TRUE CACHE BOOL "" FORCE)
if(OAGIN_ANDROID)
  set(BuildPortableVersion ON CACHE BOOL "" FORCE)
  set(BuildMVMP ON CACHE BOOL "" FORCE)
  set(BuildMVDED ON CACHE BOOL "" FORCE)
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
if(OAGIN_ANDROID)
  # Reuse the already-configured OpenJK static dependency targets.
  set(ZLIB_FOUND TRUE)
  set(ZLIB_LIBRARIES bundled_zlib)
  set(ZLIB_INCLUDE_DIRS "${CMAKE_CURRENT_SOURCE_DIR}/libs/zlib")
  set(MINIZIP_FOUND TRUE)
  set(MINIZIP_LIBRARIES bundled_minizip)
  # JK2MV files.cpp includes <unzip.h>; OpenJK keeps it in this nested include directory.
  set(MINIZIP_INCLUDE_DIRS "${CMAKE_SOURCE_DIR}/lib/minizip/include/minizip")
  set(JPEG_FOUND TRUE)
  set(JPEG_LIBRARIES bundled_libjpeg)
  set(JPEG_INCLUDE_DIR "${CMAKE_SOURCE_DIR}/lib/jpeg-9a/include")
  set(PNG_FOUND TRUE)
  set(PNG_LIBRARIES bundled_libpng)
  set(PNG_INCLUDE_DIRS "${CMAKE_SOURCE_DIR}/lib/libpng/include")
  set(GlobalDefines ${GlobalDefines} "INTERNAL_ZLIB" "INTERNAL_MINIZIP" "INTERNAL_JPEG" "INTERNAL_PNG")
  include_directories("${CMAKE_CURRENT_SOURCE_DIR}/libs/zlib" "${CMAKE_SOURCE_DIR}/lib/minizip/include/minizip" "${CMAKE_SOURCE_DIR}/lib/jpeg-9a/include" "${CMAKE_SOURCE_DIR}/lib/libpng/include")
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

    # MVSdk's q3lcc/q3cpp/q3rcc/q3asm are build-time host tools. They
    # must run on the GitHub runner, not be cross-compiled for Android ARM64.
    mvsdk_root = source / "src/mvsdk/CMakeLists.txt"
    replace_once(mvsdk_root,
        'if(BuildQVMs)\n\tadd_subdirectory("tools")\nendif()\n',
        '''# OAGIN_ANDROID_MVSDK_HOST_TOOLS
if(BuildQVMs)
  if(OAGIN_ANDROID)
    if(NOT OAGIN_MVSDK_HOST_TOOLS_DIR)
      message(FATAL_ERROR "OAgin Android requires native-host MVSdk tools; run scripts/build_jk2mv_host_tools.sh")
    endif()
    if(CMAKE_HOST_WIN32)
      set(_oagin_host_executable_suffix ".exe")
    else()
      set(_oagin_host_executable_suffix "")
    endif()
    foreach(_oagin_vm_tool ${LCC} ${CPP} ${RCC} ${ASM})
      set(_oagin_host_tool "${OAGIN_MVSDK_HOST_TOOLS_DIR}/${_oagin_vm_tool}${_oagin_host_executable_suffix}")
      if(NOT EXISTS "${_oagin_host_tool}")
        message(FATAL_ERROR "Missing native-host VM tool: ${_oagin_host_tool}")
      endif()
      add_executable(${_oagin_vm_tool} IMPORTED GLOBAL)
      set_target_properties(${_oagin_vm_tool} PROPERTIES IMPORTED_LOCATION "${_oagin_host_tool}")
    endforeach()
    unset(_oagin_vm_tool)
    unset(_oagin_host_tool)
    unset(_oagin_host_executable_suffix)
  else()
    add_subdirectory("tools")
  endif()
endif()
''',
        "OAGIN_ANDROID_MVSDK_HOST_TOOLS")

    replace_once(root, 'set(MVMENU "jk2mvmenu_${Architecture}")\n',
        '''# OAGIN_ANDROID_JK2MV_MENU_NAME
if(OAGIN_ANDROID)
  set(MVMENU "jk2mvmenu")
else()
  set(MVMENU "jk2mvmenu_${Architecture}")
endif()
''', "OAGIN_ANDROID_JK2MV_MENU_NAME")
    replace_once(root, "# Compiler defines / settings\n",
        '''# OAGIN_ANDROID_JK2MV_LINK_FLAGS
if(OAGIN_ANDROID)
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
\tif(OAGIN_ANDROID)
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
        '''\t# OAGIN_ANDROID_JK2MV_SDL_AUDIO
\tif(NOT OAGIN_ANDROID)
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
''', "OAGIN_ANDROID_JK2MV_SDL_AUDIO")

    replace_section(client, "\t# SDL2\n", "\t# EAX\n",
        """\t# OAGIN_ANDROID_JK2MV_SDL2_TARGETS
\t# SDL2 is already supplied by OpenJK for Android.
\tif(NOT OAGIN_ANDROID)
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
""", "OAGIN_ANDROID_JK2MV_SDL2_TARGETS")
    replace_once(client,
        '\tif(WIN32)\n\t\tadd_executable(${MVMP} WIN32 ${MVMPFiles})\n',
        '\t# OAGIN_ANDROID_JK2MV_SHARED_CLIENT\n\tif(OAGIN_ANDROID)\n\t\tadd_library(${MVMP} SHARED ${MVMPFiles})\n\telseif(WIN32)\n\t\tadd_executable(${MVMP} WIN32 ${MVMPFiles})\n',
        "OAGIN_ANDROID_JK2MV_SHARED_CLIENT")

    replace_once(client,
        '\tset_target_properties(${MVMP} PROPERTIES PROJECT_LABEL "jk2mvmp")\n',
        '''\t# OAGIN_ANDROID_JK2MV_CLIENT_OUTPUT
\tset_target_properties(${MVMP} PROPERTIES PROJECT_LABEL "jk2mvmp")
\tif(OAGIN_ANDROID)
\t\tset_target_properties(${MVMP} PROPERTIES OUTPUT_NAME "jk2mvmp" PREFIX "lib" SUFFIX ".so"
\t\t\tLIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/oagin-native-libs")
\tendif()
''', "OAGIN_ANDROID_JK2MV_CLIENT_OUTPUT")

    replace_once(client,
        '\tset_target_properties(${MVMENU} PROPERTIES PREFIX "") # remove "lib" prefix for library files\n',
        '''\t# OAGIN_ANDROID_JK2MV_MENU_OUTPUT
\tif(OAGIN_ANDROID)
\t\tset_target_properties(${MVMENU} PROPERTIES OUTPUT_NAME "jk2mvmenu" PREFIX "lib" SUFFIX ".so"
\t\t\tLIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/oagin-native-libs")
\telse()
\t\tset_target_properties(${MVMENU} PROPERTIES PREFIX "") # remove "lib" prefix for library files
\tendif()
''', "OAGIN_ANDROID_JK2MV_MENU_OUTPUT")

    replace_once(entry, '#ifndef DEDICATED\n#include "SDL.h"\n#endif\n',
        '''// OAGIN_ANDROID_JK2MV_SDL_MAIN
#ifndef DEDICATED
#include "SDL.h"
#if defined(__ANDROID__)
#include <SDL_main.h>
#endif
#endif
''', "OAGIN_ANDROID_JK2MV_SDL_MAIN")

    replace_once(glheader, '#elif defined( __linux__ )\n#\tinclude <GL/gl.h>\n',
        '// OAGIN_ANDROID_JK2MV_GL_HEADERS\n#elif defined(__ANDROID__)\n#\tinclude <GL/gl.h>\n#elif defined( __linux__ )\n#\tinclude <GL/gl.h>\n',
        "OAGIN_ANDROID_JK2MV_GL_HEADERS")

    replace_once(platform,
        'void Sys_PlatformInit( int argc, char *argv[] )\n{\n\tint\t\tcrashfd[2];\n',
        'void Sys_PlatformInit( int argc, char *argv[] )\n{\n// OAGIN_ANDROID_JK2MV_NO_FORK\n#if !defined(__ANDROID__)\n\tint\t\tcrashfd[2];\n',
        "OAGIN_ANDROID_JK2MV_NO_FORK")
    replace_once(platform, 'skip_crash:\n\tstruct sigaction act;\n',
        'skip_crash:\n#endif\n// OAGIN_ANDROID_JK2MV_NO_FORK_END\n\tstruct sigaction act;\n',
        "OAGIN_ANDROID_JK2MV_NO_FORK_END")
    replace_once(platform,
        '\tCom_sprintf(filename, sizeof(filename), "%s_" ARCH_STRING "." LIBRARY_EXTENSION, name);\n',
        '''// OAGIN_ANDROID_JK2MV_MODULE_SONAME
#if defined(__ANDROID__)
\tCom_sprintf(filename, sizeof(filename), "lib%s.so", name);
#else
\tCom_sprintf(filename, sizeof(filename), "%s_" ARCH_STRING "." LIBRARY_EXTENSION, name);
#endif
''', "OAGIN_ANDROID_JK2MV_MODULE_SONAME")
    replace_once(platform,
        '\tif (!mvOverride) {\n\t\tpath = Cvar_VariableString("fs_basepath");\n',
        '''#if defined(__ANDROID__)
\t// OAGIN_ANDROID_JK2MV_MODULE_LOAD
\t// Android host preloads the native JK2MV menu module before SDL_main.
\tlibHandle = dlopen(filename, RTLD_NOW);
#else
\tif (!mvOverride) {
\t\tpath = Cvar_VariableString("fs_basepath");
''', "OAGIN_ANDROID_JK2MV_MODULE_LOAD")
    replace_once(platform,
        '\t}\n\n\tdllEntry = (void (*)(intptr_t (*)(intptr_t,...))) dlsym(libHandle, "dllEntry");\n',
        '\t}\n#endif\n// OAGIN_ANDROID_JK2MV_MODULE_LOAD_END\n\ndllEntry = (void (*)(intptr_t (*)(intptr_t,...))) dlsym(libHandle, "dllEntry");\n',
        "OAGIN_ANDROID_JK2MV_MODULE_LOAD_END")

    replace_once(client,
        '\tadd_executable(${MVDED} ${MVDEDFiles})\n',
        '\t# OAGIN_ANDROID_JK2MV_DEDICATED_EXCLUDED\n\tadd_executable(${MVDED} ${MVDEDFiles})\n\tif(OAGIN_ANDROID)\n\t\tset_property(TARGET ${MVDED} PROPERTY EXCLUDE_FROM_ALL TRUE)\n\tendif()\n',
        "OAGIN_ANDROID_JK2MV_DEDICATED_EXCLUDED")
    markers = [
        (root, ["OAGIN_ANDROID_JK2MV_CHILD_SOURCE_PATHS", "OAGIN_ANDROID_JK2MV_OPTIONS", "OAGIN_ANDROID_JK2MV_LIBRARIES", "OAGIN_ANDROID_JK2MV_MENU_NAME", "OAGIN_ANDROID_JK2MV_LINK_FLAGS"]),
        (source / "src/mvsdk/CMakeLists.txt", ["OAGIN_ANDROID_MVSDK_HOST_TOOLS"]),
        (source / "libs/mongoose/CMakeLists.txt", ["OAGIN_ANDROID_JK2MV_MONGOOSE_INCLUDE"]),
        (client, ["OAGIN_ANDROID_JK2MV_DEDICATED_EXCLUDED", "OAGIN_ANDROID_JK2MV_GLES", "OAGIN_ANDROID_JK2MV_SDL_AUDIO", "OAGIN_ANDROID_JK2MV_SDL2_TARGETS", "OAGIN_ANDROID_JK2MV_SHARED_CLIENT", "OAGIN_ANDROID_JK2MV_CLIENT_OUTPUT", "OAGIN_ANDROID_JK2MV_MENU_OUTPUT"]),
        (entry, ["OAGIN_ANDROID_JK2MV_SDL_MAIN"]),
        (platform, ["OAGIN_ANDROID_JK2MV_NO_FORK", "OAGIN_ANDROID_JK2MV_MODULE_SONAME", "OAGIN_ANDROID_JK2MV_MODULE_LOAD"]),
        (glheader, ["OAGIN_ANDROID_JK2MV_GL_HEADERS"]),
        (sound_header, ["OAGIN_ANDROID_JK2MV_SDL_AUDIO_BACKEND"]),
    ]
    for path, expected in markers:
        text = path.read_text(encoding="utf-8")
        for marker in expected:
            if marker not in text:
                raise RuntimeError(f"post-patch check failed: {path} lacks {marker}")
    print("PASS: pinned JK2MV Android/ARM64 integration patches applied.")


if __name__ == "__main__":
    main()
