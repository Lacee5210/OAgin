from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
from version_assertions import assert_app_version_contract


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Dhewm3IntegrationTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_module_is_registered_arm64_only_and_versioned(self):
        assert_app_version_contract(self, (ROOT / 'app/build.gradle').read_text())
        self.assertIn("':dhewm3-runtime'", self.read("settings.gradle"))
        gradle = self.read("app/build.gradle")
        self.assertIn("implementation project(':dhewm3-runtime')", gradle)
        self.assertIn("pickFirsts += ['**/libc++_shared.so']", gradle)
        for module in ("app", "dhewm3-runtime"):
            self.assertIn("abiFilters 'arm64-v8a'", self.read(f"{module}/build.gradle"))

    def test_registry_and_catalog_use_real_adapter_for_both_games(self):
        registry = self.read("app/src/main/java/com/oagin/app/engine/EngineRegistry.java")
        self.assertIn("import com.oagin.app.engine.dhewm3.Dhewm3RuntimeAdapter;", registry)
        self.assertIn("new Dhewm3RuntimeAdapter()", registry)
        self.assertNotIn('descriptor("dhewm3"', registry)
        catalog = self.read("app/src/main/java/com/oagin/app/catalog/GameCatalog.java")
        self.assertIn('"doom3"', catalog)
        self.assertIn('"doom3-roe"', catalog)
        activity = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn("Dhewm3RuntimeAdapter.initialize(getApplicationContext())", activity)
        self.assertIn("launchDhewm3Profile", activity)
        self.assertIn('text("v" + BuildConfig.VERSION_NAME, 10, CYAN, true)', activity)

    def test_launch_contract_contains_exact_pk4_inventory_and_offline_arguments(self):
        spec = self.read("app/src/main/java/com/oagin/app/engine/dhewm3/Dhewm3RuntimeSpec.java")
        plan = self.read("app/src/main/java/com/oagin/app/engine/dhewm3/Dhewm3LaunchPlan.java")
        for name in [f"pak{i:03d}.pk4" for i in range(9)]:
            self.assertIn('"' + name + '"', spec)
        for name in ("pak000.pk4", "pak001.pk4"):
            self.assertIn('"' + name + '"', spec)
        self.assertIn('"doom3-roe"', spec)
        self.assertIn('"net_serverDedicated", "0"', plan)
        self.assertIn('"net_port", "0"', plan)
        self.assertIn("External dhewm3 mods are disabled", plan)
        self.assertIn("getCanonicalFile()", plan)
        self.assertIn("MAX_PK4_ENTRIES", plan)
        self.assertIn("MAX_PK4_EXPANDED_BYTES", plan)

    def test_runtime_manifest_is_offline_only_and_fail_closed_until_native_build(self):
        manifest = json.loads(self.read("dhewm3-runtime/src/main/assets/dhewm3/oagin-dhewm3-runtime.json"))
        self.assertEqual(manifest["upstreamVersion"], "1.5.5")
        self.assertTrue(manifest["networkingCompiledOut"])
        self.assertFalse(manifest["multiplayerSupported"])
        self.assertFalse(manifest["externalModsEnabled"])
        self.assertFalse(manifest["nativeBuildCompleted"])
        self.assertFalse(manifest["androidApi29BuildVerified"])
        self.assertFalse(manifest["offlineNetworkStubVerified"])
        self.assertFalse(manifest["commercialGameDataBundled"])
        self.assertEqual(set(manifest["nativeLibrariesExpected"]),
                         {"libD3SL.so", "libdhewm3.so", "libdhewm3roe.so", "libc++_shared.so"})
        self.assertEqual(manifest["nativeLibrariesPackaged"], [])
        self.assertEqual(manifest["nativeLibrarySha256"]["libc++_shared.so"],
                         "ab4e6c71b96b851de45a8a9bd86369e7dbc2130a44b3b4520564be94847910f2")

    def test_native_activity_and_sdl_jni_namespace_are_unique(self):
        spec = self.read("app/src/main/java/com/oagin/app/engine/dhewm3/Dhewm3RuntimeSpec.java")
        activity = self.read("dhewm3-runtime/src/main/java/com/oagin/dhewm3/Dhewm3Activity.java")
        java = ROOT / "dhewm3-runtime/src/main/java/com/oagin/dhewm3/sdl/SDLActivity.java"
        self.assertTrue(java.is_file())
        self.assertIn("com.oagin.dhewm3.sdl", spec)
        self.assertIn('new String[] {"D3SL", isRoe() ? "dhewm3roe" : "dhewm3"}', activity)
        self.assertIn("libdhewm3roe.so", activity)
        self.assertIn("getMainSharedObject", activity)
        self.assertIn('package com.oagin.dhewm3.sdl;', java.read_text(encoding="utf-8"))

    def test_cmake_uses_pinned_sdl_openal_static_gl4es_and_shared_targets(self):
        patcher = self.read("scripts/prepare_dhewm3_source.py")
        cmake = self.read("dhewm3-runtime/src/main/cpp/oagin_android_dependencies.cmake")
        builder = self.read("scripts/build_dhewm3_android_arm64.sh")
        self.assertIn("def patch_openal_soft(source: Path)", patcher)
        self.assertIn("newarray->data() + newcount", patcher)
        self.assertIn("#if defined(ANDROID) || defined(__ANDROID__)", patcher)
        self.assertIn("# applying the save-path and entry-point edits", patcher)
        self.assertIn('mtext = main.read_text(encoding="utf-8")', patcher)
        for marker in ("add_library(${DHEWM3BINARY} SHARED", "android_net_disabled.cpp", "OAGIN_SDL_SOURCE_DIR", "OAGIN_OPENAL_SOURCE_DIR", "target_include_directories(${DHEWM3BINARY} PRIVATE \"${GL4ES_SOURCE_DIR}/include\")", "initialize_gl4es()"):
            self.assertIn(marker, patcher)
        self.assertIn("set(LIBTYPE STATIC", cmake)
        self.assertIn("set(STATICLIB ON", cmake)
        self.assertIn('OUTPUT_NAME "D3SL"', cmake)
        self.assertIn("ANDROID_ABI=arm64-v8a", builder)
        self.assertIn("ANDROID_PLATFORM=android-29", builder)
        self.assertIn('EXPECTED_NDK="28.2.13676358"', builder)
        self.assertIn('"-Wl,-z,max-page-size=16384"', patcher)
        self.assertIn("if(D3XP)", patcher)
        self.assertNotIn("if(ANDROID AND D3XP)", patcher)
        self.assertIn("target_compile_definitions(${DHEWM3BINARY} PRIVATE _D3XP CTF)", patcher)

    def test_android_gl_debug_callback_matches_gles_userdata_pointer_type(self):
        patcher = self.read("scripts/prepare_dhewm3_source.py")
        self.assertIn('renderer_init = source / "neo/renderer/RenderSystem_init.cpp"', patcher)
        self.assertIn('"              const GLchar *message, const void *userParam )"', patcher)
        self.assertIn('"              const GLchar *message, void *userParam )"', patcher)

    def test_android_gl_headers_define_bc7_token_without_claiming_support(self):
        patcher = self.read("scripts/prepare_dhewm3_source.py")
        self.assertIn("#ifndef GL_COMPRESSED_RGBA_BPTC_UNORM", patcher)
        self.assertIn("#define GL_COMPRESSED_RGBA_BPTC_UNORM 0x8E8C", patcher)
        self.assertIn('image_load = source / "neo/renderer/Image_load.cpp"', patcher)
        self.assertIn("#if defined(__ANDROID__) && !defined(GL_COMPRESSED_RGBA_BPTC_UNORM)", patcher)
        self.assertIn("bptcTextureCompressionAvailable capability", patcher)

    def test_network_stub_has_no_socket_or_dns_implementation(self):
        manifest = json.loads(self.read("dhewm3-runtime/src/main/assets/dhewm3/oagin-dhewm3-runtime.json"))
        self.assertTrue(manifest["networkingCompiledOut"])
        self.assertFalse(manifest["multiplayerSupported"])
        with tempfile.TemporaryDirectory(prefix="oagin-dhewm3-source-") as temp:
            result = subprocess.run([sys.executable, str(ROOT / "scripts/prepare_dhewm3_source.py"),
                                     "--work-dir", temp, "--verify-only"],
                                    cwd=ROOT, text=True, capture_output=True, timeout=90)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            openal_aux = pathlib.Path(temp) / "deps/openal/openal-soft-1.25.2/al/auxeffectslot.cpp"
            openal_text = openal_aux.read_text(encoding="utf-8")
            self.assertIn("std::fill(newarray->data() + newcount, newarray->data() + newarray->size(), nullptr);", openal_text)
            self.assertNotIn("std::ranges::fill(*newarray | std::views::drop(newcount)", openal_text)
            openal_threads = (pathlib.Path(temp) / "deps/openal/openal-soft-1.25.2/common/althreads.h").read_text(encoding="utf-8")
            self.assertIn("#elif defined(__ANDROID__) || defined(__STDC_NO_THREADS__) || !__has_include(<threads.h>)", openal_threads)
            self.assertEqual(openal_threads.count("#elif defined(__ANDROID__) || defined(__STDC_NO_THREADS__) || !__has_include(<threads.h>)"), 2)
            qgl = pathlib.Path(temp) / "source/dhewm3-master/neo/renderer/qgl.h"
            qgl_text = qgl.read_text(encoding="utf-8")
            self.assertIn("#ifndef GL_COMPRESSED_RGBA_BPTC_UNORM", qgl_text)
            self.assertIn("#define GL_COMPRESSED_RGBA_BPTC_UNORM 0x8E8C", qgl_text)
            image_load = pathlib.Path(temp) / "source/dhewm3-master/neo/renderer/Image_load.cpp"
            image_load_text = image_load.read_text(encoding="utf-8")
            self.assertIn("#if defined(__ANDROID__) && !defined(GL_COMPRESSED_RGBA_BPTC_UNORM)", image_load_text)
            self.assertIn("#define GL_COMPRESSED_RGBA_BPTC_UNORM 0x8E8C", image_load_text)
            self.assertIn("if ( isBC7 && !glConfig.bptcTextureCompressionAvailable )", image_load_text)
            renderer_init = pathlib.Path(temp) / "source/dhewm3-master/neo/renderer/RenderSystem_init.cpp"
            renderer_init_text = renderer_init.read_text(encoding="utf-8")
            self.assertIn('R_CheckExtension( "GL_ARB_texture_compression_bptc" )', renderer_init_text)
            self.assertIn("const GLchar *message, void *userParam )", renderer_init_text)
            self.assertNotIn("const GLchar *message, const void *userParam )", renderer_init_text)
            cmake_android = (pathlib.Path(temp) / "source/dhewm3-master/neo/CMakeLists.txt").read_text(encoding="utf-8")
            self.assertIn("if(D3XP)", cmake_android)
            self.assertNotIn("if(ANDROID AND D3XP)", cmake_android)
            self.assertIn("target_compile_definitions(${DHEWM3BINARY} PRIVATE _D3XP CTF)", cmake_android)
            d3xp_definitions = cmake_android.rindex("if(D3XP)")
            hardlink_definitions = cmake_android.index(
                'set_target_properties(${DHEWM3BINARY} PROPERTIES COMPILE_DEFINITIONS "${TOOLS_DEFINES}")'
            )
            roe_fallback_definitions = cmake_android.index(
                'set_target_properties(${DHEWM3BINARY} PROPERTIES COMPILE_DEFINITIONS "__DOOM_DLL__;${TOOLS_DEFINES}")'
            )
            self.assertGreater(d3xp_definitions, hardlink_definitions)
            self.assertGreater(d3xp_definitions, roe_fallback_definitions)
            main_cpp = pathlib.Path(temp) / "source/dhewm3-master/neo/sys/linux/main.cpp"
            main_cpp_text = main_cpp.read_text(encoding="utf-8")
            self.assertIn("#if defined(ANDROID) || defined(__ANDROID__)", main_cpp_text)
            self.assertIn('extern "C" __attribute__((visibility("default"), used)) int SDL_main', main_cpp_text)
            self.assertIn("#include <SDL_system.h>", main_cpp_text)
            self.assertIn('extern "C" DECLSPEC const char * SDLCALL SDL_AndroidGetInternalStoragePath(void);', main_cpp_text)
            self.assertIn("SDL_AndroidGetInternalStoragePath()", main_cpp_text)
            d3xp_game_local = pathlib.Path(temp) / "source/dhewm3-master/neo/d3xp/Game_local.cpp"
            d3xp_game_local_text = d3xp_game_local.read_text(encoding="utf-8")
            self.assertIn('#include "tools/compilers/aas/AASFileManager.h"', d3xp_game_local_text)
            self.assertIn("#ifndef GAME_DLL\n#include \"tools/compilers/aas/AASFileManager.h\"\n#endif", d3xp_game_local_text)
            model_md3 = pathlib.Path(temp) / "source/dhewm3-master/neo/renderer/Model_md3.cpp"
            model_md3_text = model_md3.read_text(encoding="utf-8")
            self.assertIn("\t\tif ( sizeof(int) != sizeof(silInfo.indexes[0]) ) {", model_md3_text)
            self.assertNotIn("sizeof(md3Triangle_t::indexes[0])", model_md3_text)
            stub = pathlib.Path(temp) / "source/dhewm3-master/neo/sys/oagin/android_net_disabled.cpp"
            text = stub.read_text(encoding="utf-8")
            self.assertIn("Sys_InitNetworking(void) { }", text)
            self.assertIn("bool Sys_StringToNetAdr", text)
            for forbidden in ("socket(", "connect(", "sendto(", "getaddrinfo(", "recvfrom("):
                self.assertNotIn(forbidden, text)
            self.assertIn("PASS: dhewm3 1.5.5", result.stdout)

    def test_pinned_upstream_dependency_archives_match_manifest_sha256(self):
        manifest = json.loads(self.read("dhewm3-runtime/src/main/assets/dhewm3/oagin-dhewm3-runtime.json"))
        for archive_key, hash_key in (("sourceArchive", "sourceArchiveSha256"),
                                      ("sdlSourceArchive", "sdlSourceArchiveSha256"),
                                      ("openalSoftSourceArchive", "openalSoftSourceArchiveSha256")):
            archive = ROOT / manifest[archive_key]
            self.assertTrue(archive.is_file(), str(archive))
            self.assertEqual(sha256(archive), manifest[hash_key], archive.name)

    def test_native_verifier_accepts_synthetic_aarch64_soname_dependency_graph(self):
        clang = shutil.which("clang")
        readelf = shutil.which("readelf")
        if not clang or not readelf:
            self.skipTest("Clang and readelf are required for the synthetic AArch64 ELF verifier test")
        with tempfile.TemporaryDirectory(prefix="oagin-dhewm3-elf-") as temp:
            out = pathlib.Path(temp)
            cfile = out / "stub.c"
            cfile.write_text("int d3sl_stub(void) { return 2; }\n", encoding="utf-8")
            for name in ("libD3SL.so", "libc++_shared.so"):
                subprocess.run([clang, "--target=aarch64-linux-android29", "-fuse-ld=lld", "-nostdlib", "-fPIC", "-shared",
                                str(cfile), "-Wl,-soname," + name, "-Wl,-z,max-page-size=16384", "-o", str(out / name)],
                               check=True, text=True, capture_output=True, timeout=60)
            engine_c = out / "engine.c"
            engine_c.write_text("extern int d3sl_stub(void);\nextern int cxx_stub(void);\n__attribute__((visibility(\"default\"))) int SDL_main(int argc, char **argv) { return argc + (argv != 0) + d3sl_stub() + cxx_stub(); }\n", encoding="utf-8")
            for name in ("libdhewm3.so", "libdhewm3roe.so"):
                subprocess.run([clang, "--target=aarch64-linux-android29", "-fuse-ld=lld", "-nostdlib", "-fPIC", "-shared",
                                str(engine_c), "-L" + str(out), "-Wl,--no-as-needed", "-l:libD3SL.so", "-l:libc++_shared.so",
                                "-Wl,-soname," + name, "-Wl,-z,max-page-size=16384", "-o", str(out / name)],
                               check=True, text=True, capture_output=True, timeout=60)
            result = subprocess.run([sys.executable, str(ROOT / "scripts/verify_dhewm3_native.py"),
                                     "--directory", str(out), "--readelf", readelf],
                                    cwd=ROOT, text=True, capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("four-library", result.stdout)

    def test_android_build_script_stops_before_build_when_sdk_is_missing(self):
        with tempfile.TemporaryDirectory(prefix="oagin-no-android-sdk-") as temp:
            env = dict(os.environ)
            for key in ("ANDROID_HOME", "ANDROID_SDK_ROOT", "ANDROID_NDK_HOME", "ANDROID_NDK_ROOT"):
                env.pop(key, None)
            env["ANDROID_SDK_ROOT"] = temp
            result = subprocess.run(["bash", str(ROOT / "scripts/build_dhewm3_android_arm64.sh")],
                                    cwd=ROOT, env=env, text=True, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertIn("Install Android SDK Platform 36", result.stderr)
            native = ROOT / "dhewm3-runtime/src/main/jniLibs/arm64-v8a"
            self.assertFalse(native.exists() and list(native.glob("*.so")))

    def test_aggregate_build_and_apk_verifier_include_dhewm3(self):
        build = self.read("scripts/build_all_arm64_runtimes.sh")
        matrix = self.read("scripts/verify_arm64_runtime_matrix.py")
        apk = self.read("scripts/verify_oagin_arm64_apk.py")
        self.assertIn("[10/11] dhewm3", build)
        self.assertTrue((ROOT / "scripts/build_dhewm3_host_release.sh").is_file())
        self.assertIn("CMAKE_DISABLE_FIND_PACKAGE_CURL=ON", self.read("scripts/build_dhewm3_host_release.sh"))
        self.assertIn("-DLIBTYPE=SHARED", self.read("scripts/build_dhewm3_host_release.sh"))
        self.assertIn("verify_dhewm3_native.py", build)
        self.assertIn('"dhewm3": {', matrix)
        self.assertIn('"libD3SL.so"', matrix)
        self.assertIn("dhewm3-runtime/src/main/assets/dhewm3/oagin-dhewm3-runtime.json", apk)


if __name__ == "__main__":
    unittest.main()
