#!/usr/bin/env python3
"""Idempotently adapt the pinned PC runtime to OAgin Core Host ABI v1."""
from __future__ import annotations

import argparse
import os
import tempfile
from pathlib import Path

MARKER = "# OAGIN_CORE_HOST_ABI_V1_PC_PLUGIN"


def replace_once(source: str, old: str, new: str, label: str) -> str:
    """Apply one exact source transformation, accepting its already-patched form."""
    old_count = source.count(old)
    new_count = source.count(new)
    if new_count == 1 and (old_count == 0 or (old in new and old_count == 1)):
        return source
    if old_count != 1 or new_count:
        raise SystemExit(
            "Pinned PC source contract changed at " + label
            + "; expected one unpatched occurrence (found " + str(old_count)
            + ") and no patched occurrence (found " + str(new_count) + ")."
        )
    return source.replace(old, new, 1)


def atomic_write(path: Path, content: str) -> None:
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as output:
            output.write(content)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def patch_runtime_sources(source_root: Path) -> bool:
    """Keep PC user saves and registry outside the per-launch game staging folder."""
    files = source_root / "guest_files.inc"
    kernel = source_root / "guest_kernel.inc"
    header = source_root / "guest_runtime.h"
    runtime = source_root / "guest_runtime.cpp"
    for path in (files, kernel, header, runtime):
        if not path.is_file():
            raise SystemExit("Pinned PC runtime source is missing: " + str(path))

    files_source = files.read_text(encoding="utf-8")
    original_files = files_source
    changed = False
    files_source = replace_once(
        files_source,
        r'std::string guestWorkingDirectory="C:\\nfsmw";',
        r'std::string guestWorkingDirectory="C:\\nfsmw";' + "\nstd::string hostSaveRoot;",
        "guest_files.inc working directory globals",
    )
    files_source = replace_once(
        files_source,
        '    auto relative=std::filesystem::path(guest).lexically_normal();for(const auto& part:relative)if(part=="..")throw GuestStop("Guest path leaves nfsmw: "+guest);',
        '    if(!guest.empty()&&guest.front()==\'/\')guest.erase(0,1);\n'
        '    auto relative=std::filesystem::path(guest).lexically_normal();for(const auto& part:relative)if(part=="..")throw GuestStop("Guest path leaves nfsmw: "+guest);',
        "guest_files.inc relative path normalization",
    )
    files_source = replace_once(
        files_source,
        "    auto result=std::filesystem::path(hostGameRoot);",
        """    bool persistentProfilePath = false;
    if (!relative.empty()) {
        const auto first = relative.begin();
        const std::string top = lower(first->string());
        persistentProfilePath = top == "appdata" || top == "documents";
    }
    if (persistentProfilePath && hostSaveRoot.empty())
        throw GuestStop("Persistent Windows profile storage is not configured by OAgin.");
    const std::filesystem::path baseRoot = persistentProfilePath
        ? std::filesystem::path(hostSaveRoot) : std::filesystem::path(hostGameRoot);
    auto result=baseRoot;""",
        "guest_files.inc persistent profile path selection",
    )
    files_source = replace_once(
        files_source,
        "    auto root=std::filesystem::weakly_canonical(hostGameRoot);auto resolved=std::filesystem::weakly_canonical(result);",
        "    auto root=std::filesystem::weakly_canonical(baseRoot);auto resolved=std::filesystem::weakly_canonical(result);",
        "guest_files.inc profile path containment",
    )
    if files_source != original_files:
        atomic_write(files, files_source)
        changed = True

    kernel_source = kernel.read_text(encoding="utf-8")
    kernel_source = replace_once(
        kernel_source,
        'std::string registryFile(){return hostGameRoot+"/android_registry.dat";}',
        """std::string registryFile(){
    if(hostSaveRoot.empty())throw GuestStop("Persistent Windows registry storage is not configured by OAgin.");
    return (std::filesystem::path(hostSaveRoot)/"android_registry.dat").string();
}""",
        "guest_kernel.inc registry persistence path",
    )
    if kernel_source != kernel.read_text(encoding="utf-8"):
        atomic_write(kernel, kernel_source)
        changed = True

    header_source = header.read_text(encoding="utf-8")
    header_source = replace_once(
        header_source,
        "void setGuestNetworkIdentity(uint64_t identity);",
        "void setGuestNetworkIdentity(uint64_t identity);\n"
        "void setGuestSaveDirectory(const std::string& directory);",
        "guest_runtime.h save-directory API",
    )
    if header_source != header.read_text(encoding="utf-8"):
        atomic_write(header, header_source)
        changed = True

    runtime_source = runtime.read_text(encoding="utf-8")
    runtime_source = replace_once(
        runtime_source,
        """void setGuestNetworkIdentity(uint64_t identity){
    std::lock_guard<MachineMutex> lock(machine);if(memory)return;
    for(unsigned i=0;i<6;++i)guestNetworkMac[i]=uint8_t(identity>>(8*i));
    guestNetworkMac[0]=(guestNetworkMac[0]&0xfcu)|2u; // locally administered, unicast
}""",
        """void setGuestNetworkIdentity(uint64_t identity){
    std::lock_guard<MachineMutex> lock(machine);if(memory)return;
    for(unsigned i=0;i<6;++i)guestNetworkMac[i]=uint8_t(identity>>(8*i));
    guestNetworkMac[0]=(guestNetworkMac[0]&0xfcu)|2u; // locally administered, unicast
}
void setGuestSaveDirectory(const std::string& directory){
    std::lock_guard<MachineMutex> lock(machine);
    if(memory)throw std::runtime_error("Cannot change the persistent save directory after guest startup.");
    if(directory.empty())throw std::runtime_error("OAgin persistent save directory is empty.");
    std::error_code error;
    const auto canonical=std::filesystem::canonical(directory,error);
    if(error||!std::filesystem::is_directory(canonical,error)||error)
        throw std::runtime_error("OAgin persistent save directory is unavailable.");
    if(::access(canonical.c_str(),W_OK)!=0)
        throw std::runtime_error("OAgin persistent save directory is not writable.");
    hostSaveRoot=canonical.string();
}""",
        "guest_runtime.cpp save-directory setter",
    )
    if runtime_source != runtime.read_text(encoding="utf-8"):
        atomic_write(runtime, runtime_source)
        changed = True

    return changed


