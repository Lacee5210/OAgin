#!/usr/bin/env python3
"""Apply the OAgin Android shared-library/SDL2 patch to an OpenJK source tree.

The patch is intentionally narrow and fail-closed: it checks upstream anchors,
refuses unknown source layouts, and is idempotent via the OAGIN_ANDROID markers.
"""
from __future__ import annotations
import argparse
from pathlib import Path

MARKER = "# OAGIN_ANDROID_NATIVE_PORT"


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if new in text or label in text or f"# {label}" in text or f"// {label}" in text:
        return
    if old not in text:
        raise RuntimeError(f"upstream anchor not found ({label}): {path}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def has_marker(text: str, label: str) -> bool:
    # Labels are stored as CMake/C++ comments in the injected source. Check
    # both the bare identifier and its comment forms to keep reruns idempotent.
    return label in text or f"# {label}" in text or f"// {label}" in text


def inject_after(path: Path, anchor: str, content: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if has_marker(text, label):
        return
    if anchor not in text:
        raise RuntimeError(f"upstream anchor not found ({label}): {path}")
    path.write_text(text.replace(anchor, anchor + content, 1), encoding="utf-8")


def inject_before(path: Path, anchor: str, content: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if has_marker(text, label):
        return
    if anchor not in text:
        raise RuntimeError(f"upstream anchor not found ({label}): {path}")
    path.write_text(text.replace(anchor, content + anchor, 1), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, type=Path)
    args = ap.parse_args()
    root = args.source.resolve()
    required = [root / "CMakeLists.txt", root / "code/CMakeLists.txt",
                root / "code/rd-vanilla/CMakeLists.txt", root / "code/rd-vanilla/tr_init.cpp",
                root / "code/game/CMakeLists.txt",
                root / "codeJK2/game/CMakeLists.txt", root / "shared/sys/sys_main.cpp",
                root / "shared/sdl/sdl_input.cpp",
                root / "code/client/cl_main.cpp", root / "code/rd-vanilla/qgl.h",
                root / "codemp/CMakeLists.txt", root / "codemp/client/cl_main.cpp",
                root / "codemp/rd-vanilla/CMakeLists.txt", root / "codemp/rd-vanilla/qgl.h",
                root / "codemp/rd-vanilla/tr_init.cpp",
                root / "codemp/game/CMakeLists.txt", root / "codemp/cgame/CMakeLists.txt", root / "codemp/ui/CMakeLists.txt", root / "codemp/mp3code/towave.c"]
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        raise SystemExit("Not an OpenJK source tree; missing: " + ", ".join(missing))

    p = root / "CMakeLists.txt"
    inject_after(p, 'project(${ProjectName})\n', f'''\n{MARKER}_ROOT\n# Android builds Jedi Academy multiplayer plus the two single-player runtimes as shared libraries hosted by SDLActivity.\nset(CMAKE_POSITION_INDEPENDENT_CODE ON)\nif(ANDROID)\n  set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "${{CMAKE_BINARY_DIR}}/oagin-native-libs")\n  set(CMAKE_SHARED_LINKER_FLAGS "${{CMAKE_SHARED_LINKER_FLAGS}} -Wl,-z,max-page-size=16384")\n  set(CMAKE_MODULE_LINKER_FLAGS "${{CMAKE_MODULE_LINKER_FLAGS}} -Wl,-z,max-page-size=16384")\nendif()\n''', "OAGIN_ANDROID_NATIVE_PORT_ROOT")
    replace_once(p, '''execute_process(
	COMMAND "git" "describe" "--tag"
	WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
	OUTPUT_VARIABLE GIT_TAG
	RESULT_VARIABLE GIT_TAG_ERROR
	OUTPUT_STRIP_TRAILING_WHITESPACE)''', '''execute_process(
	COMMAND "git" "describe" "--tag"
	WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
	OUTPUT_VARIABLE GIT_TAG
	RESULT_VARIABLE GIT_TAG_ERROR
	OUTPUT_STRIP_TRAILING_WHITESPACE
	ERROR_QUIET)''', "OAGIN_ANDROID_NATIVE_PORT_QUIET_GIT_PROBE")
    replace_once(p, 'if(GIT_TAG_ERROR AND NOT GIT_TAG_ERROR EQUAL 0)\n\tmessage(WARNING "Unable to determine Git tag")\n\tset(GIT_TAG vUNKNOWN)\nendif()\n', '''# OAGIN_ANDROID_NATIVE_PORT_SOURCE_IDENTITY
if(GIT_TAG_ERROR AND NOT GIT_TAG_ERROR EQUAL 0)
	if(OAGIN_OPENJK_SOURCE_REVISION)
		set(GIT_TAG "${OAGIN_OPENJK_SOURCE_REVISION}")
		message(STATUS "Git metadata unavailable; using pinned OpenJK source identity ${GIT_TAG}")
	else()
		message(WARNING "Unable to determine Git tag or OAgin source identity")
		set(GIT_TAG vUNKNOWN)
	endif()
endif()
''', "OAGIN_ANDROID_NATIVE_PORT_SOURCE_IDENTITY")
    inject_after(p, 'option(BuildJK2SPRdVanilla "Whether to create projects for the jk2 sp renderer (rdjosp-vanilla_x86.dll)" OFF)\n', f'''\n{MARKER}_OPTIONS\nif(ANDROID)\n  # Jedi Academy multiplayer client and its runtime modules are built as Android shared libraries.\n  # The dedicated server and experimental renderer remain disabled on Android.\n  set(BuildMPEngine ON CACHE BOOL "" FORCE)\n  set(BuildMPRdVanilla ON CACHE BOOL "" FORCE)\n  set(BuildMPDed OFF CACHE BOOL "" FORCE)\n  set(BuildMPGame ON CACHE BOOL "" FORCE)\n  set(BuildMPCGame ON CACHE BOOL "" FORCE)\n  set(BuildMPUI ON CACHE BOOL "" FORCE)\n  set(BuildMPRend2 OFF CACHE BOOL "" FORCE)\n  set(BuildSPEngine ON CACHE BOOL "" FORCE)\n  set(BuildSPGame ON CACHE BOOL "" FORCE)\n  set(BuildSPRdVanilla ON CACHE BOOL "" FORCE)\n  set(BuildJK2SPEngine ON CACHE BOOL "" FORCE)\n  set(BuildJK2SPGame ON CACHE BOOL "" FORCE)\n  set(BuildJK2SPRdVanilla ON CACHE BOOL "" FORCE)\n  set(BuildTests OFF CACHE BOOL "" FORCE)\nendif()\n''', "OAGIN_ANDROID_NATIVE_PORT_OPTIONS")
    inject_after(p, 'option(UseInternalSDL2   "If set, use bundled SDL2."    ${UseInternalSDL2Default})\n', f'''\n{MARKER}_DEPS\nif(ANDROID)\n  set(UseInternalSDL2 OFF CACHE BOOL "Use SDL2 supplied by OAgin Android host" FORCE)\n  set(UseInternalOpenAL OFF CACHE BOOL "Use software mixer on Android" FORCE)\n  set(UseInternalZlib ON CACHE BOOL "Use bundled zlib" FORCE)\n  set(UseInternalPNG ON CACHE BOOL "Use bundled libpng" FORCE)\n  set(UseInternalJPEG ON CACHE BOOL "Use bundled libjpeg" FORCE)\n  if(NOT OAGIN_SDL2_SOURCE_DIR OR NOT EXISTS "${{OAGIN_SDL2_SOURCE_DIR}}/CMakeLists.txt")\n    message(FATAL_ERROR "OAgin Android requires SDL2 source; run scripts/bootstrap_openjk_android_dependencies.sh")\n  endif()\n  if(NOT OAGIN_GL4ES_SOURCE_DIR OR NOT EXISTS "${{OAGIN_GL4ES_SOURCE_DIR}}/CMakeLists.txt")\n    message(FATAL_ERROR "OAgin Android requires GL4ES source; run scripts/bootstrap_openjk_android_dependencies.sh")\n  endif()\n  set(SDL_SHARED ON CACHE BOOL "" FORCE)\n  set(SDL_STATIC OFF CACHE BOOL "" FORCE)\n  set(SDL_TEST OFF CACHE BOOL "" FORCE)\n  set(SDL_TESTS OFF CACHE BOOL "" FORCE)\n  set(SDL_INSTALL OFF CACHE BOOL "" FORCE)\n  add_subdirectory("${{OAGIN_SDL2_SOURCE_DIR}}" "${{CMAKE_BINARY_DIR}}/oagin-sdl2")\n  # OAgin namespace: avoid colliding with Xash3D/GZDoom's independently built SDL JNI ports.
  if(NOT TARGET SDL2)
    message(FATAL_ERROR "OAgin Android SDL source did not define the SDL2 shared-library target")
  endif()
  set_target_properties(SDL2 PROPERTIES OUTPUT_NAME OJK2 PREFIX "lib" SUFFIX ".so"
    LIBRARY_OUTPUT_DIRECTORY "${{CMAKE_BINARY_DIR}}/oagin-native-libs")
  add_subdirectory("${{OAGIN_GL4ES_SOURCE_DIR}}" "${{CMAKE_BINARY_DIR}}/oagin-gl4es")\n  if(NOT TARGET GL)\n    message(FATAL_ERROR "GL4ES source did not define the required GL shared-library target")\n  endif()\n  set_target_properties(GL PROPERTIES OUTPUT_NAME GL PREFIX "lib" SUFFIX ".so"
    LIBRARY_OUTPUT_DIRECTORY "${{CMAKE_BINARY_DIR}}/oagin-native-libs")\n  target_link_libraries(GL PUBLIC GLESv1_CM GLESv2 EGL log android dl m)\nendif()\n''', "OAGIN_ANDROID_NATIVE_PORT_DEPS")
    # The SDL target keeps its CMake target name, but the produced Android
    # shared object has an OAgin-private SONAME to avoid APK basename collisions.
    current = p.read_text(encoding="utf-8")
    sdl_marker = "OAGIN_ANDROID_NATIVE_PORT_SDL_SONAME"
    if sdl_marker not in current:
        sdl_anchor = '  add_subdirectory("${OAGIN_SDL2_SOURCE_DIR}" "${CMAKE_BINARY_DIR}/oagin-sdl2")\n'
        sdl_patch = sdl_anchor + f'''  # {sdl_marker}
  if(NOT TARGET SDL2)
    message(FATAL_ERROR "OAgin Android SDL source did not define the SDL2 shared-library target")
  endif()
  set_target_properties(SDL2 PROPERTIES OUTPUT_NAME OJK2 PREFIX "lib" SUFFIX ".so"
    LIBRARY_OUTPUT_DIRECTORY "${{CMAKE_BINARY_DIR}}/oagin-native-libs")
'''
        if sdl_anchor not in current:
            raise RuntimeError("OpenJK SDL add_subdirectory anchor not found for SONAME namespace patch")
        p.write_text(current.replace(sdl_anchor, sdl_patch, 1), encoding="utf-8")
    inject_after(p, 'set(JK2SPVanillaRenderer "rdjosp-vanilla_${Architecture}")\n', f'''\n{MARKER}_OUTPUT_NAMES\nif(ANDROID)\n  set(SPEngine "openjk_sp")\n  set(SPGame "jagame")\n  set(SPRDVanillaRenderer "rdsp-vanilla")\n  set(JK2SPEngine "openjo_sp")\n  set(JK2SPGame "jospgame")\n  set(JK2SPVanillaRenderer "rdjosp-vanilla")\n  set(MPEngine "openjk_mp")\n  set(MPGame "jampgame")\n  set(MPCGame "cgame")\n  set(MPUI "ui")\n  set(MPVanillaRenderer "rd-vanilla")\nendif()\n''', "OAGIN_ANDROID_NATIVE_PORT_OUTPUT_NAMES")

    p = root / "code/CMakeLists.txt"
    replace_once(p, '''\tif (NOT WIN32)\n\t\t# OpenGL\n\t\tfind_package(OpenGL REQUIRED)\n\t\tset(SPEngineIncludeDirectories ${SPEngineIncludeDirectories} ${OPENGL_INCLUDE_DIR})\n\t\tset(SPEngineLibraries ${SPEngineLibraries} ${OPENGL_LIBRARIES})\n\tendif()\n''', f'''\tif(ANDROID)\n\t\tset(SPEngineIncludeDirectories ${{SPEngineIncludeDirectories}} ${{OAGIN_GL4ES_SOURCE_DIR}}/include)\n\t\tset(SPEngineLibraries ${{SPEngineLibraries}} GL)\n\telseif (NOT WIN32)\n\t\t# OpenGL\n\t\tfind_package(OpenGL REQUIRED)\n\t\tset(SPEngineIncludeDirectories ${{SPEngineIncludeDirectories}} ${{OPENGL_INCLUDE_DIR}})\n\t\tset(SPEngineLibraries ${{SPEngineLibraries}} ${{OPENGL_LIBRARIES}})\n\tendif()\n''', "OAGIN_ANDROID_NATIVE_PORT_ENGINE_GL")
    replace_once(p, '''\tif(UseInternalSDL2)\n''', '''\tif(ANDROID)\n\t\tset(SPEngineIncludeDirectories ${SPEngineIncludeDirectories} ${OAGIN_SDL2_SOURCE_DIR}/include)\n\t\tset(SPEngineLibraries ${SPEngineLibraries} SDL2)\n\telseif(UseInternalSDL2)\n''', "OAGIN_ANDROID_NATIVE_PORT_ENGINE_SDL")
    replace_once(p, '''\tif(WIN32)\n\t\tset(SPEngineSysFiles\n\t\t\t${SPEngineSysFiles}\n\t\t\t"${SharedDir}/sys/sys_win32.cpp"\n\t\t\t"${SharedDir}/sys/con_passive.cpp"\n\t\t\t)\n\telse()\n''', '''\tif(WIN32)\n\t\tset(SPEngineSysFiles\n\t\t\t${SPEngineSysFiles}\n\t\t\t"${SharedDir}/sys/sys_win32.cpp"\n\t\t\t"${SharedDir}/sys/con_passive.cpp"\n\t\t\t)\n\telseif(ANDROID)\n\t\tset(SPEngineSysFiles\n\t\t\t${SPEngineSysFiles}\n\t\t\t"${SharedDir}/sys/sys_unix.cpp"\n\t\t\t"${SharedDir}/sys/con_passive.cpp"\n\t\t\t)\n\telse()\n''', "OAGIN_ANDROID_NATIVE_PORT_ENGINE_SYS")
    replace_once(p, '''\t\tif(WIN32)\n\t\t\tset(SPEngineWin32Files\n''', '''\t\tif(ANDROID)\n\t\t\tadd_library(${ProjectName} SHARED ${SPEngineFiles})\n\t\telseif(WIN32)\n\t\t\tset(SPEngineWin32Files\n''', "OAGIN_ANDROID_NATIVE_PORT_ENGINE_SHARED")
    replace_once(p, "\t\telse(WIN32)\n\t\t\tif(MakeApplicationBundles)", "\t\telse()\n\t\t\tif(MakeApplicationBundles)", "OAGIN_ANDROID_NATIVE_PORT_ENGINE_BRANCH_ELSE")
    replace_once(p, '''\t\tendif(WIN32)\n\n\t\tif(MakeApplicationBundles)''', '''\t\tendif()\n\t\t# OAGIN_ANDROID_NATIVE_PORT_ENGINE_BRANCH_END\n\n\t\tif(MakeApplicationBundles)''', "OAGIN_ANDROID_NATIVE_PORT_ENGINE_BRANCH_END")
    replace_once(p, '''\t\tif(MakeApplicationBundles)\n\t\t\tinstall(CODE "\n''', '''\t\tif(ANDROID)\n\t\t\tinstall(TARGETS ${ProjectName} LIBRARY DESTINATION . COMPONENT ${Component})\n\t\telseif(MakeApplicationBundles)\n\t\t\tinstall(CODE "\n''', "OAGIN_ANDROID_NATIVE_PORT_ENGINE_INSTALL")
    replace_once(p, '''\t\tendif(MakeApplicationBundles)\n\n\t\tset_target_properties(${ProjectName} PROPERTIES COMPILE_DEFINITIONS''', '''\t\tendif()\n\t\t# OAGIN_ANDROID_NATIVE_PORT_ENGINE_INSTALL_END\n\n\t\tset_target_properties(${ProjectName} PROPERTIES COMPILE_DEFINITIONS''', "OAGIN_ANDROID_NATIVE_PORT_ENGINE_INSTALL_END")
    inject_after(p, '''\t\tif(SPEngineLibraries)\n\t\t\ttarget_link_libraries(${ProjectName} ${SPEngineLibraries})\n\t\tendif(SPEngineLibraries)\n''', f'''\t\t# OAGIN_ANDROID_NATIVE_PORT_ENGINE_LINK\n\t\tif(ANDROID)\n\t\t\ttarget_link_libraries(${{ProjectName}} android log EGL GLESv1_CM GLESv2 dl m)\n\t\tendif()\n''', "OAGIN_ANDROID_NATIVE_PORT_ENGINE_LINK")

    p = root / "code/rd-vanilla/CMakeLists.txt"
    replace_once(p, '''\tfind_package(OpenGL REQUIRED)\n\tset(SPRDVanillaRendererIncludeDirectories ${SPRDVanillaRendererIncludeDirectories} ${OPENGL_INCLUDE_DIR})\n\tset(SPRDVanillaRendererLibraries ${SPRDVanillaRendererLibraries} ${OPENGL_LIBRARIES})\n''', '''\tif(ANDROID)\n\t\tset(SPRDVanillaRendererIncludeDirectories ${SPRDVanillaRendererIncludeDirectories} ${OAGIN_GL4ES_SOURCE_DIR}/include)\n\t\tset(SPRDVanillaRendererLibraries ${SPRDVanillaRendererLibraries} GL GLESv1_CM EGL log android)\n\telse()\n\t\tfind_package(OpenGL REQUIRED)\n\t\tset(SPRDVanillaRendererIncludeDirectories ${SPRDVanillaRendererIncludeDirectories} ${OPENGL_INCLUDE_DIR})\n\t\tset(SPRDVanillaRendererLibraries ${SPRDVanillaRendererLibraries} ${OPENGL_LIBRARIES})\n\tendif()\n''', "OAGIN_ANDROID_NATIVE_PORT_RENDERER_GL")
    replace_once(p, '''\t\tif(NOT MSVC)\n\t\t\t# remove "lib" prefix for .so/.dylib files\n\t\t\tset_target_properties(${ProjectName} PROPERTIES PREFIX "")\n\t\tendif()\n''', '''\t\tif(NOT MSVC AND NOT ANDROID)\n\t\t\t# remove "lib" prefix for desktop .so/.dylib files; Android needs lib*.so\n\t\t\tset_target_properties(${ProjectName} PROPERTIES PREFIX "")\n\t\tendif()\n''', "OAGIN_ANDROID_NATIVE_PORT_RENDERER_PREFIX")

    p = root / "code/game/CMakeLists.txt"
    replace_once(p, '''if(NOT MSVC)\n\t# remove "lib" prefix for .so/.dylib files\n\tset_target_properties(${SPGame} PROPERTIES PREFIX "")\nendif()\n''', '''if(NOT MSVC AND NOT ANDROID)\n\t# remove "lib" prefix for desktop .so/.dylib files; Android needs lib*.so\n\tset_target_properties(${SPGame} PROPERTIES PREFIX "")\nendif()\n''', "OAGIN_ANDROID_NATIVE_PORT_JKA_PREFIX")
    p = root / "codeJK2/game/CMakeLists.txt"
    replace_once(p, '''if(NOT MSVC)\n\t# remove "lib" prefix for .so/.dylib files\n\tset_target_properties(${JK2SPGame} PROPERTIES PREFIX "")\nendif()\n''', '''if(NOT MSVC AND NOT ANDROID)\n\t# remove "lib" prefix for desktop .so/.dylib files; Android needs lib*.so\n\tset_target_properties(${JK2SPGame} PROPERTIES PREFIX "")\nendif()\n''', "OAGIN_ANDROID_NATIVE_PORT_JO_PREFIX")


    p = root / "codemp/mp3code/towave.c"
    replace_once(p, '''#ifdef __linux__\n#include <sys/ioctl.h>\n#include <sys/soundcard.h>\n#include <fcntl.h>\n#include <errno.h>\n#endif''', '''#ifdef __linux__\n#include <sys/ioctl.h>\n/* OAGIN_ANDROID_NATIVE_PORT_MP3_NO_OSS_HEADER */\n#if !defined(__ANDROID__)\n#include <sys/soundcard.h>\n#endif\n#include <fcntl.h>\n#include <errno.h>\n#endif''', "OAGIN_ANDROID_NATIVE_PORT_MP3_NO_OSS_HEADER")

    # OAGIN_ANDROID_NATIVE_PORT_JKA_MP
    p = root / "codemp/CMakeLists.txt"
    replace_once(p, '''\tif (NOT WIN32)\n\t\t# OpenGL\n\t\tfind_package(OpenGL REQUIRED)\n\t\tset(MPEngineIncludeDirectories \${MPEngineIncludeDirectories} \${OPENGL_INCLUDE_DIR})\n\t\tset(MPEngineLibraries \${MPEngineLibraries} \${OPENGL_LIBRARIES})\n\tendif()\n''', '''\tif(ANDROID)\n\t\tset(MPEngineIncludeDirectories \${MPEngineIncludeDirectories} \${OAGIN_GL4ES_SOURCE_DIR}/include)\n\t\tset(MPEngineLibraries \${MPEngineLibraries} GL)\n\telseif (NOT WIN32)\n\t\t# OpenGL\n\t\tfind_package(OpenGL REQUIRED)\n\t\tset(MPEngineIncludeDirectories \${MPEngineIncludeDirectories} \${OPENGL_INCLUDE_DIR})\n\t\tset(MPEngineLibraries \${MPEngineLibraries} \${OPENGL_LIBRARIES})\n\tendif()\n''', "OAGIN_ANDROID_NATIVE_PORT_MP_ENGINE_GL")
    replace_once(p, '''\tif(UseInternalSDL2)\n''', '''\tif(ANDROID)\n\t\tset(MPEngineIncludeDirectories \${MPEngineIncludeDirectories} \${OAGIN_SDL2_SOURCE_DIR}/include)\n\t\tset(MPEngineLibraries \${MPEngineLibraries} SDL2)\n\telseif(UseInternalSDL2)\n''', "OAGIN_ANDROID_NATIVE_PORT_MP_ENGINE_SDL")
    replace_once(p, '''\tif(WIN32)\n\t\tset(MPEngineWin32Files\n\t\t\t"\${MPDir}/win32/resource.h"\n\t\t\t"\${MPDir}/win32/openjk.rc"\n\t\t\t"\${SharedDir}/sys/win_manifest.manifest"\n\t\t\t)\n\n\t\tset(MPEngineFiles \${MPEngineFiles} \${MPEngineWin32Files})\n\t\tsource_group("win32" FILES \${MPEngineWin32Files})\n\n\t\tset(MPEngineSysFiles\n\t\t\t\${MPEngineSysFiles}\n\t\t\t"\${SharedDir}/sys/sys_win32.cpp"\n\t\t\t"\${SharedDir}/sys/con_passive.cpp"\n\t\t\t)\n\telse(WIN32)\n\t\tset(MPEngineSysFiles\n\t\t\t\${MPEngineSysFiles}\n\t\t\t"\${SharedDir}/sys/sys_unix.cpp"\n\t\t\t"\${SharedDir}/sys/con_tty.cpp"\n\t\t\t)\n\tendif(WIN32)\n''', '''\tif(WIN32)\n\t\tset(MPEngineWin32Files\n\t\t\t"\${MPDir}/win32/resource.h"\n\t\t\t"\${MPDir}/win32/openjk.rc"\n\t\t\t"\${SharedDir}/sys/win_manifest.manifest"\n\t\t\t)\n\n\t\tset(MPEngineFiles \${MPEngineFiles} \${MPEngineWin32Files})\n\t\tsource_group("win32" FILES \${MPEngineWin32Files})\n\n\t\tset(MPEngineSysFiles\n\t\t\t\${MPEngineSysFiles}\n\t\t\t"\${SharedDir}/sys/sys_win32.cpp"\n\t\t\t"\${SharedDir}/sys/con_passive.cpp"\n\t\t\t)\n\telseif(ANDROID)\n\t\tset(MPEngineSysFiles\n\t\t\t\${MPEngineSysFiles}\n\t\t\t"\${SharedDir}/sys/sys_unix.cpp"\n\t\t\t"\${SharedDir}/sys/con_passive.cpp"\n\t\t\t)\n\telse()\n\t\tset(MPEngineSysFiles\n\t\t\t\${MPEngineSysFiles}\n\t\t\t"\${SharedDir}/sys/sys_unix.cpp"\n\t\t\t"\${SharedDir}/sys/con_tty.cpp"\n\t\t\t)\n\tendif()\n''', "OAGIN_ANDROID_NATIVE_PORT_MP_ENGINE_SYS")
    replace_once(p, '''\tif(WIN32)\n\t\tadd_executable(\${MPEngine} WIN32 \${MPEngineFiles})\n''', '''\tif(ANDROID)\n\t\tadd_library(\${MPEngine} SHARED \${MPEngineFiles})\n\telseif(WIN32)\n\t\tadd_executable(\${MPEngine} WIN32 \${MPEngineFiles})\n''', "OAGIN_ANDROID_NATIVE_PORT_MP_ENGINE_SHARED")
    replace_once(p, '''\tif(MakeApplicationBundles)\n\t\tinstall(CODE "\n''', '''\tif(ANDROID)\n\t\tinstall(TARGETS \${MPEngine} LIBRARY DESTINATION . COMPONENT \${JKAMPClientComponent})\n\telseif(MakeApplicationBundles)\n\t\tinstall(CODE "\n''', "OAGIN_ANDROID_NATIVE_PORT_MP_ENGINE_INSTALL")
    inject_after(p, '''\ttarget_link_libraries(\${MPEngine} \${MPEngineLibraries})\n''', '''\t# OAGIN_ANDROID_NATIVE_PORT_MP_ENGINE_LINK\n\tif(ANDROID)\n\t\ttarget_link_libraries(\${MPEngine} android log EGL GLESv1_CM GLESv2 dl m)\n\tendif()\n''', "OAGIN_ANDROID_NATIVE_PORT_MP_ENGINE_LINK")

    p = root / "codemp/rd-vanilla/CMakeLists.txt"
    replace_once(p, '''find_package(OpenGL REQUIRED)\nset(MPVanillaRendererIncludeDirectories \${MPVanillaRendererIncludeDirectories} \${OPENGL_INCLUDE_DIR})\nset(MPVanillaRendererLibraries \${MPVanillaRendererLibraries} \${OPENGL_LIBRARIES})\n''', '''if(ANDROID)\n\tset(MPVanillaRendererIncludeDirectories \${MPVanillaRendererIncludeDirectories} \${OAGIN_GL4ES_SOURCE_DIR}/include)\n\tset(MPVanillaRendererLibraries \${MPVanillaRendererLibraries} GL GLESv1_CM GLESv2 EGL log android)\nelse()\n\tfind_package(OpenGL REQUIRED)\n\tset(MPVanillaRendererIncludeDirectories \${MPVanillaRendererIncludeDirectories} \${OPENGL_INCLUDE_DIR})\n\tset(MPVanillaRendererLibraries \${MPVanillaRendererLibraries} \${OPENGL_LIBRARIES})\nendif()\n''', "OAGIN_ANDROID_NATIVE_PORT_MP_RENDERER_GL")
    replace_once(p, '''if(NOT MSVC)\n\t# remove "lib" prefix for .so/.dylib files\n\tset_target_properties(\${MPVanillaRenderer} PROPERTIES PREFIX "")\nendif()\n''', '''if(NOT MSVC AND NOT ANDROID)\n\t# remove "lib" prefix for desktop .so/.dylib files; Android needs lib*.so\n\tset_target_properties(\${MPVanillaRenderer} PROPERTIES PREFIX "")\nendif()\n''', "OAGIN_ANDROID_NATIVE_PORT_MP_RENDERER_PREFIX")

    p = root / "codemp/game/CMakeLists.txt"
    replace_once(p, '''if(NOT MSVC)\n\t# remove "lib" prefix for .so/.dylib files\n\tset_target_properties(\${MPGame} PROPERTIES PREFIX "")\nendif()\n''', '''if(NOT MSVC AND NOT ANDROID)\n\t# remove "lib" prefix for desktop .so/.dylib files; Android needs lib*.so\n\tset_target_properties(\${MPGame} PROPERTIES PREFIX "")\nendif()\n''', "OAGIN_ANDROID_NATIVE_PORT_MP_GAME_PREFIX")

    p = root / "codemp/cgame/CMakeLists.txt"
    replace_once(p, '''if(NOT MSVC)\n\t# remove "lib" prefix for .so/.dylib files\n\tset_target_properties(\${MPCGame} PROPERTIES PREFIX "")\nendif()\n''', '''if(NOT MSVC AND NOT ANDROID)\n\t# remove "lib" prefix for desktop .so/.dylib files; Android needs lib*.so\n\tset_target_properties(\${MPCGame} PROPERTIES PREFIX "")\nendif()\n''', "OAGIN_ANDROID_NATIVE_PORT_MP_CGAME_PREFIX")

    p = root / "codemp/ui/CMakeLists.txt"
    replace_once(p, '''if(NOT MSVC)\n\t# remove "lib" prefix for .so/.dylib files\n\tset_target_properties(\${MPUI} PROPERTIES PREFIX "")\nendif()\n''', '''if(NOT MSVC AND NOT ANDROID)\n\t# remove "lib" prefix for desktop .so/.dylib files; Android needs lib*.so\n\tset_target_properties(\${MPUI} PROPERTIES PREFIX "")\nendif()\n''', "OAGIN_ANDROID_NATIVE_PORT_MP_UI_PREFIX")

    p = root / "codemp/rd-vanilla/qgl.h"
    replace_once(p, '''#elif defined( __linux__ )\n#\tinclude <GL/gl.h>\n#\tinclude <GL/glx.h>\n''', '''#elif defined(__ANDROID__)\n#\tinclude <GL/gl.h>\n#elif defined( __linux__ )\n#\tinclude <GL/gl.h>\n#\tinclude <GL/glx.h>\n''', "OAGIN_ANDROID_NATIVE_PORT_MP_GL_HEADERS")

    p = root / "codemp/client/cl_main.cpp"
    replace_once(p, '''\tCom_sprintf( dllName, sizeof( dllName ), "%s_" ARCH_STRING DLL_EXT, cl_renderer->string );\n''', '''#if defined(__ANDROID__)\n\t// OAGIN_ANDROID_NATIVE_PORT_MP_RENDERER_LOAD\n\tCom_sprintf( dllName, sizeof( dllName ), "%s", cl_renderer->string );\n#else\n\tCom_sprintf( dllName, sizeof( dllName ), "%s_" ARCH_STRING DLL_EXT, cl_renderer->string );\n#endif\n''', "OAGIN_ANDROID_NATIVE_PORT_MP_RENDERER_LOAD")
    replace_once(p, '''\t\tCom_sprintf( dllName, sizeof( dllName ), DEFAULT_RENDER_LIBRARY "_" ARCH_STRING DLL_EXT );\n''', '''#if defined(__ANDROID__)\n\t\tCom_sprintf( dllName, sizeof( dllName ), "%s", DEFAULT_RENDER_LIBRARY );\n#else\n\t\tCom_sprintf( dllName, sizeof( dllName ), DEFAULT_RENDER_LIBRARY "_" ARCH_STRING DLL_EXT );\n#endif\n''', "OAGIN_ANDROID_NATIVE_PORT_MP_RENDERER_FALLBACK")

    p = root / "code/client/cl_main.cpp"
    replace_once(p, '''\tCom_sprintf( dllName, sizeof( dllName ), "%s_" ARCH_STRING DLL_EXT, cl_renderer->string );\n''', '''#if defined(__ANDROID__)\n\tCom_sprintf( dllName, sizeof( dllName ), "%s", cl_renderer->string );\n#else\n\tCom_sprintf( dllName, sizeof( dllName ), "%s_" ARCH_STRING DLL_EXT, cl_renderer->string );\n#endif\n''', "OAGIN_ANDROID_NATIVE_PORT_RENDERER_LOAD")
    replace_once(p, '''\t\tCom_sprintf( dllName, sizeof( dllName ), DEFAULT_RENDER_LIBRARY "_" ARCH_STRING DLL_EXT );\n''', '''#if defined(__ANDROID__)\n\t\tCom_sprintf( dllName, sizeof( dllName ), "%s", DEFAULT_RENDER_LIBRARY );\n#else\n\t\tCom_sprintf( dllName, sizeof( dllName ), DEFAULT_RENDER_LIBRARY "_" ARCH_STRING DLL_EXT );\n#endif\n''', "OAGIN_ANDROID_NATIVE_PORT_RENDERER_FALLBACK")

    p = root / "code/rd-vanilla/qgl.h"
    replace_once(p, '''#elif defined( __linux__ )\n#\tinclude <GL/gl.h>\n#\tinclude <GL/glx.h>\n''', '''#elif defined(__ANDROID__)\n#\tinclude <GL/gl.h>\n#elif defined( __linux__ )\n#\tinclude <GL/gl.h>\n#\tinclude <GL/glx.h>\n''', "OAGIN_ANDROID_NATIVE_PORT_GL_HEADERS")

    p = root / "shared/sys/sys_main.cpp"
    replace_once(p, '#include "sys_local.h"\n', '#include "sys_local.h"\n#if defined(__ANDROID__)\n#include <SDL_main.h>\n#endif\n', "OAGIN_ANDROID_NATIVE_PORT_SDL_MAIN")
    replace_once(p, '''void *Sys_LoadLegacyGameDll( const char *name, VMMainProc **vmMain, SystemCallProc *systemcalls )
{
	void	*libHandle = NULL;
	char	filename[MAX_OSPATH];

	Com_sprintf (filename, sizeof(filename), "%s" ARCH_STRING DLL_EXT, name);

#if defined(_DEBUG)
	libHandle = Sys_LoadLibrary( filename );
	if ( !libHandle )
#endif''', '''void *Sys_LoadLegacyGameDll( const char *name, VMMainProc **vmMain, SystemCallProc *systemcalls )
{
	void	*libHandle = NULL;
	char	filename[MAX_OSPATH];

#if defined(__ANDROID__)
	// OAGIN_ANDROID_NATIVE_PORT_MP_LEGACY_MODULE_LOAD
	Com_sprintf(filename, sizeof(filename), "lib%s.so", name);
	libHandle = Sys_LoadAndroidNativeLibrary(filename);
#else
	Com_sprintf (filename, sizeof(filename), "%s" ARCH_STRING DLL_EXT, name);
#endif

#if defined(_DEBUG)
	if (!libHandle) libHandle = Sys_LoadLibrary( filename );
	if ( !libHandle )
#endif''', "OAGIN_ANDROID_NATIVE_PORT_MP_LEGACY_MODULE_LOAD")
    marker = f'''\n#if defined(__ANDROID__)\n// OAGIN_ANDROID_NATIVE_PORT_LIBRARY_HELPER\nstatic void *Sys_LoadAndroidNativeLibrary(const char *requestedName)\n{{\n\tconst char *directory = getenv("OAGIN_OPENJK_NATIVE_LIB_DIR");\n\tif (!directory || !directory[0] || !requestedName || !requestedName[0]) return NULL;\n\tconst char *base = strrchr(requestedName, '/');\n\tbase = base ? base + 1 : requestedName;\n\tif (!base[0] || strstr(base, "..")) return NULL;\n\tfor (const char *p = base; *p; ++p)\n\t\tif (!( (*p >= 'a' && *p <= 'z') || (*p >= 'A' && *p <= 'Z') ||\n\t\t       (*p >= '0' && *p <= '9') || *p == '_' || *p == '-' || *p == '+' || *p == '.')) return NULL;\n\tchar libraryName[MAX_QPATH];\n\tconst bool hasSo = strlen(base) >= 3 && !strcmp(base + strlen(base) - 3, ".so");\n\tif (!strncmp(base, "lib", 3)) Q_strncpyz(libraryName, base, sizeof(libraryName));\n\telse Com_sprintf(libraryName, sizeof(libraryName), "lib%s%s", base, hasSo ? "" : ".so");\n\tchar fullPath[MAX_OSPATH];\n\tCom_sprintf(fullPath, sizeof(fullPath), "%s/%s", directory, libraryName);\n\tvoid *library = Sys_LoadLibrary(fullPath);\n\t// With extractNativeLibs=false, Android may load directly from the APK.\n\t// SDLActivity already preloads these libraries, so also resolve by soname.\n\tif (!library) library = Sys_LoadLibrary(libraryName);\n\treturn library;\n}}\n#endif\n'''
    inject_before(p, 'void *Sys_LoadDll( const char *name, qboolean useSystemLib )\n{', marker, "OAGIN_ANDROID_NATIVE_PORT_LIBRARY_HELPER")
    inject_after(p, '\tif ( COM_CompareExtension( name, ".pk3" ) )\n\t{\n\t\tCom_Printf( S_COLOR_YELLOW "WARNING: Rejecting DLL named \\"%s\\"", name );\n\t\treturn NULL;\n\t}\n', '''\n// OAGIN_ANDROID_NATIVE_PORT_LIBRARY_CALL\n#if defined(__ANDROID__)\n\tdllhandle = Sys_LoadAndroidNativeLibrary(name);\n\tif (dllhandle) return dllhandle;\n#endif\n''', "OAGIN_ANDROID_NATIVE_PORT_LIBRARY_CALL")
    replace_once(p, '''\tCom_sprintf (filename, sizeof(filename), "%s" ARCH_STRING DLL_EXT, name);\n\n#if defined(MACOS_X) && !defined(_JK2EXE)\n''', '''#if defined(__ANDROID__)\n\tCom_sprintf(filename, sizeof(filename), "lib%s.so", name);\n#else\n\tCom_sprintf (filename, sizeof(filename), "%s" ARCH_STRING DLL_EXT, name);\n#endif\n\n#if defined(MACOS_X) && !defined(_JK2EXE)\n''', "OAGIN_ANDROID_NATIVE_PORT_GAME_DLL_NAME")
    replace_once(p, '''\t\tconst char *searchPaths[] = {\n\t\t\thomepath,\n#ifdef MACOS_X\n\t\t\tapppath,\n#endif\n\t\t\tbasepath,\n\t\t\tcdpath,\n\t\t};\n''', '''\t\tconst char *searchPaths[] = {\n#if defined(__ANDROID__)\n\t\t\tgetenv("OAGIN_OPENJK_NATIVE_LIB_DIR") ? getenv("OAGIN_OPENJK_NATIVE_LIB_DIR") : "",\n#endif\n\t\t\thomepath,\n#ifdef MACOS_X\n\t\t\tapppath,\n#endif\n\t\t\tbasepath,\n\t\t\tcdpath,\n\t\t};\n''', "OAGIN_ANDROID_NATIVE_PORT_GAME_DLL_PATH")

    # Modern APK packaging may keep native libraries unextracted in the APK.
    # The Android Activity preloads SP game modules with System.loadLibrary; after the
    # filesystem lookup fails, reopen that already-loaded object by SONAME.
    game_dll_load_anchor = (
        "\t\tif ( !libHandle )\n"
        "\t\t\treturn NULL;\n"
        "\t}\n\n"
        "\t*GetGameAPI = (GetGameAPIProc *)Sys_LoadFunction( libHandle, \"GetGameAPI\" );\n"
    )
    game_dll_fallback = (
        "\t\t// OAGIN_ANDROID_NATIVE_PORT_GAME_DLL_SONAME_FALLBACK\n"
        "#if defined(__ANDROID__)\n"
        "\t\tif (!libHandle) libHandle = Sys_LoadAndroidNativeLibrary(filename);\n"
        "#endif\n"
    )
    inject_before(p, game_dll_load_anchor, game_dll_fallback,
                  "OAGIN_ANDROID_NATIVE_PORT_GAME_DLL_SONAME_FALLBACK")

    # GL4ES provides legacy desktop OpenGL entry points on top of the GLES
    # context created by SDL. SDL_GL_GetProcAddress alone returns GLES symbols,
    # so resolve renderer entry points from the explicitly packaged libGL.so.
    p = root / "shared/sdl/sdl_window.cpp"
    replace_once(p, '#include "sdl_icon.h"\n', '#include "sdl_icon.h"\n#if defined(__ANDROID__)\n#include <dlfcn.h>\n#include <cstdlib>\n#endif\n', "OAGIN_ANDROID_NATIVE_PORT_GL4ES_DLSYM_INCLUDE")
    replace_once(p, '''void *WIN_GL_GetProcAddress( const char *proc )
{
	return SDL_GL_GetProcAddress( proc );
}
''', '''// OAGIN_ANDROID_NATIVE_PORT_GL4ES_PROC_RESOLVER
void *WIN_GL_GetProcAddress( const char *proc )
{
#if defined(__ANDROID__)
	typedef void *(*OaginGL4ESGetProcAddress)(const char *);
	static void *gl4esHandle = NULL;
	static OaginGL4ESGetProcAddress gl4esGetProcAddress = NULL;
	if (!gl4esHandle)
	{
		const char *nativeDir = getenv("OAGIN_OPENJK_NATIVE_LIB_DIR");
		if (nativeDir && nativeDir[0])
		{
			char gl4esPath[MAX_OSPATH];
			Com_sprintf(gl4esPath, sizeof(gl4esPath), "%s/libGL.so", nativeDir);
			// OAGIN_ANDROID_GL4ES_PRIVATE_LIBRARY_FIRST
			// The extracted OAgin library must win over any platform/vendor libGL.so.
			gl4esHandle = dlopen(gl4esPath, RTLD_NOW | RTLD_LOCAL);
		}
		// With extractNativeLibs=false, Android may expose the already loaded SONAME instead.
		if (!gl4esHandle) gl4esHandle = dlopen("libGL.so", RTLD_NOW | RTLD_LOCAL);
		if (gl4esHandle)
		{
			gl4esGetProcAddress = (OaginGL4ESGetProcAddress)dlsym(
					gl4esHandle, "gl4es_GetProcAddress");
		}
	}
	if (gl4esHandle)
	{
		// OAGIN_ANDROID_GL4ES_EXTENSION_PROC_ADDRESS
		// GL4ES resolves its generated EXT/ARB aliases here, not through SDL's GLES-only resolver.
		if (gl4esGetProcAddress)
		{
			void *symbol = gl4esGetProcAddress(proc);
			if (symbol) return symbol;
		}
		void *symbol = dlsym(gl4esHandle, proc);
		if (symbol) return symbol;
	}
#endif
	return SDL_GL_GetProcAddress( proc );
}
''', "OAGIN_ANDROID_NATIVE_PORT_GL4ES_PROC_RESOLVER")

    # GL_EXT_compiled_vertex_array is an optimization, not a required GL entry-point set.
    # Android must fall back to the renderer's glArrayElement path instead of aborting.
    renderer_fallback = '''			Com_Printf ("...using GL_EXT_compiled_vertex_array\n" );
			qglLockArraysEXT = ( PFNGLLOCKARRAYSEXTPROC ) ri.GL_GetProcAddress( "glLockArraysEXT" );
			qglUnlockArraysEXT = ( PFNGLUNLOCKARRAYSEXTPROC ) ri.GL_GetProcAddress( "glUnlockArraysEXT" );
			if (!qglLockArraysEXT || !qglUnlockArraysEXT) {
				Com_Error (ERR_FATAL, "bad getprocaddress");
			}'''
    renderer_fallback_replacement = '''			qglLockArraysEXT = ( PFNGLLOCKARRAYSEXTPROC ) ri.GL_GetProcAddress( "glLockArraysEXT" );
			qglUnlockArraysEXT = ( PFNGLUNLOCKARRAYSEXTPROC ) ri.GL_GetProcAddress( "glUnlockArraysEXT" );
			if (!qglLockArraysEXT || !qglUnlockArraysEXT) {
#if defined(__ANDROID__)
				// OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK
				// This is an optional vertex-array optimization; retain the safe glArrayElement path.
				qglLockArraysEXT = NULL;
				qglUnlockArraysEXT = NULL;
				Com_Printf("...compiled vertex arrays unavailable; using legacy vertex submission\n");
#else
				Com_Error (ERR_FATAL, "bad getprocaddress");
#endif
			} else {
				Com_Printf ("...using GL_EXT_compiled_vertex_array\n" );
			}'''
    for renderer_path in (
        root / "code/rd-vanilla/tr_init.cpp",
        root / "codemp/rd-vanilla/tr_init.cpp",
    ):
        replace_once(renderer_path, renderer_fallback, renderer_fallback_replacement,
                     "OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK")

    # Android full-screen menus use KEYCATCH_UI with an absolute SDL cursor.
    # Keep relative capture for gameplay only, but continue forwarding pointer
    # deltas while the UI catcher is active so Android touch taps reach menus.
    p = root / "shared/sdl/sdl_input.cpp"
    replace_once(p, """\tif( !Cvar_VariableIntegerValue("r_fullscreen") )
\t\tSDL_ShowCursor( 1 );
""", """#if defined(__ANDROID__)
\t// OAGIN_ANDROID_MENU_CURSOR_VISIBLE
\tif( !Cvar_VariableIntegerValue("r_fullscreen") || ( Key_GetCatcher( ) & KEYCATCH_UI ) )
#else
\tif( !Cvar_VariableIntegerValue("r_fullscreen") )
#endif
\t\tSDL_ShowCursor( 1 );
""", "OAGIN_ANDROID_MENU_CURSOR_VISIBLE")
    replace_once(p, """\t\tSDL_SetRelativeMouseMode( SDL_TRUE );
\t\tSDL_SetWindowGrab( SDL_window, SDL_TRUE );

\t\tIN_GobbleMotionEvents( );
""", """\t\tSDL_SetRelativeMouseMode( SDL_TRUE );
#if defined(__ANDROID__)
\t\t// OAGIN_ANDROID_GAMEPLAY_CURSOR_HIDDEN
\t\tSDL_ShowCursor( 0 );
#endif
\t\tSDL_SetWindowGrab( SDL_window, SDL_TRUE );

\t\tIN_GobbleMotionEvents( );
""", "OAGIN_ANDROID_GAMEPLAY_CURSOR_HIDDEN")
    replace_once(p, """\t\t\tcase SDL_MOUSEMOTION:
\t\t\t\tif ( mouseActive )
""", """\t\t\tcase SDL_MOUSEMOTION:
#if defined(__ANDROID__)
\t\t\t\t// OAGIN_ANDROID_MENU_MOUSE_MOTION: allow absolute touch-cursor motion
\t\t\t\t// while the UI catcher is active and relative capture is disabled.
\t\t\t\tif ( mouseActive || ( Key_GetCatcher( ) & KEYCATCH_UI ) )
#else
\t\t\t\tif ( mouseActive )
#endif
""", "OAGIN_ANDROID_MENU_MOUSE_MOTION")
    replace_once(p, """\telse if( !cls.glconfig.isFullscreen && loading && !cls.cursorActive )
\t{
\t\t// Loading in windowed mode
\t\tIN_DeactivateMouse( );
\t}
\telse if( !( SDL_GetWindowFlags( SDL_window ) & SDL_WINDOW_INPUT_FOCUS ) )
""", """\telse if( !cls.glconfig.isFullscreen && loading && !cls.cursorActive )
\t{
\t\t// Loading in windowed mode
\t\tIN_DeactivateMouse( );
\t}
#if defined(__ANDROID__)
\telse if( Key_GetCatcher( ) & KEYCATCH_UI )
\t{
\t\t// OAGIN_ANDROID_MENU_MOUSE_MODE: full-screen menus need an absolute cursor.
\t\tIN_DeactivateMouse( );
\t}
#endif
\telse if( !( SDL_GetWindowFlags( SDL_window ) & SDL_WINDOW_INPUT_FOCUS ) )
""", "OAGIN_ANDROID_MENU_MOUSE_MODE")

    # SDL2 Android requires the main TU to export SDL_main via SDL_main.h.
    # Ensure the patch has landed at the intended sites before returning.
    checks = {
        "top-level Android CMake options": (root / "CMakeLists.txt", "OAGIN_ANDROID_NATIVE_PORT_OPTIONS"),
        "Jedi Academy Android multiplayer options": (root / "CMakeLists.txt", "set(BuildMPEngine ON CACHE BOOL \"\" FORCE)"),
        "Android MP3 decoder excludes OSS-only header": (root / "codemp/mp3code/towave.c", "OAGIN_ANDROID_NATIVE_PORT_MP3_NO_OSS_HEADER"),
        "Jedi Academy Android MP client shared library": (root / "codemp/CMakeLists.txt", "add_library(${MPEngine} SHARED ${MPEngineFiles})"),
        "Jedi Academy Android MP renderer OpenGL bridge": (root / "codemp/rd-vanilla/CMakeLists.txt", "${OAGIN_GL4ES_SOURCE_DIR}/include"),
        "Jedi Academy Android renderer SONAME": (root / "codemp/client/cl_main.cpp", "OAGIN_ANDROID_NATIVE_PORT_MP_RENDERER_LOAD"),
        "Jedi Academy Android module prefix": (root / "codemp/game/CMakeLists.txt", "NOT ANDROID"),
        "Android engine shared-library target": (root / "code/CMakeLists.txt", "add_library(${ProjectName} SHARED ${SPEngineFiles})"),
        "Android GL4ES renderer linkage": (root / "code/rd-vanilla/CMakeLists.txt", "${OAGIN_GL4ES_SOURCE_DIR}/include"),
        "Android OpenJK dynamic module lookup": (root / "shared/sys/sys_main.cpp", "Sys_LoadAndroidNativeLibrary"),
        "Android renderer module SONAME fallback": (root / "shared/sys/sys_main.cpp", "Sys_LoadLibrary(libraryName)"),
        "Android SP game module SONAME fallback": (root / "shared/sys/sys_main.cpp", "OAGIN_ANDROID_NATIVE_PORT_GAME_DLL_SONAME_FALLBACK"),
        "Android MP legacy cgame/UI/game module SONAME loader": (root / "shared/sys/sys_main.cpp", "OAGIN_ANDROID_NATIVE_PORT_MP_LEGACY_MODULE_LOAD"),
        "SDL Android native main export": (root / "shared/sys/sys_main.cpp", "#include <SDL_main.h>"),
        "GL4ES legacy OpenGL resolver": (root / "shared/sdl/sdl_window.cpp", "OAGIN_ANDROID_NATIVE_PORT_GL4ES_PROC_RESOLVER"),
        "GL4ES private library is resolved before global SONAME": (root / "shared/sdl/sdl_window.cpp", "OAGIN_ANDROID_GL4ES_PRIVATE_LIBRARY_FIRST"),
        "GL4ES extension resolver is used": (root / "shared/sdl/sdl_window.cpp", "OAGIN_ANDROID_GL4ES_EXTENSION_PROC_ADDRESS"),
        "Jedi Outcast SP optional vertex-array fallback": (root / "code/rd-vanilla/tr_init.cpp", "OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK"),
        "Jedi Outcast MP optional vertex-array fallback": (root / "codemp/rd-vanilla/tr_init.cpp", "OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK"),
        "OpenJK full-screen menu cursor mode": (root / "shared/sdl/sdl_input.cpp", "OAGIN_ANDROID_MENU_MOUSE_MODE"),
        "OpenJK menu cursor is visible": (root / "shared/sdl/sdl_input.cpp", "OAGIN_ANDROID_MENU_CURSOR_VISIBLE"),
        "OpenJK menu receives SDL mouse motion": (root / "shared/sdl/sdl_input.cpp", "OAGIN_ANDROID_MENU_MOUSE_MOTION"),
        "OpenJK gameplay cursor is hidden": (root / "shared/sdl/sdl_input.cpp", "OAGIN_ANDROID_GAMEPLAY_CURSOR_HIDDEN"),
    }
    for label, (path, needle) in checks.items():
        if needle not in path.read_text(encoding="utf-8"):
            raise RuntimeError(f"post-patch verification failed: {label}")
    print("PASS: OpenJK Android source patch applied and verified.")
    print("Targets: Jedi Academy MP + Jedi Academy SP + Jedi Outcast SP, ARM64 shared libraries.")

if __name__ == "__main__":
    main()
