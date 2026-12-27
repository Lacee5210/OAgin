cmake_minimum_required(VERSION 3.22.1)
project(oagin_shadows_data_reader LANGUAGES CXX)

option(OAGIN_SHADOWS_BUILD_TESTS "Build host-side synthetic PE32 regression tests" OFF)

add_library(oagin_shadows_data_reader STATIC
    src/pe32_image.cpp
)
target_include_directories(oagin_shadows_data_reader PUBLIC include)
target_compile_features(oagin_shadows_data_reader PUBLIC cxx_std_17)
target_compile_options(oagin_shadows_data_reader PRIVATE -Wall -Wextra -Wpedantic -Werror)
set_target_properties(oagin_shadows_data_reader PROPERTIES POSITION_INDEPENDENT_CODE ON)


if(NOT CMAKE_CROSSCOMPILING)
    add_executable(oagin_shadows_data_probe tools/inspect_data_module.cpp)
    target_link_libraries(oagin_shadows_data_probe PRIVATE oagin_shadows_data_reader)
    target_compile_features(oagin_shadows_data_probe PRIVATE cxx_std_17)
    target_compile_options(oagin_shadows_data_probe PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()

if(OAGIN_SHADOWS_BUILD_TESTS)
    enable_testing()
    add_executable(oagin_shadows_data_reader_tests tests/pe32_image_tests.cpp)
    target_link_libraries(oagin_shadows_data_reader_tests PRIVATE oagin_shadows_data_reader)
    target_compile_features(oagin_shadows_data_reader_tests PRIVATE cxx_std_17)
    target_compile_options(oagin_shadows_data_reader_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
    add_test(NAME oagin_shadows_data_reader_tests COMMAND oagin_shadows_data_reader_tests)
endif()
