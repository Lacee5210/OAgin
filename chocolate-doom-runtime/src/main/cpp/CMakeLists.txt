cmake_minimum_required(VERSION 3.22.1)
project(OAginChocolateDoom LANGUAGES C)

set(CMAKE_C_STANDARD 99)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)

# Android 15+ devices may use 16 KB pages. Align every shared object explicitly.
if(ANDROID)
    set(CMAKE_SHARED_LINKER_FLAGS "${CMAKE_SHARED_LINKER_FLAGS} -Wl,-z,max-page-size=16384 -Wl,-z,common-page-size=16384")
    set(CMAKE_MODULE_LINKER_FLAGS "${CMAKE_MODULE_LINKER_FLAGS} -Wl,-z,max-page-size=16384 -Wl,-z,common-page-size=16384")
endif()

set(SDL_SHARED ON CACHE BOOL "Build namespaced SDL shared library" FORCE)
set(SDL_STATIC OFF CACHE BOOL "Do not build duplicate static SDL" FORCE)
set(SDL_TEST OFF CACHE BOOL "Do not build SDL tests" FORCE)
set(SDL2_DISABLE_INSTALL ON CACHE BOOL "Do not install SDL from this subproject" FORCE)
set(SDL2_DISABLE_UNINSTALL ON CACHE BOOL "No SDL uninstall target" FORCE)
set(SDL_VULKAN OFF CACHE BOOL "Use the GLES2 path" FORCE)

set(OAGIN_SDL_SOURCE "${CMAKE_CURRENT_SOURCE_DIR}/vendor/SDL2-2.32.10")
set(OAGIN_CHOCOLATE_SOURCE "${CMAKE_CURRENT_SOURCE_DIR}/vendor/chocolate-doom-master")
if(NOT EXISTS "${OAGIN_SDL_SOURCE}/CMakeLists.txt" OR NOT EXISTS "${OAGIN_CHOCOLATE_SOURCE}/CMakeLists.txt")
    message(FATAL_ERROR "Pinned Chocolate Doom / SDL sources are missing. Run scripts/import_chocolate_doom_runtime.sh.")
endif()

add_subdirectory("${OAGIN_SDL_SOURCE}" "${CMAKE_CURRENT_BINARY_DIR}/sdl2")
# SDL2 upstream assigns a VERSION/SOVERSION by default. An empty SOVERSION
# produces a broken "libCDSL.so." DT_SONAME on some CMake generators; disable
# CMake's automatic SONAME and set the exact Android loader name explicitly.
set_target_properties(SDL2 PROPERTIES OUTPUT_NAME "CDSL" VERSION "" SOVERSION ""
    NO_SONAME TRUE POSITION_INDEPENDENT_CODE ON)
target_link_options(SDL2 PRIVATE "LINKER:-soname,libCDSL.so")

set(ENABLE_SDL2_MIXER OFF CACHE BOOL "OAgin uses native Chocolate Doom audio backends" FORCE)
set(ENABLE_SDL2_NET OFF CACHE BOOL "Do not include unsupported peer networking dependency" FORCE)
set(CMAKE_DISABLE_FIND_PACKAGE_FluidSynth TRUE)

add_subdirectory("${OAGIN_CHOCOLATE_SOURCE}" "${CMAKE_CURRENT_BINARY_DIR}/chocolate-doom")

foreach(target chocolate-doom chocolate-heretic chocolate-hexen chocolate-strife)
    if(NOT TARGET "${target}")
        message(FATAL_ERROR "Required Chocolate Doom runtime target is missing: ${target}")
    endif()
endforeach()

# The shared entrypoints are loaded by SDLActivity via dlsym("SDL_main").
