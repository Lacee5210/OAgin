cmake_minimum_required(VERSION 3.22.1)
project(oagin_quakespasm_android C)

if(NOT ANDROID)
    message(FATAL_ERROR "QuakeSpasm runtime must be cross-compiled with the Android NDK.")
endif()
if(NOT ANDROID_ABI STREQUAL "arm64-v8a")
    message(FATAL_ERROR "OAgin QuakeSpasm currently supports arm64-v8a only; got ${ANDROID_ABI}.")
endif()
if(DEFINED ANDROID_PLATFORM_LEVEL)
    if(ANDROID_PLATFORM_LEVEL LESS 29)
        message(FATAL_ERROR "QuakeSpasm requires Android API 29 or newer.")
    endif()
elseif(DEFINED CMAKE_SYSTEM_VERSION)
    if(CMAKE_SYSTEM_VERSION VERSION_LESS "29")
        message(FATAL_ERROR "QuakeSpasm requires Android API 29 or newer.")
    endif()
else()
    message(FATAL_ERROR "Could not verify the Android platform API level.")
endif()

foreach(required SDL_SOURCE_DIR GL4ES_SOURCE_DIR)
    if(NOT DEFINED ${required} OR NOT IS_DIRECTORY "${${required}}")
        message(FATAL_ERROR "${required} must point to a complete, reviewed source checkout.")
    endif()
endforeach()

