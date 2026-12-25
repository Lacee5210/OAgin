cmake_minimum_required(VERSION 3.22)
project(star_wars_shadows_native LANGUAGES CXX)

option(SOTE_BUILD_TESTS "Build host-side SOTE data-inspection tests" ON)
set(OAGIN_CORE_HOST_SDK "" CACHE PATH "Path to the OAgin Core Host SDK")

add_library(sote_game_data STATIC
    src/game_data_inspector.cpp
    src/launch_request.cpp
)
target_include_directories(sote_game_data PUBLIC include)
target_compile_features(sote_game_data PUBLIC cxx_std_17)
set_target_properties(sote_game_data PROPERTIES POSITION_INDEPENDENT_CODE ON)
target_compile_options(sote_game_data PRIVATE
    -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion
)

if(ANDROID)
    if(NOT OAGIN_CORE_HOST_SDK OR
       NOT EXISTS "${OAGIN_CORE_HOST_SDK}/include/oagin/core_plugin_api_v1.h")
        message(FATAL_ERROR "OAGIN_CORE_HOST_SDK must point to the checked-in Core Host SDK.")
    endif()

    find_library(SOTE_ANDROID_LIBRARY android REQUIRED)
    find_library(SOTE_LOG_LIBRARY log REQUIRED)

    add_library(star_wars_shadows_oagin_plugin SHARED
        src/core_plugin.cpp
    )
    target_include_directories(star_wars_shadows_oagin_plugin PRIVATE
        "${OAGIN_CORE_HOST_SDK}/include"
        include
    )
    target_compile_features(star_wars_shadows_oagin_plugin PRIVATE cxx_std_17)
    target_compile_options(star_wars_shadows_oagin_plugin PRIVATE
        -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion
        -fvisibility=hidden
    )
    target_link_options(star_wars_shadows_oagin_plugin PRIVATE
        "-Wl,-z,max-page-size=16384"
        "-Wl,-z,common-page-size=16384"
    )
    target_link_libraries(star_wars_shadows_oagin_plugin PRIVATE
        sote_game_data
        ${SOTE_ANDROID_LIBRARY}
        ${SOTE_LOG_LIBRARY}
    )
    set_target_properties(star_wars_shadows_oagin_plugin PROPERTIES
        OUTPUT_NAME "star_wars_shadows_oagin_plugin"
    )
elseif(SOTE_BUILD_TESTS)
    enable_testing()
    add_executable(sote_game_data_tests
        tests/game_data_tests.cpp
    )
    target_link_libraries(sote_game_data_tests PRIVATE sote_game_data)
    target_compile_features(sote_game_data_tests PRIVATE cxx_std_17)
    target_compile_options(sote_game_data_tests PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME sote_game_data_tests COMMAND sote_game_data_tests)
endif()
