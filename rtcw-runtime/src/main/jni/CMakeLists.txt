cmake_minimum_required(VERSION 3.22)
project(oagin_rtcw_android LANGUAGES C CXX)

if(NOT ANDROID OR NOT ANDROID_ABI STREQUAL "arm64-v8a")
  message(FATAL_ERROR "RTCW Android runtime supports only the arm64-v8a NDK target.")
endif()
if(NOT DEFINED OAGIN_RTCW_IORTCW_SOURCE OR
   NOT EXISTS "${OAGIN_RTCW_IORTCW_SOURCE}/SP/code/qcommon/vm.c" OR
   NOT EXISTS "${OAGIN_RTCW_IORTCW_SOURCE}/SP/code/sys/sys_main.c")
  message(FATAL_ERROR "OAGIN_RTCW_IORTCW_SOURCE must point to the prepared iortcw tree (SP/code entrypoints missing). Run scripts/bootstrap_rtcw_android_dependencies.sh first.")
endif()
if(NOT DEFINED OAGIN_RTCW_SDL2_SOURCE OR
   NOT EXISTS "${OAGIN_RTCW_SDL2_SOURCE}/CMakeLists.txt" OR
   NOT EXISTS "${OAGIN_RTCW_SDL2_SOURCE}/include/SDL.h")
  message(FATAL_ERROR "OAGIN_RTCW_SDL2_SOURCE must point to the pinned SDL2 CMake source tree.")
endif()
if(NOT DEFINED OAGIN_RTCW_GL4ES_SOURCE OR
   NOT EXISTS "${OAGIN_RTCW_GL4ES_SOURCE}/CMakeLists.txt" OR
   NOT EXISTS "${OAGIN_RTCW_GL4ES_SOURCE}/include/GL/gl.h")
  message(FATAL_ERROR "OAGIN_RTCW_GL4ES_SOURCE must point to the pinned GL4ES CMake source tree.")
endif()

set(RT "${OAGIN_RTCW_IORTCW_SOURCE}/SP/code")

set(CMAKE_POSITION_INDEPENDENT_CODE ON)
set(CMAKE_SHARED_LINKER_FLAGS "${CMAKE_SHARED_LINKER_FLAGS} -Wl,-z,max-page-size=16384 -Wl,-z,common-page-size=16384")
set(CMAKE_MODULE_LINKER_FLAGS "${CMAKE_MODULE_LINKER_FLAGS} -Wl,-z,max-page-size=16384 -Wl,-z,common-page-size=16384")
set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/oagin-native-libs")
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/oagin-native-libs")

# SDL2 is built as an OAgin-private SONAME. This prevents a load-time collision
# with the SDL libraries already shipped by other OAgin engines.
set(SDL_SHARED ON CACHE BOOL "" FORCE)
set(SDL_STATIC OFF CACHE BOOL "" FORCE)
set(SDL_TEST OFF CACHE BOOL "" FORCE)
set(SDL_TESTS OFF CACHE BOOL "" FORCE)
set(SDL_INSTALL OFF CACHE BOOL "" FORCE)
add_subdirectory("${OAGIN_RTCW_SDL2_SOURCE}" "${CMAKE_BINARY_DIR}/rtcwsdl")
if(NOT TARGET SDL2)
  message(FATAL_ERROR "Pinned SDL2 did not define the SDL2 target.")
