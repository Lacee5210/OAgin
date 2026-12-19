from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Quake4IntegrationTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_quake4_is_a_real_runtime_module_and_release_version_is_bumped(self):
        settings = self.read("settings.gradle")
        app = self.read("app/build.gradle")
        registry = self.read("app/src/main/java/com/oagin/app/engine/EngineRegistry.java")
        self.assertIn("':quake4-runtime'", settings)
        self.assertIn("implementation project(':quake4-runtime')", app)
        self.assertIn("versionCode 91", app)
        self.assertIn("versionName '0.5.83'", app)
        self.assertIn("useLegacyPackaging = true", app)
        self.assertIn("new Quake4RuntimeAdapter()", registry)
        self.assertNotIn('descriptor("idtech4"', registry)

    def test_quake4_dynamic_modules_are_extracted_for_native_library_dir_dlopen(self):
        app = self.read("app/build.gradle")
        runtime = self.read("quake4-runtime/build.gradle")
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        status = self.read("app/src/main/java/com/oagin/app/engine/quake4/Quake4RuntimeStatus.java")
        verifier = self.read("scripts/verify_oagin_arm64_apk.py")
        self.assertIn("useLegacyPackaging = true", app)
        self.assertIn("useLegacyPackaging = true", runtime)
        self.assertIn('setEnvironmentVariable("OPENQ4_NATIVE_LIBS", getApplicationInfo().nativeLibraryDir);', host)
        self.assertIn("not extracted into nativeLibraryDir (required for dlopen)", status)
        self.assertNotIn("ZipFile apk = new ZipFile(context.getApplicationInfo().sourceDir)", status)
        self.assertIn("QUAKE4_EXTRACTED_NATIVE_LIBRARIES", verifier)
        self.assertIn("info.compress_type != zipfile.ZIP_DEFLATED", verifier)

    def test_quake4_host_wraps_android_environment_errno_as_io_error(self):
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        self.assertIn("import android.system.ErrnoException;", host)
        self.assertEqual(3, host.count('setEnvironmentVariable("OPENQ4_'))
        self.assertEqual(1, host.count("Os.setenv("))
        self.assertIn("catch (ErrnoException failure)", host)
        self.assertIn("throws IOException", host)
        self.assertIn('Could not set Quake 4 environment variable: " + name, failure)', host)

    def test_quake4_redistributable_overlay_is_core_only_and_not_packaged_in_the_apk(self):
        runtime_gradle = self.read("quake4-runtime/build.gradle")
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        storage = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4PackageStorage.java")
        status = self.read("app/src/main/java/com/oagin/app/engine/quake4/Quake4RuntimeStatus.java")
        verifier = self.read("scripts/verify_oagin_arm64_apk.py")

        self.assertIn("assets.srcDirs = []", runtime_gradle)
        self.assertIn("jniLibs.srcDirs = ['src/main/jniLibs']", runtime_gradle)
        self.assertIn("Quake4PackageStorage.verifyInstalledCoreContent(getFilesDir(), getCacheDir())", host)
        self.assertNotIn("Quake4PackageStorage.extract(getAssets()", host)
        self.assertIn('"oagin/engine-cores/" + ENGINE_ID', storage)
        self.assertIn("openq4-package-manifest.txt", storage)
        self.assertIn("matches(asset, entry)", storage)
        self.assertIn("EngineCoreInstaller.readInstalled(context, Quake4RuntimeSpec.ENGINE_ID)", status)
        self.assertIn("Download the Quake 4 Core from the CORES tab", status)
        self.assertIn('if engine == "Quake 4":', verifier)
        self.assertIn("do not add them to the base APK asset inventory", verifier)
        self.assertIn('name.startswith("assets/baseoq4/")', verifier)
        self.assertIn('name.startswith("assets/quake4/")', verifier)

    def test_quake4_catalogue_points_at_the_dedicated_engine_and_real_data_marker(self):
        catalog = self.read("app/src/main/java/com/oagin/app/catalog/GameCatalog.java")
        self.assertIn('"Quake 4", "id Tech 4", "quake4"', catalog)
        self.assertIn('arr("q4base/pak001.pk4")', catalog)
        self.assertNotIn('arr("q4base/pak001.pk4", "q4base/pak000.pk4")', catalog)

    def test_quake4_retail_data_contract_requires_all_22_packages_and_no_external_mods(self):
        spec = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4RuntimeSpec.java")
        plan = self.read("app/src/main/java/com/oagin/app/engine/quake4/Quake4LaunchPlan.java")
        activity = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn("for (int i = 1; i <= 22; i++)", spec)
        self.assertIn("MAX_RETAIL_PACKAGES = 128", spec)
        self.assertIn('lower.equals("game000.pk4")', spec)
        self.assertIn('lower.startsWith("gamex")', spec)
        self.assertIn("isIgnoredRetailGameCode", plan)
        self.assertIn('"pak001.pk4"', plan)
        self.assertIn("Quake4RuntimeSpec.isIgnoredRetailGameCode(packageName)", activity)
        self.assertIn("pak023..pak025/q4cmp/zpak files are optional", activity)
        self.assertIn("REQUIRED_RETAIL_PACKAGES", plan)
        self.assertIn("External Quake 4 mods are disabled", plan)
        self.assertIn("ZipFile", plan)
        self.assertIn("replace('\\\\', '/')", plan)
        self.assertIn("entry.isDirectory()", plan)
        self.assertIn("base.listFiles((directory, name)", plan)
        self.assertIn("MAX_RETAIL_PACKAGES", plan)
        self.assertIn("name.toLowerCase(Locale.ROOT).endsWith(\".pk4\")", plan)
        self.assertIn('endsWith(".pk4")', activity)
        self.assertIn('localization zpak files', activity)
        self.assertIn('".."', plan)

    def test_quake4_uses_private_profile_staging_and_separate_sp_mp_launch_modes(self):
        activity = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn("launchQuake4Profile(launchGameId, launchProfileId, false)", activity)
        self.assertIn("launchQuake4Profile(launchGameId, launchProfileId, true)", activity)
        self.assertIn('getOrCreatePersistentSessionDirectory(\n                        this, "quake4", game.id, profileId)', activity)
        self.assertIn('"game-incoming/q4base/" + required', activity)
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        self.assertIn('new File(getFilesDir(), "oagin/runtime-staging/quake4_quake4")', host)
        self.assertIn('new EngineLaunchRequest("quake4", game.id, incoming', activity)
        self.assertIn("adapter.launch(request, multiplayer)", activity)
        self.assertIn("Quake4RuntimeAdapter.initialize(getApplicationContext())", activity)

    def test_quake4_native_host_isolated_and_fails_closed_until_provenance_is_verified(self):
        manifest = self.read("quake4-runtime/src/main/AndroidManifest.xml")
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        status = self.read("app/src/main/java/com/oagin/app/engine/quake4/Quake4RuntimeStatus.java")
        spec = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4RuntimeSpec.java")
        self.assertIn('android:process=":quake4"', manifest)
        self.assertIn('android:exported="false"', manifest)
        self.assertIn("com.oagin.quake4.sdl.SDLActivity", host)
        self.assertIn('new String[]{"OQ4Cxx", "SDL3", "quake4"}', host)
        self.assertIn("OPENQ4_CONTENT_ROOT", host)
        self.assertIn("public float[] getTouchSetup() { return null; }", host)
        self.assertIn("Quake4RuntimeSpec.REQUIRED_NATIVE_LIBRARIES", status)
        self.assertIn("native16kAligned", status)
        self.assertIn("nativeLibrariesPackagedVerified", status)
        self.assertIn("com.oagin.quake4.sdl", spec)
        self.assertIn("com_oagin_quake4_sdl", spec)

    def test_quake4_builder_pins_sources_and_relocates_both_sdl3_java_and_jni_namespaces(self):
        builder = self.read("scripts/build_quake4_android_arm64.sh")
        verifier = self.read("scripts/verify_quake4_native.py")
        self.assertIn('UPSTREAM_TAG="v0.15.0"', builder)
        self.assertIn("0fc858e6e7ea771859c122249a255a402f9c6363", builder)
        self.assertIn('30.0.16248370', builder)
        self.assertIn("native_reference_count == 0", builder)
        self.assertIn("org_libsdl_app", builder)
        self.assertIn("com_oagin_quake4_sdl", builder)
        self.assertIn("com/oagin/quake4/sdl", builder)
        self.assertIn("com.oagin.quake4.sdl", builder)
        self.assertIn("libOQ4Cxx.so", builder)
        self.assertIn("libOQ4OpenAL.so", builder)
        self.assertIn('"libgame-mp_arm64.so", "libOQ4OpenAL.so"', builder)
        self.assertNotIn('"libgame-mp_arm64.so", "libopenal.so"', builder)
        self.assertIn("patchelf --replace-needed libc++_shared.so libOQ4Cxx.so", builder)
        self.assertIn("patchelf --replace-needed libopenal.so libOQ4OpenAL.so", builder)
        self.assertIn('"libgame-mp_arm64.so", "libOQ4OpenAL.so"', verifier)
        self.assertIn("16 KB PT_LOAD alignment", verifier)
        self.assertIn("libgame-mp_arm64.so", verifier)

    def test_quake4_builder_fetches_full_history_for_stable_version_generation(self):
        builder = self.read("scripts/build_quake4_android_arm64.sh")
        self.assertIn("rev-parse --is-shallow-repository", builder)
        self.assertIn("fetch --unshallow origin", builder)
        self.assertIn("+refs/heads/*:refs/remotes/origin/*", builder)
        self.assertIn("rev-list --count HEAD", builder)
        self.assertNotIn('fetch --depth 1 origin "$UPSTREAM_COMMIT"', builder)

    def test_quake4_native_verifier_uses_the_error_collector_for_openal_conflicts(self):
        verifier = self.read("scripts/verify_quake4_native.py")
        self.assertIn('errors.append(f"{name}: conflicting shared libopenal.so dependency remains")', verifier)
        self.assertNotIn("failures.append(", verifier)

    def test_quake4_engine_artifact_is_built_and_restored_separately(self):
        build_one = self.read("scripts/build_one_android_arm64.sh")
        build_workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        package_workflow = self.read(".github/workflows/android-arm64-package-verified.yml")
        downloader = self.read("scripts/download_engine_release_artifact.py")
        self.assertIn("quake4) EXPECTED_NDK=\"30.0.16248370\"", build_one)
        self.assertIn('bash "$ROOT/scripts/build_quake4_android_arm64.sh"', build_one)
        self.assertIn('"id":"quake4","ndk":"30.0.16248370"', build_workflow)
        self.assertIn("quake4-runtime/src/main/assets/baseoq4", build_workflow)
        pack_step = build_workflow.split("name: Pack verified native runtime for durable Release storage", 1)[1]
        self.assertNotIn('"$ENGINE_MANIFEST" \\\n              quake4-runtime/src/main/assets/quake4', pack_step)
        self.assertIn('"quake4": (', downloader)
        self.assertIn("Quake 4 engine asset SHA-256 mismatch", downloader)
        self.assertIn('"quake4": "quake4"', package_workflow)
        self.assertIn("quake4-runtime", package_workflow)

    def test_quake4_is_included_in_runtime_and_final_apk_provenance_verification(self):
        matrix = self.read("scripts/verify_arm64_runtime_matrix.py")
        apk = self.read("scripts/verify_oagin_arm64_apk.py")
        audit = self.read("tools/audit_android_arm64_readiness.py")
        self.assertIn('"Quake 4": {', matrix)
        self.assertIn("EXTRA_JAVA_PACKAGES = {\"Quake 4\": \"com.oagin.quake4.sdl\"}", matrix)
        self.assertIn("Quake 4 runtime asset checksum mismatch", matrix)
        self.assertIn('"Quake 4": "quake4-runtime/src/main/assets/quake4/oagin-quake4-runtime.json"', apk)
        self.assertIn("verify_quake4_dex_hierarchy(dex_blobs)", apk)
        self.assertIn("--require-quake4", apk)
        self.assertIn('"quake4-runtime": "30.0.16248370"', audit)

    def test_quake4_launch_reuses_profile_data_cache_and_zip_validation(self):
        main = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        plan = self.read("app/src/main/java/com/oagin/app/engine/quake4/Quake4LaunchPlan.java")
        cache = self.read("app/src/main/java/com/oagin/app/storage/PersistentGameDataCache.java")
        self.assertIn('PersistentGameDataCache.stageOrReuse(', main)
        self.assertIn('PersistentGameDataCache.isValidationCached(', plan)
        self.assertIn('if (!pk4ValidationCached) validatePk4(archive)', plan)
        self.assertIn('PersistentGameDataCache.markValidationCached(', plan)
        self.assertIn('GAME_DATA_CACHE_HIT', cache)
        self.assertIn('QUAKE4_PK4_VALIDATION_CACHE_HIT', plan)

    def test_quake4_loading_overlay_waits_for_sdl_native_title_callback(self):
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        sdl = self.read("quake4-runtime/src/main/java/com/oagin/quake4/sdl/SDLActivity.java")
        self.assertIn("onSdlContentReady()", host)
        self.assertIn("showStartupOverlay()", host)
        self.assertIn("onNativeActivityTitleChanged(String title)", host)
        self.assertIn("nativeTitleReceived = true", host)
        self.assertIn("hideStartupOverlay(\"native-window-title\")", host)
        self.assertIn("activity.onNativeActivityTitleChanged(title)", sdl)
        self.assertIn("onSdlContentReady();", sdl)
        self.assertIn("QUAKE4_STARTUP_OVERLAY_DISMISSED", host)

    def test_package_restore_preserves_current_quake4_sdl_callback_source(self):
        workflow = self.read(".github/workflows/android-arm64-package-verified.yml")
        save = workflow.split("name: Save current ioquake3 OpenArena support-pack provenance", 1)[1].split(
            "\n      - name:", 1
        )[0]
        restore = workflow.split("name: Restore checked-out OpenArena support metadata after native artifact extraction", 1)[1].split(
            "\n      - name:", 1
        )[0]
        self.assertIn("quake4-runtime/src/main/java/com/oagin/quake4/sdl", save)
        self.assertIn('Q4_SDL_SOURCE="$RUNNER_TEMP/oagin-source-metadata/quake4-sdl-java"', restore)
        self.assertIn('cp -a "$Q4_SDL_SOURCE" "$Q4_SDL_TARGET"', restore)
        self.assertIn('grep -q "onSdlContentReady"', restore)
        self.assertIn('grep -q "onNativeActivityTitleChanged"', restore)
        self.assertLess(
            workflow.index("name: Restore twelve independently built ARM64 engine artifacts"),
            workflow.index("name: Restore checked-out OpenArena support metadata after native artifact extraction"),
        )

    def test_quake4_package_java_source_attestation_does_not_replace_core_provenance(self):
        matrix = self.read("scripts/verify_arm64_runtime_matrix.py")
        attestor = self.read("scripts/attest_quake4_package_java.py")
        self.assertIn('manifest.get("oaginPackageSdlJavaSourceSha256")', matrix)
        self.assertIn('manifest.get("oaginPackageSdlJavaSourceCommit")', matrix)
        self.assertIn('manifest.get("sdlJavaSourceSha256")', matrix)
        self.assertIn('manifest["oaginPackageSdlJavaSourceSha256"]', attestor)
        self.assertIn('manifest["oaginPackageSdlJavaSourceCommit"]', attestor)
        self.assertNotIn('manifest["sdlJavaSourceSha256"] =', attestor)

    def test_quake4_core_overlay_hashing_is_cached_after_first_full_verification(self):
        storage = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4PackageStorage.java")
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        self.assertIn("verifyInstalledCoreContent(File filesDir, File cacheDirectory)", storage)
        self.assertIn("QUAKE4_OVERLAY_VALIDATION_CACHE_HIT", storage)
        self.assertIn("isOverlayVerificationCached(", storage)
        self.assertIn('asset.lastModified() != item.optLong("lastModified", -1L)', storage)
        self.assertIn("!overlayVerified && !matches(asset, entry)", storage)
        self.assertIn("writeOverlayVerificationCache(", storage)
        self.assertIn("verifyInstalledCoreContent(getFilesDir(), getCacheDir())", host)

    def test_quake4_native_runtime_hashes_use_a_persistent_metadata_cache(self):
        status = self.read("app/src/main/java/com/oagin/app/engine/quake4/Quake4RuntimeStatus.java")
        cache = self.read("app/src/main/java/com/oagin/app/storage/NativeArtifactHashCache.java")
        self.assertIn('NativeArtifactHashCache.verify(context, "quake4", file, expected)', status)
        self.assertIn("NATIVE_ARTIFACT_HASH_CACHE_HIT", cache)
        self.assertIn("NATIVE_ARTIFACT_HASH_CACHE_MISS", cache)
        self.assertIn('modified == previous.optLong("lastModified", -1L)', cache)
        self.assertIn("sha256(canonical)", cache)

    def test_runtime_manifest_does_not_claim_a_physical_device_smoke_test(self):
        builder = self.read("scripts/build_quake4_android_arm64.sh")
        self.assertIn('"androidDeviceSmokeTested": False', builder)
        self.assertIn('"commercialGameDataBundled": False', builder)
        self.assertIn('"singlePlayerAvailable": True, "multiplayerAvailable": True', builder)


if __name__ == "__main__":
    unittest.main()
