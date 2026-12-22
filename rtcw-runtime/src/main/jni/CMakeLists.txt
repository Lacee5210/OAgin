cmake_minimum_required(VERSION 3.22)
project(oagin_rtcw_android LANGUAGES C CXX)

if(NOT ANDROID)
    message(FATAL_ERROR "RTCW Android native target must be configured with the Android NDK toolchain.")
endif()
if(NOT DEFINED OAGIN_RTCW_SOURCE_ROOT OR NOT IS_DIRECTORY "${OAGIN_RTCW_SOURCE_ROOT}/app/app/jni")
    message(FATAL_ERROR "OAGIN_RTCW_SOURCE_ROOT must point to the pinned 3DRTCW source root.")
endif()
if(NOT DEFINED OAGIN_RTCW_NATIVE_OUTPUT_DIRECTORY OR OAGIN_RTCW_NATIVE_OUTPUT_DIRECTORY STREQUAL "")
    message(FATAL_ERROR "OAGIN_RTCW_NATIVE_OUTPUT_DIRECTORY is required.")
endif()

set(CMAKE_POSITION_INDEPENDENT_CODE ON)
set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "${OAGIN_RTCW_NATIVE_OUTPUT_DIRECTORY}" CACHE PATH "RTCW isolated native output" FORCE)
set(CMAKE_SHARED_LINKER_FLAGS "${CMAKE_SHARED_LINKER_FLAGS} -Wl,-z,max-page-size=16384")
set(CMAKE_MODULE_LINKER_FLAGS "${CMAKE_MODULE_LINKER_FLAGS} -Wl,-z,max-page-size=16384")

# The upstream Android CMake file builds only the single-player iortcw client plus
# its native cgame/qagame/ui modules. Source preparation renames every output SONAME.
add_subdirectory("${OAGIN_RTCW_SOURCE_ROOT}/app/app/jni" "${CMAKE_BINARY_DIR}/rtc-engine")

set(_rtc_required_targets SDL2 GL main cgame qagame ui)
foreach(_target IN LISTS _rtc_required_targets)
    if(NOT TARGET "${_target}")
        message(FATAL_ERROR "Pinned RTCW source did not define required native target: ${_target}")
    endif()
endforeach()

message(STATUS "OAgin RTCW source: ${OAGIN_RTCW_SOURCE_ROOT}")
message(STATUS "OAgin RTCW isolated output: ${OAGIN_RTCW_NATIVE_OUTPUT_DIRECTORY}")