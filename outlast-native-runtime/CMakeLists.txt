cmake_minimum_required(VERSION 3.22)
project(outlast_native_runtime VERSION 0.1.0 LANGUAGES CXX)

# ByteProperty enum metadata/value decoding is covered by package_reader_tests.cpp.
# NameProperty FName name-table resolution is covered by package_reader_tests.cpp.

option(OUTLAST_BUILD_TESTS "Build host-side UE3 package parser tests" ON)

add_library(outlast_lzokay STATIC
    third_party/lzokay/lzokay.cpp
)
target_include_directories(outlast_lzokay PUBLIC third_party/lzokay)
target_compile_features(outlast_lzokay PUBLIC cxx_std_14)
set_target_properties(outlast_lzokay PROPERTIES POSITION_INDEPENDENT_CODE ON)
target_compile_options(outlast_lzokay PRIVATE -Wall -Wextra -Wpedantic)

add_library(outlast_ue3 STATIC
    src/ue3/package_reader.cpp
    src/ue3/object_graph.cpp
    src/ue3/package_catalog.cpp
    src/ue3/enum_reflection.cpp
)
target_include_directories(outlast_ue3 PUBLIC include)
target_compile_features(outlast_ue3 PUBLIC cxx_std_17)
set_target_properties(outlast_ue3 PROPERTIES POSITION_INDEPENDENT_CODE ON)
target_compile_options(outlast_ue3 PRIVATE
    -Wall -Wextra -Wpedantic
    -Wconversion -Wsign-conversion
)
target_link_libraries(outlast_ue3 PUBLIC outlast_lzokay)

if(ANDROID)
    find_library(OUTLAST_ZLIB_LIBRARY z REQUIRED)
    target_link_libraries(outlast_ue3 PUBLIC ${OUTLAST_ZLIB_LIBRARY})
else()
    find_package(ZLIB REQUIRED)
    target_link_libraries(outlast_ue3 PUBLIC ZLIB::ZLIB)
endif()

if(NOT ANDROID)
    add_executable(outlast_ue3_inspect tools/ue3_inspect.cpp)
    target_link_libraries(outlast_ue3_inspect PRIVATE outlast_ue3)
    target_compile_features(outlast_ue3_inspect PRIVATE cxx_std_17)
    target_compile_options(outlast_ue3_inspect PRIVATE -Wall -Wextra -Wpedantic)

    add_executable(outlast_catalog_inspect tools/package_catalog_inspect.cpp)
    target_link_libraries(outlast_catalog_inspect PRIVATE outlast_ue3)
    target_compile_features(outlast_catalog_inspect PRIVATE cxx_std_17)
    target_compile_options(outlast_catalog_inspect PRIVATE -Wall -Wextra -Wpedantic)

    add_executable(outlast_payload_inspect tools/payload_inspect.cpp)
    target_link_libraries(outlast_payload_inspect PRIVATE outlast_ue3)
    target_compile_features(outlast_payload_inspect PRIVATE cxx_std_17)
    target_compile_options(outlast_payload_inspect PRIVATE -Wall -Wextra -Wpedantic)
endif()

if(OUTLAST_BUILD_TESTS AND NOT ANDROID)
    enable_testing()
    add_executable(outlast_ue3_tests
        tests/package_reader_tests.cpp
    )
    target_link_libraries(outlast_ue3_tests PRIVATE outlast_ue3)
    target_compile_features(outlast_ue3_tests PRIVATE cxx_std_17)
    target_compile_options(outlast_ue3_tests PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME outlast_ue3_tests COMMAND outlast_ue3_tests)
    add_test(NAME outlast_payload_inspect_usage COMMAND outlast_payload_inspect)
    set_tests_properties(outlast_payload_inspect_usage PROPERTIES WILL_FAIL TRUE)
endif()
