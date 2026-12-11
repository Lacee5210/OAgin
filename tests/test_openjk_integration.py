import hashlib
import importlib.util
import json
import os
import pathlib
import subprocess
import tempfile
import unittest
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]


class OpenJkIntegrationTests(unittest.TestCase):
    def test_both_jedi_titles_are_catalogued_to_openjk(self):
        catalog = (ROOT / 'app/src/main/java/com/oagin/app/catalog/GameCatalog.java').read_text()
        self.assertIn('game("jko", "Jedi Knight II: Jedi Outcast", "Jedi Knight", "openjk"', catalog)
        self.assertIn('game("jka", "Jedi Knight: Jedi Academy", "Jedi Knight", "openjk"', catalog)
        self.assertIn('game("jka-mp", "Jedi Academy Multiplayer", "Jedi Knight multiplayer", "openjk"', catalog)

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
        self.assertIn('assets" + index + ".pk3', plan)
        self.assertIn('archive mods are disabled', plan)
        self.assertIn('validatePk3(assets0)', plan)

    def test_jedi_academy_multiplayer_has_its_own_preloaded_native_client(self):
        spec = (ROOT / 'app/src/main/java/com/oagin/app/engine/openjk/OpenJkRuntimeSpec.java').read_text()
        plan = (ROOT / 'app/src/main/java/com/oagin/app/engine/openjk/OpenJkLaunchPlan.java').read_text()
        gate = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkActivity.java').read_text()
        host = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkSdlActivity.java').read_text()
        catalog = (ROOT / 'app/src/main/java/com/oagin/app/catalog/GameCatalog.java').read_text()
        self.assertIn('"jka-mp"', spec)
        self.assertIn('"jka-mp"', plan)
        self.assertIn('assets" + index + ".pk3', plan)
        self.assertIn('assets" + index + ".pk3', gate)
        self.assertIn('new String[] {"OJK2", "GL", "jampgame", "cgame", "ui", "rd-vanilla", "openjk"}', host)
        self.assertIn('jka-mp', catalog)

    def test_gradle_bootstraps_pinned_jk2mv_before_cmake_configuration(self):
        gradle = (ROOT / 'openjk-runtime/build.gradle').read_text()
        self.assertIn("scripts/bootstrap_jk2mv_android.sh", gradle)
        self.assertIn("tasks.register('bootstrapJk2MvAndroid', Exec)", gradle)
        self.assertIn('dependsOn bootstrapOpenJk', gradle)
        self.assertIn('dependsOn bootstrapOpenJk, bootstrapJk2Mv', gradle)
        self.assertIn('task.dependsOn bootstrapJk2Mv', gradle)
        bootstrap = (ROOT / 'scripts/bootstrap_jk2mv_android.sh').read_text()
        self.assertIn('7d601454c3db68492289d4d4e3dc30bff39e4246', bootstrap)
        self.assertIn('4c7c463638192aead1ff3de8a88cc5de266bf3a2', bootstrap)

    def test_jk2mv_asset_cmake_patch_is_idempotent_and_bootstrap_is_single_owner(self):
        patcher_path = ROOT / 'tools/patch_jk2mv_android.py'
        patcher_source = patcher_path.read_text()
        expected_patch = '# OAGIN_ANDROID_JK2MV_ASSETS_ROOT\\nDIR "${CMAKE_CURRENT_SOURCE_DIR}"'
        self.assertIn(expected_patch, patcher_source)

        spec = importlib.util.spec_from_file_location('oagin_jk2mv_patcher', patcher_path)
        patcher = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(patcher)
        with tempfile.TemporaryDirectory() as tmp:
            cmake_file = pathlib.Path(tmp) / 'CMakeLists.txt'
            cmake_file.write_text('DIR "${CMAKE_SOURCE_DIR}/assets"\n')
            for _ in range(2):
                patcher.replace_once(
                    cmake_file,
                    'DIR "${CMAKE_SOURCE_DIR}/assets"',
                    '# OAGIN_ANDROID_JK2MV_ASSETS_ROOT\nDIR "${CMAKE_CURRENT_SOURCE_DIR}"',
                    'OAGIN_ANDROID_JK2MV_ASSETS_ROOT')
            self.assertEqual(
                cmake_file.read_text(),
                '# OAGIN_ANDROID_JK2MV_ASSETS_ROOT\nDIR "${CMAKE_CURRENT_SOURCE_DIR}"\n')

        openjk_bootstrap = (ROOT / 'scripts/bootstrap_openjk_android_dependencies.sh').read_text()
        gradle = (ROOT / 'openjk-runtime/build.gradle').read_text()
        self.assertNotIn('bootstrap_jk2mv_android.sh', openjk_bootstrap)
        self.assertIn("tasks.register('bootstrapJk2MvAndroid', Exec)", gradle)
        self.assertIn('dependsOn bootstrapOpenJk', gradle)

    def test_openjk_mp_vm_loader_patch_is_scoped_to_sys_load_game_dll(self):
        patcher_path = ROOT / 'tools/patch_openjk_android.py'
        spec = importlib.util.spec_from_file_location('oagin_openjk_patcher_vm_scope', patcher_path)
        patcher = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(patcher)

        source_text = """void *Sys_LoadLegacyGameDll(const char *name) {
    Com_sprintf(filename, sizeof(filename), "%s" ARCH_STRING DLL_EXT, name);
}
void *Sys_LoadGameDll( const char *name, GetModuleAPIProc **moduleAPI ) {
    Com_sprintf (filename, sizeof(filename), "%s" ARCH_STRING DLL_EXT, name);
    *moduleAPI = (GetModuleAPIProc *)Sys_LoadFunction(libHandle, "GetModuleAPI");
}
"""
        patcher_source = patcher_path.read_text()
        self.assertIn('replace_once_after(', patcher_source)
        self.assertIn('Sys_LoadGameDll( const char *name, GetModuleAPIProc **moduleAPI )', patcher_source)

        with tempfile.TemporaryDirectory() as tmp:
            source = pathlib.Path(tmp) / 'sys_main.cpp'
            source.write_text(source_text)
            patcher.replace_once_after(
                source,
                'void *Sys_LoadGameDll( const char *name, GetModuleAPIProc **moduleAPI )',
                '    Com_sprintf (filename, sizeof(filename), "%s" ARCH_STRING DLL_EXT, name);' + chr(10),
                '''// OAGIN_ANDROID_NATIVE_PORT_MP_VM_LOAD
#if defined(__ANDROID__)
    Com_sprintf(filename, sizeof(filename), "lib%s.so", name);
#else
    Com_sprintf (filename, sizeof(filename), "%s" ARCH_STRING DLL_EXT, name);
''',
                'OAGIN_ANDROID_NATIVE_PORT_MP_VM_LOAD')
            patcher.inject_before(
                source,
                '    *moduleAPI = (GetModuleAPIProc *)Sys_LoadFunction(libHandle, "GetModuleAPI");',
                '#endif // OAGIN_ANDROID_NATIVE_PORT_MP_VM_LOAD_END' + chr(10),
                'OAGIN_ANDROID_NATIVE_PORT_MP_VM_LOAD_END')
            patched = source.read_text()
            legacy, mp = patched.split('void *Sys_LoadGameDll', 1)
            self.assertNotIn('OAGIN_ANDROID_NATIVE_PORT_MP_VM_LOAD', legacy)
            self.assertIn('OAGIN_ANDROID_NATIVE_PORT_MP_VM_LOAD', mp)
            self.assertLess(mp.index('#if defined(__ANDROID__)'), mp.index('#endif // OAGIN_ANDROID_NATIVE_PORT_MP_VM_LOAD_END'))
            self.assertLess(mp.index('#endif // OAGIN_ANDROID_NATIVE_PORT_MP_VM_LOAD_END'),
                            mp.index('*moduleAPI ='))
            self.assertEqual(patched.count('OAGIN_ANDROID_NATIVE_PORT_MP_VM_LOAD'), 2)

    def test_android_openjk_patch_excludes_linux_oss_headers_from_mp3_helper(self):
        patcher_path = ROOT / 'tools/patch_openjk_android.py'
        patcher_source = patcher_path.read_text()
        self.assertIn('root / "codemp/mp3code/towave.c"', patcher_source)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_DISABLE_OSS_TOWAVE', patcher_source)

        spec = importlib.util.spec_from_file_location('oagin_openjk_patcher_oss', patcher_path)
        patcher = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(patcher)
        upstream_block = (
            '#ifdef __linux__' + chr(10)
            + '#include <sys/ioctl.h>' + chr(10)
            + '#include <sys/soundcard.h>' + chr(10)
            + '#include <fcntl.h>' + chr(10)
            + '#include <errno.h>' + chr(10)
            + '#endif' + chr(10)
        )
        android_block = (
            '// OAGIN_ANDROID_NATIVE_PORT_DISABLE_OSS_TOWAVE' + chr(10)
            + '#if defined(__linux__) && !defined(__ANDROID__)' + chr(10)
            + '#include <sys/ioctl.h>' + chr(10)
            + '#include <sys/soundcard.h>' + chr(10)
            + '#include <fcntl.h>' + chr(10)
            + '#include <errno.h>' + chr(10)
            + '#endif' + chr(10)
        )
        with tempfile.TemporaryDirectory() as tmp:
            source = pathlib.Path(tmp) / 'towave.c'
            source.write_text('/* upstream towave helper */' + chr(10) + upstream_block)
            patcher.replace_once(
                source, upstream_block, android_block,
                'OAGIN_ANDROID_NATIVE_PORT_DISABLE_OSS_TOWAVE')
            patched = source.read_text()
            self.assertIn('#if defined(__linux__) && !defined(__ANDROID__)', patched)
            self.assertIn('// OAGIN_ANDROID_NATIVE_PORT_DISABLE_OSS_TOWAVE', patched)
            self.assertNotIn('#ifdef __linux__', patched)
            patcher.replace_once(
                source, upstream_block, android_block,
                'OAGIN_ANDROID_NATIVE_PORT_DISABLE_OSS_TOWAVE')
            self.assertEqual(patched, source.read_text())

    def test_jk2mv_qvm_tools_are_imported_from_native_host_build(self):
        patcher_path = ROOT / 'tools/patch_jk2mv_android.py'
        patcher_source = patcher_path.read_text()
        self.assertIn('OAGIN_ANDROID_MVSDK_HOST_TOOLS', patcher_source)
        self.assertIn('add_executable(${_oagin_vm_tool} IMPORTED GLOBAL)', patcher_source)
        self.assertIn('IMPORTED_LOCATION "${_oagin_host_tool}"', patcher_source)

        spec = importlib.util.spec_from_file_location('oagin_jk2mv_host_tool_patcher', patcher_path)
        patcher = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(patcher)
        upstream = 'if(BuildQVMs)' + chr(10) + chr(9) + 'add_subdirectory("tools")' + chr(10) + 'endif()' + chr(10)
        with tempfile.TemporaryDirectory() as tmp:
            cmake_file = pathlib.Path(tmp) / 'CMakeLists.txt'
            cmake_file.write_text(upstream)
            replacement = (
                '# OAGIN_ANDROID_MVSDK_HOST_TOOLS' + chr(10)
                + 'if(BuildQVMs)' + chr(10)
                + '  if(OAGIN_ANDROID)' + chr(10)
                + '    if(NOT OAGIN_MVSDK_HOST_TOOLS_DIR)' + chr(10)
                + '      message(FATAL_ERROR "missing host tools")' + chr(10)
                + '    endif()' + chr(10)
                + '    add_executable(q3lcc IMPORTED GLOBAL)' + chr(10)
                + '  else()' + chr(10)
                + '    add_subdirectory("tools")' + chr(10)
                + '  endif()' + chr(10)
                + 'endif()' + chr(10)
            )
            patcher.replace_once(cmake_file, upstream, replacement, 'OAGIN_ANDROID_MVSDK_HOST_TOOLS')
            patched = cmake_file.read_text()
            self.assertIn('add_executable(q3lcc IMPORTED GLOBAL)', patched)
            self.assertIn('add_subdirectory("tools")', patched)
            patcher.replace_once(cmake_file, upstream, replacement, 'OAGIN_ANDROID_MVSDK_HOST_TOOLS')
            self.assertEqual(patched, cmake_file.read_text())

        host_script = (ROOT / 'scripts/build_jk2mv_host_tools.sh').read_text()
        for name in ('q3lcc', 'q3cpp', 'q3rcc', 'q3asm'):
            self.assertIn(name, host_script)
        self.assertIn('project(OAginJK2MVHostTools LANGUAGES C)', host_script)

    def test_gradle_builds_jk2mv_host_tools_before_android_cmake(self):
        gradle = (ROOT / 'openjk-runtime/build.gradle').read_text()
        self.assertIn("tasks.register('buildJk2MvHostTools', Exec)", gradle)
        self.assertIn('dependsOn bootstrapJk2Mv', gradle)
        self.assertIn('task.dependsOn bootstrapJk2Mv, buildJk2MvHostTools', gradle)
        self.assertIn('OAGIN_MVSDK_HOST_TOOLS_DIR', gradle)

    def test_android_native_engines_build_in_independent_jobs_and_reuse_gzdoom_cache(self):
        workflow = (ROOT / '.github/workflows/android-arm64-package-verified.yml').read_text()
        self.assertIn('build-gzdoom-arm64:', workflow)
        self.assertIn('build-openjk-arm64:', workflow)
        self.assertIn('needs: [select-artifacts, build-gzdoom-arm64, build-openjk-arm64]', workflow)
        self.assertIn('actions/cache/restore@v4', workflow)
        self.assertIn('actions/cache/save@v4', workflow)
        self.assertIn('OAgin-native-gzdoom-${{ github.sha }}', workflow)
        self.assertIn('OAgin-native-openjk-${{ github.sha }}', workflow)
        package = workflow.split('  package-arm64-apk:', 1)[1]
        self.assertNotIn('scripts/build_gzdoom_native.sh', package)
        self.assertNotIn('scripts/build_openjk_android.sh', package)
        self.assertIn('actions/download-artifact@v4', package)

    def test_openjk_build_compiles_qvm_host_tools_before_android_cmake(self):
        builder = (ROOT / 'scripts/build_openjk_android.sh').read_text()
        verifier = (ROOT / 'scripts/verify_openjk_cmake_configure.sh').read_text()
        gradle = (ROOT / 'openjk-runtime/build.gradle').read_text()
        bootstrap = builder.index('bash scripts/bootstrap_jk2mv_android.sh')
        host_tools = builder.index('bash scripts/build_jk2mv_host_tools.sh')
        native_cmake = builder.index(':openjk-runtime:externalNativeBuildDebug')
        self.assertLess(bootstrap, host_tools)
        self.assertLess(host_tools, native_cmake)
        self.assertIn('--output "$ROOT/openjk-runtime/build/jk2mv-host-tools"', builder)
        self.assertIn('OAGIN_MVSDK_HOST_TOOLS_DIR="$HOST_TOOLS_DIR/bin"', verifier)
        self.assertIn("outputs.files(['q3lcc', 'q3cpp', 'q3rcc', 'q3asm']", gradle)

    def test_jk2mv_mongoose_include_path_uses_nested_project_directory(self):
        patcher_path = ROOT / 'tools/patch_jk2mv_android.py'
        patcher_source = patcher_path.read_text()
        self.assertIn('source / "libs/mongoose/CMakeLists.txt"', patcher_source)
        self.assertIn('source / "libs/mongoose/include/mongoose.h"', patcher_source)
        self.assertIn('OAGIN_ANDROID_JK2MV_MONGOOSE_INCLUDE', patcher_source)
        self.assertIn(
            'set(MONGOOSE_INCLUDE_DIRS ${CMAKE_CURRENT_SOURCE_DIR}/include/ PARENT_SCOPE)',
            patcher_source,
        )

        spec = importlib.util.spec_from_file_location('oagin_jk2mv_mongoose_patcher', patcher_path)
        patcher = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(patcher)
        upstream = (
            'set(MONGOOSE_INCLUDE_DIRS ${CMAKE_SOURCE_DIR}/libs/mongoose/include/ PARENT_SCOPE)'
            + chr(10)
        )
        replacement = (
            '# OAGIN_ANDROID_JK2MV_MONGOOSE_INCLUDE' + chr(10)
            + 'set(MONGOOSE_INCLUDE_DIRS ${CMAKE_CURRENT_SOURCE_DIR}/include/ PARENT_SCOPE)'
        )
        with tempfile.TemporaryDirectory() as tmp:
            cmake_file = pathlib.Path(tmp) / 'CMakeLists.txt'
            cmake_file.write_text(upstream)
            patcher.replace_once(
                cmake_file, upstream.rstrip(chr(10)), replacement,
                'OAGIN_ANDROID_JK2MV_MONGOOSE_INCLUDE')
            patched = cmake_file.read_text()
            self.assertIn(replacement, patched)
            patcher.replace_once(
                cmake_file, upstream.rstrip(chr(10)), replacement,
                'OAGIN_ANDROID_JK2MV_MONGOOSE_INCLUDE')
            self.assertEqual(patched, cmake_file.read_text())

    def test_jk2mv_reuses_openjk_bundled_jpeg_headers_for_android(self):
        patcher = (ROOT / 'tools/patch_jk2mv_android.py').read_text()
        self.assertIn('source.parent / "OpenJK/lib/jpeg-9a/include/jpeglib.h"', patcher)
        self.assertIn('set(JPEG_INCLUDE_DIR "${CMAKE_SOURCE_DIR}/lib/jpeg-9a/include")', patcher)
        self.assertIn('"${CMAKE_SOURCE_DIR}/lib/jpeg-9a/include"', patcher)

    def test_jk2mv_reuses_openjk_bundled_png_headers_for_android(self):
        patcher = (ROOT / 'tools/patch_jk2mv_android.py').read_text()
        self.assertIn('source.parent / "OpenJK/lib/libpng/include/png.h"', patcher)
        self.assertIn('set(PNG_INCLUDE_DIRS "${CMAKE_SOURCE_DIR}/lib/libpng/include")', patcher)
        self.assertIn('"${CMAKE_SOURCE_DIR}/lib/libpng/include"', patcher)

    def test_jk2mv_uses_sdl_audio_instead_of_openal_on_android(self):
        patcher_path = ROOT / 'tools/patch_jk2mv_android.py'
        patcher_source = patcher_path.read_text()
        self.assertIn('source / "src/client/snd_local.h"', patcher_source)
        self.assertIn('OAGIN_ANDROID_JK2MV_SDL_AUDIO_BACKEND', patcher_source)
        self.assertIn('#if !defined(ANDROID) && !defined(__ANDROID__)', patcher_source)
        self.assertIn('sdl/sdl_sound.cpp', patcher_source)

        spec = importlib.util.spec_from_file_location('oagin_jk2mv_patcher_audio', patcher_path)
        patcher = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(patcher)
        with tempfile.TemporaryDirectory() as tmp:
            sound_header = pathlib.Path(tmp) / 'snd_local.h'
            sound_header.write_text('#define USE_OPENAL' + chr(10))
            for _ in range(2):
                patcher.replace_once(
                    sound_header,
                    '#define USE_OPENAL' + chr(10),
                    '''// OAGIN_ANDROID_JK2MV_SDL_AUDIO_BACKEND
#if !defined(ANDROID) && !defined(__ANDROID__)
#define USE_OPENAL
#endif
''',
                    'OAGIN_ANDROID_JK2MV_SDL_AUDIO_BACKEND')
            patched = sound_header.read_text()
            self.assertEqual(patched.count('OAGIN_ANDROID_JK2MV_SDL_AUDIO_BACKEND'), 1)
            self.assertEqual(patched.count('#define USE_OPENAL'), 1)
            self.assertIn('#if !defined(ANDROID) && !defined(__ANDROID__)', patched)

    def test_gzdoom_native_inventory_includes_prebuilt_sdl2_dependency(self):
        manifest = json.loads(
            (ROOT / 'gzdoom-runtime/src/main/assets/oagin-gzdoom-runtime.json').read_text()
        )
        self.assertIn('libSDL2.so', manifest['nativeLibrariesExpected'])
        workflow = (ROOT / '.github/workflows/android-arm64-package-verified.yml').read_text()
        self.assertIn('Reconcile cached GZDoom manifest with the SDL2 runtime', workflow)
        self.assertIn('libSDL2.so', workflow)

    def test_jedi_outcast_multiplayer_is_in_the_openjk_cmake_target_graph(self):
        patcher = (ROOT / 'tools/patch_openjk_android.py').read_text()
        verifier = (ROOT / 'scripts/verify_openjk_cmake_configure.sh').read_text()
        self.assertIn('OAGIN_ANDROID_JK2MV_SUBDIRECTORY', patcher)
        self.assertIn('add_subdirectory("${OAGIN_JK2MV_SOURCE_DIR}"', patcher)
        self.assertIn('jk2mvmp', verifier)
        self.assertIn('jk2mvmenu', verifier)
        self.assertIn('oagin-jk2mv/src/CMakeFiles/jk2mvmp.dir/link.txt', verifier)
        self.assertIn('oagin-jk2mv/src/CMakeFiles/jk2mvmenu.dir/link.txt', verifier)

    def test_combined_apk_verifier_resolves_shared_jk2mv_libraries_from_openjk(self):
        verifier = (ROOT / 'scripts/verify_oagin_arm64_apk.py').read_text()
        self.assertIn('"Jedi Outcast MP": {', verifier)
        self.assertIn('"libOJK2.so": "openjk-runtime/src/main/jniLibs/arm64-v8a/libOJK2.so"', verifier)
        self.assertIn('"libGL.so": "openjk-runtime/src/main/jniLibs/arm64-v8a/libGL.so"', verifier)
        self.assertIn('"libc++_shared.so": "openjk-runtime/src/main/jniLibs/arm64-v8a/libc++_shared.so"', verifier)
        self.assertIn('EXTERNAL_LIBRARY_DIRS.get(engine, {}).get(name)', verifier)

    def test_jedi_outcast_multiplayer_assets_are_found_outside_native_library_folder(self):
        builder = (ROOT / 'scripts/build_jk2mv_android.sh').read_text()
        self.assertIn('JK2MV_BUILD_ROOT="$(dirname "$CMAKE_OUT")"', builder)
        self.assertIn('find "$JK2MV_BUILD_ROOT" -type f -path \'*/base/assetsmv.pk3\'', builder)
        self.assertIn('find "$JK2MV_BUILD_ROOT" -type f -path \'*/base/assetsmv2.pk3\'', builder)
        self.assertNotIn('find "$CMAKE_OUT" -type f -path \'*/base/assetsmv.pk3\'', builder)

    def test_jedi_outcast_multiplayer_manifest_attests_shared_cxx_runtime(self):
        spec = (ROOT / 'app/src/main/java/com/oagin/app/engine/jk2mv/Jk2MvRuntimeSpec.java').read_text()
        builder = (ROOT / 'scripts/build_jk2mv_android.sh').read_text()
        apk_verifier = (ROOT / 'scripts/verify_jk2mv_apk.sh').read_text()
        for name in ('libOJK2.so', 'libGL.so', 'libjk2mvmp.so', 'libjk2mvmenu.so', 'libc++_shared.so'):
            self.assertIn(name, spec)
            self.assertIn(name, apk_verifier)
        self.assertIn('SHARED_SDL="$ROOT/openjk-runtime/src/main/jniLibs/arm64-v8a/libOJK2.so"', builder)
        self.assertIn('SHARED_GL="$ROOT/openjk-runtime/src/main/jniLibs/arm64-v8a/libGL.so"', builder)
        self.assertIn('SHARED_CXX="$ROOT/openjk-runtime/src/main/jniLibs/arm64-v8a/libc++_shared.so"', builder)
        self.assertIn('packaged_expected = expected | {path.name for path in shared_runtime}', builder)
        self.assertIn('shared_runtime = [shared_sdl, shared_gl, shared_cxx]', builder)
        self.assertIn('"nativeLibrarySha256":', builder)
        self.assertIn('"libc++_shared.so"', apk_verifier)

    def test_both_jedi_multiplayer_catalog_entries_use_complete_per_install_asset_validation(self):
        catalog = (ROOT / 'app/src/main/java/com/oagin/app/catalog/GameCatalog.java').read_text()
        self.assertIn('"jko-mp".equals(game.id) && !hasCompleteJediMpAssets(matches,', catalog)
        self.assertIn('"assets0.pk3", "assets1.pk3", "assets2.pk3", "assets5.pk3"', catalog)
        self.assertIn('"jka-mp".equals(game.id) && !hasCompleteJediMpAssets(matches,', catalog)
        self.assertIn('foundByBase.computeIfAbsent(candidatePrefix', catalog)
        self.assertNotIn('hasCompleteJediOutcastMpAssets', catalog)

    def test_jedi_academy_multiplayer_detection_requires_complete_base_assets(self):
        catalog = (ROOT / 'app/src/main/java/com/oagin/app/catalog/GameCatalog.java').read_text()
        self.assertIn('"jka-mp".equals(game.id) && !hasCompleteJediMpAssets(matches,', catalog)
        self.assertIn('"assets0.pk3", "assets1.pk3", "assets2.pk3", "assets3.pk3"', catalog)
        self.assertIn('Jedi Academy Multiplayer needs assets0.pk3 through assets3.pk3 together', catalog)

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
        self.assertIn('add_library(${ProjectName} SHARED ${SPEngineFiles})', engine_cmake)
        self.assertIn('OAGIN_GL4ES_SOURCE_DIR', renderer_cmake)
        self.assertIn('Sys_LoadAndroidNativeLibrary', sys_main)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_GL4ES_PROC_RESOLVER', window)
        loader = sys_main[sys_main.index('void *Sys_LoadDll( const char *name'):sys_main.index('#if defined(MACOS_X) && !defined(_JK2EXE)')]
        self.assertLess(loader.index('COM_CompareExtension( name, ".pk3" )'),
                        loader.index('OAGIN_ANDROID_NATIVE_PORT_LIBRARY_CALL'))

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
        self.assertIn("#define GIT_TAG \"archive-f68fcd6815f4\"", verifier)

    def test_native_build_script_fails_closed_and_verifies_before_apk(self):
        script = (ROOT / 'scripts/build_openjk_android.sh').read_text()
        self.assertIn('Pinned Android NDK $NDK_VERSION_REQUIRED was not found', script)
        self.assertIn('externalNativeBuildDebug', script)
        self.assertIn('verify_openjk_native.sh', script)
        self.assertIn('assembleDebug', script)
        self.assertIn('verify_openjk_apk.sh', script)
        self.assertLess(script.index('verify_openjk_native.sh'), script.index('assembleDebug'))

    def test_runtime_native_inventory_is_complete_and_not_attested_early(self):
        manifest = json.loads((ROOT / 'openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json').read_text())
        expected = {
            'libOJK2.so', 'libGL.so', 'libjagame.so', 'librdsp-vanilla.so', 'libopenjk_sp.so',
            'libjospgame.so', 'librdjosp-vanilla.so', 'libopenjo_sp.so',
            'libjampgame.so', 'libcgame.so', 'libui.so', 'librd-vanilla.so', 'libopenjk.so',
            'libc++_shared.so'
        }
        self.assertEqual(set(manifest['nativeLibrariesExpected']), expected)
        self.assertFalse(manifest['nativeBuildCompleted'])
        self.assertFalse(manifest['native16kAligned'])
        self.assertTrue(manifest['androidActivityImported'])
        self.assertFalse(manifest['androidSdlHostVerified'])
        self.assertEqual(manifest['nativeLibrariesPackaged'], [])
        self.assertEqual(manifest['nativeLibrarySha256'], {})

    def test_gradle_picks_attested_openjk_sdl_and_gl4es_libraries_when_cmake_emits_same_sonames(self):
        gradle = (ROOT / 'openjk-runtime/build.gradle').read_text()
        manifest = json.loads((ROOT / 'openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json').read_text())
        self.assertIn("pickFirsts += openJkManifest.nativeLibrariesExpected.collect", gradle)
        self.assertIn("name -> \"**/${name}\"", gradle)
        self.assertEqual(len(manifest['nativeLibrariesExpected']), len(set(manifest['nativeLibrariesExpected'])))
        self.assertIn('provenance-verified JNI bundle', gradle)
        self.assertFalse(manifest['nativeBuildCompleted'])
        self.assertEqual(manifest['nativeLibrariesPackaged'], [])
        self.assertEqual(manifest['nativeLibrarySha256'], {})
        self.assertEqual(len(manifest['nativeLibrariesExpected']), 14)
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
        self.assertIn('new String[] {"OJK2", "GL", "jospgame", "rdjosp-vanilla", "openjo_sp"}', host)
        self.assertIn('new String[] {"OJK2", "GL", "jagame", "rdsp-vanilla", "openjk_sp"}', host)
        self.assertIn('System.mapLibraryName(libraries[libraries.length - 1])', host)
        for library in ('libOJK2.so', 'libGL.so', 'libjagame.so', 'librdsp-vanilla.so',
                        'libopenjk_sp.so', 'libjospgame.so', 'librdjosp-vanilla.so',
                        'libopenjo_sp.so', 'libc++_shared.so'):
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

    def test_touch_fire_and_menu_tap_release_sdl_primary_button_state(self):
        controls = (ROOT / 'openjk-runtime/src/main/java/com/oagin/openjk/OpenJkTouchControls.java').read_text()
        shared = (ROOT / 'oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java').read_text()
        self.assertIn('extends OaginTouchControlsView', controls)
        self.assertIn('setPointerMouse(pointerId, button.mouseMask, true, x, y)', shared)
        self.assertIn('setPointerMouse(pointerId, button.mouseMask, false, x, y)', shared)
        self.assertIn('private void clickAt(float x, float y)', shared)
        self.assertIn('int clickedState = mouseButtonState | 1;', shared)
        self.assertIn('sink.mouse(clickedState, MotionEvent.ACTION_DOWN', shared)
        self.assertIn('sink.mouse(mouseButtonState, MotionEvent.ACTION_UP', shared)
        self.assertIn('int newlyReleased = before & ~targetState;', shared)
        self.assertIn('int newlyPressed = targetState & ~before;', shared)
        self.assertIn('currentState &= ~bit;', shared)
        self.assertIn('currentState |= bit;', shared)
        self.assertIn('sink.mouse(currentState, MotionEvent.ACTION_UP', shared)
        self.assertIn('sink.mouse(currentState, MotionEvent.ACTION_DOWN', shared)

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
        self.assertIn('Map<Integer, Set<Integer>> mouseOwners', controls)
        self.assertIn('int newlyPressed = targetState & ~before;', controls)
        self.assertIn('int newlyReleased = before & ~targetState;', controls)
        self.assertIn('if ((mouseButtonState & 1) != 0) return;', controls)
        self.assertIn('mouseOwners.clear();', controls)

    def test_virtual_joystick_has_a_single_pointer_owner(self):
        controls = (ROOT / 'oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java').read_text()
        self.assertIn('private int stickPointerId = -1;', controls)
        self.assertIn('stickPointerId == -1', controls)
        self.assertIn('if (stickPointerId == id) stickPointerId = -1;', controls)
        self.assertIn('sink.movement(0f, 0f);', controls)

    def test_app_gradle_disables_unused_builtin_kotlin_with_agp9_module_dsl(self):
        gradle = (ROOT / 'app/build.gradle').read_text()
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

    def test_sdl_java_importer_relocates_package_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            source = tmp / 'sdl-java'
            source.mkdir()
            for i in range(8):
                class_name = 'SDLActivity' if i == 0 else f'SDLFixture{i}'
                body = ('public class SDLActivity { public static native void nativeSetenv(String k, String v); '
                        'public static void onNativeMouse(int b, int a, float x, float y, boolean r) {} '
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
        self.assertIn('patch_openjk_sdl_jni.py', bootstrap)
        self.assertIn("SDL_JAVA_PREFIX com_oagin_openjk_sdl", bootstrap)

    def test_sdl_jni_patch_is_idempotent_and_fails_on_unknown_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            source = tmp / 'SDL_android.c'
            source.write_text(
                '#define SDL_JAVA_PREFIX                               org_libsdl_app\n'
                'register_methods(env, \"org/libsdl/app/SDLActivity\", a, 1);\n'
                'register_methods(env, \"org/libsdl/app/SDLInputConnection\", a, 1);\n'
                'register_methods(env, \"org/libsdl/app/SDLAudioManager\", a, 1);\n'
                'register_methods(env, \"org/libsdl/app/SDLControllerManager\", a, 1);\n',
                encoding='utf-8')
            script = ROOT / 'tools/patch_openjk_sdl_jni.py'
            for _ in range(2):
                subprocess.run(['python3', str(script), '--source', str(source)], check=True, capture_output=True, text=True)
            output = source.read_text(encoding='utf-8')
            prefix_line = next(line for line in output.splitlines() if line.lstrip().startswith('#define SDL_JAVA_PREFIX'))
            self.assertEqual(prefix_line.split()[:3], ['#define', 'SDL_JAVA_PREFIX', 'com_oagin_openjk_sdl'])
            self.assertIn('com/oagin/openjk/sdl/SDLActivity', output)
            self.assertNotIn('org/libsdl/app', output)
            source.write_text('/* unknown SDL source */\n', encoding='utf-8')
            result = subprocess.run(['python3', str(script), '--source', str(source)], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)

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
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_MP_SHARED_ENGINE', patcher)
        self.assertIn('OAGIN_ANDROID_NATIVE_PORT_MP_VM_LOAD', patcher)
        self.assertIn('if (!library) library = Sys_LoadLibrary(libraryName);', engine_source)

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
            'shared/sys/sys_main.cpp', 'code/client/cl_main.cpp',
            'code/rd-vanilla/qgl.h', 'shared/sdl/sdl_window.cpp',
            'codemp/CMakeLists.txt', 'codemp/client/cl_main.cpp', 'codemp/rd-vanilla/CMakeLists.txt',
            'codemp/rd-vanilla/qgl.h', 'codemp/game/CMakeLists.txt',
            'codemp/cgame/CMakeLists.txt', 'codemp/ui/CMakeLists.txt',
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
            loader = source[source.index('void *Sys_LoadDll( const char *name'):source.index('#if defined(MACOS_X) && !defined(_JK2EXE)')]
            self.assertLess(loader.index('COM_CompareExtension( name, ".pk3" )'),
                            loader.index('OAGIN_ANDROID_NATIVE_PORT_LIBRARY_CALL'))
            cmake = (root / 'CMakeLists.txt').read_text()
            self.assertIn('OAGIN_ANDROID_NATIVE_PORT_SOURCE_IDENTITY', cmake)
            self.assertIn('using pinned OpenJK source identity', cmake)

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
        self.assertIn("'if (!library) library = Sys_LoadLibrary(libraryName);'", verifier)
        self.assertIn("'OAGIN_ANDROID_NATIVE_PORT_GAME_DLL_SONAME_FALLBACK'", verifier)
        self.assertIn("'if (!libHandle) libHandle = Sys_LoadAndroidNativeLibrary(filename);'", verifier)
        self.assertIn("'OAGIN_ANDROID_NATIVE_PORT_MP_VM_LOAD'", verifier)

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
        self.assertIn('versionCode 39', gradle)
        self.assertIn("versionName '0.5.31'", gradle)


    def test_launcher_and_about_labels_match_current_app_version(self):
        source = (ROOT / 'app/src/main/java/com/oagin/app/MainActivity.java').read_text()
        self.assertIn('ANDROID FPS PLATFORM  ·  v0.5.31', source)
        self.assertIn('App version: 0.5.31', source)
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

    def test_package_workflow_installs_the_exact_android_cmake_required_by_openjk(self):
        workflow = (ROOT / '.github/workflows/android-arm64-package-verified.yml').read_text()
        self.assertIn("'cmake;3.22.1'", workflow)
        self.assertIn('Install Android SDK, CMake 3.22.1 and pinned NDK toolchains', workflow)
        builder = (ROOT / 'scripts/build_openjk_android.sh').read_text()
        self.assertIn('cmake/3.22.1/bin/cmake', builder)
        self.assertIn('Android SDK CMake 3.22.1 is missing', builder)

    def test_uploaded_openjk_archive_hash_matches_provenance(self):
        source = pathlib.Path('/mnt/data/OpenJK-master.zip')
        if not source.exists():
            self.skipTest('Uploaded OpenJK archive is not mounted in this environment.')
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        manifest = json.loads((ROOT / 'openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json').read_text())
        self.assertEqual(digest, manifest['sourceArchiveSha256'])


if __name__ == '__main__':
    unittest.main()
