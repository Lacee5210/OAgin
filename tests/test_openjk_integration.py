import hashlib
import importlib.util
import re
import json
import os
import pathlib
import subprocess
import tempfile
import unittest
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
from version_assertions import assert_app_version_contract


class OpenJkIntegrationTests(unittest.TestCase):
    def test_supported_jedi_runtime_titles_are_catalogued_to_openjk(self):
        catalog = (ROOT / 'app/src/main/java/com/oagin/app/catalog/GameCatalog.java').read_text()
        self.assertIn('game("jko", "Jedi Knight II: Jedi Outcast", "Jedi Knight", "openjk"', catalog)
        self.assertIn('game("jka", "Jedi Knight: Jedi Academy", "Jedi Knight", "openjk"', catalog)
        self.assertIn('game("jka-mp", "Jedi Knight: Jedi Academy Multiplayer", "Jedi Knight Multiplayer", "openjk"', catalog)

    def test_jedi_outcast_multiplayer_routes_to_dedicated_jk2mv_runtime(self):
        catalog = (ROOT / 'app/src/main/java/com/oagin/app/catalog/GameCatalog.java').read_text()
        registry = (ROOT / 'app/src/main/java/com/oagin/app/engine/EngineRegistry.java').read_text()
        spec = (ROOT / 'app/src/main/java/com/oagin/app/engine/openjk/OpenJkRuntimeSpec.java').read_text()
        inspector = (ROOT / 'app/src/main/java/com/oagin/app/catalog/JediGameDataInspector.java').read_text()
        main = (ROOT / 'app/src/main/java/com/oagin/app/MainActivity.java').read_text()
        host = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkSdlActivity.java').read_text()
        self.assertIn('game("jko-mp", "Jedi Knight II: Jedi Outcast Multiplayer", "Jedi Knight Multiplayer", "openjk"', catalog)
        self.assertNotIn('"openjk-jko-mp"', registry)
        self.assertIn('"jko-mp"', spec)
        self.assertIn('"jk2mv-mp"', spec)
        self.assertIn('OUTCAST_MP_ID = "jko-mp"', inspector)
        self.assertIn('dedicated JK2MV Android multiplayer client', inspector)
        self.assertNotIn('catalogue-only because the Android JK2 multiplayer client is not integrated', inspector)
        self.assertIn('hasJediTitleContext(path, "outcast", "jko", "jk2"', inspector)
        self.assertIn('isDirectlyInsideBase(path)', inspector)
        self.assertNotIn('PRODUCT_ID_ENTRY', inspector)
        self.assertNotIn('ZipEntryInspector', inspector)
        self.assertIn('engine.supportsGame(game.id)', main)
        self.assertIn('"jko-mp".equals(gameId)', host)
        self.assertIn('"jk2mpgame_arm64"', host)
        self.assertIn('"jk2mvmenu_arm64"', host)
        self.assertIn('"jk2mvmp"', host)

    def test_jk2mv_source_is_pinned_and_bootstrapped_separately(self):
        lock = json.loads((ROOT / 'openjk-runtime/src/main/assets/openjk/jk2mv-source-lock.json').read_text())
        self.assertEqual(lock['jk2mv']['commit'], '7d601454c3db68492289d4d4e3dc30bff39e4246')
        self.assertEqual(lock['mvsdk']['commit'], '4c7c463638192aead1ff3de8a88cc5de266bf3a2')
        bootstrap = (ROOT / 'scripts/bootstrap_jk2mv_android_dependencies.sh').read_text()
        patcher = (ROOT / 'tools/patch_jk2mv_android.py').read_text()
        compile(patcher, 'tools/patch_jk2mv_android.py', 'exec')
        openjk_cmake = (ROOT / 'openjk-runtime/src/main/jni/OpenJK/CMakeLists.txt').read_text()
        self.assertIn('git -C "$JK2MV_DIR" checkout --detach "$JK2MV_COMMIT"', bootstrap)
        self.assertIn('git -C "$MVSDK_DIR" checkout --detach "$MVSDK_COMMIT"', bootstrap)
        self.assertIn('git -C "$JK2MV_DIR" reset --hard "$JK2MV_COMMIT"', bootstrap)
        self.assertIn(":(exclude)src/mvsdk", bootstrap)
        self.assertIn('git -C "$MVSDK_DIR" reset --hard "$MVSDK_COMMIT"', bootstrap)
        self.assertIn('git -C "$MVSDK_DIR" reset --hard "$MVSDK_COMMIT"', bootstrap)
        self.assertIn('replacement missing idempotency marker', patcher)
        self.assertIn('injected block missing idempotency marker', patcher)
        once_helper = patcher.split('def once(', 1)[1].split('def inject(', 1)[0]
        inject_helper = patcher.split('def inject(', 1)[1].split('def main(', 1)[0]
        self.assertLess(once_helper.index('if marker in s: return'), once_helper.index('if marker not in new:'))
        self.assertLess(inject_helper.index('if marker in s: return'), inject_helper.index('if marker not in addition:'))
        self.assertIn('Run the patcher a second time without resetting the checkout to prove idempotency.', bootstrap)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_DISABLE_CROSS_QVM', patcher)
        self.assertIn('# OAGIN_ANDROID_NATIVE_PORT_DISABLE_CROSS_QVM', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_SDL_AUDIO', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_NO_FORK_CRASH_LOGGER', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_SDL_MAIN', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_SHARED_CLIENT', patcher)
        self.assertIn('/* OAGIN_ANDROID_NATIVE_PORT_SDL_AUDIO */', patcher)
        self.assertIn('snd_dma = root / "src/client/snd_dma.cpp"', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_SDL_AUDIO_FALLBACK', patcher)
        self.assertIn('mp3_towave = root / "libs/mp3/towave.c"', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_NO_OSS', patcher)
        self.assertIn('#if defined(__linux__) && !defined(__ANDROID__)', patcher)
        self.assertIn('sys/soundcard.h', patcher)
        self.assertIn('once(snd_dma,', patcher)
        self.assertIn(r'\tif (!s_UseOpenAL)\n', patcher)
        self.assertIn(r'#ifdef USE_OPENAL\n\tif (!s_UseOpenAL)\n#endif', patcher)
        self.assertIn('/* OAGIN_ANDROID_NATIVE_PORT_SDL_MAIN */', patcher)
        self.assertIn('/* OAGIN_ANDROID_NATIVE_PORT_NO_FORK_CRASH_LOGGER */', patcher)
        self.assertIn('unmask("""# OAGIN_ANDROID_NATIVE_PORT_SHARED_CLIENT', patcher)
        self.assertIn('replacement missing idempotency marker', patcher)
        self.assertIn('injected block missing idempotency marker', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_GLES_CONTEXT', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_GL4ES_PROC_RESOLVER', patcher)
        self.assertIn('OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_MODULE_PREFIX', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_MVSDK_SETUP_INCLUDE', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_MINIZIP_INCLUDE', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_MONGOOSE_INCLUDE', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_JPEG_INCLUDE', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_PNG_INCLUDE', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_ZLIB_INCLUDE', patcher)
        self.assertIn('CMAKE_CURRENT_SOURCE_DIR}/include/ PARENT_SCOPE', patcher)
        self.assertIn('CMAKE_CURRENT_SOURCE_DIR}/include/minizip', patcher)
        self.assertIn('CMAKE_CURRENT_SOURCE_DIR}/include PARENT_SCOPE', patcher)
        self.assertIn('list(APPEND MVMENUIncludeDirs "${CMAKE_BINARY_DIR}")', patcher)
        self.assertIn('# OAGIN_ANDROID_NATIVE_PORT_MODULE_PREFIX\\nif(ANDROID)', patcher)
        self.assertNotIn('OAGIN_ANDROID_NATIVE_PORT_MENU_PREFIX', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_GAME_PREFIX', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_CGAME_PREFIX', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_UI_PREFIX', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_NO_QVM_ASSET_DEPENDENCY', patcher)
        self.assertIn('PREFIX "lib"', patcher)
        for upstream_anchor in (
            'set_target_properties(${MVMENU} PROPERTIES PREFIX "") # remove "lib" prefix for library files',
            'set_target_properties(${MVGAME} PROPERTIES PREFIX "") # remove "lib" prefix for .so/.dylib files',
            'set_target_properties(${MVCGAME} PROPERTIES PREFIX "") # remove "lib" prefix for .so/.dylib files',
            'set_target_properties(${MVUI} PROPERTIES PREFIX "") # remove "lib" prefix for .so/.dylib files',
        ):
            self.assertIn(upstream_anchor, patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_JK2MV', openjk_cmake)
        self.assertIn('OAGIN_JK2MV_SOURCE_DIR', openjk_cmake)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_OUTPUT_ROOT', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_NO_QVM_ASSET_DEPENDENCY', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_MODULE_PREFIX', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_MODULE_PRIVATE_PATH', patcher)
        self.assertIn('getenv("OAGIN_OPENJK_NATIVE_LIB_DIR")', patcher)
        self.assertIn('dlopen(nativePath, RTLD_NOW | RTLD_LOCAL)', patcher)
        self.assertIn('dlopen(soname, RTLD_NOW | RTLD_LOCAL)', patcher)
        self.assertIn('OAGIN_ANDROID_MODULE_LOAD_FAILURE_DEFERRED', patcher)
        self.assertIn('OAGIN_JK2MV_MODULE_LOAD', patcher)
        self.assertLess(
            patcher.index('dlopen(nativePath, RTLD_NOW | RTLD_LOCAL)'),
            patcher.index('dlopen(soname, RTLD_NOW | RTLD_LOCAL)'),
        )
        self.assertIn('PREFIX "lib"', patcher)
        self.assertIn('OAGIN_JK2MV_SOURCE_DIR=${jk2mvSource.absolutePath}', (ROOT / 'openjk-runtime/build.gradle').read_text())
        cmake_gate = (ROOT / 'scripts/verify_openjk_cmake_configure.sh').read_text()
        self.assertIn('-DCMAKE_SYSTEM_PROCESSOR=aarch64', cmake_gate)
        self.assertIn('-DSystemProcessor=arm64', cmake_gate)
        self.assertIn('-DANDROID_ABI=arm64-v8a', cmake_gate)
        self.assertIn('cmake --build "$TMP/build" --target assetsmv', cmake_gate)
        self.assertIn('JK2MV_ASSET="$TMP/build/oagin-jk2mv-runtime/base/assetsmv.pk3"', cmake_gate)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_OUTPUT_ROOT', cmake_gate)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_MVSDK_SETUP_INCLUDE', cmake_gate)
        self.assertIn('mvsdk_setup.h', cmake_gate)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_MINIZIP_INCLUDE', cmake_gate)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_MONGOOSE_INCLUDE', cmake_gate)
        self.assertIn('CMAKE_EXPORT_COMPILE_COMMANDS=ON', cmake_gate)
        self.assertIn("  -DCMAKE_BUILD_TYPE=Release \\", cmake_gate.splitlines())
        self.assertIn('JK2MV_SOURCE/libs/minizip/include/minizip', cmake_gate)
        self.assertIn('JK2MV_SOURCE/libs/mongoose/include', cmake_gate)
        for soname in ('libjk2mvmp.so', 'libjk2mvmenu_arm64.so',
                       'libjk2mpgame_arm64.so', 'libcgame_arm64.so', 'libui_arm64.so'):
            self.assertIn(soname, cmake_gate)

    def test_openjk_core_restore_whitelists_and_verifies_jk2mv_assets_and_source_lock(self):
        downloader = (ROOT / 'scripts/download_engine_release_artifact.py').read_text()
        workflow = (ROOT / '.github/workflows/android-arm64-per-engine.yml').read_text()
        self.assertIn('if native_dir.startswith("openjk-runtime/")', downloader)
        self.assertIn('openjk-runtime/src/main/assets/jk2mv/base/oagin-jk2mv-assetsmv-7d6014-4c7c46.pk3', downloader)
        self.assertIn('openjk-runtime/src/main/assets/openjk/jk2mv-source-lock.json', downloader)
        self.assertIn('OpenJK Core JK2MV PK3 SHA-256 does not match', downloader)
        self.assertIn('OpenJK/JK2MV native library SHA-256 mismatch', downloader)
        self.assertIn('OpenJK Core {key} source lock does not match', downloader)
        self.assertIn('JK2MV_SOURCE_LOCK="openjk-runtime/src/main/assets/openjk/jk2mv-source-lock.json"', workflow)
        self.assertIn('"$JK2MV_MENU_ASSET" "$JK2MV_SOURCE_LOCK"', workflow)

    def test_jk2mv_menu_pk3_is_hash_attested_before_private_profile_staging(self):
        gate = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkActivity.java').read_text()
        native = (ROOT / 'scripts/verify_openjk_native.sh').read_text()
        apk = (ROOT / 'scripts/verify_openjk_apk.sh').read_text()
        host = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkSdlActivity.java').read_text()
        self.assertIn('stageJk2MvAssets(getIntent())', gate)
        self.assertIn('expectedJk2MvAssetsSha256()', gate)
        self.assertIn('sha256File(destination)', gate)
        self.assertIn('jk2mvAssetsSha256', gate)
        self.assertIn('"assetsmv.pk3"', gate)
        self.assertIn('jk2mvAssetsStagedFileName', gate)
        self.assertIn('jk2mvAssetsStagedFileName', native)
        self.assertIn('jk2mvAssetsStagedFileName', apk)
        self.assertIn('jk2mvAssetsBuilt', native)
        self.assertIn('jk2mvAssetsSha256', native)
        self.assertIn('jk2mvAssetsSize', native)
        self.assertIn('jk2mvAssetsSha256', apk)
        self.assertIn('GLOBAL DEFAULT vmMain and dllEntry exports', native)
        self.assertIn("'libjk2mvmenu_arm64.so'", native)
        self.assertIn('GLOBAL DEFAULT SDL_main entry point', native)
        self.assertIn('--dyn-syms --wide', native)
        self.assertIn('OAGIN_NDK_READELF', native)
        self.assertIn('libjk2mpgame_arm64.so libcgame_arm64.so libui_arm64.so libjk2mvmenu_arm64.so', native)
        self.assertIn('final String assetName = "oagin-jk2mv-assetsmv-7d6014-4c7c46.pk3";', gate)
        self.assertIn('final String assetPath = "jk2mv/base/" + assetName;', gate)
        self.assertIn('getAssets().open(assetPath)', gate)
        self.assertIn('"jk2mvmp"', host)
        status = (ROOT / 'app/src/main/java/com/oagin/app/engine/openjk/OpenJkRuntimeStatus.java').read_text()
        self.assertIn('verifyJk2MvAssets(context, manifest)', status)
        self.assertIn('openjk/jk2mv-source-lock.json', status)
        self.assertIn('assets/jk2mv/base/', status)

    def test_jk2mv_legacy_package_refresh_preserves_different_user_pk3_files(self):
        gate = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkActivity.java').read_text()
        helper = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/Jk2MvPk3Content.java').read_text()
        junit = (ROOT / 'app/src/test/java/com/oagin/app/engine/openjk/OpenJkJk2MvAssetCompatibilityTest.java').read_text()
        workflow = (ROOT / '.github/workflows/android-arm64-package-verified.yml').read_text()

        self.assertIn(':app:testDebugUnitTest', workflow)
        self.assertIn('Jk2MvPk3Content.hasSamePayload(destination, temporary)', gate)
        self.assertIn('android.system.Os.rename(temporary.getAbsolutePath(), destination.getAbsolutePath())', gate)
        self.assertIn('OPENJK_JK2MV_ASSETS_REFRESHED', gate)
        self.assertIn('OPENJK_JK2MV_ASSETS_CONFLICT', gate)
        self.assertIn('action=preserved-existing-file', gate)
        self.assertIn('MAX_UNCOMPRESSED_BYTES', helper)
        self.assertIn('duplicate case-insensitive entry paths', helper)
        self.assertIn('hasSamePayload', junit)
        self.assertIn('different file contents', junit)

    def test_runtime_module_is_included_and_activity_is_private(self):
        settings = (ROOT / 'settings.gradle').read_text()
        self.assertIn("':openjk-runtime'", settings)
        manifest = (ROOT / 'openjk-runtime/src/main/AndroidManifest.xml').read_text()
        self.assertIn('com.oagin.openjk.OpenJkActivity', manifest)
        self.assertIn('com.oagin.openjk.OpenJkSdlActivity', manifest)
        self.assertIn('android:exported="false"', manifest)
        self.assertIn('android:process=":openjk"', manifest)
        gate = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkActivity.java').read_text()
        host = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkSdlActivity.java').read_text()
        self.assertIn('validate(getIntent())', gate)
        self.assertLess(gate.index('validate(getIntent())'), gate.index('startActivity(nativeHost)'))
        self.assertIn('extends SDLActivity', host)

    def test_openjk_launch_gate_and_sdl_host_emit_diagnostic_startup_markers(self):
        gate = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkActivity.java').read_text()
        host = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkSdlActivity.java').read_text()
        self.assertIn('OAgin.OpenJK', gate)
        self.assertIn('Launch gate received gameId=', gate)
        self.assertIn('Validated request forwarded to OpenJkSdlActivity', gate)
        self.assertIn('Could not start OpenJkSdlActivity', gate)
        self.assertIn('SDL Activity onCreate entered', host)
        self.assertIn('brokenLibraries=', host)
        self.assertIn('SDL main object resolution:', host)
        self.assertIn('SDL Activity resumed;', host)


    def test_openjk_sdl_stops_after_native_library_load_failure_before_jni_calls(self):
        host = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkSdlActivity.java').read_text()
        sdl = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/sdl/SDLActivity.java').read_text()
        failure = host.index('if (mBrokenLibraries)')
        error_event = host.index('OPENJK_SDL_LIBRARY_LOAD_FAILED', failure)
        abort_return = host.index('return;', error_event)
        jni_setup = host.index('SDLActivity.nativeSetenv("OAGIN_OPENJK_NATIVE_LIB_DIR"')
        self.assertLess(failure, error_event)
        self.assertLess(error_event, abort_return)
        self.assertLess(abort_return, jni_setup)
        self.assertIn('mBrokenLibrariesError = errorMsgBrokenLib', sdl)
        self.assertIn('OPENJK_SDL_NATIVE_LIBRARY_LOAD_ERROR', sdl)

    def test_openjk_isolated_process_writes_startup_and_native_main_events_to_oagin_log(self):
        diagnostics = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkDiagnostics.java').read_text()
        host = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkSdlActivity.java').read_text()
        sdl = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/sdl/SDLActivity.java').read_text()
        self.assertIn('OPENJK_GATE_ENTER', (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkActivity.java').read_text())
        self.assertIn('OPENJK_SDL_CREATE_BEGIN', host)
        self.assertIn('OPENJK_NATIVE_MAIN_ENTER', sdl)
        self.assertIn('OPENJK_NATIVE_MAIN_RETURN', sdl)
        self.assertIn('Environment.isExternalStorageManager()', diagnostics)
        self.assertIn('new File(context.getFilesDir(), "oagin")', diagnostics)
        self.assertIn('"oagin.log"', diagnostics)

    def test_openjk_sdl_oncreate_linkage_errors_are_captured(self):
        host = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkSdlActivity.java').read_text()
        self.assertIn('catch (RuntimeException | LinkageError failure)', host)
        self.assertIn('OPENJK_SDL_CREATE_EXCEPTION', host)
        self.assertIn('OPENJK_ENVIRONMENT_SETUP_EXCEPTION', host)
        self.assertIn('showStartupDiagnostic', host)
        env_failure = host.index('OPENJK_ENVIRONMENT_SETUP_EXCEPTION')
        env_return = host.index('return;', env_failure)
        touch_overlay = host.index('new OpenJkTouchControls(this)')
        self.assertLess(env_failure, env_return)
        self.assertLess(env_return, touch_overlay)

    def test_runtime_is_fail_closed_until_native_port_is_attested(self):
        manifest = json.loads((ROOT / 'openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json').read_text())
        self.assertFalse(manifest['nativeBuildCompleted'])
        self.assertFalse(manifest['native16kAligned'])
        self.assertTrue(manifest['androidActivityImported'])
        self.assertFalse(manifest['androidSdlHostVerified'])
        self.assertFalse(manifest['commercialGameDataBundled'])
        self.assertEqual(manifest['nativeLibrariesPackaged'], [])
        self.assertEqual(manifest['nativeLibrarySha256'], {})

    def test_launch_contract_has_separate_single_player_variants_and_disables_mods(self):
        spec = (ROOT / 'app/src/main/java/com/oagin/app/engine/openjk/OpenJkRuntimeSpec.java').read_text()
        plan = (ROOT / 'app/src/main/java/com/oagin/app/engine/openjk/OpenJkLaunchPlan.java').read_text()
        self.assertIn('"jko"', spec)
        self.assertIn('"jka"', spec)
        self.assertIn('"jk2-sp"', spec)
        self.assertIn('"jka-sp"', spec)
        self.assertIn('"jka-mp"', spec)
        self.assertIn('archive mods are disabled', plan)
        self.assertIn('validatePk3(assets0)', plan)

    def test_openjk_game_data_stager_preserves_the_complete_detected_parent_tree(self):
        main = (ROOT / 'app/src/main/java/com/oagin/app/MainActivity.java').read_text()
        helper = (ROOT / 'app/src/main/java/com/oagin/app/engine/openjk/OpenJkGameDataStager.java').read_text()
        java_test = (ROOT / 'app/src/test/java/com/oagin/app/engine/openjk/OpenJkGameDataStagerTest.java').read_text()
        self.assertIn('OpenJkGameDataStager.selectFiles(sourcePath, sourceFiles)', main)
        self.assertIn('DESTINATION_ROOT = "game-incoming/base/"', helper)
        self.assertIn('startsWithIgnoreCase(candidatePath, sourcePrefix)', helper)
        self.assertIn('Textures/Custom/extra.pk3', java_test)
        self.assertIn('Custom Jedi Install/Jedi Academy/GameData/base/assets0.pk3', java_test)
        self.assertIn('directly inside the game\'s base/', helper)
        self.assertNotIn('clearStagingSubdirectory', main[main.index('private void launchOpenJkProfile'):main.index('private static String xashGameDirectoryName')])
        self.assertIn('OpenJkProfileDataStore.resolve(session)', main)

    def test_jedi_private_base_is_created_once_and_reused_without_clearing(self):
        main = (ROOT / 'app/src/main/java/com/oagin/app/MainActivity.java').read_text()
        store = (ROOT / 'app/src/main/java/com/oagin/app/engine/openjk/OpenJkProfileDataStore.java').read_text()
        launch_method = main[main.index('private void launchOpenJkProfile'):main.index('private static String xashGameDirectoryName')]
        self.assertIn('if (layout.baseDirectoryExisted)', launch_method)
        self.assertIn('FileStager.stageEntries(this, stageEntries, session', launch_method)
        self.assertIn('OpenJkProfileDataStore.removeEmptyCreatedDirectories(layout)', launch_method)
        self.assertNotIn('clearStagingSubdirectory', launch_method)
        self.assertIn('new File(root, "base")', store)
        self.assertIn('baseDirectoryExisted', store)
        self.assertIn('if (!base.exists() && !base.mkdirs())', store)
        self.assertIn('if (!layout.baseDirectoryExisted && base.isDirectory())', store)
        self.assertIn('if (!layout.gameRootDirectoryExisted && root.isDirectory())', store)

    def test_native_verifier_rejects_unpinned_zip_and_clears_success_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            project = tmp / 'project'
            (project / 'openjk-runtime/src/main/assets/openjk').mkdir(parents=True)
            (project / 'scripts').mkdir()
            manifest = {
                'schemaVersion': 1, 'nativeBuildCompleted': True, 'native16kAligned': True,
                'nativeBuildAbi': 'arm64-v8a', 'nativeLibrariesExpected': ['libopenjk_android.so'],
                'nativeLibrariesPackaged': ['libopenjk_android.so'], 'nativeLibrarySha256': {'libopenjk_android.so': 'a' * 64}
            }
            manifest_path = project / 'openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json'
            manifest_path.write_text(json.dumps(manifest))
            script = project / 'scripts/verify_openjk_native.sh'
            script.write_bytes((ROOT / 'scripts/verify_openjk_native.sh').read_bytes())
            env = dict(os.environ)
            env.pop('OPENJK_SOURCE_DIR', None)
            result = subprocess.run(['bash', str(script)], cwd=project, env=env, text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            after = json.loads(manifest_path.read_text())
            self.assertFalse(after['nativeBuildCompleted'])
            self.assertFalse(after['native16kAligned'])
            self.assertEqual(after['nativeLibrariesPackaged'], [])

    def test_native_build_contract_contains_both_game_variants_and_gl4es_resolver(self):
        source = ROOT / 'openjk-runtime/src/main/jni/OpenJK'
        root_cmake = (source / 'CMakeLists.txt').read_text()
        engine_cmake = (source / 'code/CMakeLists.txt').read_text()
        renderer_cmake = (source / 'code/rd-vanilla/CMakeLists.txt').read_text()
        sys_main = (source / 'shared/sys/sys_main.cpp').read_text()
        window = (source / 'shared/sdl/sdl_window.cpp').read_text()
        self.assertIn('set(BuildJK2SPEngine ON CACHE BOOL "" FORCE)', root_cmake)
        self.assertIn('set(BuildSPEngine ON CACHE BOOL "" FORCE)', root_cmake)
        self.assertIn('set(SPEngine "openjk_sp")', root_cmake)
        self.assertIn('set(JK2SPEngine "openjo_sp")', root_cmake)
        self.assertIn('set(BuildMPEngine ON CACHE BOOL "" FORCE)', root_cmake)
        self.assertIn('set(MPEngine "openjk_mp")', root_cmake)
        mp_cmake = (source / 'codemp/CMakeLists.txt').read_text()
        mp_renderer = (source / 'codemp/rd-vanilla/CMakeLists.txt').read_text()
        mp_client = (source / 'codemp/client/cl_main.cpp').read_text()
        self.assertIn('add_library(${MPEngine} SHARED ${MPEngineFiles})', mp_cmake)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_MP_ENGINE_LINK', mp_cmake)
        self.assertIn('OAGIN_GL4ES_SOURCE_DIR', mp_renderer)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_MP_RENDERER_LOAD', mp_client)
        self.assertIn('add_library(${ProjectName} SHARED ${SPEngineFiles})', engine_cmake)
        self.assertIn('OAGIN_GL4ES_SOURCE_DIR', renderer_cmake)
        self.assertIn('Sys_LoadAndroidNativeLibrary', sys_main)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_GL4ES_PROC_RESOLVER', window)
        self.assertIn('OAGIN_ANDROID_GL4ES_PRIVATE_LIBRARY_FIRST', window)
        self.assertIn('OAGIN_ANDROID_GL4ES_EXTENSION_PROC_ADDRESS', window)
        self.assertIn('OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK',
                      (source / 'code/rd-vanilla/tr_init.cpp').read_text())
        self.assertIn('OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK',
                      (source / 'codemp/rd-vanilla/tr_init.cpp').read_text())
        loader = sys_main[sys_main.index('void *Sys_LoadDll( const char *name'):sys_main.index('#if defined(MACOS_X) && !defined(_JK2EXE)')]
        self.assertLess(loader.index('COM_CompareExtension( name, ".pk3" )'),
                        loader.index('OAGIN_ANDROID_NATIVE_PORT_LIBRARY_CALL'))

    def test_gl4es_resolver_uses_private_library_and_gl4es_extension_lookup_first(self):
        source = ROOT / 'openjk-runtime/src/main/jni/OpenJK/shared/sdl/sdl_window.cpp'
        text = source.read_text()
        private_load = text.index('dlopen(gl4esPath, RTLD_NOW | RTLD_LOCAL)')
        global_fallback = text.index('dlopen("libGL.so", RTLD_NOW | RTLD_LOCAL)')
        extension_lookup = text.index('gl4es_GetProcAddress')
        self.assertLess(private_load, global_fallback)
        self.assertIn('OAGIN_ANDROID_GL4ES_PRIVATE_LIBRARY_FIRST', text)
        self.assertIn('OAGIN_ANDROID_GL4ES_EXTENSION_PROC_ADDRESS', text)
        self.assertIn('gl4esGetProcAddress(proc)', text)
        self.assertLess(extension_lookup, text.index('void *symbol = dlsym(gl4esHandle, proc)'))

    def test_dedicated_jk2mv_uses_private_gl4es_resolver_and_optional_array_fallback(self):
        patcher = (ROOT / 'tools/patch_jk2mv_android.py').read_text()
        verifier = (ROOT / 'scripts/verify_openjk_native.sh').read_text()

        self.assertIn('renderer = root / "src/renderer/tr_init.cpp"', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_GL4ES_DLSYM_INCLUDE', patcher)
        self.assertIn('/* OAGIN_ANDROID_NATIVE_PORT_GL4ES_DLSYM_INCLUDE */', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_GL4ES_PROC_RESOLVER', patcher)
        self.assertIn('OAGIN_ANDROID_GL4ES_PRIVATE_LIBRARY_FIRST', patcher)
        self.assertIn('OAGIN_ANDROID_GL4ES_EXTENSION_PROC_ADDRESS', patcher)
        self.assertLess(patcher.index('gl4esGetProcAddress(proc)'),
                        patcher.index('void *symbol = dlsym(gl4esHandle, proc)'))
        self.assertIn('OAGIN_OPENJK_NATIVE_LIB_DIR', patcher)
        self.assertIn('dlopen(gl4esPath, RTLD_NOW | RTLD_LOCAL)', patcher)

        self.assertIn('once(window,', patcher)
        self.assertIn('once(renderer,', patcher)
        self.assertIn('once(shader_init,', patcher)
        self.assertIn('OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK', patcher)
        self.assertIn('capability-gated nonfatal glow shaders', patcher)
        self.assertIn('using legacy vertex submission', patcher)
        self.assertIn('#if defined(__ANDROID__)', patcher)
        self.assertIn('Com_Error(ERR_FATAL, "bad getprocaddress");', patcher)

        self.assertIn("jk2mv_source / 'src/sdl/sdl_window.cpp':", verifier)
        self.assertIn("jk2mv_source / 'src/renderer/tr_init.cpp':", verifier)
        self.assertIn("'OAGIN_ANDROID_NATIVE_PORT_GL4ES_PROC_RESOLVER'", verifier)
        self.assertIn("'OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK'", verifier)

    def test_jk2mv_optional_glow_programs_are_capability_gated_and_nonfatal_on_android(self):
        patcher = (ROOT / 'tools/patch_jk2mv_android.py').read_text()
        verifier = (ROOT / 'scripts/verify_openjk_native.sh').read_text()

        self.assertIn('shader_init = root / "src/renderer/tr_shader.cpp"', patcher)
        self.assertIn('extern bool g_bDynamicGlowSupported;', patcher)
        self.assertIn('if ( g_bDynamicGlowSupported && qglGenProgramsARB )', patcher)
        self.assertIn('if ( g_bDynamicGlowSupported && qglCombinerParameteriNV )', patcher)
        self.assertIn('else if ( g_bDynamicGlowSupported && qglGenProgramsARB )', patcher)
        self.assertIn('OAGIN_JK2MV_GLOW_SHADER_SKIP reason=required-renderer-extensions-unavailable', patcher)
        self.assertIn('OAGIN_JK2MV_GLOW_SHADER_FALLBACK stage=vertex-program errorPosition=%d', patcher)
        self.assertIn('OAGIN_JK2MV_GLOW_SHADER_FALLBACK stage=fragment-program errorPosition=%d', patcher)
        self.assertIn('g_bDynamicGlowSupported = false;', patcher)
        self.assertIn('ri.Cvar_Set("r_DynamicGlow", "0");', patcher)
        self.assertIn('OAGIN_JK2MV_SHADER_INIT: internal-complete', patcher)
        self.assertIn("jk2mv_source / 'src/renderer/tr_shader.cpp':", verifier)
        self.assertIn("'OAGIN_JK2MV_GLOW_VERTEX_PROGRAM_FAILSAFE'", verifier)
        self.assertIn("'OAGIN_JK2MV_GLOW_FRAGMENT_PROGRAM_FAILSAFE'", verifier)

    def test_dedicated_jk2mv_native_console_and_signal_diagnostics_reach_oagin_log(self):
        patcher = (ROOT / 'tools/patch_jk2mv_android.py').read_text()
        verifier = (ROOT / 'scripts/verify_openjk_native.sh').read_text()
        host = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkSdlActivity.java').read_text()
        diagnostics = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkDiagnostics.java').read_text()
        surface = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/sdl/SDLSurface.java').read_text()
        sdl = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/sdl/SDLActivity.java').read_text()

        self.assertIn('OAGIN_ANDROID_NATIVE_STARTUP_LOGGING', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_LOG_HELPERS', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_LOG_HELPERS', verifier)
        self.assertIn('OAGIN_ANDROID_NATIVE_CONSOLE_LOG', patcher)
        self.assertIn('Oagin_AndroidNativeLogConsole(msg)', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_SIGNAL_DIAGNOSTICS_BEGIN', patcher)
        self.assertIn('Oagin_AndroidNativeLogSignal(sig, info ? info->si_addr : NULL)', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_SIGNAL_DIAGNOSTICS_END', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_LOG_INIT', patcher)
        self.assertIn('/* OAGIN_ANDROID_NATIVE_LOG_PHASE_CONSOLE */', patcher)
        self.assertIn('/* OAGIN_ANDROID_NATIVE_LOG_PHASE_COMMON */', patcher)
        self.assertIn('/* OAGIN_ANDROID_NATIVE_SIGNAL_DIAGNOSTICS_BEGIN */', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_SIGNAL_DIAGNOSTICS_BEGIN', verifier)
        self.assertIn('OAGIN_ANDROID_NATIVE_CONSOLE_LOG', verifier)
        self.assertIn('OAGIN_OPENJK_NATIVE_LOG_FILE', host)
        self.assertIn('nativeLogFilePath(this)', host)
        self.assertIn('public static String nativeLogFilePath(Context context)', diagnostics)
        self.assertIn('OPENJK_SDL_SURFACE_READY', surface)
        self.assertIn('OPENJK_NATIVE_MAIN_ENTER', sdl)

    def test_android_optional_compiled_vertex_arrays_fall_back_without_fatal_error(self):
        for relative in (
            'openjk-runtime/src/main/jni/OpenJK/code/rd-vanilla/tr_init.cpp',
            'openjk-runtime/src/main/jni/OpenJK/codemp/rd-vanilla/tr_init.cpp',
        ):
            source = (ROOT / relative).read_text()
            self.assertIn('OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK', source)
            self.assertIn('#if defined(__ANDROID__)', source)
            self.assertIn('qglLockArraysEXT = NULL;', source)
            self.assertIn('qglUnlockArraysEXT = NULL;', source)
            self.assertIn('using legacy vertex submission', source)
            self.assertIn('Com_Error (ERR_FATAL, "bad getprocaddress");', source)
            self.assertIn('if ( qglLockArraysEXT )', source)

    def test_gl4es_exports_compiled_vertex_array_proc_lookup_aliases(self):
        gl4es = ROOT / 'openjk-runtime/src/main/jni/gl4es'
        getter = (gl4es / 'src/gl/getter.c').read_text()
        lookup = (gl4es / 'src/gl/gl_lookup.c').read_text()
        implementation = (gl4es / 'src/gl/gl4es.c').read_text()
        self.assertIn('GL_EXT_compiled_vertex_array ', getter)
        self.assertIn('_EXT(glLockArrays);', lookup)
        self.assertIn('_EXT(glUnlockArrays);', lookup)
        self.assertIn('AliasExport(void,glLockArrays,EXT,', implementation)
        self.assertIn('AliasExport(void,glUnlockArrays,EXT,', implementation)

    def test_android_openjk_renderer_uses_actual_sdl_surface_view_dimensions(self):
        source_root = ROOT / 'openjk-runtime/src/main/jni'
        window = (source_root / 'OpenJK/shared/sdl/sdl_window.cpp').read_text()
        android_window = (source_root / 'SDL2/src/video/android/SDL_androidwindow.c').read_text()

        # SDL's Android backend substitutes the requested video mode with the
        # actual SurfaceView dimensions before the native OpenJK host queries it.
        self.assertIn('window->w = Android_SurfaceWidth;', android_window)
        self.assertIn('window->h = Android_SurfaceHeight;', android_window)

        helper_start = window.index('static qboolean OAGIN_SyncAndroidRendererResolution')
        helper_end = window.index('static rserr_t GLimp_SetMode', helper_start)
        helper_text = window[helper_start:helper_end]
        self.assertIn('SDL_GetWindowSize(window, &surfaceWidth, &surfaceHeight);', helper_text)
        self.assertIn('glConfig->vidWidth = surfaceWidth;', helper_text)
        self.assertIn('glConfig->vidHeight = surfaceHeight;', helper_text)
        self.assertIn('surfaceWidth <= 0 || surfaceHeight <= 0', helper_text)

        # Both SDL window-creation paths synchronize the viewport, and the GL
        # path does it before fullscreen display-mode setup and EGL context creation.
        first_create = window.index('if( ( screen = SDL_CreateWindow( windowTitle, x, y')
        first_sync = window.index('if (!OAGIN_SyncAndroidRendererResolution(screen, glConfig))', first_create)
        fullscreen_setup = window.index('if( fullscreen )', first_sync)
        context_create = window.index('SDL_GL_CreateContext( screen )', first_sync)
        self.assertLess(first_create, first_sync)
        self.assertLess(first_sync, fullscreen_setup)
        self.assertLess(first_sync, context_create)
        self.assertEqual(window.count('if (!OAGIN_SyncAndroidRendererResolution(screen, glConfig))'), 2)

    def test_pinned_source_identity_replaces_unknown_git_tag_for_archive_builds(self):
        root_cmake = (ROOT / 'openjk-runtime/src/main/jni/OpenJK/CMakeLists.txt').read_text()
        gradle = (ROOT / 'openjk-runtime/build.gradle').read_text()
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_SOURCE_IDENTITY', root_cmake)
        self.assertIn('OAGIN_OPENJK_SOURCE_REVISION', root_cmake)
        self.assertIn('ERROR_QUIET)', root_cmake)
        self.assertIn("new JsonSlurper().parse(file('src/main/assets/openjk/oagin-openjk-runtime.json'))", gradle)
        self.assertIn('archive-${rawSourceRevision.substring', gradle)
        self.assertIn('"-DOAGIN_OPENJK_SOURCE_REVISION=${sourceRevisionLabel}"', gradle)
        verifier = (ROOT / 'scripts/verify_openjk_cmake_configure.sh').read_text()
        self.assertIn('EXPECTED_GIT_TAG="$(git -C "$SOURCE" describe --tag 2>/dev/null)"', verifier)
        self.assertIn('EXPECTED_GIT_TAG="archive-f68fcd6815f4"', verifier)
        self.assertIn('matches the Git tag or pinned archive fallback', verifier)

    def test_native_build_script_fails_closed_and_verifies_before_apk(self):
        script = (ROOT / 'scripts/build_openjk_android.sh').read_text()
        self.assertIn('Pinned Android NDK $NDK_VERSION_REQUIRED was not found', script)
        self.assertIn('externalNativeBuildDebug', script)
        self.assertIn('verify_openjk_cmake_configure.sh', script)
        self.assertIn('libopenjk_mp.so', script)
        self.assertIn('libjk2mvmp.so', script)
        self.assertIn('JK2MV_SOURCE_DIR=', script)
        self.assertIn('JK2MV_ASSET_PATH=', script)
        self.assertIn('oagin-jk2mv-runtime/base/assetsmv.pk3', script)
        workflow = (ROOT / '.github/workflows/android-arm64-per-engine.yml').read_text()
        self.assertIn('openjk-runtime/src/main/assets/jk2mv/base/oagin-jk2mv-assetsmv-7d6014-4c7c46.pk3', workflow)
        self.assertIn('JNI_DIR=', script)
        self.assertIn('verify_openjk_native.sh', script)
        self.assertIn('assembleDebug', script)
        self.assertIn('verify_openjk_apk.sh', script)
        self.assertLess(script.index('verify_openjk_native.sh'), script.index('assembleDebug'))

    def test_runtime_native_inventory_is_complete_and_not_attested_early(self):
        manifest = json.loads((ROOT / 'openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json').read_text())
        expected = {
            'libOJK2.so', 'libGL.so', 'libjagame.so', 'librdsp-vanilla.so', 'libopenjk_sp.so',
            'libjospgame.so', 'librdjosp-vanilla.so', 'libopenjo_sp.so',
            'libjampgame.so', 'libcgame.so', 'libui.so', 'librd-vanilla.so', 'libopenjk_mp.so',
            'libjk2mpgame_arm64.so', 'libcgame_arm64.so', 'libui_arm64.so',
            'libjk2mvmenu_arm64.so', 'libjk2mvmp.so', 'libc++_shared.so'
        }
        spec = (ROOT / 'app/src/main/java/com/oagin/app/engine/openjk/OpenJkRuntimeSpec.java').read_text()
        for library in expected:
            self.assertIn('"' + library + '"', spec)
        self.assertEqual(set(manifest['nativeLibrariesExpected']), expected)
        self.assertTrue(manifest['androidActivityImported'])
        self.assertFalse(manifest['androidSdlHostVerified'])
        if os.environ.get('OAGIN_REQUIRE_OPENJK_NATIVE') == '1':
            self.assertTrue(manifest['nativeBuildCompleted'])
            self.assertTrue(manifest['native16kAligned'])
            self.assertEqual(set(manifest['nativeLibrariesPackaged']), expected)
        else:
            self.assertFalse(manifest['nativeBuildCompleted'])
            self.assertFalse(manifest['native16kAligned'])
            self.assertEqual(manifest['nativeLibrariesPackaged'], [])


    def test_gradle_picks_attested_openjk_sdl_and_gl4es_libraries_when_cmake_emits_same_sonames(self):
        gradle = (ROOT / 'openjk-runtime/build.gradle').read_text()
        manifest = json.loads((ROOT / 'openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json').read_text())
        self.assertIn("pickFirsts += openJkManifest.nativeLibrariesExpected.collect", gradle)
        self.assertIn("name -> \"**/${name}\"", gradle)
        self.assertEqual(len(manifest['nativeLibrariesExpected']), len(set(manifest['nativeLibrariesExpected'])))
        self.assertIn('provenance-verified JNI bundle', gradle)
        if manifest.get('nativeBuildCompleted'):
            for library in manifest['nativeLibrariesExpected']:
                with self.subTest(library=library):
                    binary = ROOT / 'openjk-runtime/src/main/jniLibs/arm64-v8a' / library
                    self.assertIn(library, manifest['nativeLibrariesExpected'])
                    self.assertEqual(
                        hashlib.sha256(binary.read_bytes()).hexdigest(),
                        manifest['nativeLibrarySha256'][library],
                    )
        else:
            self.assertEqual(manifest['nativeLibrariesPackaged'], [])
            self.assertEqual(manifest['nativeLibrarySha256'], {})
        verifier = (ROOT / 'scripts/verify_openjk_apk.sh').read_text()
        self.assertIn('hashes[library] != digest', verifier)

    def test_openjk_verified_jni_packaging_mode_skips_cmake_outputs_and_verifies_apk_hashes(self):
        gradle = (ROOT / 'openjk-runtime/build.gradle').read_text()
        workflow = (ROOT / '.github/workflows/android-arm64-package-verified.yml').read_text()
        verifier = (ROOT / 'scripts/verify_openjk_apk.sh').read_text()
        self.assertIn("OAGIN_USE_VERIFIED_OPENJK_JNILIBS", gradle)
        self.assertIn("task.enabled = false", gradle)
        self.assertIn("task.name.startsWith('configureCMake')", gradle)
        self.assertIn("task.name.startsWith('buildCMake')", gradle)
        self.assertIn("-POAGIN_USE_VERIFIED_OPENJK_JNILIBS=true", workflow)
        self.assertIn("for library in expected", verifier)
        self.assertIn("hashes[library] != digest", verifier)

    def test_openjk_developer_cmake_build_keeps_strict_cxx_runtime_identity_gate(self):
        gradle = (ROOT / 'openjk-runtime/build.gradle').read_text()
        workflow = (ROOT / '.github/workflows/android-arm64-package-verified.yml').read_text()
        aggregate = (ROOT / '.github/workflows/android-arm64-per-engine.yml').read_text()
        self.assertIn("def verifyOpenJkCxxRuntimeIdentity", gradle)
        self.assertIn('include "**/obj/arm64-v8a/${name}"', gradle)
        self.assertIn("builtHash != attestedHash", gradle)
        self.assertIn("tasks.matching { it.name == 'mergeDebugNativeLibs' }.configureEach", gradle)
        self.assertNotIn("expected.each { String name ->", gradle)
        self.assertIn("'ndk;28.2.13676358'", workflow)
        self.assertIn("NDK=\"$ANDROID_SDK_ROOT/ndk/28.2.13676358\"", workflow)
        self.assertIn("'ndk;28.2.13676358'", aggregate)
        self.assertIn("NDK=\"$ANDROID_SDK_ROOT/ndk/28.2.13676358\"", aggregate)
        self.assertNotIn("ndk;29.0.14206865", workflow)
        self.assertNotIn("ndk;29.0.14206865", aggregate)

    def test_native_dependency_bootstrap_preserves_gl4es_commit_lock(self):
        script = (ROOT / 'scripts/bootstrap_openjk_android_dependencies.sh').read_text()
        self.assertIn('LOCKED_GL4ES_COMMIT', script)
        self.assertIn('git clone --filter=blob:none --no-checkout', script)
        self.assertLess(script.index('native-dependencies.json is invalid or incomplete'), script.index('curl --fail --location'))
        self.assertIn('checked-out GL4ES commit differs', script)
        self.assertIn('git -C "$GL4ES_DIR" checkout --detach "$LOCKED_GL4ES_COMMIT"', script)


    def test_sdl_host_preloads_the_correct_engine_and_dynamic_modules_per_game(self):
        host = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkSdlActivity.java').read_text()
        spec = (ROOT / 'app/src/main/java/com/oagin/app/engine/openjk/OpenJkRuntimeSpec.java').read_text()
        self.assertIn('String[] libraries = {"OJK2", "GL", "jospgame", "rdjosp-vanilla", "openjo_sp"};', host)
        self.assertIn('String[] libraries = {"OJK2", "GL", "jagame", "rdsp-vanilla", "openjk_sp"};', host)
        self.assertIn('String[] libraries = {"OJK2", "GL", "jampgame", "cgame", "ui", "rd-vanilla", "openjk_mp"};', host)
        self.assertIn('"jk2mpgame_arm64"', host)
        self.assertIn('"cgame_arm64"', host)
        self.assertIn('"ui_arm64"', host)
        self.assertIn('"jk2mvmenu_arm64"', host)
        self.assertIn('"jk2mvmp"', host)
        self.assertIn('Selected dedicated JK2MV Jedi Outcast multiplayer library set:', host)
        self.assertIn('Selected Jedi Outcast single-player library set:', host)
        self.assertIn('Selected Jedi Academy single-player library set:', host)
        self.assertIn('Selected Jedi Academy multiplayer library set:', host)
        self.assertIn('System.mapLibraryName(libraries[libraries.length - 1])', host)
        for library in ('libOJK2.so', 'libGL.so', 'libjagame.so', 'librdsp-vanilla.so',
                        'libopenjk_sp.so', 'libjospgame.so', 'librdjosp-vanilla.so',
                        'libopenjo_sp.so', 'libjampgame.so', 'libcgame.so', 'libui.so',
                        'librd-vanilla.so', 'libopenjk_mp.so', 'libjk2mpgame_arm64.so', 'libcgame_arm64.so',
                        'libui_arm64.so', 'libjk2mvmenu_arm64.so', 'libjk2mvmp.so', 'libc++_shared.so'):
            self.assertIn('"' + library + '"', spec)

    def test_touch_inputs_are_released_before_sdl_activity_pauses(self):
        controls = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkTouchControls.java').read_text()
        shared = (ROOT / 'oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java').read_text()
        host = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkSdlActivity.java').read_text()
        self.assertIn('extends OaginTouchControlsView', controls)
        self.assertIn('public void releaseAll()', shared)
        self.assertIn('if (touchControls != null) touchControls.releaseAll();', host)
        self.assertLess(host.index('touchControls.releaseAll();'), host.index('super.onPause();'))

    def test_running_single_task_native_session_rejects_engine_replacement(self):
        host = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkSdlActivity.java').read_text()
        manifest = (ROOT / 'openjk-runtime/src/main/AndroidManifest.xml').read_text()
        self.assertIn('android:launchMode="singleTask"', manifest)
        self.assertIn('protected void onNewIntent(Intent intent)', host)
        self.assertIn('Toast.LENGTH_LONG', host)
        self.assertIn('Új játék vagy profil indítása előtt zárd be', host)

    def test_openjk_ui_catcher_disables_relative_capture_and_keeps_menu_motion(self):
        source = (ROOT / 'openjk-runtime/src/main/jni/OpenJK/shared/sdl/sdl_input.cpp').read_text()
        patcher = (ROOT / 'tools/patch_openjk_android.py').read_text()

        # OpenJK fullscreen menus set KEYCATCH_UI; they must release SDL's
        # relative grab and show the cursor instead of treating every frame
        # as gameplay. Menu motion still has to pass through SDL's event pump.
        self.assertIn('OAGIN_ANDROID_MENU_MOUSE_MODE', source)
        self.assertIn('if( Key_GetCatcher( ) & KEYCATCH_UI )', source)
        self.assertIn('OAGIN_ANDROID_MENU_CURSOR_VISIBLE', source)
        self.assertIn('Key_GetCatcher( ) & KEYCATCH_UI )', source)
        self.assertIn('OAGIN_ANDROID_MENU_MOUSE_MOTION', source)
        self.assertIn('if ( mouseActive || ( Key_GetCatcher( ) & KEYCATCH_UI ) )', source)
        self.assertIn('OAGIN_ANDROID_GAMEPLAY_CURSOR_HIDDEN', source)
        self.assertIn('SDL_ShowCursor( 0 );', source)
        self.assertIn('#if defined(__ANDROID__)', source)
        self.assertIn('#if defined(__ANDROID__)', patcher)

        # A clean source import must reapply the same menu-mode patch.
        self.assertIn('shared/sdl/sdl_input.cpp', patcher)
        self.assertIn('OAGIN_ANDROID_MENU_MOUSE_MODE', patcher)
        self.assertIn('OAGIN_ANDROID_MENU_MOUSE_MOTION', patcher)


    def test_touch_fire_and_menu_tap_release_sdl_primary_button_state(self):
        controls = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkTouchControls.java').read_text()
        shared = (ROOT / 'oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java').read_text()
        tracker = (ROOT / 'oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/MouseButtonTracker.java').read_text()
        self.assertIn('extends OaginTouchControlsView', controls)
        self.assertIn('setPointerMouse(pointerId, button.mouseMask, true, x, y)', shared)
        self.assertIn('setPointerMouse(pointerId, button.mouseMask, false, x, y)', shared)
        self.assertIn('private void clickAt(float x, float y)', shared)
        self.assertIn('int clickedState = mouseButtons.getButtonState() | 1;', shared)
        self.assertIn('sink.mouse(clickedState, MotionEvent.ACTION_DOWN', shared)
        self.assertIn('sink.mouse(mouseButtons.getButtonState(), MotionEvent.ACTION_UP', shared)
        self.assertIn('int newlyReleased = buttonState & ~targetState;', tracker)
        self.assertIn('int newlyPressed = targetState & ~buttonState;', tracker)
        self.assertIn('listener.onTransition(currentState, false);', tracker)
        self.assertIn('listener.onTransition(currentState, true);', tracker)
        self.assertIn('boolean relative = gameplayMode;', shared)

    def test_multitouch_key_ownership_prevents_early_key_release(self):
        controls = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkTouchControls.java').read_text()
        shared = (ROOT / 'oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java').read_text()
        self.assertIn('extends OaginTouchControlsView', controls)
        self.assertIn('Map<Integer, Set<Integer>> keyOwners', shared)
        self.assertIn('owners.add(pointerId) && owners.size() == 1', shared)
        self.assertIn('owners.remove(pointerId) && owners.isEmpty()', shared)
        self.assertIn('releasePointerKeys(id);', shared)


    def test_multitouch_fire_and_menu_tap_preserve_active_primary_button(self):
        controls = (ROOT / 'oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java').read_text()
        tracker = (ROOT / 'oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/MouseButtonTracker.java').read_text()
        self.assertIn('private final MouseButtonTracker mouseButtons = new MouseButtonTracker();', controls)
        self.assertNotIn('mouseOwners', controls)
        self.assertIn('int newlyPressed = targetState & ~buttonState;', tracker)
        self.assertIn('int newlyReleased = buttonState & ~targetState;', tracker)
        self.assertIn('if (gameplayMode || (mouseButtons.getButtonState() & 1) != 0) return;', controls)
        self.assertIn('sink.mouse(mouseButtons.getButtonState(), MotionEvent.ACTION_MOVE, absoluteX, absoluteY, false);', controls)
        self.assertIn('mouseButtons.releaseAll(', controls)

    def test_virtual_joystick_has_a_single_pointer_owner(self):
        controls = (ROOT / 'oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java').read_text()
        self.assertIn('private int stickPointerId = -1;', controls)
        self.assertIn('stickPointerId == -1', controls)
        self.assertIn('if (stickPointerId == id) stickPointerId = -1;', controls)
        self.assertIn('sink.movement(0f, 0f);', controls)

    def test_app_gradle_disables_unused_builtin_kotlin_with_agp9_module_dsl(self):
        gradle = (ROOT / 'app/build.gradle').read_text()
        assert_app_version_contract(self, gradle)
        self.assertIn('enableKotlin = false', gradle)
        self.assertIn("id 'com.android.application' version '9.1.1'", (ROOT / 'build.gradle').read_text())
        self.assertIn("ndkVersion '28.2.13676358'", gradle)

    def test_sdl_android_java_and_resource_sources_are_wired_into_gradle(self):
        gradle = (ROOT / 'openjk-runtime/build.gradle').read_text()
        bootstrap = (ROOT / 'scripts/bootstrap_openjk_android_dependencies.sh').read_text()
        self.assertIn("src/main/java", gradle)
        self.assertIn("android-project/app/src/main/res", gradle)
        self.assertIn("import_openjk_sdl_java.py", bootstrap)
        self.assertIn("com.oagin.openjk.sdl", bootstrap)
        self.assertIn("SDL_RES=", bootstrap)
        self.assertIn("SDL2 Android resources are not in the Android source set", bootstrap)
        self.assertIn('patch_openjk_sdl_jni.py', bootstrap)
        self.assertIn('patch_openjk_sdl_diagnostics.py', bootstrap)
        self.assertIn('com_oagin_openjk_sdl', bootstrap)


    def test_openjk_sdl_package_isolated_from_xash_placeholder(self):
        gradle = (ROOT / 'openjk-runtime/build.gradle').read_text()
        activity = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkActivity.java').read_text()
        runtime_spec = (ROOT / 'app/src/main/java/com/oagin/app/engine/openjk/OpenJkRuntimeSpec.java').read_text()
        self.assertIn("namespace 'com.oagin.openjk.sdl'", gradle)
        self.assertNotIn('src/main/jni/SDL2/android-project/app/src/main/java', gradle)
        host = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkSdlActivity.java').read_text()
        self.assertIn('com.oagin.openjk.sdl.SDLActivity', host)
        self.assertIn('com.oagin.openjk.sdl.SDLActivity', runtime_spec)
        self.assertIn('com.oagin.openjk.OpenJkSdlActivity', runtime_spec)
        self.assertTrue((ROOT / 'xash3d-runtime/src/main/java/org/libsdl/app/SDLActivity.java').is_file())


    def test_openjk_sdl_diagnostics_patcher_is_idempotent_on_clean_upstream_activity(self):
        with tempfile.TemporaryDirectory() as tmp:
            activity = pathlib.Path(tmp) / 'SDLActivity.java'
            activity.write_text(
                'package com.oagin.openjk.sdl;\n'
                'import java.util.Hashtable;\n'
                'import java.util.Locale;\n'
                'public class SDLActivity {\n'
                '    public static boolean mBrokenLibraries = true;\n'
                '    protected void onCreate() {\n'
                '        String errorMsgBrokenLib = "";\n'
                '        try {\n'
                '            loadLibraries();\n'
                '            mBrokenLibraries = false; /* success */\n'
                '        } catch(UnsatisfiedLinkError e) {\n'
                '            System.err.println(e.getMessage());\n'
                '            mBrokenLibraries = true;\n'
                '            errorMsgBrokenLib = e.getMessage();\n'
                '        } catch(Exception e) {\n'
                '            System.err.println(e.getMessage());\n'
                '            mBrokenLibraries = true;\n'
                '            errorMsgBrokenLib = e.getMessage();\n'
                '        }\n'
                '        if (!mBrokenLibraries) {\n'
                '            String expected_version = "2.32.10";\n'
                '            String version = nativeGetVersion();\n'
                '            if (!version.equals(expected_version)) {\n'
                '                mBrokenLibraries = true;\n'
                '                errorMsgBrokenLib = "SDL C/Java version mismatch (expected " + expected_version + ", got " + version + ")";\n'
                '            }\n'
                '        }\n'
                '    }\n'
                '}\n'
                'class SDLMain implements Runnable {\n'
                '    public void run() {\n'
                '        String library = "libopenjk_sp.so";\n'
                '        String function = "SDL_main";\n'
                '        String[] arguments = new String[0];\n'
                '        SDLActivity.nativeRunMain(library, function, arguments);\n'
                '    }\n'
                '}\n',
                encoding='utf-8')
            patcher = ROOT / 'tools/patch_openjk_sdl_diagnostics.py'
            for _ in range(2):
                subprocess.run(
                    ['python3', str(patcher), '--activity', str(activity)],
                    check=True, capture_output=True, text=True)
            result = activity.read_text(encoding='utf-8')
            self.assertEqual(result.count('public static String mBrokenLibrariesError'), 1)
            self.assertEqual(result.count('OPENJK_SDL_NATIVE_LIBRARY_LOAD_ERROR'), 1)
            self.assertEqual(result.count('OPENJK_NATIVE_MAIN_ENTER'), 1)
            self.assertIn('mBrokenLibrariesError = errorMsgBrokenLib', result)
            self.assertIn('import com.oagin.openjk.OpenJkDiagnostics;', result)

    def test_clean_openjk_sdl_bootstrap_reapplies_diagnostics_after_import(self):
        bootstrap = (ROOT / 'scripts/bootstrap_openjk_android_dependencies.sh').read_text()
        importer = bootstrap.index('import_openjk_sdl_java.py')
        diagnostics = bootstrap.index('patch_openjk_sdl_diagnostics.py')
        provenance = bootstrap.index('provenance_path.write_text')
        self.assertLess(importer, diagnostics)
        self.assertLess(diagnostics, provenance)
        self.assertIn('patch_openjk_sdl_diagnostics.py', (ROOT / 'tests/test_openjk_integration.py').read_text())

    def test_sdl_java_importer_relocates_package_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            source = tmp / 'sdl-java'
            source.mkdir()
            for i in range(8):
                class_name = 'SDLActivity' if i == 0 else f'SDLFixture{i}'
                body = ('import android.widget.RelativeLayout; public class SDLActivity { '
                        'protected RelativeLayout mLayout; protected android.view.View mSurface; '
                        '    protected static int mLastCursorID; '
                        'public void attach() { mLayout.addView(mSurface); } '
                        'public static native void nativeSetenv(String k, String v); '
                        'public static void onNativeMouse(int b, int a, float x, float y, boolean r) {} '
                        'public static boolean createCustomCursor(int width, int height, int[] colors) {\n'
                        '        ++mLastCursorID;\n        return true;\n    } '
                        'public static void destroyCustomCursor(int cursorID) { } '
                        'public static boolean setCustomCursor(int cursorID) {\n        return true;\n    } '
                        'public static boolean setSystemCursor(int cursorID) {\n        return true;\n    } '
                        'public static boolean setRelativeMouseEnabled(boolean enabled) { '
                        'return SDLActivity.getMotionListener().setRelativeMouseEnabled(enabled); } '
                        'protected String[] getLibraries() { return new String[0]; } }' if i == 0 else f'class {class_name} {{}}')
                (source / f'{class_name}.java').write_text(f'package org.libsdl.app;\n{body}\n', encoding='utf-8')
            destination = tmp / 'output/com/oagin/openjk/sdl'
            importer = ROOT / 'tools/import_openjk_sdl_java.py'
            for _ in range(2):
                subprocess.run(['python3', str(importer), '--source', str(source), '--destination', str(destination)], check=True, capture_output=True, text=True)
            imported = (destination / 'SDLActivity.java').read_text(encoding='utf-8')
            self.assertIn('package com.oagin.openjk.sdl;', imported)
            self.assertNotIn('org.libsdl.app', imported)
            self.assertEqual(len(list(destination.glob('*.java'))), 8)

    def test_sdl_native_jni_registration_is_relocated_with_java_package(self):
        patcher = (ROOT / 'tools/patch_openjk_sdl_jni.py').read_text()
        bootstrap = (ROOT / 'scripts/bootstrap_openjk_android_dependencies.sh').read_text()
        self.assertIn('org_libsdl_app', patcher)
        self.assertIn('com_oagin_openjk_sdl', patcher)
        self.assertIn('HID_DEVICE_MANAGER_JAVA_INTERFACE', patcher)
        self.assertIn('HIDDeviceRegisterCallback', patcher)
        self.assertIn('HIDDeviceReleaseCallback', patcher)
        self.assertIn('patch_openjk_sdl_jni.py', bootstrap)
        self.assertIn("SDL_JAVA_PREFIX com_oagin_openjk_sdl", bootstrap)
        self.assertIn('--source "$SDL_DIR/src/core/android/SDL_android.c"', bootstrap)
        self.assertIn('--source "$SDL_DIR/src/hidapi/android/hid.cpp"', bootstrap)

    def test_openjk_clean_sdl_import_reapplies_the_aspect_ratio_viewport(self):
        bootstrap = (ROOT / 'scripts/bootstrap_openjk_android_dependencies.sh').read_text()
        patcher = (ROOT / 'tools/patch_sdl_aspect_viewport.py').read_text()
        sdl = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/sdl/SDLActivity.java').read_text()
        self.assertIn('patch_sdl_aspect_viewport.py', bootstrap)
        self.assertIn('OaginGameViewport', patcher)
        self.assertIn('new OaginGameViewport(this, mLayout)', sdl)
        self.assertIn('com.oagin.touchcontrols.OaginGameViewport', sdl)

    def test_sdl_jni_patch_updates_core_and_hid_sources_idempotently(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            core = tmp / 'SDL_android.c'
            core.write_text(
                '#define SDL_JAVA_PREFIX                               org_libsdl_app\n'
                'register_methods(env, "org/libsdl/app/SDLActivity", a, 1);\n'
                'register_methods(env, "org/libsdl/app/SDLInputConnection", a, 1);\n'
                'register_methods(env, "org/libsdl/app/SDLAudioManager", a, 1);\n'
                'register_methods(env, "org/libsdl/app/SDLControllerManager", a, 1);\n',
                encoding='utf-8')
            hid = tmp / 'hid.cpp'
            hid.write_text(
                '#define SDL_JAVA_PREFIX                                 org_libsdl_app\n'
                '#define HID_DEVICE_MANAGER_JAVA_INTERFACE(function) CONCAT1(SDL_JAVA_PREFIX, HIDDeviceManager, function)\n'
                'JNIEXPORT void JNICALL HID_DEVICE_MANAGER_JAVA_INTERFACE(HIDDeviceRegisterCallback)(JNIEnv*, jobject);\n'
                'JNIEXPORT void JNICALL HID_DEVICE_MANAGER_JAVA_INTERFACE(HIDDeviceReleaseCallback)(JNIEnv*, jobject);\n',
                encoding='utf-8')
            script = ROOT / 'tools/patch_openjk_sdl_jni.py'
            command = [
                'python3', str(script),
                '--source', str(core),
                '--source', str(hid),
            ]
            for _ in range(2):
                subprocess.run(command, check=True, capture_output=True, text=True)

            core_output = core.read_text(encoding='utf-8')
            core_prefix = next(
                line for line in core_output.splitlines()
                if line.lstrip().startswith('#define SDL_JAVA_PREFIX')
            )
            self.assertEqual(core_prefix.split()[:3],
                             ['#define', 'SDL_JAVA_PREFIX', 'com_oagin_openjk_sdl'])
            self.assertIn('com/oagin/openjk/sdl/SDLActivity', core_output)
            self.assertNotIn('org/libsdl/app', core_output)

            hid_output = hid.read_text(encoding='utf-8')
            hid_prefix = next(
                line for line in hid_output.splitlines()
                if line.lstrip().startswith('#define SDL_JAVA_PREFIX')
            )
            self.assertEqual(hid_prefix.split()[:3],
                             ['#define', 'SDL_JAVA_PREFIX', 'com_oagin_openjk_sdl'])
            self.assertIn('HID_DEVICE_MANAGER_JAVA_INTERFACE(HIDDeviceRegisterCallback)', hid_output)
            self.assertIn('HID_DEVICE_MANAGER_JAVA_INTERFACE(HIDDeviceReleaseCallback)', hid_output)
            self.assertNotIn('org_libsdl_app', hid_output)

            unknown = tmp / 'unknown.c'
            unknown.write_text('/* unknown SDL source */\n', encoding='utf-8')
            result = subprocess.run(
                ['python3', str(script), '--source', str(unknown)],
                capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)

    def test_openjk_apk_verifier_requires_relocated_hid_jni_exports(self):
        verifier = (ROOT / 'scripts/verify_openjk_apk.sh').read_text()
        self.assertIn('Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceRegisterCallback', verifier)
        self.assertIn('Java_com_oagin_openjk_sdl_HIDDeviceManager_HIDDeviceReleaseCallback', verifier)
        self.assertIn('llvm-readelf', verifier)
        self.assertIn('android_ndk_host.sh', verifier)
        self.assertIn('oagin_ndk_init', verifier)
        self.assertIn('Java_org_libsdl_app_HIDDeviceManager_HIDDevice', verifier)

    def test_isolated_engine_workflow_materializes_verified_git_lfs_inputs(self):
        workflow = (ROOT / '.github/workflows/android-arm64-per-engine.yml').read_text()
        self.assertIn('lfs: false', workflow)
        self.assertIn('git lfs fetch origin "$fetch_ref"', workflow)
        self.assertIn('git lfs checkout', workflow)
        self.assertIn('git lfs fsck --objects', workflow)
        self.assertIn('Git LFS pointer files remain instead of materialized objects', workflow)

    def test_sdl_main_library_resolves_with_modern_uncompressed_packaging(self):
        host = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkSdlActivity.java').read_text()
        gradle = (ROOT / 'openjk-runtime/build.gradle').read_text()
        self.assertIn('useLegacyPackaging = false', gradle)
        self.assertIn('getMainSharedObject()', host)
        self.assertIn('System.mapLibraryName(libraries[libraries.length - 1])', host)
        self.assertIn('extracted.isFile() ? extracted.getAbsolutePath() : soname', host)

    def test_clean_source_patcher_applies_module_soname_fallback(self):
        patcher = (ROOT / 'tools/patch_openjk_android.py').read_text()
        engine_source = (ROOT / 'openjk-runtime/src/main/jni/OpenJK/shared/sys/sys_main.cpp').read_text()
        self.assertIn('Sys_LoadLibrary(libraryName)', patcher)
        self.assertIn('Android renderer module SONAME fallback', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_GAME_DLL_SONAME_FALLBACK', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_MP_LEGACY_MODULE_LOAD', patcher)
        self.assertIn('if (!library) library = Sys_LoadLibrary(libraryName);', engine_source)

    def test_android_mp3_decoder_excludes_linux_oss_soundcard_header(self):
        source = (ROOT / 'openjk-runtime/src/main/jni/OpenJK/codemp/mp3code/towave.c').read_text()
        patcher = (ROOT / 'tools/patch_openjk_android.py').read_text()
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_MP3_NO_OSS_HEADER', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_MP3_NO_OSS_HEADER', source)
        self.assertIn('#if !defined(__ANDROID__)\n#include <sys/soundcard.h>\n#endif', source)

    def test_jk2mv_loader_defers_both_original_returns_on_android_idempotently(self):
        patcher_path = ROOT / 'tools/patch_jk2mv_android.py'
        spec = importlib.util.spec_from_file_location('oagin_jk2mv_android_patcher', patcher_path)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        patcher = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(patcher)

        fixture = r'''void *Sys_LoadModuleLibrary(...) {
    if (!mvOverride) {
        Com_DPrintf(" failed: %s\n", dlerror());
            return NULL;
    } else {
        Com_DPrintf(" failed: %s\n", dlerror());
            return NULL;
    }
    dllEntry(...);
}
'''
        patched = patcher.defer_android_module_load_failures(fixture)
        self.assertEqual(2, patched.count('OAGIN_ANDROID_MODULE_LOAD_FAILURE_DEFERRED'))
        lines = patched.splitlines()
        guarded = sum(1 for i in range(len(lines) - 2)
                      if lines[i].strip() == '#if !defined(__ANDROID__)'
                      and lines[i + 1].strip() == 'return NULL; /* OAGIN_ANDROID_MODULE_LOAD_FAILURE_DEFERRED */'
                      and lines[i + 2].strip() == '#endif')
        self.assertEqual(2, guarded)
        self.assertEqual(patched, patcher.defer_android_module_load_failures(patched))
        self.assertEqual(2, sum(1 for line in lines if line.strip().startswith('return NULL;')))

    def test_mp_legacy_vm_loader_resolves_preloaded_android_modules_by_soname(self):
        source = (ROOT / 'openjk-runtime/src/main/jni/OpenJK/shared/sys/sys_main.cpp').read_text()
        start = source.index('void *Sys_LoadLegacyGameDll(')
        end = source.index('void *Sys_LoadSPGameDll(', start)
        body = source[start:end]
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_MP_LEGACY_MODULE_LOAD', body)
        self.assertIn('Com_sprintf(filename, sizeof(filename), "lib%s.so", name);', body)
        self.assertIn('libHandle = Sys_LoadAndroidNativeLibrary(filename);', body)
        self.assertIn('if (!libHandle) libHandle = Sys_LoadLibrary( filename );', body)

    def test_sp_game_loader_has_uncompressed_apk_soname_fallback(self):
        source = (ROOT / 'openjk-runtime/src/main/jni/OpenJK/shared/sys/sys_main.cpp').read_text()
        start = source.index('void *Sys_LoadSPGameDll(')
        end = source.index('void *Sys_LoadGameDll(', start)
        body = source[start:end]
        lookup = body.index('Sys_LoadDllFromPaths(')
        fallback = body.index('OAGIN_ANDROID_NATIVE_PORT_GAME_DLL_SONAME_FALLBACK')
        self.assertIn('Sys_LoadAndroidNativeLibrary(filename)', body)
        self.assertLess(lookup, fallback)
        self.assertLess(fallback, body.index('if ( !libHandle )\n\t\t\treturn NULL;', fallback))

    def test_clean_upstream_zip_patcher_injects_sp_game_soname_fallback_idempotently(self):
        archive = pathlib.Path('/mnt/data/OpenJK-master.zip')
        if not archive.is_file():
            self.skipTest('Uploaded OpenJK archive is not mounted in this environment.')
        required = (
            'CMakeLists.txt', 'code/CMakeLists.txt', 'code/rd-vanilla/CMakeLists.txt',
            'code/game/CMakeLists.txt', 'codeJK2/game/CMakeLists.txt',
            'code/rd-vanilla/tr_init.cpp',
            'shared/sys/sys_main.cpp', 'code/client/cl_main.cpp',
            'code/rd-vanilla/qgl.h', 'shared/sdl/sdl_window.cpp',
            'shared/sdl/sdl_input.cpp',
            'codemp/CMakeLists.txt', 'codemp/client/cl_main.cpp',
            'codemp/rd-vanilla/CMakeLists.txt', 'codemp/rd-vanilla/qgl.h',
            'codemp/rd-vanilla/tr_init.cpp',
            'codemp/game/CMakeLists.txt', 'codemp/cgame/CMakeLists.txt',
            'codemp/ui/CMakeLists.txt', 'codemp/mp3code/towave.c',
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / 'OpenJK-master'
            with zipfile.ZipFile(archive) as source_zip:
                for relative in required:
                    member = 'OpenJK-master/' + relative
                    (root / relative).parent.mkdir(parents=True, exist_ok=True)
                    (root / relative).write_bytes(source_zip.read(member))
            patcher = ROOT / 'tools/patch_openjk_android.py'
            for _ in range(2):
                subprocess.run(['python3', str(patcher), '--source', str(root)],
                               check=True, text=True, capture_output=True)
            source = (root / 'shared/sys/sys_main.cpp').read_text()
            start = source.index('void *Sys_LoadSPGameDll(')
            end = source.index('void *Sys_LoadGameDll(', start)
            body = source[start:end]
            self.assertEqual(body.count('OAGIN_ANDROID_NATIVE_PORT_GAME_DLL_SONAME_FALLBACK'), 1)
            self.assertIn('Sys_LoadAndroidNativeLibrary(filename)', body)
            patched_window = (root / 'shared/sdl/sdl_window.cpp').read_text()
            self.assertIn('OAGIN_ANDROID_GL4ES_PRIVATE_LIBRARY_FIRST', patched_window)
            self.assertIn('OAGIN_ANDROID_GL4ES_EXTENSION_PROC_ADDRESS', patched_window)
            for relative in ('code/rd-vanilla/tr_init.cpp', 'codemp/rd-vanilla/tr_init.cpp'):
                patched_renderer = (root / relative).read_text()
                self.assertIn('OAGIN_ANDROID_GL_EXT_COMPILED_VERTEX_ARRAY_FALLBACK', patched_renderer)
                self.assertIn('using legacy vertex submission', patched_renderer)
            loader = source[source.index('void *Sys_LoadDll( const char *name'):source.index('#if defined(MACOS_X) && !defined(_JK2EXE)')]
            self.assertLess(loader.index('COM_CompareExtension( name, ".pk3" )'),
                            loader.index('OAGIN_ANDROID_NATIVE_PORT_LIBRARY_CALL'))
            cmake = (root / 'CMakeLists.txt').read_text()
            self.assertIn('OAGIN_ANDROID_NATIVE_PORT_SOURCE_IDENTITY', cmake)
            self.assertIn('using pinned OpenJK source identity', cmake)
            sdl_input = (root / 'shared/sdl/sdl_input.cpp').read_text()
            for marker in ('OAGIN_ANDROID_MENU_CURSOR_VISIBLE',
                           'OAGIN_ANDROID_GAMEPLAY_CURSOR_HIDDEN',
                           'OAGIN_ANDROID_MENU_MOUSE_MOTION',
                           'OAGIN_ANDROID_MENU_MOUSE_MODE'):
                self.assertIn(marker, sdl_input)

    def test_gl4es_android_build_disables_gbm_kmsdrm_path(self):
        gradle = (ROOT / 'openjk-runtime/build.gradle').read_text()
        verifier = (ROOT / 'scripts/verify_openjk_cmake_configure.sh').read_text()
        self.assertIn("'-DGBM=OFF'", gradle)
        self.assertNotIn("'-DGBM=ON'", gradle)
        self.assertIn('if((NOT GBM) OR PANDORA)', verifier)
        self.assertIn('Android must not enable the GBM/KMSDRM pkg-config dependency path', verifier)
        self.assertIn('-DGBM=OFF', verifier)

    def test_native_dependency_lock_pins_gl4es_release_and_sdl_hash(self):
        lock = json.loads((ROOT / 'openjk-runtime/src/main/assets/openjk/native-dependencies.json').read_text())
        self.assertEqual(lock['gl4es']['tag'], 'v1.1.6')
        self.assertEqual(lock['gl4es']['commit'], 'c9895df34cd466c23bc60c2bd3db3d87e98fcbe7')
        self.assertEqual(lock['sdl2']['version'], '2.32.10')
        bootstrap = (ROOT / 'scripts/bootstrap_openjk_android_dependencies.sh').read_text()
        self.assertIn('refusing an unpinned GL4ES checkout', bootstrap)
        self.assertIn('checked-out GL4ES commit differs from native-dependencies.json', bootstrap)

    def test_apk_verifier_checks_relocated_sdl_activity_and_both_hosts(self):
        verifier = (ROOT / 'scripts/verify_openjk_apk.sh').read_text()
        self.assertIn("b'Lcom/oagin/openjk/OpenJkActivity;'", verifier)
        self.assertIn("b'Lcom/oagin/openjk/OpenJkSdlActivity;'", verifier)
        self.assertIn("b'Lcom/oagin/openjk/sdl/SDLActivity;'", verifier)
        self.assertNotIn("b'Lorg/libsdl/app/SDLActivity;'", verifier)

    def test_readiness_inspector_checks_sdk_bundled_cmake_version(self):
        inspector = (ROOT / 'scripts/inspect_openjk_android_readiness.py').read_text()
        self.assertIn('def has_android_cmake_3_22', inspector)
        self.assertIn('Path(sdk) / "cmake" / "3.22.1" / "bin" / "cmake"', inspector)
        self.assertIn("Gradle's externalNativeBuild resolves the version from the Android SDK", inspector)
        self.assertIn('has_sdk_platform_36', inspector)
        self.assertIn('has_sdk_build_tools_36', inspector)
        self.assertIn('has_java_17_or_newer', inspector)
        self.assertIn('"cmake_3_22_available": has_android_cmake_3_22(sdk)', inspector)

    def test_native_verifier_requires_the_same_module_soname_fallback(self):
        verifier = (ROOT / 'scripts/verify_openjk_native.sh').read_text()
        self.assertIn("'OAGIN_ANDROID_NATIVE_PORT_MODULE_PREFIX'", verifier)
        self.assertNotIn("'OAGIN_ANDROID_NATIVE_PORT_MENU_PREFIX'", verifier)
        self.assertIn("'if (!library) library = Sys_LoadLibrary(libraryName);'", verifier)
        self.assertIn("'OAGIN_ANDROID_NATIVE_PORT_GAME_DLL_SONAME_FALLBACK'", verifier)
        self.assertIn("'if (!libHandle) libHandle = Sys_LoadAndroidNativeLibrary(filename);'", verifier)
        self.assertIn("'OAGIN_ANDROID_MODULE_LOAD_FAILURE_DEFERRED'", verifier)
        self.assertIn("both JK2MV module-load failure returns must be guarded", verifier)

    def test_android_ndk_version_is_pinned_consistently_across_modules_and_build_script(self):
        required = "28.2.13676358"
        app_gradle = (ROOT / 'app/build.gradle').read_text()
        runtime_gradle = (ROOT / 'openjk-runtime/build.gradle').read_text()
        build_script = (ROOT / 'scripts/build_openjk_android.sh').read_text()
        inspector = (ROOT / 'scripts/inspect_openjk_android_readiness.py').read_text()
        self.assertIn(f"ndkVersion '{required}'", app_gradle)
        self.assertIn(f"ndkVersion '{required}'", runtime_gradle)
        self.assertIn(f'NDK_VERSION_REQUIRED="{required}"', build_script)
        self.assertIn('This project pins Android NDK', build_script)
        self.assertIn('The NDK environment variable must point to the SDK-pinned directory', build_script)
        self.assertIn('android_ndk_path_matches_gradle_sdk_selection', inspector)
        self.assertIn('platforms/android-36/android.jar', build_script)
        self.assertIn('build-tools/36.0.0/aapt2', build_script)
        self.assertIn('cmake/3.22.1/bin/cmake', build_script)
        self.assertIn('Java 17 or newer', build_script)
        self.assertIn(f'PINNED_NDK_VERSION = "{required}"', inspector)

    def test_agp_and_gradle_wrapper_versions_are_compatible(self):
        root_gradle = (ROOT / 'build.gradle').read_text()
        wrapper = (ROOT / 'gradle/wrapper/gradle-wrapper.properties').read_text()
        self.assertIn("version '9.1.1'", root_gradle)
        self.assertIn('gradle-9.6.0-bin.zip', wrapper)
        self.assertIn('distributionSha256Sum=', wrapper)

    def test_release_version_is_bumped_for_native_port_source(self):
        gradle = (ROOT / 'app/build.gradle').read_text()
        assert_app_version_contract(self, gradle)


    def test_launcher_and_about_labels_match_current_app_version(self):
        source = (ROOT / 'app/src/main/java/com/oagin/app/MainActivity.java').read_text()
        self.assertIn('text("OAgin", 20, ORANGE, true)', source)
        self.assertIn('text("v" + BuildConfig.VERSION_NAME, 10, CYAN, true)', source)
        self.assertIn('App version: " + BuildConfig.VERSION_NAME', source)
        self.assertNotIn('v0.5.8', source)
        self.assertNotIn('App version: 0.5.8', source)

    def test_ci_installs_the_pinned_android_toolchain_and_runs_verified_native_build(self):
        workflow = (ROOT / '.github/workflows/android-arm64-full-build.yml').read_text()
        aggregate = (ROOT / 'scripts/build_all_arm64_runtimes.sh').read_text()
        self.assertIn("'ndk;28.2.13676358'", workflow)
        self.assertIn("'cmake;3.22.1'", workflow)
        self.assertIn("'platforms;android-36'", workflow)
        self.assertIn("'build-tools;36.0.0'", workflow)
        self.assertIn('ANDROID_NDK_OPENJK=', workflow)
        self.assertIn('bash scripts/build_oagin_all_arm64.sh', workflow)
        self.assertIn('python3 -m unittest discover -s tests -v', workflow)
        self.assertIn('verify_arm64_runtime_matrix.py', workflow)
        self.assertIn('OAgin-${{ steps.release_asset.outputs.version_name }}-Android-ARM64-debug', workflow)
        self.assertIn('bash scripts/build_openjk_android.sh', aggregate)

    def test_uploaded_openjk_archive_hash_matches_provenance(self):
        source = pathlib.Path('/mnt/data/OpenJK-master.zip')
        if not source.exists():
            self.skipTest('Uploaded OpenJK archive is not mounted in this environment.')
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        manifest = json.loads((ROOT / 'openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json').read_text())
        self.assertEqual(digest, manifest['sourceArchiveSha256'])


    def test_jedi_outcast_mp_gl4es_fix_packages_only_verified_openjk_core(self):
        artifact_runs = json.loads((ROOT / '.oagin-engine-artifact-runs.json').read_text())
        self.assertEqual(53292263273, artifact_runs['openjk'])
        matrix = (ROOT / '.oagin-build-engine-matrix').read_text()
        matrix_engine = next((line.split("=", 1)[1] for line in matrix.splitlines()
                              if line.startswith("engine=")), "")
        self.assertIn(matrix_engine, ("openjk", "package"))
        self.assertIn('jk2mv-menu-module-nativeLibraryDir-loader-fix', matrix)
        self.assertEqual(53292263273, artifact_runs['openjk'])
        self.assertIn("0.5.134", artifact_runs["package_request"])

        package_workflow = (ROOT / '.github/workflows/android-arm64-package-verified.yml').read_text()
        per_engine_workflow = (ROOT / '.github/workflows/android-arm64-per-engine.yml').read_text()
        self.assertIn('feature/jedi-outcast-multiplayer-android', package_workflow)
        self.assertIn('PACKAGE_VERIFIED_ENGINES_ONLY', package_workflow)
        self.assertIn('if branch_app_only and marker_engine != "package":', package_workflow)
        self.assertIn('Package deferred: isolated engine request is still active', package_workflow)
        self.assertIn('OAGIN_USE_VERIFIED_OPENJK_JNILIBS=true', package_workflow)
        self.assertIn('-x :openjk-runtime:bootstrapOpenJkAndroidDependencies', package_workflow)
        self.assertIn(':app:assembleDebug', package_workflow)
        self.assertIn('bash scripts/verify_openjk_apk.sh "$APK"', package_workflow)
        self.assertIn('Publish Jedi Outcast Multiplayer integration APK as a non-latest candidate', package_workflow)
        self.assertIn('oagin-apk-rc-jedi-outcast-mp-', package_workflow)
        self.assertIn('if choice == "package"', per_engine_workflow)
        self.assertIn('Package-only handoff (no native engine build)', per_engine_workflow)

        app_gradle = (ROOT / 'app/build.gradle').read_text()
        self.assertIn("versionCode 142", app_gradle)
        self.assertIn("versionName '0.5.134'", app_gradle)


if __name__ == '__main__':
    unittest.main()
