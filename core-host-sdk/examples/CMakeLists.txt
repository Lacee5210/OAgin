cmake_minimum_required(VERSION 3.22.1)
project(oagin_core_host_sdk_example LANGUAGES CXX)

add_library(example_oagin_plugin SHARED
    minimal_core_plugin.cpp
)

target_include_directories(example_oagin_plugin PRIVATE
    "${CMAKE_CURRENT_LIST_DIR}/../include"
)

target_compile_features(example_oagin_plugin PRIVATE cxx_std_17)
target_compile_options(example_oagin_plugin PRIVATE
    -Wall
    -Wextra
    -fvisibility=hidden
)
target_link_options(example_oagin_plugin PRIVATE
    "-Wl,-z,max-page-size=16384"
    "-Wl,-z,common-page-size=16384"
)

find_library(android-lib android)
find_library(log-lib log)
target_link_libraries(example_oagin_plugin PRIVATE
    ${android-lib}
    ${log-lib}
)
