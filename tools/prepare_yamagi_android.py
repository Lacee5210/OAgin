#!/usr/bin/env python3
"""Prepare the pinned Yamagi Quake II + SDL2 source tree for OAgin's Android ARM64 build.

This script is deterministic and deliberately refuses unknown upstream layouts. It copies
SDL 2.32.10 Android Java sources, relocates their Java/JNI namespace, and applies only the
small Android host/loader/CMake integration required by OAgin.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
YAMAGI = ROOT / "yamagi-runtime/src/main/cpp/vendor/quake2-8.70"
SDL_ARCHIVE = ROOT / "third_party/sources/SDL2-2.32.10.tar.gz"
YAMAGI_SHA256 = "f1d7168b82f95f2f33c6ae935dad0b476bf9b9f54eb63947a5dbdd5e1b1732a5"
SDL_SHA256 = "5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def replace_once(path: Path, old: str, new: str, marker: str) -> None:
    text = path.read_text(encoding="utf-8")
    if marker in text or new in text:
        return
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"Refusing source drift: expected one patch anchor in {path}, found {count}: {old[:90]!r}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def patch_cmake() -> None:
    cmake = YAMAGI / "CMakeLists.txt"
    text = cmake.read_text(encoding="utf-8")
    if "OAGIN_YAMAGI_ANDROID_BEGIN" in text:
        # The source tree already has the main OAgin Android port. Apply any
        # subsequent idempotent hardening updates instead of returning early.
        soname_updates = (
            (
                'target_link_options(game PRIVATE "-Wl,-z,max-page-size=16384" "-Wl,-z,common-page-size=16384")',
                'target_link_options(game PRIVATE "-Wl,-soname,libgame.so" "-Wl,-z,max-page-size=16384" "-Wl,-z,common-page-size=16384")',
                "libgame.so",
            ),
            (
                'target_link_options(ref_gles3 PRIVATE "-Wl,-z,max-page-size=16384" "-Wl,-z,common-page-size=16384")',
                'target_link_options(ref_gles3 PRIVATE "-Wl,-soname,libref_gles3.so" "-Wl,-z,max-page-size=16384" "-Wl,-z,common-page-size=16384")',
                "libref_gles3.so",
            ),
        )
        for old, new, marker in soname_updates:
            if old in text:
                text = text.replace(old, new, 1)
            if new not in text:
                raise SystemExit(f"Yamagi Android SONAME hardening anchor missing: {marker}")
        cmake.write_text(text, encoding="utf-8")
        return

    old_sdl = '''if (SDL3_SUPPORT)
\tfind_package(SDL3 REQUIRED)
\tadd_definitions(-DUSE_SDL3)
else()
\tfind_package(SDL2 REQUIRED)
\tlist(APPEND yquake2IncludeDirectories "${SDL2_INCLUDE_DIR}/..")
\tlist(APPEND yquake2SDLLinkerFlags ${SDL2_LIBRARY})
endif()'''
    new_sdl = '''# OAGIN_YAMAGI_ANDROID_BEGIN
if(ANDROID)
\tif(NOT OAGIN_SDL2_SOURCE_DIR OR NOT EXISTS "${OAGIN_SDL2_SOURCE_DIR}/CMakeLists.txt")
\t\tmessage(FATAL_ERROR "OAgin requires OAGIN_SDL2_SOURCE_DIR to point to extracted SDL 2.32.10 sources")
\tendif()
\tset(SDL_SHARED ON CACHE BOOL "Build SDL shared library" FORCE)
\tset(SDL_STATIC OFF CACHE BOOL "Do not build SDL static library" FORCE)
\tset(SDL_TEST OFF CACHE BOOL "Do not build SDL tests" FORCE)
\tset(SDL_TESTS OFF CACHE BOOL "Do not build SDL tests" FORCE)
\tset(SDL_INSTALL OFF CACHE BOOL "Do not install SDL" FORCE)
\tadd_subdirectory("${OAGIN_SDL2_SOURCE_DIR}" "${CMAKE_BINARY_DIR}/sdl2" EXCLUDE_FROM_ALL)
\tif(NOT TARGET SDL2)
\t\tmessage(FATAL_ERROR "SDL2 shared target was not created")
\tendif()
\tset_target_properties(SDL2 PROPERTIES OUTPUT_NAME YQ2S VERSION "" SOVERSION "")
\tset(SDL2_INCLUDE_DIR "${OAGIN_SDL2_SOURCE_DIR}/include/SDL2")
\tset(SDL2_LIBRARY SDL2)
\tlist(APPEND yquake2IncludeDirectories "${SDL2_INCLUDE_DIR}/..")
\tlist(APPEND yquake2SDLLinkerFlags ${SDL2_LIBRARY})
elseif(SDL3_SUPPORT)
\tfind_package(SDL3 REQUIRED)
\tadd_definitions(-DUSE_SDL3)
else()
\tfind_package(SDL2 REQUIRED)
\tlist(APPEND yquake2IncludeDirectories "${SDL2_INCLUDE_DIR}/..")
\tlist(APPEND yquake2SDLLinkerFlags ${SDL2_LIBRARY})
endif()
# OAGIN_YAMAGI_ANDROID_END'''
    if text.count(old_sdl) != 1:
        raise SystemExit("Refusing source drift: SDL CMake dependency block changed upstream.")
    text = text.replace(old_sdl, new_sdl, 1)

    # The stock non-Windows path carries a desktop executable entry point. Android supplies SDL_main.
    old_platform = '''if(${CMAKE_SYSTEM_NAME} MATCHES "Windows")
\tset(Platform-Specific-Source ${Backends-Windows-Source} ${Backends-Windows-Header})
\tset(REF-Platform-Specific-Source ${REF-Windows-Source})
else()
\tset(Platform-Specific-Source ${Backends-Unix-Source})
\tset(REF-Platform-Specific-Source ${REF-Unix-Source})
endif()'''
    new_platform = '''if(ANDROID)
\tset(Platform-Specific-Source
\t\t${BACKENDS_SRC_DIR}/android/oagin_android_main.c
\t\t${BACKENDS_SRC_DIR}/unix/network.c
\t\t${BACKENDS_SRC_DIR}/unix/signalhandler.c
\t\t${BACKENDS_SRC_DIR}/unix/system.c
\t\t${BACKENDS_SRC_DIR}/unix/shared/hunk.c)
\tset(REF-Platform-Specific-Source ${REF-Unix-Source})
elseif(${CMAKE_SYSTEM_NAME} MATCHES "Windows")
\tset(Platform-Specific-Source ${Backends-Windows-Source} ${Backends-Windows-Header})
\tset(REF-Platform-Specific-Source ${REF-Windows-Source})
else()
\tset(Platform-Specific-Source ${Backends-Unix-Source})
\tset(REF-Platform-Specific-Source ${REF-Unix-Source})
endif()'''
    if text.count(old_platform) != 1:
        raise SystemExit("Refusing source drift: platform source selection block changed upstream.")
    text = text.replace(old_platform, new_platform, 1)

    old_main = '''# Main Quake 2 executable

if(${CMAKE_SYSTEM_NAME} MATCHES "Windows")'''
    new_main = '''# Main Quake 2 executable

if(ANDROID)
\tadd_library(yquake2 SHARED ${Client-Source} ${Client-SDL-Source} ${Client-Header}
\t\t\t${Platform-Specific-Source} ${Backends-Generic-Source})
\tset_target_properties(yquake2 PROPERTIES
\t\t\tOUTPUT_NAME yquake2
\t\t\tLIBRARY_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/release)
\ttarget_link_libraries(yquake2 ${yquake2LinkerFlags} ${yquake2ClientLinkerFlags}
\t\t\t${yquake2SDLLinkerFlags} ${yquake2ZLibLinkerFlags} android log EGL GLESv3)
\tif(TARGET SDL2)
\t\ttarget_link_libraries(yquake2 SDL2)
\tendif()
\ttarget_link_options(yquake2 PRIVATE "-Wl,-z,max-page-size=16384" "-Wl,-z,common-page-size=16384")
elseif(${CMAKE_SYSTEM_NAME} MATCHES "Windows")'''
    if text.count(old_main) != 1:
        raise SystemExit("Refusing source drift: main target anchor changed upstream.")
    text = text.replace(old_main, new_main, 1)

    old_server = '''# Quake 2 Dedicated Server
add_executable(q2ded ${Server-Source} ${Server-Header} ${Platform-Specific-Source}
\t\t${Backends-Generic-Source})'''
    new_server = '''# OAgin ships a client-only Android runtime; no dedicated server target is generated.
if(NOT ANDROID)
# Quake 2 Dedicated Server
add_executable(q2ded ${Server-Source} ${Server-Header} ${Platform-Specific-Source}
\t\t${Backends-Generic-Source})'''
    if text.count(old_server) != 1:
        raise SystemExit("Refusing source drift: q2ded target anchor changed upstream.")
    text = text.replace(old_server, new_server, 1)
    old_server_end = '''\ttarget_link_libraries(q2ded ${yquake2LinkerFlags} ${yquake2ServerLinkerFlags} ${yquake2ZLibLinkerFlags})
endif()

# Build the game dynamic library'''
    new_server_end = '''\ttarget_link_libraries(q2ded ${yquake2LinkerFlags} ${yquake2ServerLinkerFlags} ${yquake2ZLibLinkerFlags})
endif()
endif() # NOT ANDROID

# Build the game dynamic library'''
    if text.count(old_server_end) != 1:
        raise SystemExit("Refusing source drift: q2ded target end anchor changed upstream.")
    text = text.replace(old_server_end, new_server_end, 1)

    text = text.replace('''set_target_properties(game PROPERTIES
\t\tPREFIX ""
\t\tSUFFIX ${CMAKE_SHARED_LIBRARY_SUFFIX}
\t\t)''', '''set_target_properties(game PROPERTIES
\t\tPREFIX ""
\t\tSUFFIX ${CMAKE_SHARED_LIBRARY_SUFFIX}
\t\t)
if(ANDROID)
\tset_target_properties(game PROPERTIES PREFIX "lib" LIBRARY_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/release
\t\tRUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/release)
\ttarget_link_options(game PRIVATE "-Wl,-soname,libgame.so" "-Wl,-z,max-page-size=16384" "-Wl,-z,common-page-size=16384")
endif()''', 1)

    # Move game module outside baseq2 on Android; runtime host loads it from nativeLibraryDir.
    old_game_dirs = '''else() # single-config, like normal Makefiles
\tset_target_properties(game PROPERTIES
\t\tLIBRARY_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/release/baseq2
\t\tRUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/release/baseq2
\t\t)
endif()'''
    new_game_dirs = '''else() # single-config, like normal Makefiles
\tif(ANDROID)
\t\tset_target_properties(game PROPERTIES LIBRARY_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/release
\t\t\tRUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/release)
\telse()
\t\tset_target_properties(game PROPERTIES
\t\t\tLIBRARY_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/release/baseq2
\t\t\tRUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/release/baseq2)
\tendif()
endif()'''
    if text.count(old_game_dirs) != 1:
        raise SystemExit("Refusing source drift: game library output directory block changed upstream.")
    text = text.replace(old_game_dirs, new_game_dirs, 1)

    # Only the GLES3 renderer is built for Android; expose the lib-prefixed name expected by dlopen.
    old_renderer_prefix = '''set_target_properties(ref_gles3 PROPERTIES
\t\tPREFIX ""
\t\t#COMPILE_DEFINITIONS "YQ2_GL3_GLES3=1;YQ2_GL3_GLES=1"'''
    new_renderer_prefix = '''set_target_properties(ref_gles3 PROPERTIES
\t\tPREFIX ""
\t\t#COMPILE_DEFINITIONS "YQ2_GL3_GLES3=1;YQ2_GL3_GLES=1"'''
    if text.count(old_renderer_prefix) != 1:
        raise SystemExit("Refusing source drift: GLES3 target anchor changed upstream.")
    text = text.replace(old_renderer_prefix, new_renderer_prefix, 1)
    # Inject Android settings immediately after the GLES3 target properties closing block.
    anchor = '''\t\tSUFFIX ${CMAKE_SHARED_LIBRARY_SUFFIX}
\t\t)
target_include_directories(ref_gles3 PRIVATE ${CMAKE_SOURCE_DIR}/src/client/refresh/gl3/glad-gles3/include)'''
    replacement = '''\t\tSUFFIX ${CMAKE_SHARED_LIBRARY_SUFFIX}
\t\t)
if(ANDROID)
\tset_target_properties(ref_gles3 PROPERTIES PREFIX "lib" LIBRARY_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/release
\t\tRUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/release)
\ttarget_link_options(ref_gles3 PRIVATE "-Wl,-soname,libref_gles3.so" "-Wl,-z,max-page-size=16384" "-Wl,-z,common-page-size=16384")
endif()
target_include_directories(ref_gles3 PRIVATE ${CMAKE_SOURCE_DIR}/src/client/refresh/gl3/glad-gles3/include)'''
    if text.count(anchor) != 1:
        raise SystemExit("Refusing source drift: GLES3 output block changed upstream.")
    text = text.replace(anchor, replacement, 1)
    # GL renderer links to GLES3/EGL only for this Android module.
    anchor = '''target_link_libraries(ref_gles3 ${yquake2LinkerFlags} ${yquake2SDLLinkerFlags})
if(SDL3_SUPPORT)'''
    replacement = '''target_link_libraries(ref_gles3 ${yquake2LinkerFlags} ${yquake2SDLLinkerFlags})
if(ANDROID)
\ttarget_link_libraries(ref_gles3 SDL2 EGL GLESv3 android log)
endif()
if(SDL3_SUPPORT)'''
    if text.count(anchor) != 1:
        raise SystemExit("Refusing source drift: GLES3 link block changed upstream.")
    text = text.replace(anchor, replacement, 1)

    # The Android SDL2 build doesn't need desktop executable exports or dedicated server symbols.
    cmake.write_text(text, encoding="utf-8")


def patch_native_sources() -> None:
    misc = YAMAGI / "src/backends/generic/misc.c"
    misc_text = misc.read_text(encoding="utf-8")
    if "#include <stdlib.h>" not in misc_text:
        replace_once(misc, "#include <stdio.h>\n#include <string.h>",
                     "#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>", "OAGIN_ANDROID_STDLIB_INCLUDE")
    old = '''\tif(exeDir[0] != '\\0') {
\t\treturn exeDir;
\t}

\tSetExecutablePath(exeDir);'''
    new = '''\tif(exeDir[0] != '\\0') {
\t\treturn exeDir;
\t}

#ifdef __ANDROID__
\tconst char *oaginBinaryDir = getenv("OAGIN_YQ2_BINDIR");
\tif (oaginBinaryDir != NULL && oaginBinaryDir[0] != '\\0')
\t{
\t\tQ_strlcpy(exeDir, oaginBinaryDir, sizeof(exeDir));
\t\tif (exeDir[strlen(exeDir) - 1] != '/') Q_strlcat(exeDir, "/", sizeof(exeDir));
\t\treturn exeDir;
\t}
#endif

\tSetExecutablePath(exeDir);'''
    replace_once(misc, old, new, "OAGIN_ANDROID_BINDIR")

    vid = YAMAGI / "src/client/vid/vid.c"
    old = '''\tsnprintf(path, len, "%sref_%s.%s", Sys_GetBinaryDir(), renderer, lib_ext);'''
    new = '''#ifdef __ANDROID__
\tsnprintf(path, len, "%slibref_%s.%s", Sys_GetBinaryDir(), renderer, lib_ext);
#else
\tsnprintf(path, len, "%sref_%s.%s", Sys_GetBinaryDir(), renderer, lib_ext);
#endif'''
    replace_once(vid, old, new, "OAGIN_ANDROID_RENDERER_PATH")

    system = YAMAGI / "src/backends/unix/system.c"
    old = '''\t/* now run through the search paths */
\tpath = NULL;

\twhile (1)'''
    new = '''#ifdef __ANDROID__
\t/* OAgin keeps the engine/game modules in Android's private nativeLibraryDir. */
\tsnprintf(name, sizeof(name), "%slibgame.so", Sys_GetBinaryDir());
\tgame_library = dlopen(name, RTLD_NOW);
\tif (!game_library)
\t{
\t\tCom_Printf("Could not load Android game module %s: %s\\n", name, dlerror());
\t\treturn NULL;
\t}
#else
\t/* now run through the search paths */
\tpath = NULL;

\twhile (1)'''
    replace_once(system, old, new, "OAGIN_ANDROID_GAME_MODULE")
    end = '''\t}

\tGetGameAPI = (fnAPI)dlsym(game_library, "GetGameAPI");'''
    # This matching brace closes the stock path search; add the Android conditional end.
    replace_once(system, end, '''\t}
#endif /* __ANDROID__ */

\tGetGameAPI = (fnAPI)dlsym(game_library, "GetGameAPI");''', "OAGIN_ANDROID_GAME_MODULE_END")


def write_android_main() -> None:
    main = YAMAGI / "src/backends/android/oagin_android_main.c"
    main.parent.mkdir(parents=True, exist_ok=True)
    main.write_text(r'''/* OAgin Android SDL entry point for the Yamagi Quake II client. */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include "../../common/header/common.h"

void setCustomCfgDir(const char *dir);

static int is_directory(const char *path)
{
    struct stat st;
    return path != NULL && stat(path, &st) == 0 && S_ISDIR(st.st_mode);
}

__attribute__((visibility("default"))) int SDL_main(int argc, char **argv)
{
    char *binary_dir = NULL;
    char *home_dir = NULL;
    char **filtered = (char **)calloc((size_t)argc + 1, sizeof(char *));
    int filtered_count = 0;
    if (filtered == NULL) return 1;

    for (int i = 0; i < argc; ++i) {
        if (strcmp(argv[i], "-oagin-libdir") == 0 || strcmp(argv[i], "-oagin-homedir") == 0) {
            if (i + 1 >= argc || argv[i + 1] == NULL || argv[i + 1][0] == '\0') {
                free(filtered); return 2;
            }
            if (strcmp(argv[i], "-oagin-libdir") == 0) binary_dir = argv[i + 1];
            else home_dir = argv[i + 1];
            ++i;
            continue;
        }
        filtered[filtered_count++] = argv[i];
    }

    if (binary_dir == NULL || !is_directory(binary_dir) || home_dir == NULL || !is_directory(home_dir)) {
        free(filtered); return 3;
    }
    if (setenv("OAGIN_YQ2_BINDIR", binary_dir, 1) != 0 || setenv("HOME", home_dir, 1) != 0) {
        free(filtered); return 4;
    }
    setenv("LC_ALL", "C", 1);

    for (int i = 0; i < filtered_count; ++i) {
        if (strcmp(filtered[i], "-datadir") == 0) {
            char resolved[MAX_OSPATH];
            if (i + 1 >= filtered_count || !is_directory(filtered[i + 1]) || realpath(filtered[i + 1], resolved) == NULL) {
                free(filtered); return 5;
            }
            Q_strlcpy(datadir, resolved, sizeof(datadir));
        } else if (strcmp(filtered[i], "-cfgdir") == 0) {
            if (i + 1 >= filtered_count || filtered[i + 1][0] == '\0' || strchr(filtered[i + 1], '/') != NULL
                    || strstr(filtered[i + 1], "..") != NULL) {
                free(filtered); return 6;
            }
            setCustomCfgDir(filtered[i + 1]);
        }
    }

    Sys_SetupFPU();
    Qcommon_Init(filtered_count, filtered);
    free(filtered);
    return 0;
}
''', encoding="utf-8")


def prepare_sdl_java(sdl_extract: Path) -> None:
    source = sdl_extract / "android-project/app/src/main/java/org/libsdl/app"
    if not source.is_dir() or not (source / "SDLActivity.java").is_file():
        raise SystemExit("SDL 2.32.10 archive does not contain the expected Android Java source tree.")
    java_root = ROOT / "yamagi-runtime/src/main/java"
    target = java_root / "org/libsdl/app"
    relocated = java_root / "com/oagin/yamagi/sdl"
    if relocated.exists(): shutil.rmtree(relocated)
    if target.exists(): shutil.rmtree(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target)
    relocator = ROOT / "tools/relocate_sdl_java_package.py"
    namespace_check = ROOT / "yamagi-runtime/src/main/cpp/namespace-check"
    namespace_check.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, str(relocator), "--java-root", str(java_root), "--native-root", str(sdl_extract),
                    "--from-package", "org.libsdl.app", "--to-package", "com.oagin.yamagi.sdl"], check=True)
    # Also require the relocated SDL package to have a concrete Activity entry point.
    if not (relocated / "SDLActivity.java").is_file():
        raise SystemExit("SDL Android Java package relocation did not create SDLActivity.java.")
    patcher = ROOT / "tools/patch_sdl_android_activity.py"
    subprocess.run([sys.executable, str(patcher), "--activity", str(relocated / "SDLActivity.java")], check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdl-extract-dir", type=Path, required=True)
    args = parser.parse_args()
    if not YAMAGI.is_dir() or not (YAMAGI / "CMakeLists.txt").is_file():
        raise SystemExit(f"Pinned Yamagi source checkout is missing: {YAMAGI}")
    if not SDL_ARCHIVE.is_file() or sha256(SDL_ARCHIVE) != SDL_SHA256:
        raise SystemExit("SDL 2.32.10 source archive hash mismatch or missing archive.")
    if not (ROOT / "quake2-8.70.zip").is_file():
        # The original engine archive is also kept in third_party to make release packaging deterministic.
        archive = ROOT / "third_party/sources/quake2-8.70.zip"
        if not archive.is_file() or sha256(archive) != YAMAGI_SHA256:
            raise SystemExit("Pinned quake2-8.70.zip source archive is missing or its SHA-256 differs.")
    if args.sdl_extract_dir.exists(): shutil.rmtree(args.sdl_extract_dir)
    args.sdl_extract_dir.mkdir(parents=True, exist_ok=True)
    with tarfile.open(SDL_ARCHIVE, "r:gz") as archive:
        root = args.sdl_extract_dir.resolve()
        for member in archive.getmembers():
            destination = (root / member.name).resolve()
            if not destination.is_relative_to(root):
                raise SystemExit("Rejected SDL archive path traversal.")
        archive.extractall(root, filter="data")
    # Upstream SDL tarball has a single top-level directory.
    children = list(args.sdl_extract_dir.iterdir())
    if len(children) == 1 and children[0].is_dir():
        extracted = children[0]
        for item in list(extracted.iterdir()): shutil.move(str(item), args.sdl_extract_dir / item.name)
        extracted.rmdir()
    if not (args.sdl_extract_dir / "include/SDL.h").is_file():
        raise SystemExit("Unexpected SDL source archive layout (include/SDL.h missing).")
    # Yamagi includes SDL headers as <SDL2/SDL.h>, while SDL's upstream archive
    # exposes include/SDL.h. Mirror the Debian-style include namespace without
    # copying or changing SDL headers.
    sdl2_include = args.sdl_extract_dir / "include/SDL2"
    if not sdl2_include.exists():
        sdl2_include.symlink_to(".", target_is_directory=True)
    elif not sdl2_include.is_symlink():
        raise SystemExit("Refusing to overwrite a non-symlink SDL2 include directory.")
    prepare_sdl_java(args.sdl_extract_dir)
    patch_native_sources()
    write_android_main()
    patch_cmake()
    print("Prepared Yamagi Quake II 8.70 for OAgin Android: SDL2 Java/JNI relocated, Android SDL_main, private module loading and GLES3/16KB CMake targets configured.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
