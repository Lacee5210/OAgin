import json
import os
import pathlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
from version_assertions import assert_app_version_contract


class QuakeSpasmIntegrationTests(unittest.TestCase):
    def read(self, relative):
        return (ROOT / relative).read_text(encoding='utf-8')

    def test_module_is_included_and_arm64_only(self):
        assert_app_version_contract(self, (ROOT / 'app/build.gradle').read_text())
        self.assertIn("':quakespasm-runtime'", self.read('settings.gradle'))
        self.assertIn("implementation project(':quakespasm-runtime')", self.read('app/build.gradle'))
        self.assertIn("abiFilters 'arm64-v8a'", self.read('quakespasm-runtime/build.gradle'))

    def test_registry_uses_real_adapter_not_catalogue_descriptor(self):
        registry = self.read('app/src/main/java/com/oagin/app/engine/EngineRegistry.java')
        self.assertIn('import com.oagin.app.engine.quakespasm.QuakeSpasmRuntimeAdapter;', registry)
        self.assertIn('add(map, new QuakeSpasmRuntimeAdapter());', registry)
        self.assertNotIn('descriptor("quakespasm", "QuakeSpasm"', registry)
        catalog = self.read('app/src/main/java/com/oagin/app/catalog/GameCatalog.java')
        for game in ('quake1', 'quake1-hipnotic', 'quake1-rogue'):
            self.assertIn('"' + game + '"', catalog)
        self.assertIn('"quakespasm"', catalog)

    def test_main_activity_initializes_and_exposes_quakespasm_launch_adapter(self):
        activity = self.read('app/src/main/java/com/oagin/app/MainActivity.java')
        self.assertIn('QuakeSpasmRuntimeAdapter.initialize(getApplicationContext())', activity)
        self.assertIn('profileEngine instanceof QuakeSpasmRuntimeAdapter', activity)
        self.assertIn('launchQuakeSpasmProfile(launchGameId, launchProfileId)', activity)
        self.assertIn('private void launchQuakeSpasmProfile(String gameId, String profileId)', activity)
        self.assertIn('id1/pak0.pak', activity)
        self.assertIn('id1/pak1.pak', activity)
        self.assertIn('QuakeSpasmRuntimeStatus', activity)
        self.assertIn('text("v" + BuildConfig.VERSION_NAME, 10, CYAN, true)', activity)

    def test_quakespasm_launch_plan_is_profile_private_and_expansion_aware(self):
        spec = self.read('app/src/main/java/com/oagin/app/engine/quakespasm/QuakeSpasmRuntimeSpec.java')
        plan = self.read('app/src/main/java/com/oagin/app/engine/quakespasm/QuakeSpasmLaunchPlan.java')
        adapter = self.read('app/src/main/java/com/oagin/app/engine/quakespasm/QuakeSpasmRuntimeAdapter.java')
        self.assertIn('"quake1-hipnotic"', spec)
        self.assertIn('"quake1-rogue"', spec)
        self.assertIn('"libQS2S.so"', spec)
        self.assertIn('"libquakespasm.so"', spec)
        self.assertIn('"-hipnotic"', plan)
        self.assertIn('"-rogue"', plan)
        self.assertIn('baseOverride == null || !base0.equals(baseOverride)', plan)
        self.assertIn('requireInside(id1, base1, "pak1.pak")', plan)
        self.assertIn('External QuakeSpasm mods are disabled', plan)
        self.assertIn('QuakeSpasmRuntimeStatus.inspect(context)', adapter)
        self.assertIn('if (!runtime.ready)', adapter)

    def test_runtime_provenance_is_pending_and_fail_closed(self):
        manifest = json.loads(self.read('quakespasm-runtime/src/main/assets/quakespasm/oagin-quakespasm-runtime.json'))
        self.assertEqual(manifest['sdlSoname'], 'libQS2S.so')
        self.assertEqual(manifest['sdlLoadLibraryName'], 'QS2S')
        self.assertEqual(manifest['sdlJavaPackage'], 'com.oagin.quakespasm.sdl')
        self.assertTrue(manifest['gl4esStaticLink'])
        self.assertFalse(manifest['gl4esSourceVerified'])
        self.assertFalse(manifest['gl4esContextInitVerified'])
        self.assertFalse(manifest['nativeBuildCompleted'])
        self.assertFalse(manifest['native16kAligned'])
        self.assertFalse(manifest['androidApi29BuildVerified'])
        self.assertFalse(manifest['commercialGameDataBundled'])
        self.assertEqual(manifest['nativeLibrariesExpected'], ['libQS2S.so', 'libquakespasm.so'])
        self.assertEqual(manifest['nativeLibrariesPackaged'], [])
        self.assertEqual(manifest['nativeLibrarySha256'], {})

    def test_unique_sdl_namespace_and_activity_classes(self):
        module_java = ROOT / 'quakespasm-runtime/src/main/java/com/oagin/quakespasm/sdl'
        self.assertTrue((module_java / 'SDLActivity.java').is_file())
        self.assertIn('package com.oagin.quakespasm.sdl;', (module_java / 'SDLActivity.java').read_text())
        activity = self.read('quakespasm-runtime/src/main/java/com/oagin/quakespasm/QuakeSpasmActivity.java')
        self.assertIn('new String[] {"QS2S", "quakespasm"}', activity)
        self.assertIn('libquakespasm.so', activity)
        self.assertIn('onNativeKeyDown', activity)
        manifest = self.read('quakespasm-runtime/src/main/AndroidManifest.xml')
        self.assertIn('com.oagin.quakespasm.QuakeSpasmActivity', manifest)
        self.assertIn('android:exported="false"', manifest)
        self.assertIn('android:process=":quakespasm"', manifest)

    def test_gl4es_is_explicitly_initialized_after_sdl_creates_gles2_context(self):
        source = self.read('quakespasm-runtime/src/main/cpp/vendor/quakespasm-master/Quake/gl_vidsdl.c')
        self.assertIn('SDL_GL_CONTEXT_PROFILE_ES', source)
        self.assertIn('SDL_GL_CONTEXT_MAJOR_VERSION, 2', source)
        self.assertIn('set_getprocaddress(SDL_GL_GetProcAddress)', source)
        self.assertIn('set_getmainfbsize(OAGIN_GL4ES_GetMainFBSize)', source)
        self.assertIn('initialize_gl4es()', source)
        self.assertIn('close_gl4es()', source)
        self.assertEqual(source.count('static qboolean oagin_gl4es_initialized = false;'), 1)
        self.assertLess(source.index('SDL_GL_CreateContext(draw_context)'), source.index('initialize_gl4es()'))
        self.assertLess(source.index('initialize_gl4es()'), source.index('GL_Init (', source.index('SDL_GL_CreateContext(draw_context)')))

    def test_native_cmake_uses_unique_sdl_and_static_gl4es(self):
        cmake = self.read('quakespasm-runtime/src/main/cpp/CMakeLists.txt')
        self.assertIn('ANDROID_ABI STREQUAL "arm64-v8a"', cmake)
        self.assertIn('OUTPUT_NAME "QS2S"', cmake)
        self.assertIn('-Wl,-soname,libQS2S.so', cmake)
        self.assertIn('set(STATICLIB ON', cmake)
        self.assertIn('set(NOEGL ON', cmake)
        self.assertIn('set(NO_INIT_CONSTRUCTOR ON', cmake)
        self.assertIn('list(TRANSFORM QUAKESPASM_SOURCES PREPEND "${QUAKE_DIR}/")', cmake)
        self.assertLess(cmake.index('list(TRANSFORM QUAKESPASM_SOURCES PREPEND'), cmake.index('add_library(quakespasm SHARED'))
        self.assertIn('add_library(quakespasm SHARED', cmake)
        self.assertIn('target_link_libraries(quakespasm PRIVATE', cmake)
        self.assertIn('-Wl,-z,max-page-size=16384', cmake)
        self.assertIn('-Wl,--no-undefined', cmake)

    def test_build_pipeline_requires_pinned_gl4es_and_verified_ndk(self):
        script = self.read('scripts/build_quakespasm_android_arm64.sh')
        self.assertIn('EXPECTED_NDK="28.2.13676358"', script)
        self.assertIn('GL4ES_EXPECTED_COMMIT', script)
        self.assertIn('rev-parse HEAD', script)
        self.assertIn('verify_quakespasm_native.py', script)
        self.assertIn('write_quakespasm_provenance.py', script)
        self.assertLess(script.index('verify_quakespasm_native.py'), script.index('write_quakespasm_provenance.py'))
        self.assertIn('tools/relocate_sdl_java_package.py', script)
        self.assertIn('--to-package com.oagin.quakespasm.sdl', script)

    def test_sdl_jni_relocator_changes_java_and_native_namespace(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            java_root = root / 'java'
            native_root = root / 'native'
            old_dir = java_root / 'org/libsdl/app'
            old_dir.mkdir(parents=True)
            native_root.mkdir()
            (old_dir / 'SDLActivity.java').write_text('package org.libsdl.app;\nclass SDLActivity {}\n')
            (native_root / 'SDL_android.c').write_text('#define SDL_JAVA_PREFIX org_libsdl_app\n')
            result = subprocess.run([
                sys.executable, str(ROOT / 'tools/relocate_sdl_java_package.py'),
                '--java-root', str(java_root), '--native-root', str(native_root),
                '--from-package', 'org.libsdl.app', '--to-package', 'com.oagin.quakespasm.sdl',
            ], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            moved = java_root / 'com/oagin/quakespasm/sdl/SDLActivity.java'
            self.assertTrue(moved.is_file())
            self.assertIn('package com.oagin.quakespasm.sdl;', moved.read_text())
            self.assertIn('com_oagin_quakespasm_sdl', (native_root / 'SDL_android.c').read_text())
            self.assertNotIn('org_libsdl_app', (native_root / 'SDL_android.c').read_text())

    def test_native_verifier_rejects_missing_or_incomplete_arm64_libraries(self):
        with tempfile.TemporaryDirectory() as temporary:
            empty = pathlib.Path(temporary)
            result = subprocess.run([
                sys.executable, str(ROOT / 'scripts/verify_quakespasm_native.py'),
                '--directory', str(empty), '--readelf', shutil.which('readelf') or '/usr/bin/readelf',
            ], text=True, capture_output=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn('expected exactly', result.stdout)

    def test_build_script_fails_closed_without_android_sdk(self):
        with tempfile.TemporaryDirectory() as temporary:
            env = dict(os.environ)
            env.pop('ANDROID_HOME', None)
            env.pop('ANDROID_SDK_ROOT', None)
            env['ANDROID_SDK_ROOT'] = temporary
            result = subprocess.run(['bash', str(ROOT / 'scripts/build_quakespasm_android_arm64.sh')],
                                    cwd=ROOT, env=env, text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn('Install Android SDK Platform 36', result.stderr)

    def test_java_launch_plan_compiles_and_passes_pak_and_expansion_checks(self):
        if not shutil.which('javac') or not shutil.which('java'):
            self.skipTest('JDK is not installed in this environment.')
        with tempfile.TemporaryDirectory() as temporary:
            out = pathlib.Path(temporary)
            java_sources = [
                ROOT / 'app/src/main/java/com/oagin/app/engine/EngineLaunchRequest.java',
                ROOT / 'app/src/main/java/com/oagin/app/engine/quakespasm/QuakeSpasmRuntimeSpec.java',
                ROOT / 'app/src/main/java/com/oagin/app/engine/quakespasm/QuakeSpasmLaunchPlan.java',
                ROOT / 'tests/java/QuakeSpasmLaunchPlanHarness.java',
            ]
            compile_result = subprocess.run(['javac', '-d', str(out), *map(str, java_sources)],
                                            text=True, capture_output=True)
            self.assertEqual(compile_result.returncode, 0, compile_result.stdout + compile_result.stderr)
            result = subprocess.run(['java', '-cp', str(out), 'QuakeSpasmLaunchPlanHarness'],
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('10/10 cases', result.stdout)

    def test_arm64_matrix_and_aggregate_builder_include_quakespasm(self):
        matrix = self.read('scripts/verify_arm64_runtime_matrix.py')
        build_all = self.read('scripts/build_all_arm64_runtimes.sh')
        self.assertIn('"QuakeSpasm"', matrix)
        self.assertIn('libQS2S.so', matrix)
        self.assertIn('com.oagin.quakespasm.sdl', matrix)
        self.assertIn('Runtime matrix: ', matrix)
        self.assertIn('build_quakespasm_android_arm64.sh', build_all)
        self.assertIn('Verify all eleven runtime manifests', build_all)
        self.assertIn('verify_quakespasm_native.py', build_all)


if __name__ == '__main__':
    unittest.main()
