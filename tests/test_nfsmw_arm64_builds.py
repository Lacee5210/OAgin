import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"

class NfsmwBuildContractTests(unittest.TestCase):
    def read(self, path):
        return (ROOT / path).read_text(encoding="utf-8")

    def test_build_ids_are_independent_and_not_all_pending(self):
        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        dispatcher = self.read("scripts/build_one_android_arm64.sh")
        self.assertIn("- nfsmw-xbox", workflow)
        self.assertIn("- nfsmw-pc", workflow)
        self.assertIn('elif choice in ("nfsmw-xbox", "nfsmw-pc")', workflow)
        self.assertIn('nfsmw-xbox)', dispatcher)
        self.assertIn('nfsmw-pc)', dispatcher)
        engines_start = workflow.index("engines = [")
        engines_end = workflow.index("]", engines_start)
        normal_matrix = workflow[engines_start:engines_end]
        self.assertNotIn('"id":"nfsmw-xbox"', normal_matrix)
        self.assertNotIn('"id":"nfsmw-pc"', normal_matrix)

    def test_private_game_data_never_enters_public_release_jobs(self):
        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        self.assertIn("matrix.id != 'nfsmw-xbox' && matrix.id != 'nfsmw-pc'", workflow)
        self.assertIn("no public Release upload", workflow)
        self.assertIn('release_selected = [item for item in selected if item["id"] not in ("nfsmw-xbox", "nfsmw-pc")]', workflow)
        self.assertIn("needs.select-engines.outputs.release_matrix", workflow)
        self.assertIn("if: matrix.id != 'nfsmw-xbox' && matrix.id != 'nfsmw-pc'", workflow)
        self.assertIn("oagin-private-game-data", self.read("scripts/build_nfsmw_xbox_android_arm64.sh"))
        self.assertIn("oagin-private-game-data", self.read("scripts/build_nfsmw_pc_android_arm64.sh"))

    def test_build_scripts_pin_expected_game_images_and_toolchains(self):
        xbox = self.read("scripts/build_nfsmw_xbox_android_arm64.sh")
        pc = self.read("scripts/build_nfsmw_pc_android_arm64.sh")
        self.assertIn("f636a16af04171089f879a4bed646e185c734233", xbox)
        self.assertIn("28.2.13676358", xbox)
        self.assertIn("80774c2e5d619b4f120b48d4462896fd504c263399d203a238769cffde1d253c", pc)
        self.assertIn("28.2.13676358", pc)
        self.assertIn("server.dll", pc)
        self.assertIn("d3dx9_26.dll", pc)
        self.assertIn("abk_module.py", pc)
        self.assertIn("prepare_server.py", pc)
        self.assertIn("PASS: server.dll and d3dx9_26.dll are valid x86 PE32 modules.", pc)
        self.assertIn("--reuse-generated", xbox)

    def test_each_builder_uses_the_shared_ndk_host_resolver(self):
        for relative in (
            "scripts/build_nfsmw_xbox_android_arm64.sh",
            "scripts/build_nfsmw_pc_android_arm64.sh",
        ):
            source = self.read(relative)
            self.assertIn('source "$ROOT/scripts/android_ndk_host.sh"', source)
            self.assertIn('oagin_ndk_init "$NDK"', source)
            self.assertIn('OAGIN_NDK_READELF', source)
            self.assertNotIn("prebuilt/linux-x86_64", source)
        pc = self.read("scripts/build_nfsmw_pc_android_arm64.sh")
        self.assertIn("OAGIN_NDK_CXX_RUNTIME", pc)

    def test_verifier_accepts_only_16k_aarch64_shared_objects(self):
        sys.path.insert(0, str(SCRIPTS))
        import verify_nfsmw_arm64_bundle as verifier
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            library = folder / "libmain.so"
            library.write_bytes(b"not-a-real-elf-but-readelf-is-mocked")
            fake = folder / "llvm-readelf"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import os, sys\n"
                "arg = sys.argv[1]\n"
                "if arg == '-h':\n"
                " print('Class: ELF64\\\nData: 2\\'s complement, little endian\\\nType: DYN (Shared object file)\\\nMachine: AArch64')\n"
                "elif arg == '-lW':\n"
                " print('LOAD 0x0 0x0 0x0 0x1000 0x1000 R E 0x' + ('1000' if os.getenv('BADALIGN') else '4000'))\n"
                "elif arg == '-d':\n"
                " print('(SONAME) Library soname: [libmain.so]')\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)
            good = verifier.inspect(library, str(fake))
            self.assertEqual(good["ptLoadAlignments"], ["0x4000"])
            with patch.dict(os.environ, {"BADALIGN": "1"}):
                with self.assertRaises(ValueError):
                    verifier.inspect(library, str(fake))

    def test_verifier_required_inventory_separates_the_two_ports(self):
        sys.path.insert(0, str(SCRIPTS))
        import verify_nfsmw_arm64_bundle as verifier
        self.assertIn("libSDL3.so", verifier.REQUIRED["xbox"])
        self.assertIn("libnfsmw_pc_oagin_plugin.so", verifier.REQUIRED["pc"])
        self.assertIn("libdxvk_android.so", verifier.REQUIRED["pc"])
        self.assertNotIn("libnfsmw_android.so", verifier.REQUIRED["pc"])
        self.assertNotIn("libmain.so", verifier.REQUIRED["pc"])
        self.assertIn('"privateInputDigestsAndPins": inputs', self.read("scripts/verify_nfsmw_arm64_bundle.py"))

    def test_pc_builder_uses_the_oagin_core_host_target(self):
        pc = self.read("scripts/build_nfsmw_pc_android_arm64.sh")
        patcher = self.read("scripts/patch_nfsmw_pc_oagin_core.py")
        self.assertIn("patch_nfsmw_pc_oagin_core.py", pc)
        self.assertIn("--target nfsmw_pc_oagin_plugin", pc)
        self.assertIn("OAGIN_CORE_SDK_INCLUDE", pc)
        self.assertIn("OAGIN_CORE_PLUGIN_SOURCE", pc)
        self.assertIn("libnfsmw_pc_oagin_plugin.so", pc)
        self.assertIn("libdxvk_android.so", pc)
        self.assertIn("oagin-nfsmw-pc-runtime.json", pc)
        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        self.assertIn('"manifest":"oagin-private-engine-cache/nfsmw-pc/oagin-nfsmw-pc-runtime.json"', workflow)
        self.assertIn('"native_dir":"oagin-private-engine-cache/nfsmw-pc/native-libs/arm64-v8a"', workflow)
        self.assertIn('test -s "$ENGINE_MANIFEST"', workflow)
        self.assertIn("oagin-plugin-source.sha256", pc)
        self.assertIn("OAGIN_CORE_HOST_ABI_V1_PC_PLUGIN", patcher)
        self.assertIn("add_library(nfsmw_pc_oagin_plugin SHARED", patcher)
        self.assertIn("target_link_libraries(nfsmw_pc_oagin_plugin", patcher)
        self.assertIn("vulkan_driver.cpp", patcher)
        self.assertIn("NFS_CUSTOM_DRIVERS", patcher)
        self.assertIn("adrenotools", patcher)
        self.assertIn("--exclude-libs,libadrenotools.a:liblinkernsbypass.a", patcher)
        self.assertNotIn("-uANativeActivity_onCreate", patcher)

    def test_pc_manifest_contains_the_core_installer_contract(self):
        verifier = self.read("scripts/verify_nfsmw_arm64_bundle.py")
        self.assertIn('"nativeBuildAbi": "arm64-v8a"', verifier)
        self.assertIn('"commercialGameDataBundled": False', verifier)
        self.assertIn('"nativeLibrariesPackaged": packaged_names', verifier)
        self.assertIn('"nativeLibrarySha256": {item["name"]: item["sha256"] for item in libs}', verifier)
        self.assertIn('"entrypointLibrary": "libnfsmw_pc_oagin_plugin.so"', verifier)
        self.assertIn('"id": "nfsmw-pc"', verifier)
        self.assertIn('"stageDirectories": [', verifier)
        self.assertIn('"Speed.exe"', verifier)
        self.assertIn('"d3dx9_26.dll"', verifier)
        self.assertIn('"server.cfg"', verifier)
        self.assertIn('"requiredFiles": ["Speed.exe", "d3dx9_26.dll"]', verifier)

    def test_pc_core_input_and_touch_contract_is_separate_from_xbox(self):
        plugin = self.read("core-host-sdk/engines/nfsmw_pc/nfsmw_pc_oagin_plugin.cpp")
        activity = self.read("app/src/main/java/com/oagin/app/cores/CorePluginActivity.java")
        overlay = self.read("app/src/main/java/com/oagin/app/cores/NfsmwPcTouchOverlayView.java")
        self.assertIn('constexpr char kEngineId[] = "nfsmw-pc"', plugin)
        self.assertIn('findChildCaseInsensitive(root, "Speed.exe")', plugin)
        self.assertIn('findChildCaseInsensitive(root, "d3dx9_26.dll")', plugin)
        self.assertNotIn('findChildCaseInsensitive(root, "server.dll")', plugin)
        self.assertIn('lowerAscii(it->path().extension().string()) == ".abk"', plugin)
        self.assertIn("instance.padAxes[0] = event->axis_x", plugin)
        self.assertIn("instance.padAxes[3] = event->axis_z", plugin)
        self.assertIn("bool updateGamepadKey(CoreInstance& instance", plugin)
        self.assertIn("void refreshGamepad(CoreInstance& instance, bool driving)", plugin)
        self.assertIn("guestGamepadInUse()", plugin)
        self.assertIn("desired[0xc8] = up || instance.padKeyDown[7]", plugin)
        self.assertIn("desired[0x01] = instance.padKeyDown[8] || instance.padKeyDown[9]", plugin)
        self.assertIn("instance.padAxes[2] = (instance.padKeyDown[6] ? 1.f : 0.f)", plugin)
        self.assertIn("instance.padAxes[2] = (instance.padKeyDown[6] ? 1.f : 0.f)", plugin)
        self.assertIn("instance.padKeyDown[7] ? 1.f : 0.f", plugin)
        self.assertIn('if ("nfsmw-pc".equals(engineId))', activity)
        self.assertIn('button(canvas, width * 0.965f', overlay)
        self.assertIn("setClickable(false)", overlay)
        self.assertIn("instance.paused = window == nullptr", plugin)
        self.assertIn("if (!window) {", plugin)

    def test_pc_network_identity_is_random_persistent_and_forwarded_to_guest(self):
        adapter = self.read("app/src/main/java/com/oagin/app/engine/CorePluginEngineAdapter.java")
        plugin = self.read("core-host-sdk/engines/nfsmw_pc/nfsmw_pc_oagin_plugin.cpp")
        self.assertIn('getSharedPreferences(preferenceName, Context.MODE_PRIVATE)', adapter)
        self.assertIn('final String preferenceName = "nfsmw_pc_network_identity_v1"', adapter)
        self.assertIn('UUID.randomUUID()', adapter)
        self.assertIn('launch.put("networkIdentity", nfsmwPcNetworkIdentity())', adapter)
        self.assertIn('parseNetworkIdentity(jsonStringField(launchJson, "networkIdentity"))', plugin)
        self.assertIn('setGuestNetworkIdentity(', plugin)
        self.assertIn('value.size() != 16', plugin)
        self.assertIn('result == 0', plugin)
        self.assertNotIn('ANDROID_ID', adapter)
        self.assertNotIn('getHardwareAddress', adapter)

    def test_core_host_preserves_plugin_create_error_details(self):
        bridge = self.read("app/src/main/cpp/oagin_core_host_jni.cpp")
        api = self.read("core-host-sdk/include/oagin/core_plugin_api_v1.h")
        self.assertIn("ABI v1 explicitly permits NULL here", bridge)
        self.assertIn("if (plugin->api->last_error)", bridge)
        self.assertIn("last_error)(void* instance)", api)
        self.assertIn("instance == NULL for a diagnostic", api)
        self.assertNotIn("if (instance->opaque && plugin->api->last_error)", bridge)

    def test_pc_patcher_moves_profile_data_and_registry_out_of_game_staging(self):
        sys.path.insert(0, str(SCRIPTS))
        import patch_nfsmw_pc_oagin_core as patcher
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "guest_files.inc").write_text(
                'std::string guestWorkingDirectory="C:\\\\nfsmw";\n'
                '    auto relative=std::filesystem::path(guest).lexically_normal();for(const auto& part:relative)if(part=="..")throw GuestStop("Guest path leaves nfsmw: "+guest);\n'
                '    if(mods)if(auto* mod=gameMods.find(relative,"NFSMW"))return mod->path;\n'
                '    auto result=std::filesystem::path(hostGameRoot);\n'
                '    auto root=std::filesystem::weakly_canonical(hostGameRoot);auto resolved=std::filesystem::weakly_canonical(result);\n',
                encoding="utf-8",
            )
            (root / "guest_kernel.inc").write_text(
                'std::string registryFile(){return hostGameRoot+"/android_registry.dat";}\n',
                encoding="utf-8",
            )
            (root / "guest_runtime.h").write_text(
                "void setGuestNetworkIdentity(uint64_t identity);\n",
                encoding="utf-8",
            )
            (root / "guest_runtime.cpp").write_text(
                "void setGuestNetworkIdentity(uint64_t identity){\n"
                "    std::lock_guard<MachineMutex> lock(machine);if(memory)return;\n"
                "    for(unsigned i=0;i<6;++i)guestNetworkMac[i]=uint8_t(identity>>(8*i));\n"
                "    guestNetworkMac[0]=(guestNetworkMac[0]&0xfcu)|2u; // locally administered, unicast\n"
                "}\n",
                encoding="utf-8",
            )

            patcher.patch_runtime_sources(root)
            first = {name: (root / name).read_text(encoding="utf-8") for name in (
                "guest_files.inc", "guest_kernel.inc", "guest_runtime.h", "guest_runtime.cpp"
            )}
            patcher.patch_runtime_sources(root)
            second = {name: (root / name).read_text(encoding="utf-8") for name in first}
            self.assertEqual(first, second)
            self.assertIn("std::string hostSaveRoot;", first["guest_files.inc"])
            self.assertIn("guest.front()=='/'", first["guest_files.inc"])
            self.assertIn('top == "appdata" || top == "documents"', first["guest_files.inc"])
            self.assertIn("const std::filesystem::path baseRoot", first["guest_files.inc"])
            self.assertIn("weakly_canonical(baseRoot)", first["guest_files.inc"])
            self.assertIn('path(hostSaveRoot)/"android_registry.dat"', first["guest_kernel.inc"])
            self.assertIn("void setGuestSaveDirectory(const std::string& directory);", first["guest_runtime.h"])
            self.assertIn("hostSaveRoot=canonical.string();", first["guest_runtime.cpp"])

    def test_pc_patcher_fails_closed_when_profile_path_source_contract_changes(self):
        sys.path.insert(0, str(SCRIPTS))
        import patch_nfsmw_pc_oagin_core as patcher
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "guest_files.inc").write_text("std::string guestWorkingDirectory = changed;\n", encoding="utf-8")
            (root / "guest_kernel.inc").write_text(
                'std::string registryFile(){return hostGameRoot+"/android_registry.dat";}\n',
                encoding="utf-8",
            )
            (root / "guest_runtime.h").write_text("void setGuestNetworkIdentity(uint64_t identity);\n", encoding="utf-8")
            (root / "guest_runtime.cpp").write_text(
                "void setGuestNetworkIdentity(uint64_t identity){\n"
                "    std::lock_guard<MachineMutex> lock(machine);if(memory)return;\n"
                "    for(unsigned i=0;i<6;++i)guestNetworkMac[i]=uint8_t(identity>>(8*i));\n"
                "    guestNetworkMac[0]=(guestNetworkMac[0]&0xfcu)|2u; // locally administered, unicast\n"
                "}\n",
                encoding="utf-8",
            )
            with self.assertRaises(SystemExit):
                patcher.patch_runtime_sources(root)

    def test_pc_save_directory_is_separate_from_recreated_game_staging(self):
        adapter = self.read("app/src/main/java/com/oagin/app/engine/CorePluginEngineAdapter.java")
        launcher = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        plugin = self.read("core-host-sdk/engines/nfsmw_pc/nfsmw_pc_oagin_plugin.cpp")
        patcher = self.read("scripts/patch_nfsmw_pc_oagin_core.py")
        self.assertIn('new File(profileDirectory, "user_files")', adapter)
        self.assertIn('launch.put("saveDirectory", saveDirectory.getCanonicalPath())', adapter)
        self.assertIn('clearStagingSubdirectory(this, session, "game")', launcher)
        self.assertIn('clearStagingSubdirectory(this, session, "mods")', launcher)
        self.assertIn("validatePersistentSaveDirectory", plugin)
        self.assertIn("setGuestSaveDirectory(instance->saveRoot.string())", plugin)
        self.assertIn("persistentProfilePath", patcher)
        self.assertIn('top == "appdata" || top == "documents"', patcher)
        self.assertIn('path(hostSaveRoot)/"android_registry.dat"', patcher)

    def test_pc_cmake_patch_is_idempotent(self):
        sys.path.insert(0, str(SCRIPTS))
        import patch_nfsmw_pc_oagin_core as patcher
        with tempfile.TemporaryDirectory() as temp:
            cmake = Path(temp) / "CMakeLists.txt"
            cmake.write_text("cmake_minimum_required(VERSION 3.22)\nadd_library(nfs_guest OBJECT guest.c)\n",
                             encoding="utf-8")
            self.assertTrue(patcher.patch(cmake))
            first = cmake.read_text(encoding="utf-8")
            self.assertFalse(patcher.patch(cmake))
            second = cmake.read_text(encoding="utf-8")
            self.assertEqual(first, second)
            self.assertEqual(second.count("OAGIN_CORE_HOST_ABI_V1_PC_PLUGIN"), 1)
            self.assertIn("\n# OAGIN_CORE_HOST_ABI_V1_PC_PLUGIN", second)
            self.assertNotIn("\\n# OAGIN_CORE_HOST_ABI_V1_PC_PLUGIN", second)
            self.assertIn("\n# OAGIN_NFSMW_DXVK_16K_LAYOUT", second)
            self.assertNotIn("\\n# OAGIN_NFSMW_DXVK_16K_LAYOUT", second)
            self.assertEqual(second.count("OAGIN_NFSMW_DXVK_16K_LAYOUT"), 1)
            self.assertIn("if(TARGET dxvk_android)", second)
            self.assertIn("target_link_options(dxvk_android PRIVATE", second)
            dxvk_layout = second.split("# OAGIN_NFSMW_DXVK_16K_LAYOUT", 1)[1]
            self.assertIn("target_link_options(dxvk_android PRIVATE", dxvk_layout)
            self.assertIn('"-Wl,-z,max-page-size=16384"', dxvk_layout)
            self.assertIn('"-Wl,-z,common-page-size=16384"', dxvk_layout)
            self.assertIn('${OAGIN_CORE_PLUGIN_SOURCE}', second)
            # Existing self-hosted caches can already contain the older ABI block,
            # but not the new DXVK alignment block. The patcher must migrate them.
            legacy = second.split("# OAGIN_NFSMW_DXVK_16K_LAYOUT", 1)[0].rstrip() + "\n"
            cmake.write_text(legacy, encoding="utf-8")
            self.assertTrue(patcher.patch(cmake))
            migrated = cmake.read_text(encoding="utf-8")
            self.assertEqual(migrated.count("OAGIN_NFSMW_DXVK_16K_LAYOUT"), 1)
            self.assertFalse(patcher.patch(cmake))
            self.assertEqual(migrated, cmake.read_text(encoding="utf-8"))
            self.assertIn('$<TARGET_OBJECTS:nfs_guest>', second)

    def test_dispatcher_invokes_exactly_one_nfsmw_builder(self):
        dispatcher = self.read("scripts/build_one_android_arm64.sh")
        self.assertIn('nfsmw-xbox)\n    bash "$ROOT/scripts/build_nfsmw_xbox_android_arm64.sh"', dispatcher)
        self.assertIn('nfsmw-pc)\n    bash "$ROOT/scripts/build_nfsmw_pc_android_arm64.sh"', dispatcher)

if __name__ == "__main__":
    unittest.main()
