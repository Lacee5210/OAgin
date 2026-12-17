cmake_minimum_required(VERSION 3.22.1)
project(oagin_core_host LANGUAGES C CXX)

get_filename_component(OAGIN_ROOT "${CMAKE_CURRENT_LIST_DIR}/../../../../" ABSOLUTE)

add_library(oagin_core_host SHARED
    oagin_core_host_jni.cpp
)

target_include_directories(oagin_core_host PRIVATE
    "${OAGIN_ROOT}/core-host-sdk/include"
)

target_compile_features(oagin_core_host PRIVATE cxx_std_17)
target_compile_options(oagin_core_host PRIVATE
    -Wall
    -Wextra
    -Wno-unused-parameter
    -fvisibility=hidden
)
target_link_options(oagin_core_host PRIVATE
    "-Wl,-z,max-page-size=16384"
    "-Wl,-z,common-page-size=16384"
)

find_library(android-lib android)
find_library(log-lib log)
find_library(dl-lib dl)

target_link_libraries(oagin_core_host PRIVATE
    ${android-lib}
    ${log-lib}
    ${dl-lib}
)
