from __future__ import annotations
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODULE = ROOT / 'chocolate-doom-runtime'
APP = ROOT / 'app/src/main/java/com/oagin/app'


class ChocolateDoomIntegrationTests(unittest.TestCase):
    def test_pinned_upstream_archives_are_present_and_match_manifest(self):
        manifest = json.loads((MODULE / 'src/main/assets/chocolate/oagin-chocolate-doom-runtime.json').read_text())
        for archive, field in ((manifest['sourceArchive'], 'sourceArchiveSha256'),
                               (manifest['sdlSourceArchive'], 'sdlSourceArchiveSha256')):
            path = ROOT / archive
            self.assertTrue(path.is_file(), archive)
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), manifest[field])

    def test_module_is_included_and_restricted_to_arm64(self):
        self.assertIn(":chocolate-doom-runtime", (ROOT / 'settings.gradle').read_text())
        gradle = (ROOT / 'chocolate-doom-runtime/build.gradle').read_text()
        self.assertIn("abiFilters 'arm64-v8a'", gradle)
        self.assertIn("minSdk 29", gradle)
        self.assertIn("useLegacyPackaging = false", gradle)
        app_gradle = (ROOT / 'app/build.gradle').read_text()
        self.assertIn("implementation project(':chocolate-doom-runtime')", app_gradle)
        self.assertIn("versionName '0.5.33'", app_gradle)

    def test_registry_uses_runtime_adapter_not_metadata_placeholder(self):
        registry = (APP / 'engine/EngineRegistry.java').read_text()
        self.assertIn('new ChocolateDoomRuntimeAdapter()', registry)
        self.assertNotIn('descriptor("chocolate-doom"', registry)
        main = (ROOT / 'app/src/main/java/com/oagin/app/MainActivity.java').read_text()
        self.assertIn('ChocolateDoomRuntimeAdapter.initialize(getApplicationContext())', main)
        self.assertIn('launchChocolateDoomProfile', main)
        self.assertIn('FileStager.getOrCreatePersistentSessionDirectory', main)

    def test_catalog_game_support_matches_chocolate_contract(self):
        catalog = (APP / 'catalog/GameCatalog.java').read_text()
        spec = (APP / 'engine/chocolate/ChocolateDoomRuntimeSpec.java').read_text()
        expected = ['doom1', 'doom2', 'freedoom', 'finaldoom-tnt', 'finaldoom-plutonia', 'heretic', 'hexen', 'strife']
        for game in expected:
            self.assertIn('"' + game + '"', catalog)
            self.assertIn('"' + game + '"', spec)
        self.assertNotIn('"hexen2"', spec)

    def test_sdl_java_and_native_jni_namespaces_are_fully_relocated(self):
        java_root = MODULE / 'src/main/java/com/oagin/chocdoom/sdl'
        self.assertTrue((java_root / 'SDLActivity.java').is_file())
        self.assertTrue((java_root / 'SDL.java').is_file())
        sources = [*java_root.rglob('*.java'),
                   *(MODULE / 'src/main/cpp/vendor/SDL2-2.32.10/src').rglob('*.c'),
                   *(MODULE / 'src/main/cpp/vendor/SDL2-2.32.10/src').rglob('*.h')]
        text = '\n'.join(path.read_text(errors='ignore') for path in sources)
        self.assertNotIn('org.libsdl.app', text)
        self.assertNotIn('Java_org_libsdl_app', text)
        self.assertIn('Java_com_oagin_chocdoom_sdl_SDLActivity', text)
        activity = (MODULE / 'src/main/java/com/oagin/chocdoom/ChocolateDoomActivity.java').read_text()
        self.assertIn('return new String[] {"CDSL", engine};', activity)
        self.assertIn('onNativeKeyDown', activity)
        self.assertIn('onNativeKeyUp', activity)

    def test_sdl_activity_resolves_engine_by_soname_for_uncompressed_apks(self):
        activity = (MODULE / 'src/main/java/com/oagin/chocdoom/ChocolateDoomActivity.java').read_text()
        self.assertIn('getMainSharedObject()', activity)
        self.assertIn('System.mapLibraryName(libraries[libraries.length - 1])', activity)
        self.assertIn('return extracted.isFile() ? extracted.getAbsolutePath() : soname;', activity)
        self.assertIn('useLegacyPackaging = false', (MODULE / 'build.gradle').read_text())

    def test_cmake_builds_four_shared_game_entrypoints_with_unique_sdl_name(self):
        cmake = (MODULE / 'src/main/cpp/CMakeLists.txt').read_text()
        source_cmake = (MODULE / 'src/main/cpp/vendor/chocolate-doom-master/src/CMakeLists.txt').read_text()
        self.assertIn('OUTPUT_NAME "CDSL"', cmake)
        self.assertIn('NO_SONAME TRUE', cmake)
        self.assertIn('LINKER:-soname,libCDSL.so', cmake)
        self.assertIn('-Wl,-z,max-page-size=16384', cmake)
        for target, output in [('doom', 'cdoom'), ('heretic', 'cheretic'), ('hexen', 'chexen'), ('strife', 'cstrife')]:
            self.assertRegex(source_cmake, rf'add_library\("\$\{{PROGRAM_PREFIX\}}{target}" SHARED')
            self.assertIn(f'OUTPUT_NAME "{output}"', source_cmake)
        self.assertIn('OAgin Android build must provide the pinned SDL2::SDL2 target',
                      (MODULE / 'src/main/cpp/vendor/chocolate-doom-master/CMakeLists.txt').read_text())

    def test_native_manifest_is_pending_until_five_android_arm64_libraries_are_verified(self):
        manifest = json.loads((MODULE / 'src/main/assets/chocolate/oagin-chocolate-doom-runtime.json').read_text())
        self.assertFalse(manifest['nativeBuildCompleted'])
        self.assertFalse(manifest['native16kAligned'])
        self.assertEqual(manifest['nativeBuildAbi'], '')
        self.assertEqual(manifest['nativeLibrariesPackaged'], [])
        self.assertEqual(set(manifest['nativeLibrariesExpected']), {
            'libCDSL.so', 'libcdoom.so', 'libcheretic.so', 'libchexen.so', 'libcstrife.so'})
        self.assertFalse(manifest['commercialGameDataBundled'])

    def test_android_native_build_is_fail_closed_and_integrated_into_global_build(self):
        build = (ROOT / 'scripts/build_chocolate_doom_android_arm64.sh').read_text()
        verify = (ROOT / 'scripts/verify_chocolate_doom_runtime.py').read_text()
        global_build = (ROOT / 'scripts/build_all_arm64_runtimes.sh').read_text()
        for name in ['chocolate-doom', 'chocolate-heretic', 'chocolate-hexen', 'chocolate-strife']:
            self.assertIn(name, build)
        self.assertIn('verify_chocolate_doom_runtime.py', build)
        self.assertIn('--attest', build)
        self.assertIn('nativeBuildCompleted', verify)
        self.assertIn('SDL_main', verify)
        self.assertIn('build_chocolate_doom_android_arm64.sh', global_build)
        self.assertIn('verify_arm64_runtime_matrix.py --require-all', global_build)

    def test_launch_plan_rejects_path_escape_and_checks_wad_headers(self):
        java = (APP / 'engine/chocolate/ChocolateDoomLaunchPlan.java').read_text()
        self.assertIn('requireInside(root, file', java)
        self.assertIn('mustBeIwad && !iwad', java)
        self.assertIn('WAD directory bounds are invalid', java)
        self.assertIn('Unsupported Chocolate Doom add-on type', java)
        self.assertIn('args.add("-iwad")', java)
        self.assertIn('args.add("-savedir")', java)

    def test_matrix_includes_chocolate_and_namespaced_sdl(self):
        matrix = (ROOT / 'scripts/verify_arm64_runtime_matrix.py').read_text(encoding='utf-8')
        self.assertIn('"Chocolate Doom"', matrix)
        self.assertIn('"libCDSL.so", "CDSL", "com.oagin.chocdoom.sdl"', matrix)
        result = subprocess.run([sys.executable, str(ROOT / 'scripts/verify_arm64_runtime_matrix.py')],
                                cwd=ROOT, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        expected = 0
        for manifest_path in (
            'openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json',
            'jk2mv-runtime/src/main/assets/jk2mv/oagin-jk2mv-runtime.json',
            'gzdoom-runtime/src/main/assets/oagin-gzdoom-runtime.json',
        ):
            manifest = json.loads((ROOT / manifest_path).read_text())
            expected += int(manifest.get('nativeBuildCompleted') is True
                            and manifest.get('native16kAligned') is True
                            and manifest.get('nativeBuildAbi') == 'arm64-v8a')
        self.assertIn('PENDING Chocolate Doom:', result.stdout)
        self.assertIn('Runtime matrix: {}/12'.format(expected), result.stdout)
        self.assertIn('PASS: SDL SONAMEs and Java/JNI packages are unique', result.stdout)
    def test_apk_verifier_accepts_exact_library_hashes_and_rejects_tampering(self):
        import importlib.util
        import tempfile
        import zipfile
        spec = importlib.util.spec_from_file_location('verify_chocolate_doom_apk', ROOT / 'scripts/verify_chocolate_doom_apk.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        libraries = ['libCDSL.so', 'libcdoom.so', 'libcheretic.so', 'libchexen.so', 'libcstrife.so']
        payloads = {name: (name + '-test-binary').encode() for name in libraries}
        import hashlib
        manifest = {
            'nativeBuildCompleted': True,
            'nativeBuildAbi': 'arm64-v8a',
            'native16kAligned': True,
            'nativeBuildMethod': 'oagin-cmake-android-ndk',
            'nativeLibrariesExpected': libraries,
            'nativeLibrariesPackaged': libraries,
            'nativeLibrarySha256': {name: hashlib.sha256(value).hexdigest() for name, value in payloads.items()},
        }
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            manifest_file = tmp / 'manifest.json'
            manifest_file.write_text(json.dumps(manifest))
            apk = tmp / 'test.apk'
            with zipfile.ZipFile(apk, 'w') as archive:
                archive.writestr('assets/chocolate/oagin-chocolate-doom-runtime.json', manifest_file.read_bytes())
                archive.writestr('classes.dex', b'dex test')
                for name, payload in payloads.items():
                    archive.writestr('lib/arm64-v8a/' + name, payload)
            self.assertEqual(module.verify_apk(apk, manifest_file), [])
            tampered_apk = tmp / 'tampered.apk'
            with zipfile.ZipFile(tampered_apk, 'w') as archive:
                archive.writestr('assets/chocolate/oagin-chocolate-doom-runtime.json', manifest_file.read_bytes())
                archive.writestr('classes.dex', b'dex test')
                for name, payload in payloads.items():
                    archive.writestr('lib/arm64-v8a/' + name, b'tampered' if name == 'libcdoom.so' else payload)
            self.assertTrue(any('APK native hash mismatch for libcdoom.so' in issue
                                for issue in module.verify_apk(tampered_apk, manifest_file)))

    def test_apk_verifier_checks_packaged_library_hashes_and_runtime_manifest(self):
        verifier = (ROOT / 'scripts/verify_chocolate_doom_apk.py').read_text()
        self.assertIn('nativeLibrarySha256', verifier)
        self.assertIn('nativeBuildAbi', verifier)
        self.assertIn('libSDL2.so leaked into APK', verifier)
        workflow = (ROOT / '.github/workflows/android-arm64-full-build.yml').read_text()
        aggregate = (ROOT / 'scripts/build_all_arm64_runtimes.sh').read_text()
        self.assertIn('build_oagin_all_arm64.sh', workflow)
        self.assertIn('verify_chocolate_doom_apk.py', aggregate)

    def test_android_build_requires_sdl_legacy_cpufeatures_source_explicitly(self):
        build = (ROOT / 'scripts/build_chocolate_doom_android_arm64.sh').read_text()
        self.assertIn('sources/android/cpufeatures/cpu-features.c', build)
        self.assertIn('SDL 2.32.10 source requires the NDK cpufeatures compatibility source', build)

    def test_chocolate_doom_manifest_has_no_binary_attestation_until_built(self):
        libdir = MODULE / 'src/main/jniLibs/arm64-v8a'
        self.assertEqual(list(libdir.glob('*.so')), [])
        verifier = (ROOT / 'scripts/verify_chocolate_doom_runtime.py').read_text()
        self.assertIn("if actual != sorted(EXPECTED)", verifier)
        self.assertIn('PT_LOAD alignment is not 16 KB', verifier)


if __name__ == '__main__':
    unittest.main()