endif()
set_target_properties(SDL2 PROPERTIES OUTPUT_NAME RTCWSL PREFIX "lib" SUFFIX ".so"
  LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/oagin-native-libs")

# GL4ES wraps SDL's Android EGL/GLES surface; OAgin builds it as a private SONAME.
set(NOEGL ON CACHE BOOL "" FORCE)
set(USE_ANDROID_LOG ON CACHE BOOL "" FORCE)
set(NO_INIT_CONSTRUCTOR ON CACHE BOOL "" FORCE)
add_subdirectory("${OAGIN_RTCW_GL4ES_SOURCE}" "${CMAKE_BINARY_DIR}/rtcwgl4es")
if(NOT TARGET GL)
  message(FATAL_ERROR "Pinned GL4ES did not define the GL target.")
endif()
set_target_properties(GL PROPERTIES OUTPUT_NAME RTCWGL PREFIX "lib" SUFFIX ".so" VERSION "" SOVERSION ""
  LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/oagin-native-libs")

add_compile_definitions(ARCH_STRING=\"aarch64\")
file(GLOB JPEG_SRC "${RT}/jpeg-8c/j*.c")
list(FILTER JPEG_SRC EXCLUDE REGEX "jmem(ansi|name|mac|dos)|jpegtran|jcdjpeg|ckconfig|cjpeg|djpeg|rdjpgcom|wrjpgcom|jmemmgr_x")
file(GLOB ZLIB_SRC "${RT}/zlib-1.2.11/*.c")
set_source_files_properties(${JPEG_SRC} ${ZLIB_SRC} ${RT}/qcommon/puff.c PROPERTIES COMPILE_FLAGS -w)

file(GLOB BOTLIB "${RT}/botlib/*.c")
file(GLOB SERVER "${RT}/server/*.c")
file(GLOB RENDERER "${RT}/renderer/*.c")
list(FILTER RENDERER EXCLUDE REGEX "tr_altivec|tr_subs|tr_bloom")
file(GLOB QCOMMON "${RT}/qcommon/*.c")
list(FILTER QCOMMON EXCLUDE REGEX "vm_(x86|powerpc|sparc|armv7l|none)")
file(GLOB SPLINES "${RT}/splines/*.cpp")
list(FILTER SPLINES EXCLUDE REGEX "splines/q_shared")

set(CLIENT cl_cgame cl_cin cl_console cl_input cl_keys cl_main cl_net_chan cl_parse cl_scrn cl_touch cl_ui cl_avi
  snd_adpcm snd_dma snd_mem snd_mix snd_wavelet snd_main snd_codec snd_codec_wav)
list(TRANSFORM CLIENT PREPEND "${RT}/client/")
list(TRANSFORM CLIENT APPEND .c)

add_library(rtcw_main SHARED
  ${QCOMMON} ${SERVER} ${BOTLIB} ${CLIENT} ${RENDERER} ${JPEG_SRC} ${ZLIB_SRC} ${SPLINES}
  ${RT}/sdl/sdl_input.c ${RT}/sdl/sdl_snd.c ${RT}/sdl/sdl_glimp.c ${RT}/sdl/sdl_gamma.c
  ${RT}/sys/con_log.c ${RT}/sys/sys_main.c ${RT}/sys/sys_unix.c ${RT}/sys/con_passive.c)
target_compile_definitions(rtcw_main PRIVATE BOTLIB NO_GZIP NO_VM_COMPILED USE_GL4ES USE_INTERNAL_JPEG
  PRODUCT_VERSION=\"OAgin-RTCW-Android\" USE_ABS_MOUSE_GRAB_ON_ANDROID=0)
target_include_directories(rtcw_main PRIVATE
  ${RT}/qcommon ${RT}/client ${RT}/server ${RT}/botlib ${RT}/renderer ${RT}/sdl ${RT}/sys
  ${RT}/jpeg-8c ${RT}/zlib-1.2.11 ${RT}/splines
  ${OAGIN_RTCW_SDL2_SOURCE}/include ${OAGIN_RTCW_GL4ES_SOURCE}/include)
target_link_libraries(rtcw_main PRIVATE SDL2 GL log m dl android)
set_target_properties(rtcw_main PROPERTIES OUTPUT_NAME RTCWMain PREFIX "lib" SUFFIX ".so")

function(rtcw_game_module target output defs)
  set(SRC ${ARGN})
  add_library(${target} SHARED ${SRC} ${RT}/qcommon/q_math.c ${RT}/qcommon/q_shared.c)
  target_compile_definitions(${target} PRIVATE ${defs})
  target_include_directories(${target} PRIVATE ${RT}/qcommon ${RT}/game ${RT}/cgame ${RT}/ui ${RT}/botlib)
  target_compile_options(${target} PRIVATE -w)
  set_target_properties(${target} PROPERTIES OUTPUT_NAME ${output} PREFIX "lib" SUFFIX ".so")
endfunction()

file(GLOB CG "${RT}/cgame/*.c")
rtcw_game_module(rtcw_cgame RTCWCG "CGAMEDLL;CGAME" ${CG} ${RT}/game/bg_animation.c ${RT}/game/bg_misc.c
  ${RT}/game/bg_pmove.c ${RT}/game/bg_slidemove.c ${RT}/game/bg_lib.c ${RT}/ui/ui_shared.c)
file(GLOB GM "${RT}/game/*.c")
rtcw_game_module(rtcw_qagame RTCWQG "GAMEDLL;QAGAME" ${GM})
rtcw_game_module(rtcw_ui RTCWUI "UI" ${RT}/ui/ui_main.c ${RT}/ui/ui_atoms.c ${RT}/ui/ui_gameinfo.c
  ${RT}/ui/ui_players.c ${RT}/ui/ui_shared.c ${RT}/ui/ui_syscalls.c ${RT}/game/bg_misc.c ${RT}/game/bg_lib.c)

foreach(target rtcw_main rtcw_cgame rtcw_qagame rtcw_ui)
  target_link_options(${target} PRIVATE "-Wl,-z,max-page-size=16384" "-Wl,-z,common-page-size=16384")
endforeach()
