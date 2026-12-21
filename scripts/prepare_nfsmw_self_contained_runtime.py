#!/usr/bin/env python3
"""Patch the pinned NFSMW Android recompiler to run without external PE files."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess

PINNED_PC_COMMIT = "df00a1abce60b791db8209984b44007905cd6d2a"


class PatchError(RuntimeError):
    pass


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise PatchError("%s: expected one source anchor, found %d" % (label, count))
    return text.replace(old, new, 1)


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise PatchError("Required upstream source is missing: " + str(path)) from exc


def write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def patch_game_data(root: Path) -> None:
    path = root / "android/app/src/main/cpp/game_data.h"
    text = read(path)
    start = text.find("inline void checkGameData() {")
    if start < 0:
        if "PE images are embedded in the native Core" in text:
            return
        raise PatchError("game_data.h: checkGameData() not found")
    end = text.find("\n}", start)
    if end < 0:
        raise PatchError("game_data.h: checkGameData() terminator not found")
    end += 2
    replacement = r'''inline void checkGameData() {
    const std::string root(kGameRoot);
    // PE executables and DirectX helper images are build-time references embedded in the Core.
    for (const char* name : {"CARS", "FRONTEND", "GLOBAL", "LANGUAGES", "MOVIES", "NIS", "SOUND", "TRACKS"}) {
        const auto path = root + "/" + name;
        DIR* dir = opendir(path.c_str());
        if (!dir) throw std::runtime_error("Cannot read game directory: " + path);
        unsigned files = 0;
        while (auto* entry = readdir(dir)) if (entry->d_name[0] != '.') ++files;
        closedir(dir);
        if (!files) throw std::runtime_error("Empty game directory: " + path);
        __android_log_print(ANDROID_LOG_INFO, "NFSMW", "Data directory %s: %u entries", name, files);
    }
    __android_log_print(ANDROID_LOG_INFO, "NFSMW", "Game data readable at %s; PE images are embedded in the native Core", kGameRoot);
}'''
    write(path, text[:start] + replacement + text[end:])


def patch_guest_runtime(root: Path) -> None:
    path = root / "android/app/src/main/cpp/guest_runtime.cpp"
    text = read(path)
    if '#include "nfsmw_embedded_images.h"' not in text:
        text = replace_once(
            text,
            '#include "guest_runtime.h"\n',
            '#include "guest_runtime.h"\n#include "nfsmw_embedded_images.h"\n',
            "embedded PE header include",
        )

    start = text.find("void loadImage(const char* path) {")
    if start >= 0:
        end = text.find("\n}\nuint32_t callGuest", start)
        if end < 0:
            raise PatchError("guest_runtime.cpp: loadImage() end marker not found")
        old_block = text[start:end + 2]
        body_anchor = "    auto dos=fileStruct<pe_dos_header>(file,0);"
        body_at = old_block.find(body_anchor)
        if body_at < 0:
            raise PatchError("guest_runtime.cpp: PE parser body not found")
        new_block = (
            "void loadImage() {\n"
            "    // PE headers, imports, resources and data are embedded by the private build.\n"
            "    std::vector<unsigned char> file = nfsmwEmbeddedSpeedPe();\n"
            + old_block[body_at:]
        )
        text = text[:start] + new_block + text[end + 2:]
    elif "void loadImage()" not in text or "nfsmwEmbeddedSpeedPe()" not in text:
        raise PatchError("guest_runtime.cpp: loadImage source contract mismatch")

    if "std::string connectGuestRuntime(const char* executable) {" in text:
        text = replace_once(
            text,
            "std::string connectGuestRuntime(const char* executable) {",
            "std::string connectGuestRuntime(const char* gameRoot) {",
            "runtime game-root parameter",
        )
    old_root = "hostGameRoot=std::string(executable); hostGameRoot=hostGameRoot.substr(0,hostGameRoot.find_last_of('/'));"
    if old_root in text:
        text = replace_once(text, old_root, "hostGameRoot=std::string(gameRoot);", "host game-root assignment")
    elif "hostGameRoot=std::string(gameRoot);" not in text:
        raise PatchError("guest_runtime.cpp: hostGameRoot assignment missing")
    if "loadImage(executable);" in text:
        text = replace_once(text, "loadImage(executable);", "loadImage();", "embedded Speed PE loader")
    elif "loadImage();" not in text:
        raise PatchError("guest_runtime.cpp: loadImage call missing")
    write(path, text)


def patch_guest_modules(root: Path) -> None:
    path = root / "android/app/src/main/cpp/guest_modules.inc"
    text = read(path)
    old = (
        '    std::ifstream stream(gamePath(std::string("C:\\\\nfsmw\\\\")+name),std::ios::binary);\n'
        '    if(!stream){NFS_RUNTIME_LOG(ANDROID_LOG_WARN,"NFSMW","%s is missing from the game folder",name.c_str());return 0;}\n'
        '    std::vector<unsigned char> file((std::istreambuf_iterator<char>(stream)),{});'
    )
    new = (
        '    // The D3DX PE data image and its lifted code are part of the private native Core.\n'
        '    // LAN hosting is disabled in this single-player target; no server.dll is opened.\n'
        '    if(name!="d3dx9_26.dll"){NFS_RUNTIME_LOG(ANDROID_LOG_WARN,"NFSMW","%s is not enabled in this Core",name.c_str());return 0;}\n'
        '    std::vector<unsigned char> file = nfsmwEmbeddedD3dxPe();'
    )
    if old in text:
        text = replace_once(text, old, new, "embedded D3DX module")
    elif "nfsmwEmbeddedD3dxPe()" not in text:
        raise PatchError("guest_modules.inc: runtime DLL open block missing")
    write(path, text)


def patch_game_root_contract(root: Path) -> None:
    path = root / "android/app/src/main/cpp/guest_runtime.h"
    text = read(path)
    old = (
        "// Maps the owner's PE data, binds imports, tests lifted code and attempts CRT\n"
        "// entry until the first unsupported host service. Returns an honest status.\n"
        "std::string connectGuestRuntime(const char* executable);"
    )
    new = (
        "// Loads embedded PE data images and attempts the lifted CRT entry.\n"
        "// gameRoot points to the user's data directory, never to an executable.\n"
        "std::string connectGuestRuntime(const char* gameRoot);"
    )
    if old in text:
        text = replace_once(text, old, new, "guest runtime header contract")
    elif "connectGuestRuntime(const char* gameRoot)" not in text:
        raise PatchError("guest_runtime.h: API declaration mismatch")
    write(path, text)

    worker = root / "android/app/src/main/cpp/guest_boot_worker.h"
    text = read(worker)
    text = text.replace("std::string executable_,status_", "std::string gameRoot_,status_")
    text = text.replace("connectGuestRuntime(self.executable_.c_str())", "connectGuestRuntime(self.gameRoot_.c_str())")
    text = text.replace("void start(const std::string& executable)", "void start(const std::string& gameRoot)")
    text = text.replace("executable_=executable;", "gameRoot_=gameRoot;")
    if "executable_" in text or "executable" in text:
        raise PatchError("guest_boot_worker.h: stale executable path identifier remains")
    write(worker, text)

    main = root / "android/app/src/main/cpp/main.cpp"
    text = read(main)
    old_call = 'host.guestWorker.start(std::string(kGameRoot) + "/speed.exe");'
    if old_call in text:
        text = replace_once(text, old_call, "host.guestWorker.start(kGameRoot);", "NativeActivity game root")
    elif "host.guestWorker.start(kGameRoot);" not in text:
        raise PatchError("main.cpp: game-worker launch path missing")
    write(main, text)


def patch_cmake(root: Path) -> None:
    path = root / "android/app/src/main/cpp/CMakeLists.txt"
    text = read(path)
    server_expr = "$" + "{SERVER_GEN_SOURCES}"
    old_server = (
        "if(NOT SERVER_GEN_SOURCES)\n"
        '    message(FATAL_ERROR "Missing LAN server code: run scripts/prepare_server.py with your server.dll")\n'
        "endif()\n"
        "list(APPEND ANDROID_GEN_SOURCES " + server_expr + ")"
    )
    new_server = (
        "set(SERVER_GEN_SOURCES)\n"
        'message(STATUS "NFSMW LAN hosting disabled; server.dll is not required")'
    )
    if old_server in text:
        text = replace_once(text, old_server, new_server, "optional server build")
    elif "NFSMW LAN hosting disabled" not in text or "set(SERVER_GEN_SOURCES)" not in text:
        raise PatchError("CMakeLists.txt: mandatory server source block missing or LAN code is not force-disabled")

    root_expr = "$" + "{NFS_ROOT}"
    embedded_expr = "$" + "{EMBEDDED_IMAGES_SOURCE}"
    embedded_decl = (
        'set(EMBEDDED_IMAGES_SOURCE "' + root_expr + '/src/runtime/nfsmw_embedded_images.cpp")\n'
        'if(NOT EXISTS "' + root_expr + '/src/runtime/nfsmw_embedded_images.h" OR NOT EXISTS "' + root_expr + '/src/runtime/nfsmw_embedded_images.cpp")\n'
        '    message(FATAL_ERROR "Generate the embedded NFSMW PE images before configuring CMake")\n'
        "endif()\n"
    )
    if "EMBEDDED_IMAGES_SOURCE" not in text:
        anchor = 'set(ABK_GEN_DIR "' + root_expr + '/src/recomp/gen_abk")'
        text = replace_once(text, anchor, embedded_decl + anchor, "embedded PE CMake declaration")

    original = (
        'add_library(nfsmw_android SHARED main.cpp guest_runtime.cpp d3d9_bridge.cpp '
        'vulkan_driver.cpp "' + root_expr + '/src/runtime/overrides.c" "' + root_expr + '/src/runtime/widescreen.c" '
        '"' + root_expr + '/src/runtime/abk_code.c" $<TARGET_OBJECTS:nfs_guest>)'
    )
    revised = (
        'add_library(nfsmw_android SHARED main.cpp guest_runtime.cpp d3d9_bridge.cpp '
        'vulkan_driver.cpp "' + root_expr + '/src/runtime/overrides.c" "' + root_expr + '/src/runtime/widescreen.c" '
        '"' + root_expr + '/src/runtime/abk_code.c" "' + embedded_expr + '" $<TARGET_OBJECTS:nfs_guest>)'
    )
    if original in text:
        text = replace_once(text, original, revised, "embedded PE source registration")
    elif embedded_expr not in text:
        raise PatchError("CMakeLists.txt: nfsmw_android source list mismatch")

    old_link = "target_link_libraries(nfsmw_android PRIVATE native_app_glue android log vulkan dxvk_android aaudio dl)"
    if old_link in text:
        text = replace_once(
            text, old_link,
            "target_link_libraries(nfsmw_android PRIVATE native_app_glue android log vulkan dxvk_android aaudio dl z)",
            "zlib link",
        )
    elif "dxvk_android aaudio dl z)" not in text:
        raise PatchError("CMakeLists.txt: Android link list mismatch")
    write(path, text)


def prepare(root: Path, enforce_pin: bool = True) -> None:
    root = root.resolve(strict=True)
    if enforce_pin:
        try:
            head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        except (OSError, subprocess.CalledProcessError) as exc:
            raise PatchError("Upstream NFSMW source must be a Git checkout") from exc
        if head != PINNED_PC_COMMIT:
            raise PatchError("Unexpected upstream source revision: " + head)
    patch_game_data(root)
    patch_guest_runtime(root)
    patch_guest_modules(root)
    patch_game_root_contract(root)
    patch_cmake(root)
    game_data = read(root / "android/app/src/main/cpp/game_data.h")
    runtime = read(root / "android/app/src/main/cpp/guest_runtime.cpp")
    modules = read(root / "android/app/src/main/cpp/guest_modules.inc")
    worker = read(root / "android/app/src/main/cpp/guest_boot_worker.h")
    cmake = read(root / "android/app/src/main/cpp/CMakeLists.txt")
    if "speed.exe" in game_data.lower() or "nfsmwEmbeddedSpeedPe()" not in runtime:
        raise PatchError("Speed.exe is still required by the runtime data check or PE loader")
    if "gamePath(std::string" in modules or "nfsmwEmbeddedD3dxPe()" not in modules:
        raise PatchError("D3DX still has an external-file runtime path")
    if "executable_" in worker:
        raise PatchError("Guest boot worker still stores an executable path")
    server_expr = "$" + "{SERVER_GEN_SOURCES}"
    if cmake.count("set(SERVER_GEN_SOURCES)") != 1 or ("list(APPEND ANDROID_GEN_SOURCES " + server_expr + ")") in cmake:
        raise PatchError("CMake must explicitly disable all server-generated sources for the single-player Core")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--allow-unpinned-source", action="store_true",
                        help="Test-only; never use for production build.")
    args = parser.parse_args()
    prepare(args.source_root, enforce_pin=not args.allow_unpinned_source)
    print("PASS: Speed.exe and D3DX PE images load from embedded native data, not game storage.")
    print("PASS: runtime input is the game-data directory; server.dll is optional and LAN hosting is disabled.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except PatchError as exc:
        raise SystemExit("ERROR: " + str(exc))
