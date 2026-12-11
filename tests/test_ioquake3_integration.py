import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class Ioquake3IntegrationTests(unittest.TestCase):
    def read(self, relative):
        return (ROOT / relative).read_text(encoding='utf-8')

    def test_module_registry_activity_and_game_catalog_are_connected(self):
        settings = self.read('settings.gradle')
        app_gradle = self.read('app/build.gradle')
        registry = self.read('app/src/main/java/com/oagin/app/engine/EngineRegistry.java')
        activity = self.read('app/src/main/java/com/oagin/app/MainActivity.java')
        self.assertIn("':ioquake3-runtime'", settings)
        self.assertIn("implementation project(':ioquake3-runtime')", app_gradle)
        self.assertIn("versionName '0.5.31'", app_gradle)
        self.assertIn('new Ioquake3RuntimeAdapter()', registry)
        self.assertIn('Ioquake3RuntimeAdapter.initialize(getApplicationContext())', activity)
        self.assertIn('Ioquake3RuntimeSpec.selectedPackageDirectory(gameId)', activity)
        self.assertIn('launchIoquake3Profile(launchGameId, launchProfileId)', activity)
        catalog = self.read('app/src/main/java/com/oagin/app/catalog/GameCatalog.java')
        for game in ('"quake3"', '"quake3-team-arena"', '"openarena"'):
            self.assertIn(game, catalog)
        self.assertIn('arr("ioquake3")', catalog)

    def test_manifest_is_pinned_and_fail_closed_until_native_build(self):
        manifest = json.loads(self.read('ioquake3-runtime/src/main/assets/ioquake3/oagin-ioquake3-runtime.json'))
        self.assertEqual(manifest['sourceArchiveSha256'], '18c8e7dcd42d1d4c31189020fcd0a4178ffbee9bb43c322cdc8d8f2cbc0e0023')
        self.assertEqual(manifest['sdlSourceArchiveSha256'], '5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165')
        self.assertEqual(manifest['sdlSoname'], 'libQ3SL.so')
        self.assertEqual(manifest['sdlLoadLibraryName'], 'Q3SL')
        self.assertEqual(manifest['sdlJavaPackage'], 'com.oagin.ioquake3.sdl')
        self.assertEqual(set(manifest['nativeLibrariesExpected']), {'libQ3SL.so', 'libioquake3.so'})
        self.assertFalse(manifest['nativeBuildCompleted'])
        self.assertFalse(manifest['native16kAligned'])
        self.assertEqual(manifest['nativeLibrariesPackaged'], [])

    def test_sdl_java_namespace_and_native_loader_agree(self):
        package = ROOT / 'ioquake3-runtime/src/main/java/com/oagin/ioquake3/sdl'
        self.assertTrue((package / 'SDLActivity.java').is_file())
        java = (package / 'SDLActivity.java').read_text(encoding='utf-8')
        self.assertIn('package com.oagin.ioquake3.sdl;', java)
        self.assertNotIn('package org.libsdl.app;', java)
        manifest = (ROOT / 'ioquake3-runtime/src/main/AndroidManifest.xml').read_text()
        self.assertIn('com.oagin.ioquake3.Ioquake3Activity', manifest)
        activity = self.read('ioquake3-runtime/src/main/java/com/oagin/ioquake3/Ioquake3Activity.java')
        self.assertIn('new String[] {"Q3SL", "ioquake3"}', activity)
        self.assertIn('String library = extracted.isFile() ? extracted.getAbsolutePath() : "libioquake3.so";', activity)
        self.assertIn('return library;', activity)
        self.assertIn('Log.i(TAG, "SDL main library: " + library)', activity)

    def test_java_launch_plan_compiles_and_passes_pk3_checks(self):
        if not shutil.which('javac') or not shutil.which('java'):
            self.skipTest('JDK is not installed in this environment.')
        with tempfile.TemporaryDirectory() as temporary:
            out = pathlib.Path(temporary)
            sources = [
                ROOT / 'app/src/main/java/com/oagin/app/engine/EngineLaunchRequest.java',
                ROOT / 'app/src/main/java/com/oagin/app/engine/ioquake3/Ioquake3RuntimeSpec.java',
                ROOT / 'app/src/main/java/com/oagin/app/engine/ioquake3/Ioquake3LaunchPlan.java',
                ROOT / 'tests/java/Ioquake3LaunchPlanHarness.java',
            ]
            compiled = subprocess.run(['javac', '-Xlint:all', '-d', str(out), *map(str, sources)], text=True, capture_output=True)
            self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
            executed = subprocess.run(['java', '-cp', str(out), 'Ioquake3LaunchPlanHarness'], text=True, capture_output=True)
            self.assertEqual(executed.returncode, 0, executed.stdout + executed.stderr)
            self.assertIn('10/10 cases passed', executed.stdout)

    def test_source_prepare_pins_archives_and_patches_android_build(self):
        with tempfile.TemporaryDirectory(prefix='oagin-ioq3-prep-') as temporary:
            result = subprocess.run([
                sys.executable, str(ROOT / 'scripts/prepare_ioquake3_source.py'),
                '--work-dir', str(pathlib.Path(temporary) / 'work'),
            ], cwd=ROOT, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            source = pathlib.Path(temporary) / 'work/source/ioq3-main'
            sdl = pathlib.Path(temporary) / 'work/deps/SDL2-2.32.10'
            client_cmake = (source / 'cmake/client.cmake').read_text()
            client_sources = client_cmake.split('set(CLIENT_SOURCES', 1)[1].split(')', 1)[0]
            self.assertNotIn("libmumblelink.c", client_sources)
            self.assertIn('if(USE_MUMBLE)', client_cmake)
            self.assertIn('${CLIENT_LIBRARY_SOURCES}', client_cmake)
            self.assertIn("${SOURCE_DIR}/client/libmumblelink.c", client_cmake)
            self.assertIn('add_library(${CLIENT_BINARY} SHARED', (source / 'cmake/client.cmake').read_text())
            for config in ('DEBUG', 'RELEASE', 'RELWITHDEBINFO', 'MINSIZEREL'):
                self.assertIn(f'LIBRARY_OUTPUT_DIRECTORY_{config} "${{OAGIN_NATIVE_OUTPUT_DIR}}"', client_cmake)
            self.assertIn('OUTPUT_NAME "Q3SL"', (source / 'cmake/libraries/sdl.cmake').read_text())
            self.assertIn('SDL_GL_CONTEXT_PROFILE_ES', (sdl / 'include/SDL_video.h').read_text())
            self.assertIn('com_oagin_ioquake3_sdl', (sdl / 'src/core/android/SDL_android.c').read_text())
            self.assertFalse((sdl / 'src/core/android/SDL_android.c').read_text().count('org_libsdl_app'))
            self.assertTrue((sdl / 'android-project/app/src/main/java/com/oagin/ioquake3/sdl/SDLActivity.java').is_file())

    def test_native_verifier_rejects_missing_payload(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = subprocess.run([
                sys.executable, str(ROOT / 'scripts/verify_ioquake3_native.py'),
                '--directory', temporary, '--readelf', shutil.which('readelf') or '/usr/bin/readelf',
            ], text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn('expected required', result.stderr)

    def test_native_verifier_accepts_optional_unified_cxx_runtime(self):
        clang = shutil.which('clang')
        lld = shutil.which('ld.lld')
        readelf = shutil.which('llvm-readelf') or shutil.which('readelf')
        if not clang or not lld or not readelf:
            self.skipTest('Clang, lld and readelf are required for the synthetic AArch64 ELF test.')
        with tempfile.TemporaryDirectory(prefix='oagin-ioq3-cxx-elf-') as temporary:
            directory = pathlib.Path(temporary)
            (directory / 'sdl.c').write_text('int Q3SL_init(void) { return 7; }\\n')
            (directory / 'engine.c').write_text(
                'extern int Q3SL_init(void);\\n'
                '__attribute__((visibility("default"))) int SDL_main(int argc, char **argv) '
                '{ (void)argc; (void)argv; return Q3SL_init(); }\\n')
            (directory / 'cxx.c').write_text('int oagin_cxx_runtime_marker(void) { return 1; }\\n')
            subprocess.run([clang, '--target=aarch64-linux-android29', '-fuse-ld=lld', '-nostdlib',
                            '-fPIC', '-shared', str(directory / 'sdl.c'), '-o', str(directory / 'libQ3SL.so'),
                            '-Wl,-soname,libQ3SL.so', '-Wl,-z,max-page-size=16384'], check=True)
            subprocess.run([clang, '--target=aarch64-linux-android29', '-fuse-ld=lld', '-nostdlib',
                            '-fPIC', '-shared', str(directory / 'engine.c'), '-L' + str(directory),
                            '-Wl,--no-as-needed', '-l:libQ3SL.so', '-o', str(directory / 'libioquake3.so'),
                            '-Wl,-soname,libioquake3.so', '-Wl,-z,max-page-size=16384'], check=True)
            subprocess.run([clang, '--target=aarch64-linux-android29', '-fuse-ld=lld', '-nostdlib',
                            '-fPIC', '-shared', str(directory / 'cxx.c'), '-o', str(directory / 'libc++_shared.so'),
                            '-Wl,-soname,libc++_shared.so', '-Wl,-z,max-page-size=16384'], check=True)
            result = subprocess.run([sys.executable, str(ROOT / 'scripts/verify_ioquake3_native.py'),
                                     '--directory', str(directory), '--readelf', readelf],
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('3 AArch64 ELF64 ET_DYN libraries', result.stdout)
            self.assertIn('exported SDL_main and 16 KB PT_LOAD alignment', result.stdout)

    def test_native_verifier_accepts_synthetic_aarch64_elf_with_soname_and_sdl_main(self):
        clang = shutil.which('clang')
        lld = shutil.which('ld.lld')
        readelf = shutil.which('llvm-readelf') or shutil.which('readelf')
        if not clang or not lld or not readelf:
            self.skipTest('Clang, lld and readelf are required for the synthetic AArch64 ELF test.')
        with tempfile.TemporaryDirectory(prefix='oagin-ioq3-elf-') as temporary:
            directory = pathlib.Path(temporary)
            (directory / 'sdl.c').write_text('int Q3SL_init(void) { return 7; }\n')
            (directory / 'engine.c').write_text(
                'extern int Q3SL_init(void);\n'
                '__attribute__((visibility("default"))) int SDL_main(int argc, char **argv) '
                '{ (void)argc; (void)argv; return Q3SL_init(); }\n')
            subprocess.run([clang, '--target=aarch64-linux-android29', '-fuse-ld=lld', '-nostdlib',
                            '-fPIC', '-shared', str(directory / 'sdl.c'), '-o', str(directory / 'libQ3SL.so'),
                            '-Wl,-soname,libQ3SL.so', '-Wl,-z,max-page-size=16384'], check=True)
            subprocess.run([clang, '--target=aarch64-linux-android29', '-fuse-ld=lld', '-nostdlib',
                            '-fPIC', '-shared', str(directory / 'engine.c'), '-L' + str(directory),
                            '-Wl,--no-as-needed', '-l:libQ3SL.so', '-o', str(directory / 'libioquake3.so'),
                            '-Wl,-soname,libioquake3.so', '-Wl,-z,max-page-size=16384'], check=True)
            result = subprocess.run([sys.executable, str(ROOT / 'scripts/verify_ioquake3_native.py'),
                                     '--directory', str(directory), '--readelf', readelf],
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('exported SDL_main and 16 KB PT_LOAD alignment', result.stdout)

    def test_android_builder_fails_closed_without_sdk_and_ndk(self):
        with tempfile.TemporaryDirectory() as temporary:
            env = dict(os.environ)
            for key in ('ANDROID_HOME', 'ANDROID_SDK_ROOT', 'ANDROID_NDK_HOME', 'ANDROID_NDK_ROOT'):
                env.pop(key, None)
            env['ANDROID_SDK_ROOT'] = temporary
            result = subprocess.run(['bash', str(ROOT / 'scripts/build_ioquake3_android_arm64.sh')],
                                    cwd=ROOT, env=env, text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn('Install Android SDK Platform 36', result.stderr)
            libdir = ROOT / 'ioquake3-runtime/src/main/jniLibs/arm64-v8a'
            self.assertFalse(libdir.exists() and list(libdir.glob('*.so')))

    def test_global_matrix_and_builder_include_ioquake3(self):
        matrix = self.read('scripts/verify_arm64_runtime_matrix.py')
        aggregate = self.read('scripts/build_all_arm64_runtimes.sh')
        apk = self.read('scripts/verify_oagin_arm64_apk.py')
        self.assertIn('"ioquake3": {', matrix)
        self.assertIn('libQ3SL.so', matrix)
        self.assertIn('com.oagin.ioquake3.sdl', matrix)
        self.assertIn('build_ioquake3_android_arm64.sh', aggregate)
        self.assertIn('verify_ioquake3_apk.py', aggregate)
        self.assertIn('build_dhewm3_android_arm64.sh', aggregate)
        self.assertIn('dhewm3-runtime/src/main/assets/dhewm3/oagin-dhewm3-runtime.json', apk)
        self.assertIn('ioquake3-runtime/src/main/assets/ioquake3/oagin-ioquake3-runtime.json', apk)

    def test_runtime_matrix_counts_twelve_and_reports_pending_ioquake3_dhewm3_and_yamagi(self):
        result = subprocess.run([sys.executable, str(ROOT / 'scripts/verify_arm64_runtime_matrix.py')],
                                cwd=ROOT, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('PENDING ioquake3:', result.stdout)
        self.assertIn('PENDING dhewm3:', result.stdout)
        self.assertIn('PENDING Yamagi Quake II:', result.stdout)
        self.assertIn('Runtime matrix: 0/12', result.stdout)
        self.assertIn('PASS: SDL SONAMEs and Java/JNI packages are unique', result.stdout)

    def test_aggregate_builder_verifies_all_twelve_before_apk(self):
        script = self.read('scripts/build_all_arm64_runtimes.sh')
        self.assertIn('[9/11] ioquake3', script)
        self.assertIn('all twelve runtime manifests', script)
        self.assertLess(script.index('verify_arm64_runtime_matrix.py --require-all'), script.index(':app:assembleDebug'))


    def test_app_runtime_status_accepts_optional_unified_cxx_library(self):
        spec = self.read('app/src/main/java/com/oagin/app/engine/ioquake3/Ioquake3RuntimeSpec.java')
        status = self.read('app/src/main/java/com/oagin/app/engine/ioquake3/Ioquake3RuntimeStatus.java')
        self.assertIn('SHARED_CXX_RUNTIME = "libc++_shared.so"', spec)
        self.assertIn('isValidNativeLibraryInventory', spec)
        self.assertIn('sameNativeLibraryInventory', status)
        self.assertIn('librariesToVerify', status)
        self.assertIn('for (String library : librariesToVerify)', status)

        if not shutil.which('javac') or not shutil.which('java'):
            self.skipTest('JDK is required for the ioquake3 native inventory harness.')
        source = ROOT / 'app/src/main/java/com/oagin/app/engine/ioquake3/Ioquake3RuntimeSpec.java'
        harness = ROOT / 'tests/java/Ioquake3RuntimeInventoryHarness.java'
        with tempfile.TemporaryDirectory() as temporary:
            compiled = subprocess.run(
                ['javac', '-d', temporary, str(source), str(harness)],
                cwd=ROOT, text=True, capture_output=True,
            )
            self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
            executed = subprocess.run(
                ['java', '-cp', temporary, 'Ioquake3RuntimeInventoryHarness'],
                cwd=ROOT, text=True, capture_output=True,
            )
            self.assertEqual(executed.returncode, 0, executed.stdout + executed.stderr)
            self.assertIn('PASS: ioquake3 required and optional ARM64', executed.stdout)

    def test_game_details_offer_direct_play_when_data_and_runtime_are_ready(self):
        activity = self.read('app/src/main/java/com/oagin/app/MainActivity.java')
        self.assertIn('dialog.setPositiveButton("PLAY", (d, w) -> launchGameFromDetails(game))', activity)
        self.assertIn('private void launchGameFromDetails(GameDefinition game)', activity)
        self.assertIn('mods.createProfile(game.id, "Default", engine.id())', activity)
        self.assertIn('if (!engine.isRuntimeBundled())', activity)
        self.assertIn('launchGzdoomProfile(game.id, profileId)', activity)
        self.assertIn('launchIoquake3Profile(game.id, profileId)', activity)
        self.assertIn('setTitle("Runtime diagnostics")', activity)
        self.assertIn('status.blockers', activity)


    def test_openarena_uses_standalone_base_protocol_memory_and_startup_log(self):
        plan = self.read('app/src/main/java/com/oagin/app/engine/ioquake3/Ioquake3LaunchPlan.java')
        self.assertIn('"com_basegame", "baseoa"', plan)
        self.assertIn('"fs_basegame", "baseoa"', plan)
        self.assertIn('"com_protocol", "71"', plan)
        self.assertIn('"com_legacyProtocol", "71"', plan)
        self.assertIn('"com_hunkMegs", "256"', plan)
        self.assertIn('"com_zoneMegs", "64"', plan)
        self.assertIn('"com_soundMegs", "32"', plan)
        self.assertIn('"logfile", "2"', plan)

        harness = self.read('tests/java/Ioquake3LaunchPlanHarness.java')
        self.assertIn('hasPair(p.arguments, "com_basegame", "baseoa")', harness)
        self.assertIn('hasPair(p.arguments, "com_protocol", "71")', harness)
        self.assertIn('hasPair(p.arguments, "logfile", "2")', harness)

    def test_touch_controls_use_shared_virtual_stick_look_and_multitouch_actions(self):
        controls = self.read('ioquake3-runtime/src/main/java/com/oagin/ioquake3/Ioquake3TouchControls.java')
        activity = self.read('ioquake3-runtime/src/main/java/com/oagin/ioquake3/Ioquake3Activity.java')
        shared = self.read('oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java')
        self.assertIn('extends OaginTouchControlsView', controls)
        self.assertIn('MotionEvent.ACTION_POINTER_DOWN', shared)
        self.assertIn('ROLE_STICK', shared)
        self.assertIn('ROLE_LOOK', shared)
        self.assertIn('Map<Integer, Set<Integer>> keyOwners', shared)
        self.assertIn('Map<Integer, Set<Integer>> mouseOwners', shared)
        self.assertIn('private void clickAt(float x, float y)', shared)
        self.assertIn('void releaseAll()', shared)
        self.assertIn('KeyEvent.KEYCODE_W', controls)
        self.assertIn('KeyEvent.KEYCODE_SHIFT_LEFT', controls)
        self.assertIn('touchControls = new Ioquake3TouchControls(this)', activity)
        self.assertIn('touchControls.releaseAll()', activity)
        self.assertIn('SDLActivity.onNativeMouse(buttonState, action, x, y, relative)', controls)
        self.assertNotIn('addKeyButton(row, "W"', activity)

    def test_openarena_android_support_pack_is_pinned_and_valid_pk3(self):
        asset = ROOT / 'ioquake3-runtime/src/main/assets/ioquake3/pak7-android.pk3'
        self.assertTrue(asset.is_file(), 'OpenArena Android support pak must be included as an Android engine asset')
        content = asset.read_bytes()
        self.assertEqual(len(content), 573748)
        import hashlib
        self.assertEqual(hashlib.sha256(content).hexdigest(),
                         'ebc5865e9f1251766f3d3a3c1daf68118467efd9b52d17a892e075f5bbdef0f9')
        import zipfile
        with zipfile.ZipFile(asset) as archive:
            entries = archive.namelist()
            self.assertTrue(entries)
            self.assertFalse(any(name.startswith('/') or '..' in pathlib.PurePosixPath(name).parts for name in entries))
            self.assertTrue(archive.testzip() is None)

    def test_openarena_android_pack_is_installed_only_in_private_baseoa(self):
        spec = self.read('app/src/main/java/com/oagin/app/engine/ioquake3/Ioquake3RuntimeSpec.java')
        installer = self.read('app/src/main/java/com/oagin/app/engine/ioquake3/Ioquake3RuntimeInstaller.java')
        adapter = self.read('app/src/main/java/com/oagin/app/engine/ioquake3/Ioquake3RuntimeAdapter.java')
        self.assertIn('ANDROID_SUPPORT_PACK_ASSET = "ioquake3/pak7-android.pk3"', spec)
        self.assertIn('ANDROID_SUPPORT_PACK_SHA256 = "ebc5865e9f1251766f3d3a3c1daf68118467efd9b52d17a892e075f5bbdef0f9"', spec)
        self.assertIn('if ("openarena".equals(plan.gameId)) installOpenArenaAndroidSupportPack(context, plan);', installer)
        self.assertIn('context.getAssets().open(Ioquake3RuntimeSpec.ANDROID_SUPPORT_PACK_ASSET)', installer)
        self.assertIn('Ioquake3LaunchPlan.validatePk3(temporary)', installer)
        self.assertIn('new File(plan.dataDirectory, "baseoa")', installer)
        self.assertIn('Ioquake3RuntimeInstaller.prepare(context, plan)', adapter)
        self.assertNotIn('pak7-android.pk3', self.read('app/src/main/java/com/oagin/app/engine/ioquake3/Ioquake3LaunchPlan.java'))

    def test_openarena_android_support_pack_is_attested_inside_apk(self):
        manifest = json.loads(self.read('ioquake3-runtime/src/main/assets/ioquake3/oagin-ioquake3-runtime.json'))
        verifier = self.read('scripts/verify_ioquake3_apk.py')
        self.assertTrue(manifest['androidSupportPackaged'])
        self.assertEqual(manifest['androidSupportPackFilename'], 'pak7-android.pk3')
        self.assertEqual(manifest['androidSupportPackSourceRepository'],
                         'https://github.com/PlayFDroid/openarena-android')
        self.assertEqual(manifest['androidSupportPackSourceCommit'], '9616037d5c0e49163b2ef96b89ff61b45f5f47d9')
        self.assertEqual(manifest['androidSupportPackSizeBytes'], 573748)
        self.assertIn('assets/ioquake3/pak7-android.pk3', verifier)
        self.assertIn('OpenArena Android support pak SHA-256 differs', verifier)
        self.assertIn('packed_manifest != manifest', verifier)

    def test_openarena_gles2_startup_contract_is_pinned_and_first_person(self):
        status = self.read('app/src/main/java/com/oagin/app/engine/ioquake3/Ioquake3RuntimeStatus.java')
        manifest = json.loads(self.read('ioquake3-runtime/src/main/assets/ioquake3/oagin-ioquake3-runtime.json'))
        plan = self.read('app/src/main/java/com/oagin/app/engine/ioquake3/Ioquake3LaunchPlan.java')
        prepared = self.read('scripts/prepare_ioquake3_source.py')
        self.assertEqual(manifest['androidGraphicsApi'], 'OpenGL ES 2.0')
        self.assertEqual(manifest['glesBackendMajor'], 2)
        self.assertEqual(manifest['androidContextProfile'], 'GLES2')
        self.assertFalse(manifest['rendererDlOpen'])
        self.assertIn('"r_preferOpenGLES", "1"', plan)
        self.assertIn('r_preferOpenGLES = ri.Cvar_Get( "r_preferOpenGLES", "1"', prepared)
        self.assertIn('"cg_thirdPerson", "0"', plan)

    def test_ioquake3_sdl_touch_mapping_uses_full_android_mouse_state(self):
        shared = self.read('oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java')
        controls = self.read('ioquake3-runtime/src/main/java/com/oagin/ioquake3/Ioquake3TouchControls.java')
        self.assertIn('sink.mouse(mouseButtonState, MotionEvent.ACTION_MOVE', shared)
        self.assertIn('sink.mouse(currentState, MotionEvent.ACTION_UP', shared)
        self.assertIn('sink.mouse(currentState, MotionEvent.ACTION_DOWN', shared)
        self.assertIn('default void lookTouch(int action, float x, float y, float dx, float dy) { }', shared)
        self.assertIn('SDLActivity.onNativeMouse(buttonState, action, x, y, relative)', controls)
        self.assertIn('int newlyReleased = before & ~targetState;', shared)
        self.assertIn('int newlyPressed = targetState & ~before;', shared)

    def test_openarena_overlay_forwards_physical_mouse_and_keyboard_is_hidden_at_start(self):
        shared = self.read('oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java')
        controls = self.read('ioquake3-runtime/src/main/java/com/oagin/ioquake3/Ioquake3TouchControls.java')
        sdl = self.read('ioquake3-runtime/src/main/java/com/oagin/ioquake3/sdl/SDLActivity.java')
        manifest = self.read('ioquake3-runtime/src/main/AndroidManifest.xml')

        self.assertIn('default boolean genericMotion(View view, MotionEvent event)', shared)
        self.assertIn('default boolean mouseTouch(View view, MotionEvent event)', shared)
        self.assertIn('sink.genericMotion(this, event)', shared)
        self.assertIn('sink.mouseTouch(this, event)', shared)
        self.assertIn('InputDevice.SOURCE_MOUSE_RELATIVE', shared)
        self.assertIn('SDLActivity.onNativeGenericMotionEvent(view, event)', controls)
        self.assertIn('SDLActivity.onNativeMouseTouchEvent(event)', controls)
        self.assertIn('MotionEvent.ACTION_BUTTON_PRESS', sdl)
        self.assertIn('MotionEvent.ACTION_BUTTON_RELEASE', sdl)
        self.assertIn('listener.inRelativeMode()', sdl)
        self.assertIn('stateAlwaysHidden|adjustNothing', manifest)
        self.assertIn('SOFT_INPUT_STATE_ALWAYS_HIDDEN', sdl)

    def test_fire_button_pointer_does_not_enter_the_camera_look_path(self):
        shared = self.read('oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java')
        move_handler = shared.split('if (action == MotionEvent.ACTION_MOVE)', 1)[1].split(
            'if (action == MotionEvent.ACTION_CANCEL)', 1)[0]
        self.assertIn('state.role == ROLE_LOOK', move_handler)
        self.assertIn('sink.mouse(mouseButtonState, MotionEvent.ACTION_MOVE', move_handler)
        self.assertIn('if (role == ROLE_BUTTON) pressButton(id, button, x, y)', shared)
        self.assertIn('if (state.role == ROLE_BUTTON) releaseButton(id, state.button, x, y)', shared)
        self.assertIn('private int lookPointerId = -1;', shared)
        self.assertIn('role = ROLE_IGNORED;', shared)
        self.assertIn('sink.lookTouch(MotionEvent.ACTION_UP, x, y, 0f, 0f)', shared)
        self.assertIn('lookPointerId = -1;', shared)

    def test_ioquake3_activity_logs_validated_startup_arguments(self):
        activity = self.read('ioquake3-runtime/src/main/java/com/oagin/ioquake3/Ioquake3Activity.java')
        self.assertIn('Log.i(TAG, "Starting ioquake3 with "', activity)
        self.assertIn('Log.e(TAG, "Launch arguments are missing', activity)
        self.assertIn('Log.i(TAG, "SDL main library: "', activity)


if __name__ == '__main__':
    unittest.main()