set(QUAKE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/vendor/quakespasm-master/Quake")
if(NOT EXISTS "${QUAKE_DIR}/main_sdl.c" OR NOT EXISTS "${QUAKE_DIR}/gl_vidsdl.c")
    message(FATAL_ERROR "Pinned QuakeSpasm source tree is incomplete.")
endif()
if(NOT EXISTS "${GL4ES_SOURCE_DIR}/include/gl4esinit.h" OR NOT EXISTS "${GL4ES_SOURCE_DIR}/src/CMakeLists.txt")
    message(FATAL_ERROR "GL4ES source checkout is incomplete; include/gl4esinit.h and src/CMakeLists.txt are required.")
endif()

# SDL is built as a uniquely named shared library so it cannot collide with
# the SDL JNI libraries used by the other engines in the combined APK.
set(SDL_SHARED ON CACHE BOOL "Build SDL shared" FORCE)
set(SDL_STATIC OFF CACHE BOOL "Disable duplicate SDL static archive" FORCE)
set(SDL_TEST OFF CACHE BOOL "Disable SDL test programs" FORCE)
set(SDL_TESTS OFF CACHE BOOL "Disable SDL test programs" FORCE)
set(SDL_EXAMPLES OFF CACHE BOOL "Disable SDL examples" FORCE)
set(SDL_INSTALL_TESTS OFF CACHE BOOL "Disable SDL tests install" FORCE)
add_subdirectory("${SDL_SOURCE_DIR}" "${CMAKE_CURRENT_BINARY_DIR}/sdl2" EXCLUDE_FROM_ALL)
if(NOT TARGET SDL2)
    message(FATAL_ERROR "SDL2 CMake target was not created.")
endif()
set_target_properties(SDL2 PROPERTIES
    OUTPUT_NAME "QS2S"
    VERSION ""
    SOVERSION ""
    C_VISIBILITY_PRESET default
)
target_link_options(SDL2 PRIVATE "-Wl,-soname,libQS2S.so")

# GL4ES is compiled into the engine, not installed as libGL.so. This avoids
# global libGL basename collisions and uses SDL's already-current GLES2 context.
set(ANDROID ON CACHE BOOL "GL4ES Android backend" FORCE)
set(STATICLIB ON CACHE BOOL "Build GL4ES statically" FORCE)
set(NOX11 ON CACHE BOOL "No X11 context creation" FORCE)
set(NOEGL ON CACHE BOOL "Use SDL-created EGL/GLES context" FORCE)
set(NO_LOADER ON CACHE BOOL "No dynamic GL loader" FORCE)
set(NO_INIT_CONSTRUCTOR ON CACHE BOOL "Explicit GL4ES initialization" FORCE)
set(DEFAULT_ES 2 CACHE STRING "GLES2 backend" FORCE)
set(USE_ANDROID_LOG ON CACHE BOOL "Android logcat" FORCE)
set(GBM OFF CACHE BOOL "Disable GBM" FORCE)
add_subdirectory("${GL4ES_SOURCE_DIR}" "${CMAKE_CURRENT_BINARY_DIR}/gl4es" EXCLUDE_FROM_ALL)
if(NOT TARGET GL)
    message(FATAL_ERROR "GL4ES static target GL was not created.")
endif()

set(QUAKESPASM_SOURCES
    strlcat.c strlcpy.c
    gl_refrag.c gl_rlight.c gl_rmain.c gl_fog.c gl_rmisc.c r_part.c r_world.c
    gl_screen.c gl_sky.c gl_warp.c gl_vidsdl.c gl_draw.c image.c gl_texmgr.c
    gl_mesh.c r_sprite.c r_alias.c r_brush.c gl_model.c
    in_sdl.c
    snd_dma.c snd_mix.c snd_mem.c bgmusic.c snd_codec.c snd_flac.c snd_wave.c
    snd_vorbis.c snd_opus.c snd_mp3.c snd_mp3tag.c snd_mikmod.c snd_modplug.c
    snd_xmp.c snd_umx.c snd_sdl.c cd_sdl.c
    net_bsd.c net_udp.c net_dgrm.c net_loop.c net_main.c
    chase.c cl_demo.c cl_input.c cl_main.c cl_parse.c cl_tent.c console.c keys.c
    menu.c sbar.c view.c wad.c cmd.c common.c miniz.c crc.c cvar.c cfgfile.c
    host.c host_cmd.c mathlib.c pr_cmds.c pr_edict.c pr_exec.c sv_main.c sv_move.c
    sv_phys.c sv_user.c world.c zone.c pl_linux.c sys_sdl_unix.c main_sdl.c
)
foreach(source IN LISTS QUAKESPASM_SOURCES)
    if(NOT EXISTS "${QUAKE_DIR}/${source}")
        message(FATAL_ERROR "Required QuakeSpasm source is missing: ${source}")
    endif()
endforeach()

# Validate source names relative to the upstream Quake directory above, then
# pass absolute paths to add_library. CMake otherwise resolves bare names
# against this Android wrapper's current directory and misses files such as
# Quake/strlcat.c even though the upstream source is present.
list(TRANSFORM QUAKESPASM_SOURCES PREPEND "${QUAKE_DIR}/")

add_library(quakespasm SHARED ${QUAKESPASM_SOURCES})
target_include_directories(quakespasm PRIVATE
    "${QUAKE_DIR}"
    "${GL4ES_SOURCE_DIR}/include"
    "${GL4ES_SOURCE_DIR}/src"
)
target_compile_definitions(quakespasm PRIVATE
    USE_SDL2
    DO_USERDIRS=1
    USE_CODEC_WAVE
    OAGIN_GL4ES=1
    NO_SDL_CONFIG=1
)
target_compile_options(quakespasm PRIVATE
    -Wall -Wextra -Wno-unused-parameter -Wno-missing-field-initializers
    -fno-strict-aliasing -fwrapv -fPIC
)
target_link_libraries(quakespasm PRIVATE
    SDL2 GL android log GLESv2 EGL m z
)
set_target_properties(quakespasm PROPERTIES
    OUTPUT_NAME "quakespasm"
    C_VISIBILITY_PRESET default
    POSITION_INDEPENDENT_CODE ON
)

# Android 15+ devices with 16 KB pages require PT_LOAD alignment of at least 16 KB.
foreach(target SDL2 quakespasm)
    target_link_options(${target} PRIVATE
        "-Wl,-z,max-page-size=16384"
        "-Wl,-z,common-page-size=16384"
        "-Wl,--no-undefined"
    )
endforeach()
