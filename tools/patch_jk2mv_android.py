#!/usr/bin/env python3
"""Idempotent Android patcher for pinned JK2MV + MVSDK sources."""
from __future__ import annotations
import argparse
from pathlib import Path

def unmask(s: str) -> str:
    return s.replace("@{", "$" + "{")

def read(p: Path) -> str:
    if not p.is_file(): raise RuntimeError(f"required JK2MV source is missing: {p}")
    return p.read_text(encoding="utf-8")

def write(p: Path, s: str) -> None:
    p.write_text(s, encoding="utf-8", newline="\n")

def replace(p: Path, old: str, new: str, marker: str) -> None:
    s = read(p); old = unmask(old); new = unmask(new)
    if marker in s or new in s: return
    if old not in s: raise RuntimeError(f"upstream anchor not found ({marker}): {p}")
    write(p, s.replace(old, new, 1))

def inject(p: Path, anchor: str, addition: str, marker: str) -> None:
    s = read(p); anchor = unmask(anchor); addition = unmask(addition)
    if marker in s: return
    if anchor not in s: raise RuntimeError(f"upstream anchor not found ({marker}): {p}")
    write(p, s.replace(anchor, anchor + addition, 1))

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, type=Path)
    root = ap.parse_args().source.resolve()
    cm = root / "CMakeLists.txt"
    src = root / "src/CMakeLists.txt"
    sdk = root / "src/mvsdk/CMakeLists.txt"
    sysmain = root / "src/sys/sys_main.cpp"
    sysunix = root / "src/sys/sys_unix.cpp"
    window = root / "src/sdl/sdl_window.cpp"
    sound = root / "src/client/snd_local.h"
    required = [cm, src, sdk, sysmain, sysunix, window, sound,
        root / "assets/CMakeLists.txt",
        root / "src/mvsdk/code/game/CMakeLists.txt",
        root / "src/mvsdk/code/cgame/CMakeLists.txt",
        root / "src/mvsdk/code/ui/CMakeLists.txt"]
    missing = [str(p) for p in required if not p.is_file()]
    if missing: raise SystemExit("ERROR: incomplete JK2MV/MVSDK source tree: " + ", ".join(missing))

    # The JK2MV CMake project can be nested below OpenJK; rebase source roots.
    s = read(cm)
    if "OAGIN_ANDROID_NATIVE_PORT_ROOT" not in s:
        s = s.replace(unmask("@{CMAKE_SOURCE_DIR}"), unmask("@{CMAKE_CURRENT_SOURCE_DIR}"))
        anchor = unmask("project(@{ProjectName})\n")
        if anchor not in s: raise RuntimeError("JK2MV project() anchor not found")
        block = unmask("""
# OAGIN_ANDROID_NATIVE_PORT_ROOT
if(ANDROID)
  set(CMAKE_POSITION_INDEPENDENT_CODE ON)
  set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "@{CMAKE_BINARY_DIR}/oagin-native-libs")
  set(CMAKE_SHARED_LINKER_FLAGS "@{CMAKE_SHARED_LINKER_FLAGS} -Wl,-z,max-page-size=16384")
  set(CMAKE_MODULE_LINKER_FLAGS "@{CMAKE_MODULE_LINKER_FLAGS} -Wl,-z,max-page-size=16384")
  set(BuildPortableVersion ON CACHE BOOL "" FORCE)
  set(BuildMVMP ON CACHE BOOL "" FORCE)
  set(BuildMVDED OFF CACHE BOOL "" FORCE)
  set(BuildMVSDK ON CACHE BOOL "" FORCE)
endif()
""")
        write(cm, s.replace(anchor, anchor + block, 1))

    for p in (src, root / "assets/CMakeLists.txt"):
        s = read(p)
        if "OAGIN_ANDROID_NATIVE_PORT_PROJECT_ROOT" not in s:
            s = s.replace(unmask("@{CMAKE_BINARY_DIR}"), unmask("@{PROJECT_BINARY_DIR}"))
            s = s.replace(unmask("@{CMAKE_SOURCE_DIR}"), unmask("@{PROJECT_SOURCE_DIR}"))
            write(p, "# OAGIN_ANDROID_NATIVE_PORT_PROJECT_ROOT\n" + s)

    # QVM compilers are host binaries; use the native ARM64 MVSDK modules.
    replace(sdk,
        '''if(NOT InMV)
\toption(BuildQVMs "Whether to create targets for building QVM files" ON)
else()
\tset(BuildQVMs ON)
endif()
''',
        '''if(NOT InMV)
\toption(BuildQVMs "Whether to create targets for building QVM files" ON)
elseif(ANDROID)
\tset(BuildQVMs OFF)
else()
\tset(BuildQVMs ON)
endif()
''', "OAGIN_ANDROID_NATIVE_PORT_DISABLE_CROSS_QVM")

    replace(sound, "#define USE_OPENAL\n",
        "#if !defined(__ANDROID__)\n#define USE_OPENAL\n#endif\n",
        "OAGIN_ANDROID_NATIVE_PORT_SDL_AUDIO")
    inject(sysmain, '#ifndef DEDICATED\n#include "SDL.h"\n#endif\n',
        '#if defined(__ANDROID__)\n#include <SDL_main.h>\n#endif\n',
        "OAGIN_ANDROID_NATIVE_PORT_SDL_MAIN")

    # Android lifecycle does not use a forked desktop crash logger.
    replace(sysunix,
        '''\tint\t\tcrashfd[2];
\tpid_t\tcrashpid;

\tif (pipe(crashfd) == -1) {
\t\tperror("pipe()");
\t\tgoto skip_crash;
\t}

\tif ((crashpid = fork()) == -1) {
\t\tperror("fork()");
\t\tgoto skip_crash;
\t}

\tif (crashpid == 0) {
\t\tclose(crashfd[1]);
\t\tcrashlogfd = crashfd[0];
\t\tSys_CrashLogger(argc, argv);
\t} else {
\t\tclose(crashfd[0]);
\t\tcrashlogfd = crashfd[1];
\t}
skip_crash:
''',
        '''#if !defined(__ANDROID__)
\tint\t\tcrashfd[2];
\tpid_t\tcrashpid;
\tif (pipe(crashfd) == -1) { perror("pipe()"); goto skip_crash; }
\tif ((crashpid = fork()) == -1) { perror("fork()"); goto skip_crash; }
\tif (crashpid == 0) {
\t\tclose(crashfd[1]); crashlogfd = crashfd[0]; Sys_CrashLogger(argc, argv);
\t} else {
\t\tclose(crashfd[0]); crashlogfd = crashfd[1];
\t}
skip_crash:
#endif
''', "OAGIN_ANDROID_NATIVE_PORT_NO_FORK_CRASH_LOGGER")

    # Java loads modules from the APK before SDL_main; resolve their SONAMEs.
    inject(sysunix,
        "\t\tlibHandle = dlopen(filePath, RTLD_NOW);\n\t\tif (!libHandle) {\n",
        '''#if defined(__ANDROID__)
\t\t\tchar soname[MAX_QPATH];
\t\t\tCom_sprintf(soname, sizeof(soname), "lib%s", filename);
\t\t\tlibHandle = dlopen(soname, RTLD_NOW);
#endif
\t\tif (!libHandle) {
''', "OAGIN_ANDROID_NATIVE_PORT_MODULE_SONAME")
    inject(sysunix,
        "\t\tlibHandle = dlopen(lpath, RTLD_NOW);\n\t\tif (!libHandle) {\n",
        '''#if defined(__ANDROID__)
\t\t\tchar soname[MAX_QPATH];
\t\t\tCom_sprintf(soname, sizeof(soname), "lib%s", filename);
\t\t\tlibHandle = dlopen(soname, RTLD_NOW);
#endif
\t\tif (!libHandle) {
''', "OAGIN_ANDROID_NATIVE_PORT_MV_MODULE_SONAME")

    # Reuse OAgin's SDL2/GL4ES targets and skip the OpenAL SDK on Android.
    s = read(src)
    if "OAGIN_ANDROID_NATIVE_PORT_GRAPHICS_AUDIO" not in s:
        old = unmask('''\t# OpenGL
\tset(OpenGL_GL_PREFERENCE GLVND)
\tfind_package(OpenGL)
\tif(NOT OPENGL_FOUND)
\t\tmessage(FATAL_ERROR "OpenGL dev files not found!")
\tendif()
\tset(MVMPIncludeDirs @{MVMPIncludeDirs} @{OPENGL_INCLUDE_DIR})
\tset(MVMPLibraries @{MVMPLibraries} @{OPENGL_LIBRARIES})
\tif(UseInternalOpenAL)
\t\tset(MVMPLibraries @{MVMPLibraries} @{LIBDir}/OpenAL/lib/@{Architecture}/OpenAL32.lib)
\t\tset(MVMPIncludeDirs @{MVMPIncludeDirs} "@{LIBDir}/OpenAL/include")
\telse()
\t\tfind_package(OpenAL)
\t\tif(NOT OPENAL_FOUND)
\t\t\tmessage(FATAL_ERROR "OpenAL dev files not found!")
\t\tendif()
\t\tset(MVMPIncludeDirs @{MVMPIncludeDirs} @{OPENAL_INCLUDE_DIR})
\t\tset(MVMPLibraries @{MVMPLibraries} @{OPENAL_LIBRARY})
\tendif()
\t# SDL2
\tif(UseInternalSDL2)
''')
        new = unmask('''\t# OAGIN_ANDROID_NATIVE_PORT_GRAPHICS_AUDIO
\tif(ANDROID)
\t\tset(MVMPIncludeDirs @{MVMPIncludeDirs} @{OAGIN_GL4ES_SOURCE_DIR}/include @{OAGIN_SDL2_SOURCE_DIR}/include)
\t\tset(MVMPLibraries @{MVMPLibraries} GL SDL2)
\telse()
\t\tset(OpenGL_GL_PREFERENCE GLVND)
\t\tfind_package(OpenGL)
\t\tif(NOT OPENGL_FOUND)
\t\t\tmessage(FATAL_ERROR "OpenGL dev files not found!")
\t\tendif()
\t\tset(MVMPIncludeDirs @{MVMPIncludeDirs} @{OPENGL_INCLUDE_DIR})
\t\tset(MVMPLibraries @{MVMPLibraries} @{OPENGL_LIBRARIES})
\t\tif(UseInternalOpenAL)
\t\t\tset(MVMPLibraries @{MVMPLibraries} @{LIBDir}/OpenAL/lib/@{Architecture}/OpenAL32.lib)
\t\t\tset(MVMPIncludeDirs @{MVMPIncludeDirs} "@{LIBDir}/OpenAL/include")
\t\telse()
\t\t\tfind_package(OpenAL)
\t\t\tif(NOT OPENAL_FOUND)
\t\t\t\tmessage(FATAL_ERROR "OpenAL dev files not found!")
\t\t\tendif()
\t\t\tset(MVMPIncludeDirs @{MVMPIncludeDirs} @{OPENAL_INCLUDE_DIR})
\t\t\tset(MVMPLibraries @{MVMPLibraries} @{OPENAL_LIBRARY})
\t\tendif()
\tendif()
\t# SDL2
\tif(ANDROID)
\t\t# Supplied by parent OAgin CMake project.
\telseif(UseInternalSDL2)
''')
        if old not in s: raise RuntimeError(f"JK2MV OpenGL/OpenAL/SDL anchor not found: {src}")
        s = s.replace(old, new, 1)
        old_target = unmask('''\tif(WIN32)
\t\tadd_executable(@{MVMP} WIN32 @{MVMPFiles})
\telseif(APPLE AND NOT BuildPortableVersion)
''')
        new_target = unmask('''\tif(ANDROID)
\t\tadd_library(@{MVMP} SHARED @{MVMPFiles})
\telseif(WIN32)
\t\tadd_executable(@{MVMP} WIN32 @{MVMPFiles})
\telseif(APPLE AND NOT BuildPortableVersion)
''')
        if old_target not in s: raise RuntimeError(f"JK2MV engine target anchor not found: {src}")
        s = s.replace(old_target, new_target, 1)
        s = s.replace(unmask("\ttarget_link_libraries(@{MVMP} @{MVMPLibraries} @{JPEG_LIBRARIES} @{PNG_LIBRARIES} @{MINIZIP_LIBRARIES} @{ZLIB_LIBRARIES})\n"),
            unmask("\ttarget_link_libraries(@{MVMP} @{MVMPLibraries} @{JPEG_LIBRARIES} @{PNG_LIBRARIES} @{MINIZIP_LIBRARIES} @{ZLIB_LIBRARIES})\n\t# OAGIN_ANDROID_NATIVE_PORT_LINK\n\tif(ANDROID)\n\t\ttarget_link_libraries(@{MVMP} android log EGL GLESv1_CM GLESv2 dl m)\n\tendif()\n"), 1)
        s = s.replace(unmask("\tif(BuildMVSDK)\n\t\tadd_dependencies(@{MVMP} assetsmv2)\n\tendif()\n"),
            unmask("\tif(BuildMVSDK AND NOT ANDROID)\n\t\tadd_dependencies(@{MVMP} assetsmv2)\n\tendif()\n"), 1)
        s = s.replace(unmask('\tset_target_properties(@{MVMENU} PROPERTIES PREFIX "") # remove "lib" prefix for library files\n'),
            unmask('\tif(NOT ANDROID)\n\t\tset_target_properties(@{MVMENU} PROPERTIES PREFIX "")\n\tendif()\n'), 1)
        write(src, s)

    # Android keeps the standard lib prefix on the ARM64 MVSDK modules.
    for rel, target, marker in (
        ("src/mvsdk/code/game/CMakeLists.txt", "MVGAME", "OAGIN_ANDROID_NATIVE_PORT_GAME_PREFIX"),
        ("src/mvsdk/code/cgame/CMakeLists.txt", "MVCGAME", "OAGIN_ANDROID_NATIVE_PORT_CGAME_PREFIX"),
        ("src/mvsdk/code/ui/CMakeLists.txt", "MVUI", "OAGIN_ANDROID_NATIVE_PORT_UI_PREFIX"),
    ):
        p = root / rel
        old = 'if(NOT MSVC)\n\t# remove "lib" prefix for .so/.dylib files\n\tset_target_properties(@{' + target + '} PROPERTIES PREFIX "")\nendif()\n'
        new = 'if(NOT MSVC AND NOT ANDROID)\n\t# Desktop modules are prefix-less; Android packages lib*.so.\n\tset_target_properties(@{' + target + '} PROPERTIES PREFIX "")\nendif()\n'
        replace(p, old, new, marker)

    # Force GLES2/EGL for Android; GL4ES supplies legacy GL entry points.
    replace(window,
        '''\t\t\tif ( windowDesc->gl.majorVersion )
\t\t\t{
\t\t\t\tint compactVersion = windowDesc->gl.majorVersion * 100 + windowDesc->gl.minorVersion * 10;
\t\t\t\tSDL_GL_SetAttribute( SDL_GL_CONTEXT_MAJOR_VERSION, windowDesc->gl.majorVersion );
\t\t\t\tSDL_GL_SetAttribute( SDL_GL_CONTEXT_MINOR_VERSION, windowDesc->gl.minorVersion );
\t\t\t\tif ( windowDesc->gl.profile == GLPROFILE_ES || compactVersion >= 320 )
\t\t\t\t{
\t\t\t\t\tint profile;
\t\t\t\t\tswitch ( windowDesc->gl.profile )
\t\t\t\t\t{
\t\t\t\t\tdefault:
\t\t\t\t\tcase GLPROFILE_COMPATIBILITY: profile = SDL_GL_CONTEXT_PROFILE_COMPATIBILITY; break;
\t\t\t\t\tcase GLPROFILE_CORE: profile = SDL_GL_CONTEXT_PROFILE_CORE; break;
\t\t\t\t\tcase GLPROFILE_ES: profile = SDL_GL_CONTEXT_PROFILE_ES; break;
\t\t\t\t\t}
\t\t\t\t\tSDL_GL_SetAttribute( SDL_GL_CONTEXT_PROFILE_MASK, profile );
\t\t\t\t}
\t\t\t}
''',
        '''#if defined(__ANDROID__)
\t\t\t/* OAGIN_ANDROID_NATIVE_PORT_GLES_CONTEXT */
\t\t\tSDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION, 2);
\t\t\tSDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION, 0);
\t\t\tSDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK, SDL_GL_CONTEXT_PROFILE_ES);
#else
\t\t\tif ( windowDesc->gl.majorVersion )
\t\t\t{
\t\t\t\tint compactVersion = windowDesc->gl.majorVersion * 100 + windowDesc->gl.minorVersion * 10;
\t\t\t\tSDL_GL_SetAttribute( SDL_GL_CONTEXT_MAJOR_VERSION, windowDesc->gl.majorVersion );
\t\t\t\tSDL_GL_SetAttribute( SDL_GL_CONTEXT_MINOR_VERSION, windowDesc->gl.minorVersion );
\t\t\t\tif ( windowDesc->gl.profile == GLPROFILE_ES || compactVersion >= 320 )
\t\t\t\t{
\t\t\t\t\tint profile;
\t\t\t\t\tswitch ( windowDesc->gl.profile )
\t\t\t\t\t{
\t\t\t\t\tdefault: profile = SDL_GL_CONTEXT_PROFILE_COMPATIBILITY; break;
\t\t\t\t\tcase GLPROFILE_CORE: profile = SDL_GL_CONTEXT_PROFILE_CORE; break;
\t\t\t\t\tcase GLPROFILE_ES: profile = SDL_GL_CONTEXT_PROFILE_ES; break;
\t\t\t\t\t}
\t\t\t\t\tSDL_GL_SetAttribute( SDL_GL_CONTEXT_PROFILE_MASK, profile );
\t\t\t\t}
\t\t\t}
#endif
''', "OAGIN_ANDROID_NATIVE_PORT_GLES_CONTEXT")

    # Bundle compression and image dependencies for Android cross compilation.
    s = read(cm)
    if "OAGIN_ANDROID_NATIVE_PORT_BUNDLED_DEPS" not in s:
        anchor = unmask('\toption(UseInternalMiniZip "Whether to use the included minizip instead of a locally installed one" @{UseInternalMiniZipDefault})\n')
        if anchor not in s: raise RuntimeError("JK2MV bundled dependency option anchor not found")
        s = s.replace(anchor, anchor + '''
if(ANDROID)
  set(UseInternalPNG ON CACHE BOOL "" FORCE)
  set(UseInternalJPEG ON CACHE BOOL "" FORCE)
  set(UseInternalZLIB ON CACHE BOOL "" FORCE)
  set(UseInternalMiniZip ON CACHE BOOL "" FORCE)
endif()
# OAGIN_ANDROID_NATIVE_PORT_BUNDLED_DEPS
''', 1)
        write(cm, s)

    checks = [
        (cm, ["OAGIN_ANDROID_NATIVE_PORT_ROOT", "OAGIN_ANDROID_NATIVE_PORT_BUNDLED_DEPS"]),
        (src, ["OAGIN_ANDROID_NATIVE_PORT_GRAPHICS_AUDIO", "OAGIN_ANDROID_NATIVE_PORT_LINK", "add_library(@{MVMP} SHARED @{MVMPFiles})"]),
        (sdk, ["OAGIN_ANDROID_NATIVE_PORT_DISABLE_CROSS_QVM"]),
        (sysmain, ["OAGIN_ANDROID_NATIVE_PORT_SDL_MAIN"]),
        (sysunix, ["OAGIN_ANDROID_NATIVE_PORT_NO_FORK_CRASH_LOGGER", "OAGIN_ANDROID_NATIVE_PORT_MODULE_SONAME", "OAGIN_ANDROID_NATIVE_PORT_MV_MODULE_SONAME"]),
        (window, ["OAGIN_ANDROID_NATIVE_PORT_GLES_CONTEXT"]),
        (sound, ["OAGIN_ANDROID_NATIVE_PORT_SDL_AUDIO"]),
    ]
    for p, markers in checks:
        text = read(p)
        for marker in markers:
            if unmask(marker) not in text: raise RuntimeError(f"patch verification failed ({marker}): {p}")
    print("PASS: JK2MV Android patch applied (SDL2, GLES2/GL4ES, native modules, SDL audio, 16 KB alignment).")

if __name__ == "__main__":
    main()
