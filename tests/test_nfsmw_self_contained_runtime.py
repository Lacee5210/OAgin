from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import prepare_nfsmw_self_contained_runtime as patcher


def put(root: Path, relative: str, content: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def create_upstream_fixture(root: Path) -> None:
    put(root, "android/app/src/main/cpp/game_data.h", r'''#pragma once
inline void checkGameData() {
    const std::string root(kGameRoot);
    FILE* exe = std::fopen((root + "/speed.exe").c_str(), "rb");
    if (!exe) throw std::runtime_error("missing");
}''')
    put(root, "android/app/src/main/cpp/guest_runtime.cpp", r'''#include "guest_runtime.h"
void loadImage(const char* path) {
    std::ifstream stream(path,std::ios::binary);
    if (!stream) throw GuestStop("Cannot open game PE");
    std::vector<unsigned char> file((std::istreambuf_iterator<char>(stream)),{});
    auto dos=fileStruct<pe_dos_header>(file,0);
}
uint32_t callGuest(int value);
std::string connectGuestRuntime(const char* executable) {
    hostGameRoot=std::string(executable); hostGameRoot=hostGameRoot.substr(0,hostGameRoot.find_last_of('/'));
    loadImage(executable);
}''')
    put(root, "android/app/src/main/cpp/guest_modules.inc", r'''uint32_t loadGuestModule(const std::string& name){
    std::ifstream stream(gamePath(std::string("C:\\nfsmw\\")+name),std::ios::binary);
    if(!stream){NFS_RUNTIME_LOG(ANDROID_LOG_WARN,"NFSMW","%s is missing from the game folder",name.c_str());return 0;}
    std::vector<unsigned char> file((std::istreambuf_iterator<char>(stream)),{});
    if (name == "d3dx9_26.dll") return 1;
    return 0;
}''')
    put(root, "android/app/src/main/cpp/guest_runtime.h", '''// Maps the owner's PE data, binds imports, tests lifted code and attempts CRT
// entry until the first unsupported host service. Returns an honest status.
std::string connectGuestRuntime(const char* executable);
''')
    put(root, "android/app/src/main/cpp/guest_boot_worker.h", '''class GuestBootWorker {
    std::string executable_,status_;
    static void* run(void* context) {
        auto& self=*static_cast<GuestBootWorker*>(context);
        auto result=connectGuestRuntime(self.executable_.c_str());
    }
    void start(const std::string& executable) {
        executable_=executable;
    }
};
''')
    put(root, "android/app/src/main/cpp/main.cpp", '''void startGuest() {
    host.guestWorker.start(std::string(kGameRoot) + "/speed.exe");
}
''')
    root_var = "$" + "{NFS_ROOT}"
    server_sources = "$" + "{SERVER_GEN_SOURCES}"
    target_objects = "$" + "<TARGET_OBJECTS:nfs_guest>"
    cmake = "\n".join([
        'set(SERVER_GEN_DIR "' + root_var + '/src/recomp/gen_server")',
        'file(GLOB SERVER_GEN_SOURCES "' + root_var + '/src/recomp/gen_server/server_recomp_*.c")',
        "if(NOT SERVER_GEN_SOURCES)",
        '    message(FATAL_ERROR "Missing LAN server code: run scripts/prepare_server.py with your server.dll")',
        "endif()",
        "list(APPEND ANDROID_GEN_SOURCES " + server_sources + ")",
        'set(ABK_GEN_DIR "' + root_var + '/src/recomp/gen_abk")',
        'add_library(nfsmw_android SHARED main.cpp guest_runtime.cpp d3d9_bridge.cpp vulkan_driver.cpp "' + root_var + '/src/runtime/overrides.c" "' + root_var + '/src/runtime/widescreen.c" "' + root_var + '/src/runtime/abk_code.c" ' + target_objects + ")",
        "target_link_libraries(nfsmw_android PRIVATE native_app_glue android log vulkan dxvk_android aaudio dl)",
        "",
    ])
    put(root, "android/app/src/main/cpp/CMakeLists.txt", cmake)


class NfsmwSelfContainedPatchTests(unittest.TestCase):
    def make_tree(self, root: Path) -> Path:
        source = root / "upstream"
        create_upstream_fixture(source)
        return source

    def test_patch_replaces_runtime_pe_opens_with_embedded_images(self):
        with tempfile.TemporaryDirectory() as temp:
            source = self.make_tree(Path(temp))
            patcher.prepare(source, enforce_pin=False)
            game_data = (source / "android/app/src/main/cpp/game_data.h").read_text(encoding="utf-8")
            runtime = (source / "android/app/src/main/cpp/guest_runtime.cpp").read_text(encoding="utf-8")
            modules = (source / "android/app/src/main/cpp/guest_modules.inc").read_text(encoding="utf-8")
            worker = (source / "android/app/src/main/cpp/guest_boot_worker.h").read_text(encoding="utf-8")
            main = (source / "android/app/src/main/cpp/main.cpp").read_text(encoding="utf-8")
            cmake = (source / "android/app/src/main/cpp/CMakeLists.txt").read_text(encoding="utf-8")

            self.assertNotIn("speed.exe", game_data.lower())
            self.assertIn("nfsmwEmbeddedSpeedPe()", runtime)
            self.assertIn("void loadImage()", runtime)
            self.assertNotIn("loadImage(executable)", runtime)
            self.assertIn("hostGameRoot=std::string(gameRoot);", runtime)
            self.assertIn("nfsmwEmbeddedD3dxPe()", modules)
            self.assertNotIn("gamePath(std::string", modules)
            self.assertIn("gameRoot_", worker)
            self.assertNotIn("executable", worker)
            self.assertIn("host.guestWorker.start(kGameRoot);", main)
            self.assertNotIn("speed.exe", main.lower())
            self.assertIn("NFSMW LAN hosting disabled", cmake)
            self.assertIn("set(SERVER_GEN_SOURCES)", cmake)
            self.assertNotIn("list(APPEND ANDROID_GEN_SOURCES ${SERVER_GEN_SOURCES})", cmake)
            self.assertLess(cmake.index("file(GLOB SERVER_GEN_SOURCES"), cmake.index("set(SERVER_GEN_SOURCES)"))
            self.assertIn("EMBEDDED_IMAGES_SOURCE", cmake)
            self.assertIn("aaudio dl z)", cmake)

    def test_patch_is_idempotent_for_a_pinned_source_checkout(self):
        with tempfile.TemporaryDirectory() as temp:
            source = self.make_tree(Path(temp))
            patcher.prepare(source, enforce_pin=False)
            paths = [
                "android/app/src/main/cpp/game_data.h",
                "android/app/src/main/cpp/guest_runtime.cpp",
                "android/app/src/main/cpp/guest_modules.inc",
                "android/app/src/main/cpp/guest_runtime.h",
                "android/app/src/main/cpp/guest_boot_worker.h",
                "android/app/src/main/cpp/main.cpp",
                "android/app/src/main/cpp/CMakeLists.txt",
            ]
            first = {name: (source / name).read_bytes() for name in paths}
            patcher.prepare(source, enforce_pin=False)
            second = {name: (source / name).read_bytes() for name in paths}
            self.assertEqual(first, second)

    def test_runtime_contract_has_no_server_file_loader(self):
        with tempfile.TemporaryDirectory() as temp:
            source = self.make_tree(Path(temp))
            patcher.prepare(source, enforce_pin=False)
            modules = (source / "android/app/src/main/cpp/guest_modules.inc").read_text(encoding="utf-8")
            cmake = (source / "android/app/src/main/cpp/CMakeLists.txt").read_text(encoding="utf-8")
            self.assertNotIn("gamePath(std::string", modules)
            self.assertNotIn("std::ifstream stream", modules)
            self.assertIn("no server.dll is opened", modules)
            self.assertIn("set(SERVER_GEN_SOURCES)", cmake)
            self.assertNotIn("list(APPEND ANDROID_GEN_SOURCES ${SERVER_GEN_SOURCES})", cmake)
            self.assertNotIn("prepare_server.py", cmake)
            self.assertNotIn("Missing LAN server code", cmake)


if __name__ == "__main__":
    unittest.main()
