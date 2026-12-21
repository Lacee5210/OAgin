from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ModularEngineCoresTests(unittest.TestCase):
    def read(self, relative):
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_modular_core_regression_methods_are_not_duplicated(self):
        source = self.read("tests/test_modular_engine_cores.py")
        names = re.findall(r"^    def (test_[A-Za-z0-9_]+)\(", source, re.MULTILINE)
        self.assertEqual(len(names), len(set(names)),
                         "Duplicate unittest method names silently override earlier regression tests.")

    def test_core_store_has_dedicated_ui_and_keeps_engine_launch_registration_fail_closed(self):
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        registry = self.read("app/src/main/java/com/oagin/app/engine/EngineRegistry.java")
        descriptor = self.read("app/src/main/java/com/oagin/app/engine/EngineDescriptor.java")
        self.assertIn('navButton("CORES", "cores")', main)
        self.assertIn('else if ("cores".equals(currentTab)) renderCores();', main)
        self.assertIn("checkForCoreUpdates", main)
        self.assertIn("installCoreRelease", main)
        self.assertIn("EngineCoreInstaller.install", main)
        self.assertIn('isRuntimeBundled() { return false; }', descriptor)
        self.assertNotIn("EngineCoreLoader.load", main)
        # Native library download/installation must not make an engine launchable before
        # its existing Activity/JNI adapter has been migrated and verified.
        self.assertNotIn("Core installed => launch ready", main)
        self.assertIn("implementation project(':gzdoom-runtime')", self.read("app/build.gradle"))

    def test_installed_legacy_and_unknown_cores_are_catalogued_without_launch_promotion(self):
        registry = self.read("app/src/main/java/com/oagin/app/engine/CorePluginRegistry.java")
        descriptor = self.read("app/src/main/java/com/oagin/app/cores/CoreCatalogDescriptor.java")
        plugin = self.read("app/src/main/java/com/oagin/app/cores/CorePluginDescriptor.java")
        catalog = self.read("app/src/main/java/com/oagin/app/catalog/GameCatalog.java")
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn("CoreCatalogDescriptor.fromInstalled(context, core)", registry)
        self.assertIn("catalog.gameDefinitions()", registry)
        self.assertIn("catalog.explicit || builtIn == null", registry)
        self.assertIn("CATALOGUED_ENGINES", registry)
        self.assertIn('MANIFEST_KEY = "oaginCatalog"', descriptor)
        self.assertIn("legacyFallback(expectedEngineId, runtimeManifest)", descriptor)
        self.assertIn('addManifestPath(patterns, manifest, "linuxExecutableRelativePath")', descriptor)
        self.assertIn("readInstalledRuntimeManifest(context, installed)", plugin)
        self.assertIn("public static synchronized boolean hasEngine(String engineId)", catalog)
        self.assertIn("GameCatalog.hasEngine(release.engineId)", main)
        # A legacy Core is catalogued separately; native launch registration still
        # only happens for the explicit ABI v1 plugin descriptor.
        legacy_start = registry.index("if (descriptor == null)")
        catalog_registration = registry.index("pluginGames.addAll(catalog.gameDefinitions())", legacy_start)
        legacy_continue = registry.index("continue;", catalog_registration)
        legacy_branch = registry[legacy_start:legacy_continue]
        self.assertIn("catalog.gameDefinitions()", legacy_branch)
        self.assertNotIn("new CorePluginEngineAdapter", legacy_branch)

    def test_folder_provisioning_merges_all_manifest_and_catalogue_paths(self):
        provisioner = self.read("app/src/main/java/com/oagin/app/cores/CoreGameDirectoryProvisioner.java")
        catalog = self.read("app/src/main/java/com/oagin/app/cores/CoreCatalogDescriptor.java")
        installer = self.read("app/src/main/java/com/oagin/app/cores/EngineCoreInstaller.java")
        self.assertIn("CoreCatalogDescriptor.fromRuntimeManifest(engineId, runtimeManifest)", provisioner)
        self.assertIn("catalog.appendDirectories(result, unique)", provisioner)
        self.assertIn("CoreCatalogDescriptor.fromRuntimeManifest(release.engineId, runtimeManifest)", installer)
        self.assertIn("CoreGameDirectoryProvisioner.addDirectory(result, unique, game.libraryDirectory)", catalog)
        self.assertIn("legacyDirectories(engineId)", provisioner)

    def test_github_release_discovery_is_pinned_to_expected_oagin_asset_names(self):
        source = self.read("app/src/main/java/com/oagin/app/cores/GitHubCoreRepository.java")
        self.assertIn(r'oagin-engine-([a-z0-9-]+)-([0-9]+)', source)
        self.assertIn('OAgin-ARM64-" + engineId + "-" + buildNumber + ".tar.gz"', source)
        self.assertIn("validateAssetApiUrl(repository, archiveUrl)", source)
        self.assertIn("validateAssetApiUrl(repository, checksumUrl)", source)
        self.assertIn('"api.github.com".equalsIgnoreCase(url.getHost())', source)
        self.assertIn('connection = open(redirect, accept)', source)
        self.assertIn('connection = open(redirect, "application/octet-stream")', source)
        self.assertIn('if (!"https".equalsIgnoreCase(url.getProtocol()))', source)

    def test_public_core_source_is_fixed_and_requires_no_user_credentials(self):
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        repository = self.read("app/src/main/java/com/oagin/app/cores/GitHubCoreRepository.java")
        installer = self.read("app/src/main/java/com/oagin/app/cores/EngineCoreInstaller.java")
        self.assertIn('DEFAULT_REPOSITORY = "Lacee5210/OAgin"', repository)
        self.assertIn("fetchLatestCores(repository)", main)
        self.assertRegex(main, r"EngineCoreInstaller\.install\(this,\s*repository, release,")
        self.assertNotIn("GitHubTokenStore", main)
        self.assertNotIn("tokenInput", main)
        self.assertNotIn("SAVE TOKEN", main)
        self.assertNotIn("String token", repository)
        self.assertNotIn("Authorization", repository)
        self.assertNotIn("String token", installer)
        self.assertNotIn(" token,", installer)

    def test_public_core_http_client_never_sends_authorization_header(self):
        repository = self.read("app/src/main/java/com/oagin/app/cores/GitHubCoreRepository.java")
        self.assertIn('open(URL url, String accept)', repository)
        self.assertNotIn('setRequestProperty("Authorization"', repository)
        self.assertNotIn("Bearer ", repository)
        self.assertNotIn("open(url, token", repository)
        self.assertNotIn("open(new URL(assetApiUrl), token", repository)
        self.assertIn("Only HTTPS Core repositories are supported", repository)

    def test_core_installer_verifies_checksum_elf_and_manifest_before_activation(self):
        source = self.read("app/src/main/java/com/oagin/app/cores/EngineCoreInstaller.java")
        self.assertIn("SHA-256 does not match", source)
        self.assertIn("validateRuntimeManifest(release, runtimeManifest)", source)
        self.assertIn("verifyArm64Elf(library)", source)
        self.assertIn('if (elfClass != 2 || data != 1 || machine != 183)', source)
        self.assertIn("nativeBuildCompleted", source)
        self.assertIn("native16kAligned", source)
        self.assertIn("commercialGameDataBundled", source)
        self.assertIn("StandardCopyOption.ATOMIC_MOVE", source)
        self.assertIn("active-core.json", source)
        self.assertIn("alignment < 0x4000L", source)
        self.assertIn("alignment % 0x4000L", source)
        self.assertIn("virtualAddress % 0x4000L", source)
        self.assertIn('commercialDataFlag instanceof Boolean', source)
        self.assertIn('archive.length() != release.archiveSizeBytes', source)

    def test_core_elf_dependency_offsets_are_bounded_by_dt_strsz(self):
        source = self.read("app/src/main/java/com/oagin/app/cores/EngineCoreInstaller.java")
        fixture = self.read("app/src/test/java/com/oagin/app/cores/EngineCoreInstallerElfDependenciesTest.java")
        self.assertIn("DT_STRSZ = 10", source)
        self.assertIn("offset >= strtabSize", source)
        self.assertNotIn("offset > 1024 * 1024", source)
        self.assertIn("strtabSize <= fileSize - delta", source)
        self.assertIn("dynamicSize > input.length() - dynamicOffset", source)
        self.assertIn("boolean hasDynamicSegment = false;", source)
        self.assertIn("hasDynamicSegment = true;", source)
        self.assertIn("if (!hasDynamicSegment) return Collections.emptySet();", source)
        self.assertIn("dynamicSize < 0", source)
        self.assertIn("ELF PT_DYNAMIC has no DT_NULL terminator", source)
        self.assertIn("readsNeededLibraryWhenStringOffsetExceedsOneMiB", fixture)
        self.assertIn("(1L << 20) + 128", fixture)
        self.assertIn("rejectsNeededOffsetAtEndOfDynamicStringTable", fixture)
        self.assertIn("rejectsNeededNameWithoutTerminatorInsideDynamicStringTable", fixture)

    def test_core_tar_extractor_rejects_traversal_links_devices_and_excessive_sizes(self):
        source = self.read("app/src/main/java/com/oagin/app/cores/EngineCoreInstaller.java")
        self.assertIn('name.startsWith("/")', source)
        self.assertIn('name.indexOf', source)
        self.assertIn('"..".equals(part)', source)
        self.assertIn("type == '5'", source)
        self.assertIn("unsupported TAR entry type", source)
        self.assertIn("MAX_EXTRACTED_BYTES", source)
        self.assertIn("MAX_TAR_ENTRIES", source)
        self.assertIn('Files.isSymbolicLink', self.read("app/src/main/java/com/oagin/app/storage/StorageRepository.java"))

    def test_bfg_core_install_invalidates_main_activity_runtime_status_cache(self):
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn("ENGINE_CORE_INSTALL_COMPLETE", main)
        self.assertIn("invalidateRuntimeStatusAfterCoreInstall(release.engineId)", main)
        self.assertIn("ENGINE_RUNTIME_STATUS_INVALIDATED", main)
        self.assertIn("ENGINE_RUNTIME_STATUS_REFRESH_SUPERSEDED", main)
        self.assertIn("final long requestedGeneration = runtimeStatusGeneration;", main)

    def test_core_native_loader_rechecks_hashes_and_requires_process_restart_for_updates(self):
        source = self.read("app/src/main/java/com/oagin/app/cores/EngineCoreLoader.java")
        self.assertIn("System.load(library.getAbsolutePath())", source)
        self.assertIn("LOADED_LIBRARY_HASHES", source)
        self.assertIn("Restart OAgin to activate the update", source)
        self.assertIn("sha256(library)", source)
        self.assertIn("new File(payload, relative).getCanonicalFile()", source)

    def test_core_downloader_only_accepts_core_archive_and_checksum_assets(self):
        source = self.read("app/src/main/java/com/oagin/app/cores/EngineCoreInstaller.java")
        self.assertIn("OAgin-ARM64-", source)
        self.assertIn("readExpectedChecksum", source)
        self.assertIn("expectedFile", source)
        self.assertIn('(?:.*/)?', source)
        self.assertIn("downloadSmallAsset(repository, release.checksumAssetUrl", source)
        self.assertIn("downloadAsset(safeRepository, release.archiveAssetUrl", source)

    def test_manifest_declares_internet_and_no_http_cleartext(self):
        manifest = self.read("app/src/main/AndroidManifest.xml")
        self.assertIn('android.permission.INTERNET', manifest)
        self.assertIn('android:usesCleartextTraffic="false"', manifest)

    def test_game_library_index_is_compressed_persistent_and_bounded(self):
        cache = self.read("app/src/main/java/com/oagin/app/storage/GameLibraryCache.java")
        self.assertIn("GZIPInputStream", cache)
        self.assertIn("GZIPOutputStream", cache)
        self.assertIn("MAX_CACHE_BYTES = 128 * 1024 * 1024", cache)
        self.assertIn("MAX_ENTRIES = 110000", cache)
        self.assertIn("cache exceeds the expanded size limit", cache)
        self.assertIn("sourceKey", cache)
        self.assertIn("game-library-index-v1.json.gz", cache)

    def test_scan_source_key_invalidates_cache_when_permission_or_sources_change(self):
        source = self.read("app/src/main/java/com/oagin/app/storage/StorageRepository.java")
        self.assertIn("scanSourceKey()", source)
        self.assertIn("OAginPublicStorage.hasAccess(context)", source)
        self.assertIn("getPersistedUriPermissions()", source)
        self.assertIn('getString("manual_files", "[]")', source)
        self.assertIn("GameCatalog.all()", source)
        self.assertIn('String material = "v2|catalog="', source)
        self.assertIn("game.dataPatterns", source)

    def test_game_library_is_loaded_from_cache_and_not_rescanned_on_every_resume(self):
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        on_resume = main.split("@Override protected void onResume()", 1)[1].split(
            "private void promptForOaginSharedStorageAccess()", 1
        )[0]
        self.assertIn("ensureLibraryCacheCurrent()", on_resume)
        self.assertNotIn("refreshLibrary(false)", on_resume)
        self.assertIn("loadCachedLibraryOrScan(false, false)", main)
        self.assertIn("GameLibraryCache.load(this, sourceKey)", main)
        self.assertIn("GameLibraryCache.save(this, snapshot)", main)
        self.assertIn("Executors.newSingleThreadExecutor()", main)
        self.assertIn("Process.THREAD_PRIORITY_BACKGROUND", main)
        self.assertIn("LIBRARY_INDEX_CACHE_HIT", main)
        self.assertIn("SCAN LIBRARY", main)

    def test_engine_native_status_is_inspected_once_in_background_not_during_ui_render(self):
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        render = main.split("private void renderLibrary()", 1)[1].split(
            "private void renderMods()", 1
        )[0]
        self.assertIn("cachedRuntimeStatus(engine)", render)
        self.assertNotIn("engine.isRuntimeBundled()", render)
        self.assertIn("requestRuntimeStatusRefresh(false)", main)
        self.assertIn("runtimeStatusExecutor.execute", main)
        self.assertIn("inspectRuntimeUiStatus(engine)", main)
        self.assertIn("Process.THREAD_PRIORITY_BACKGROUND", main)
        self.assertIn("engineRuntimeStatusCache.putAll(refreshed)", main)
        launch = main.split("private void launchGameFromDetails", 1)[1].split(
            "private void ", 1
        )[0]
        self.assertIn("cachedRuntimeStatus(engine)", launch)
        self.assertNotIn("engine.isRuntimeBundled()", launch)
        details = main.split("private void showGameDetails", 1)[1].split(
            "private void ", 1
        )[0]
        self.assertIn("cachedRuntimeStatus(engine)", details)
        self.assertNotIn("engine.isRuntimeBundled()", details)
        diagnostics = main.split("private void showRuntimeDiagnostics", 1)[1].split(
            "private void ", 1
        )[0]
        self.assertIn("runtimeStatusExecutor.execute", diagnostics)
        analyzer = self.read("app/src/main/java/com/oagin/app/mods/LaunchReadinessAnalyzer.java")
        self.assertIn("boolean runtimeAvailable)", analyzer)

    def test_full_scan_remains_a_user_requested_background_operation(self):
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn('scan.setOnClickListener(v -> refreshLibrary(true));', main)
        scan = main.split("private GameLibraryCache.Snapshot scanLibrarySnapshot", 1)[1].split(
            "private String runtimeStatusMessage", 1
        )[0]
        self.assertIn("storage.scanOaginGamesDirectory()", scan)
        self.assertIn("storage.scanSavedTree()", scan)
        self.assertIn("JediGameDataInspector.inspect(null, files)", scan)

    def test_quake4_sdl3_java_host_sources_are_pinned_and_namespace_isolated(self):
        root = ROOT / "quake4-runtime/src/main/java/com/oagin/quake4/sdl"
        expected = {
            "HIDDevice.java", "HIDDeviceBLESteamController.java", "HIDDeviceManager.java",
            "HIDDeviceUSB.java", "SDL.java", "SDLActivity.java", "SDLAudioManager.java",
            "SDLControllerManager.java", "SDLDummyEdit.java", "SDLInputConnection.java",
            "SDLSensorManager.java", "SDLSurface.java",
        }
        actual = {item.name for item in root.glob("*.java")}
        self.assertEqual(expected, actual)
        for source in root.glob("*.java"):
            content = source.read_text(encoding="utf-8")
            self.assertIn("package com.oagin.quake4.sdl;", content)
            self.assertNotIn("org.libsdl.app", content)
            self.assertNotIn("org/libsdl/app", content)
            self.assertNotIn("org_libsdl_app", content)
        self.assertTrue((ROOT / "third_party/licenses/SDL3-3.4.18-LICENSE.txt").is_file())
        license_text = self.read("third_party/licenses/SDL3-3.4.18-LICENSE.txt")
        self.assertIn("Copyright (C) 1997-2026 Sam Lantinga", license_text)
        self.assertIn("Permission is granted to anyone", license_text)
        self.assertIn("This notice may not be removed", license_text)

    def test_modular_core_feature_branch_publishes_a_non_latest_apk_candidate(self):
        workflow = self.read(".github/workflows/android-arm64-package-verified.yml")
        self.assertIn("Publish modular Core Store APK as a non-latest candidate", workflow)
        self.assertIn("refs/heads/feature/modular-engine-cores-library-scan-cache", workflow)
        self.assertIn("oagin-apk-rc-modular-cores-${GITHUB_RUN_ID}", workflow)
        self.assertIn("--prerelease --no-make-latest", workflow)

    def test_current_native_module_dependencies_are_not_removed_before_adapter_migration(self):
        # The Core Store is only the first step. Removing module dependencies before
        # each Activity/JNI/status adapter has migrated would break current game launch.
        app_gradle = self.read("app/build.gradle")
        for module in ("gzdoom-runtime", "doom3bfg-runtime", "quake4-runtime", "openjk-runtime"):
            self.assertIn("project(':" + module + "')", app_gradle)



    def test_q2repro_android_host_module_is_materialized_in_both_package_sparse_checkouts(self):
        workflow = self.read(".github/workflows/android-arm64-package-verified.yml")
        self.assertEqual(2, workflow.count("q2repro-runtime"))
        settings = self.read("settings.gradle")
        app_gradle = self.read("app/build.gradle")
        self.assertIn("':q2repro-runtime'", settings)
        self.assertIn("project(':q2repro-runtime')", app_gradle)

    def test_q2repro_core_store_release_is_visible_and_uses_its_existing_android_adapter(self):
        release = self.read("app/src/main/java/com/oagin/app/cores/CoreRelease.java")
        registry = self.read("app/src/main/java/com/oagin/app/engine/EngineRegistry.java")
        catalog = self.read("app/src/main/java/com/oagin/app/catalog/GameCatalog.java")
        status = self.read("app/src/main/java/com/oagin/app/engine/q2repro/Q2ReproRuntimeStatus.java")
        self.assertIn('return "Quake II Enhanced · Q2REPRO";', release)
        self.assertIn('new Q2ReproRuntimeAdapter()', registry)
        self.assertIn('"quake2-enhanced"', catalog)
        self.assertIn('"baseq2/pak0.pak"', catalog)
        self.assertIn("EngineCoreInstaller.readInstalled", status)
        self.assertIn("com.oagin.q2repro.Q2ReproActivity", status)

    def test_quake2_enhanced_details_play_routes_to_q2repro_profile_launcher(self):
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        dispatch = main.split("private void launchGameFromDetails", 1)[1].split(
            "private void showGameDetails", 1
        )[0]
        q2repro_route = (
            "else if (engine instanceof Q2ReproRuntimeAdapter) "
            "launchQ2ReproProfile(game.id, profileId);"
        )
        self.assertIn(q2repro_route, dispatch)
        self.assertLess(
            dispatch.index(q2repro_route),
            dispatch.index("else if (engine instanceof CorePluginEngineAdapter)"),
        )

        launcher = main.split("private void launchQ2ReproProfile", 1)[1].split(
            "private void launchXash3dProfile", 1
        )[0]
        self.assertIn("Q2REPRO_LAUNCH_PREFLIGHT_START", launcher)
        self.assertIn('new java.io.File(incoming, "baseq2/pak0.pak")', launcher)
        self.assertIn('new EngineLaunchRequest("q2repro", game.id, incoming', launcher)

    def test_q2repro_core_store_publisher_reuses_verified_artifact_without_native_rebuild(self):
        workflow = self.read(".github/workflows/publish-q2repro-core.yml")
        self.assertIn("actions/download-artifact@v4", workflow)
        self.assertIn("OAgin-ARM64-q2repro-", workflow)
        self.assertIn("verify_q2repro_core_release.py", workflow)
        self.assertIn("oagin-engine-q2repro-", workflow)
        self.assertIn("prerelease: true", workflow)
        self.assertIn("make_latest: false", workflow)
        self.assertNotIn("scripts/build_q2repro_android_arm64.sh", workflow)
        self.assertNotIn("clang", workflow.lower())

    def test_q2repro_core_store_accepts_public_prerelease_records(self):
        repository = self.read("app/src/main/java/com/oagin/app/cores/GitHubCoreRepository.java")
        self.assertIn('release.optBoolean("draft", false)', repository)
        self.assertNotIn('release.optBoolean("prerelease", false)', repository)
        self.assertIn("buildNumber > old.buildNumber", repository)

if __name__ == "__main__":
    unittest.main()
