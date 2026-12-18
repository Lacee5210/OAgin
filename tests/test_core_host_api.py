from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


class CoreHostApiV1Tests(unittest.TestCase):
    def test_native_sdk_publishes_a_versioned_c_abi_and_required_lifecycle_callbacks(self) -> None:
        header = read("core-host-sdk/include/oagin/core_plugin_api_v1.h")
        self.assertIn("#define OAGIN_CORE_HOST_ABI_V1 1u", header)
        self.assertIn('"oagin_core_query_v1"', header)
        for callback in (
            "create", "surface_created", "surface_changed", "surface_destroyed",
            "input", "pause", "resume", "destroy", "last_error",
        ):
            self.assertIn(f"(*{callback})", header)
        self.assertIn("ANativeWindow", header)
        self.assertIn("OAginCoreInputEventV1", header)
        self.assertIn("Return nonzero when handled", header)

    def test_apk_native_host_loads_only_the_verified_native_plugin_entrypoint(self) -> None:
        host = read("app/src/main/cpp/oagin_core_host_jni.cpp")
        self.assertIn("dlopen(path.c_str(), RTLD_NOW | RTLD_LOCAL)", host)
        self.assertIn("dlsym(library, OAGIN_CORE_PLUGIN_QUERY_SYMBOL_V1)", host)
        self.assertIn("OAGIN_CORE_HOST_ABI_V1", host)
        self.assertIn("api->engine_id", host)
        self.assertIn("api->surface_created", host)
        self.assertIn("api->surface_changed", host)
        self.assertIn("api->surface_destroyed", host)
        self.assertIn("api->input", host)
        self.assertIn("return instance->plugin->api->input(instance->opaque, &event) != 0 ? JNI_TRUE : JNI_FALSE;", host)
        self.assertIn("if (plugin->api->last_error)", host)
        self.assertIn("ABI v1 explicitly permits NULL here", host)
        self.assertIn("plugin->api->last_error(instance->opaque)", host)
        self.assertNotIn("DexClassLoader", host)
        self.assertNotIn("PathClassLoader", host)
        self.assertNotIn("JNI_CreateJavaVM", host)

    def test_java_bridge_and_isolated_activity_forward_surface_input_and_lifecycle(self) -> None:
        bridge = read("app/src/main/java/com/oagin/app/cores/CorePluginNativeBridge.java")
        activity = read("app/src/main/java/com/oagin/app/cores/CorePluginActivity.java")
        for method in (
            "nativeLoad", "nativeCreate", "nativeSurfaceCreated", "nativeSurfaceChanged",
            "nativeSurfaceDestroyed", "nativeTouch", "nativeKey", "nativeMotion",
            "nativePause", "nativeResume", "nativeLastError", "nativeDestroy",
        ):
            self.assertIn(method, bridge)
        self.assertIn("native boolean nativeKey", bridge)
        self.assertIn("native boolean nativeMotion", bridge)
        for marker in (
            "SurfaceHolder.Callback", "dispatchTouchEvent", "dispatchGenericMotionEvent",
            "nativeSurfaceCreated", "nativeSurfaceChanged",
            "nativeSurfaceDestroyed", "nativeTouch", "nativeKey", "nativeMotion",
            "nativePause", "nativeResume", "EngineCoreLoader.load",
        ):
            self.assertIn(marker, activity)
        self.assertIn("if (handled) return true;", activity)
        self.assertIn("return handled || super.dispatchGenericMotionEvent(event);", activity)
        self.assertIn("Capture the complete gesture here", activity)
        self.assertIn("AtomicInteger ACTIVE_HOST_ACTIVITIES", activity)
        self.assertIn("ACTIVE_HOST_ACTIVITIES.incrementAndGet()", activity)
        self.assertIn("ACTIVE_HOST_ACTIVITIES.decrementAndGet()", activity)
        self.assertIn("if (remainingHostActivities <= 0)", activity)

        manifest = read("app/src/main/AndroidManifest.xml")
        self.assertIn('android:name=".cores.CorePluginActivity"', manifest)
        self.assertIn('android:process=":oaginCoreHost"', manifest)
        self.assertIn('android:exported="false"', manifest)

    def test_runtime_manifest_descriptor_is_bound_to_the_verified_native_inventory(self) -> None:
        descriptor = read("app/src/main/java/com/oagin/app/cores/CorePluginDescriptor.java")
        installer = read("app/src/main/java/com/oagin/app/cores/EngineCoreInstaller.java")
        self.assertIn('MANIFEST_KEY = "oaginCorePlugin"', descriptor)
        self.assertIn('api.optInt("minimum"', descriptor)
        self.assertIn('api.optInt("maximum"', descriptor)
        self.assertIn("entrypointLibrary", descriptor)
        self.assertIn("packagedLibraries.contains(entrypoint)", descriptor)
        self.assertIn("requiredFiles", descriptor)
        self.assertIn("stageDirectories", descriptor)
        self.assertIn("stageFiles", descriptor)
        self.assertIn("primaryDataFile", descriptor)
        self.assertIn("baseGameDataFile", descriptor)
        self.assertIn("CorePluginDescriptor.fromRuntimeManifest(release.engineId, runtimeManifest, packaged)", installer)
        self.assertIn("listInstalledCores(Context context)", installer)

    def test_installed_core_plugins_are_merged_into_dynamic_engine_and_game_registries(self) -> None:
        plugin_registry = read("app/src/main/java/com/oagin/app/engine/CorePluginRegistry.java")
        engine_registry = read("app/src/main/java/com/oagin/app/engine/EngineRegistry.java")
        catalog = read("app/src/main/java/com/oagin/app/catalog/GameCatalog.java")
        self.assertIn("EngineCoreInstaller.listInstalledCores(context)", plugin_registry)
        self.assertIn("CorePluginDescriptor.fromInstalled(context, core)", plugin_registry)
        self.assertIn("GameCatalog.replaceCorePluginGames(pluginGames)", plugin_registry)
        self.assertIn("CorePluginRegistry.get(id)", engine_registry)
        self.assertIn("CorePluginRegistry.all()", engine_registry)
        self.assertIn("BUILTIN_GAMES", catalog)
        self.assertIn("replaceCorePluginGames", catalog)

    def test_main_activity_discovers_plugins_after_install_and_uses_generic_launch_route(self) -> None:
        main = read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn("CorePluginRegistry.refresh(getApplicationContext())", main)
        self.assertIn("EngineCoreInstaller.listInstalledCores(this)", main)
        self.assertIn('"local-file".equals(installedCore.metadata.optString("repository", ""))', main)
        self.assertIn("INSTALLED PRIVATE CORES", main)
        self.assertIn("CorePluginEngineAdapter", main)
        self.assertIn("launchCorePluginProfile(game.id, profileId)", main)
        self.assertIn("prefixBeforeRequiredPath", main)
        self.assertIn("isSafeCoreRelativePath", main)
        self.assertIn("loadCachedLibraryOrScan(true, false)", main)
        self.assertIn('if ("cores".equals(currentTab)', main)
        self.assertIn("final EngineAdapter diagnosticEngine = engine;", main)
        self.assertIn('showRuntimeDiagnostics(diagnosticEngine)', main)
        self.assertNotIn('showRuntimeDiagnostics(engine));', main)

    def test_installed_core_creates_safe_user_game_directories(self) -> None:
        installer = read("app/src/main/java/com/oagin/app/cores/EngineCoreInstaller.java")
        provisioner = read("app/src/main/java/com/oagin/app/cores/CoreGameDirectoryProvisioner.java")
        descriptor = read("app/src/main/java/com/oagin/app/cores/CorePluginDescriptor.java")
        main = read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn("CoreGameDirectoryProvisioner.provision(context, installed)", installer)
        self.assertIn("CoreGameDirectoryProvisioner.provision(context, already)", installer)
        self.assertIn("gameDirectoryProvisioning", installer)
        self.assertIn('runtimeManifest.optJSONArray("gameDataDirectories")', provisioner)
        self.assertIn('"outlast"', provisioner)
        self.assertIn('"DOOM 3 BFG Edition/base"', provisioner)
        self.assertIn("DocumentsContract.createDocument", provisioner)
        self.assertIn("OAginPublicStorage.ensureCreated(context)", provisioner)
        self.assertIn("Files.isSymbolicLink", provisioner)
        self.assertIn("libraryDirectory", descriptor)
        self.assertIn("provisionInstalledCoreGameDirectories()", main)
        self.assertIn("folderResult.summarySuffix()", main)
        self.assertIn("getContentResolver().takePersistableUriPermission(uri, grantedFlags)", main)
        workflow = read(".github/workflows/android-arm64-package-verified.yml")
        self.assertIn("--tests com.oagin.app.cores.CoreGameDirectoryProvisionerTest", workflow)


    def test_core_installer_imports_nio_files_for_symlink_validation(self) -> None:
        installer = read("app/src/main/java/com/oagin/app/cores/EngineCoreInstaller.java")
        self.assertIn("import java.nio.file.Files;", installer)
        self.assertIn("Files.isSymbolicLink(engineDirectory.toPath())", installer)

    def test_generic_host_library_is_built_by_the_apk_and_verified_inside_the_apk(self) -> None:
        gradle = read("app/build.gradle")
        cmake = read("app/src/main/cpp/CMakeLists.txt")
        verifier = read("scripts/verify_oagin_arm64_apk.py")
        workflow = read(".github/workflows/android-arm64-package-verified.yml")
        self.assertIn("externalNativeBuild", gradle)
        self.assertIn("CMakeLists.txt", gradle)
        self.assertIn("oagin_core_host", cmake)
        self.assertIn("liboagin_core_host.so", verifier)
        self.assertIn("core-host-sdk/**", workflow)
        self.assertIn("scripts/verify_core_host_sdk_example.py", workflow)

    def test_package_checkout_uses_git_compatible_sparse_checkout_add_syntax(self) -> None:
        workflow = read(".github/workflows/android-arm64-package-verified.yml")
        self.assertIn("git sparse-checkout set --cone", workflow)
        self.assertIn("git sparse-checkout add core-host-sdk", workflow)
        self.assertNotIn("git sparse-checkout add --cone", workflow)

    def test_package_materialization_keeps_core_host_sdk_available_for_regression_tests(self) -> None:
        workflow = read(".github/workflows/android-arm64-package-verified.yml")
        materialize = workflow.split(
            "- name: Materialize required project sources from the sparse runner checkout", 1
        )[1].split("- name: Run source syntax checks before native builds", 1)[0]
        self.assertIn("core-host-sdk", materialize)
        self.assertIn("test -s core-host-sdk/include/oagin/core_plugin_api_v1.h", materialize)
        self.assertIn(
            "test -s core-host-sdk/examples/oagin-core-plugin-manifest.example.json",
            materialize,
        )

    def test_sdk_example_has_an_independent_android_ndk_build_and_elf_verifier(self) -> None:
        cmake = read("core-host-sdk/examples/CMakeLists.txt")
        verifier = read("scripts/verify_core_host_sdk_example.py")
        workflow = read(".github/workflows/android-arm64-package-verified.yml")
        self.assertIn("example_oagin_plugin", cmake)
        self.assertIn("-DANDROID_PLATFORM=android-29", workflow)
        self.assertIn("-Wl,-z,max-page-size=16384", cmake)
        self.assertIn("oagin_core_query_v1", verifier)
        self.assertIn("AArch64", verifier)
        self.assertIn("16384", verifier)
        self.assertIn("Compile and verify Core Host SDK ABI v1 example", workflow)

    def test_plugin_manifest_example_has_a_declared_packaged_entrypoint_and_safe_game_data_rules(self) -> None:
        sample = json.loads(read("core-host-sdk/examples/oagin-core-plugin-manifest.example.json"))
        plugin = sample["oaginCorePlugin"]
        entrypoint = plugin["entrypointLibrary"]
        self.assertIn(entrypoint, sample["nativeLibrariesExpected"])
        self.assertIn(entrypoint, sample["nativeLibrariesPackaged"])
        self.assertEqual(plugin["hostApi"]["minimum"], 1)
        self.assertLessEqual(plugin["hostApi"]["minimum"], 1)
        self.assertGreaterEqual(plugin["hostApi"]["maximum"], 1)
        game = plugin["games"][0]
        self.assertTrue(game["requiredFiles"])
        self.assertTrue(game["stageDirectories"] or game["stageFiles"])
        for path in game["requiredFiles"] + game["stageDirectories"] + game["stageFiles"]:
            self.assertFalse(path.startswith("/"))
            self.assertNotIn("..", path.split("/"))
            self.assertNotIn("\\", path)

    def test_new_engine_contract_is_native_only_and_legacy_cores_are_not_auto_promoted(self) -> None:
        descriptor = read("app/src/main/java/com/oagin/app/cores/CorePluginDescriptor.java")
        activity = read("app/src/main/java/com/oagin/app/cores/CorePluginActivity.java")
        adapter = read("app/src/main/java/com/oagin/app/engine/CorePluginEngineAdapter.java")
        plugin_registry = read("app/src/main/java/com/oagin/app/engine/CorePluginRegistry.java")
        self.assertIn("if (descriptor == null)", plugin_registry)
        self.assertIn("Legacy Core", plugin_registry)
        self.assertIn("entrypointLibrary", descriptor)
        self.assertIn("CorePluginActivity.class", adapter)
        self.assertIn("gameDirectory", adapter)
        self.assertNotIn("DexClassLoader", activity)
        self.assertNotIn("PathClassLoader", activity)
        registry = read("app/src/main/java/com/oagin/app/engine/CorePluginRegistry.java")
        self.assertIn("CORE_PLUGIN_REGISTRATION_SKIPPED", registry)
        self.assertIn("safeError(failure.getMessage())", registry)
        self.assertRegex(registry, r"value\.replace\('\\n', ' '\)\.replace\('\\r', ' '\)")


    def test_core_plugin_staging_uses_actual_case_preserved_source_paths(self) -> None:
        main = read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn("staged.get(spec.primaryDataFile.toLowerCase(java.util.Locale.ROOT))", main)
        self.assertIn("staged.get(spec.baseGameDataFile.toLowerCase(java.util.Locale.ROOT))", main)
        self.assertIn("new java.io.File(session, primaryEntry.relativePath)", main)
        self.assertIn("new java.io.File(session, baseEntry.relativePath)", main)
        self.assertIn("Windows source trees are case-insensitive", main)
        self.assertNotIn("new java.io.File(gameDirectory, spec.primaryDataFile)", main)

    def test_private_core_archive_has_a_user_initiated_local_import_path(self) -> None:
        main = read("app/src/main/java/com/oagin/app/MainActivity.java")
        installer = read("app/src/main/java/com/oagin/app/cores/EngineCoreInstaller.java")
        self.assertIn("REQ_LOCAL_CORE_ARCHIVE", main)
        self.assertIn("Intent.ACTION_OPEN_DOCUMENT", main)
        self.assertIn("chooseLocalCoreArchive()", main)
        self.assertIn("EngineCoreInstaller.installLocalArchive(", main)
        self.assertIn("CorePluginRegistry.refresh(getApplicationContext())", main)
        self.assertIn("Local imports are intentionally separate", installer)
        local_method = installer.split("public static InstalledCore installLocalArchive", 1)[1].split(
            "private static void copyLocalArchive", 1
        )[0]
        self.assertIn("TarGzExtractor.extract", local_method)
        self.assertIn('activateExtractedPayload(context, "local-file"', local_method)
        self.assertNotIn("GitHubCoreRepository", local_method)
        self.assertIn("nativeLibrariesPackaged", installer)
        self.assertIn("nativeLibrarySha256", installer)



if __name__ == "__main__":
    unittest.main()
