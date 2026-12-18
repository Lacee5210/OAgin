#!/usr/bin/env python3
"""Idempotently add the OAgin Core Host ABI v1 target to the pinned PC port."""
from __future__ import annotations

import argparse
import os
import tempfile
from pathlib import Path

MARKER = "# OAGIN_CORE_HOST_ABI_V1_PC_PLUGIN"


def patch(cmake_path: Path) -> bool:
    source = cmake_path.read_text(encoding="utf-8")
    count = source.count(MARKER)
    if count > 1:
        raise SystemExit("CMakeLists.txt contains duplicate OAgin PC Core patch markers.")
    if count == 1:
        required = (
            "add_library(nfsmw_pc_oagin_plugin SHARED",
            "OAGIN_CORE_PLUGIN_SOURCE",
            "oagin/core_plugin_api_v1.h",
            "vulkan_driver.cpp",
            "NFS_CUSTOM_DRIVERS",
            "adrenotools",
        )
        missing = [item for item in required if item not in source]
        if missing:
            raise SystemExit("Existing OAgin PC Core patch is incomplete: " + ", ".join(missing))
        return False

    block = r'''

# OAGIN_CORE_HOST_ABI_V1_PC_PLUGIN
# Keep the upstream NativeActivity launcher target intact for upstream builds.
# OAgin instead loads this separate shared object through CorePluginActivity.
set(OAGIN_CORE_SDK_INCLUDE "" CACHE PATH "OAgin Core Host ABI include directory")
set(OAGIN_CORE_PLUGIN_SOURCE "" CACHE FILEPATH "OAgin PC Core Host adapter source")
if(NOT EXISTS "${OAGIN_CORE_SDK_INCLUDE}/oagin/core_plugin_api_v1.h")
    message(FATAL_ERROR "OAgin Core Host ABI header is missing: ${OAGIN_CORE_SDK_INCLUDE}")
endif()
if(NOT EXISTS "${OAGIN_CORE_PLUGIN_SOURCE}")
    message(FATAL_ERROR "OAgin PC Core Host adapter source is missing: ${OAGIN_CORE_PLUGIN_SOURCE}")
endif()

add_library(nfsmw_pc_oagin_plugin SHARED
    "${OAGIN_CORE_PLUGIN_SOURCE}"
    guest_runtime.cpp
    d3d9_bridge.cpp
    vulkan_driver.cpp
    "${NFS_ROOT}/src/runtime/overrides.c"
    "${NFS_ROOT}/src/runtime/widescreen.c"
    "${NFS_ROOT}/src/runtime/abk_code.c"
    $<TARGET_OBJECTS:nfs_guest>
)
target_include_directories(nfsmw_pc_oagin_plugin SYSTEM PRIVATE
    "${DXVK_SOURCE}/include/native"
    "${DXVK_SOURCE}/include/native/windows"
    "${DXVK_SOURCE}/include/native/directx"
)
target_include_directories(nfsmw_pc_oagin_plugin PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}"
    "${OAGIN_CORE_SDK_INCLUDE}"
    "${PCRECOMP}/runtime/recomp32"
    "${PCRECOMP}/runtime/win32hle"
    "${GEN_DIR}"
    "${SERVER_GEN_DIR}"
    "${NFS_ROOT}/src/runtime"
    "${NFSU2_ROOT}/src/runtime"
)
target_compile_definitions(nfsmw_pc_oagin_plugin PRIVATE
    RECOMP_STRICT_ICALL
    RECOMP_X87_WINDOW
    NFS_SERVER_DLL
    VK_USE_PLATFORM_ANDROID_KHR
)
target_compile_features(nfsmw_pc_oagin_plugin PRIVATE cxx_std_17)
target_compile_options(nfsmw_pc_oagin_plugin PRIVATE
    -O2 -fno-strict-aliasing -ffp-contract=off -fvisibility=hidden -Wall -Wextra
    -Wno-missing-field-initializers
)
target_link_libraries(nfsmw_pc_oagin_plugin PRIVATE
    dxvk_android android log vulkan aaudio dl
)
target_link_options(nfsmw_pc_oagin_plugin PRIVATE
    "-Wl,--exclude-libs,libadrenotools.a:liblinkernsbypass.a"
    "-Wl,-z,max-page-size=16384"
)
if(NFS_CUSTOM_DRIVERS)
    target_link_libraries(nfsmw_pc_oagin_plugin PRIVATE adrenotools)
    target_compile_definitions(nfsmw_pc_oagin_plugin PRIVATE NFS_CUSTOM_DRIVERS)
    add_dependencies(nfsmw_pc_oagin_plugin main_hook file_redirect_hook gsl_alloc_hook hook_impl)
endif()
if(NFS_GUEST_LTO)
    target_link_options(nfsmw_pc_oagin_plugin PRIVATE
        -flto=thin
        "-Wl,--thinlto-jobs=4"
        "-Wl,--thinlto-cache-dir=${CMAKE_BINARY_DIR}/thinlto-cache"
    )
endif()
'''
    updated = source.rstrip() + "\n" + block
    cmake_path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=cmake_path.name + ".", dir=str(cmake_path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as output:
            output.write(updated)
        os.replace(temporary, cmake_path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cmake", type=Path, required=True, help="Pinned PC port CMakeLists.txt")
    args = parser.parse_args()
    if not args.cmake.is_file():
        raise SystemExit("PC port CMakeLists.txt does not exist: " + str(args.cmake))
    changed = patch(args.cmake)
    print("PASS: OAgin PC Core Host target " + ("added." if changed else "already present (idempotent)."))


if __name__ == "__main__":
    main()