def patch(cmake_path: Path) -> bool:
    source = cmake_path.read_text(encoding="utf-8")
    plugin_count = source.count(MARKER)
    if plugin_count > 1:
        raise SystemExit("CMakeLists.txt contains duplicate OAgin PC Core patch markers.")

    changed = False
    if plugin_count == 1:
        required = (
            "add_library(nfsmw_pc_oagin_plugin SHARED",
            "OAGIN_CORE_PLUGIN_SOURCE",
            "oagin/core_plugin_api_v1.h",
            "vulkan_driver.cpp",
            "NFS_CUSTOM_DRIVERS",
            "adrenotools",
            "-Wl,-z,max-page-size=16384",
            "-Wl,-z,common-page-size=16384",
        )
        missing = [item for item in required if item not in source]
        if missing:
            raise SystemExit("Existing OAgin PC Core patch is incomplete: " + ", ".join(missing))
    else:
        source = source.rstrip() + "\\n" + PLUGIN_BLOCK
        changed = True

    dxvk_count = source.count(DXVK_LAYOUT_MARKER)
    if dxvk_count > 1:
        raise SystemExit("CMakeLists.txt contains duplicate DXVK 16 KB layout patch markers.")
    if dxvk_count == 1:
        required_dxvk = (
            "if(TARGET dxvk_android)",
            "target_link_options(dxvk_android PRIVATE",
            "-Wl,-z,max-page-size=16384",
            "-Wl,-z,common-page-size=16384",
        )
        marker_position = source.index(DXVK_LAYOUT_MARKER)
        dxvk_block = source[marker_position:]
        missing = [item for item in required_dxvk if item not in dxvk_block]
        if missing:
            raise SystemExit("Existing DXVK 16 KB layout patch is incomplete: " + ", ".join(missing))
    else:
        source = source.rstrip() + "\\n" + DXVK_LAYOUT_BLOCK
        changed = True

    if changed:
        atomic_write(cmake_path, source)
    return changed


PLUGIN_BLOCK = r'''
    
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
    "-Wl,-z,common-page-size=16384"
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

DXVK_LAYOUT_MARKER = "# OAGIN_NFSMW_DXVK_16K_LAYOUT"
DXVK_LAYOUT_BLOCK = r'''
 
# OAGIN_NFSMW_DXVK_16K_LAYOUT
# DXVK is a separate shared Core dependency, so it must independently meet
# Android's 16 KB PT_LOAD alignment requirement too.
if(TARGET dxvk_android)
    target_link_options(dxvk_android PRIVATE
        "-Wl,-z,max-page-size=16384"
        "-Wl,-z,common-page-size=16384"
    )
else()
    message(FATAL_ERROR "The pinned DXVK Android target was not created; refusing an incomplete NFS PC Core.")
endif()
'''


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cmake", type=Path, required=True, help="Pinned PC port CMakeLists.txt")
    args = parser.parse_args()
    if not args.cmake.is_file():
        raise SystemExit("PC port CMakeLists.txt does not exist: " + str(args.cmake))
    changed = patch(args.cmake)
    runtime_changed = patch_runtime_sources(args.cmake.parent)
    print("PASS: OAgin PC Core Host target " + ("added." if changed else "already present (idempotent)."))
    print("PASS: persistent game saves and registry " + ("patched." if runtime_changed else "already patched."))


if __name__ == "__main__":
    main()
