import contextlib
import hashlib
import importlib.util
import io
import json
import os
import pathlib
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]


def make_gzdoom_test_dex(
    game_superclass="Lcom/oagin/gzdoom/sdl2012/SDLActivity;",
    extra_strings=(),
):
    game = "Lcom/msa/freedoom/Game;"
    sdl = "Lcom/oagin/gzdoom/sdl2012/SDLActivity;"
    native = "Lcom/oagin/gzdoom/sdl/NativeLib;"
    yamagi_activity = "Lcom/oagin/yamagi/YamagiActivity;"
    yamagi_sdl = "Lcom/oagin/yamagi/sdl/SDLActivity;"
    rtcw_launch_activity = "Lcom/oagin/rtcw/RtcwLaunchActivity;"
    rtcw_sdl_activity = "Lcom/oagin/rtcw/RtcwSdlActivity;"
    rtcw_sdl = "Lcom/oagin/rtcw/sdl/SDLActivity;"
    activity = "Landroid/app/Activity;"
    object_class = "Ljava/lang/Object;"
    type_descriptors = sorted({
        game, sdl, native, yamagi_activity, yamagi_sdl,
        rtcw_launch_activity, rtcw_sdl_activity, rtcw_sdl,
        activity, object_class, game_superclass
    })
    strings = sorted(set(type_descriptors).union(extra_strings))
    string_index = {value: i for i, value in enumerate(strings)}
    type_index = {value: i for i, value in enumerate(type_descriptors)}
    string_ids_off = 0x70
    type_ids_off = string_ids_off + len(strings) * 4
    class_defs_off = type_ids_off + len(type_descriptors) * 4
    data_off = class_defs_off + 8 * 32

    string_data = bytearray()
    string_offsets = []
    for value in strings:
        string_offsets.append(data_off + len(string_data))
        encoded = value.encode("utf-8")
        # All fixture strings are ASCII, so DEX UTF-16 length equals byte length.
        string_data.append(len(value))
        string_data.extend(encoded)
        string_data.append(0)

    dex = bytearray(data_off)
    dex.extend(string_data)
    dex[:8] = b"dex\n039\0"
    struct.pack_into("<III", dex, 0x20, len(dex), 0x70, 0x12345678)
    struct.pack_into("<II", dex, 0x38, len(strings), string_ids_off)
    struct.pack_into("<II", dex, 0x40, len(type_descriptors), type_ids_off)
    struct.pack_into("<II", dex, 0x60, 8, class_defs_off)
    struct.pack_into("<II", dex, 0x68, len(string_data), data_off)

    for i, offset in enumerate(string_offsets):
        struct.pack_into("<I", dex, string_ids_off + i * 4, offset)
    for i, descriptor in enumerate(type_descriptors):
        struct.pack_into("<I", dex, type_ids_off + i * 4, string_index[descriptor])

    class_items = sorted((
        (game, game_superclass),
        (sdl, activity),
        (native, object_class),
        (yamagi_activity, yamagi_sdl),
        (yamagi_sdl, activity),
        (rtcw_launch_activity, activity),
        (rtcw_sdl_activity, rtcw_sdl),
        (rtcw_sdl, activity),
    ), key=lambda item: type_index[item[0]])
    for i, (class_name, superclass) in enumerate(class_items):
        class_index = type_index[class_name]
        superclass_index = type_index[superclass]
        struct.pack_into(
            "<8I", dex, class_defs_off + i * 32,
            class_index, 1, superclass_index, 0, 0xffffffff, 0, 0, 0,
        )
    return bytes(dex)


class Arm64RuntimeMatrixTests(unittest.TestCase):
    def test_all_integrated_runtime_modules_are_arm64_restricted(self):
        app = (ROOT / 'app/build.gradle').read_text()
        self.assertIn("abiFilters 'arm64-v8a'", app)
        modules = ('gzdoom-runtime', 'fteqw-runtime', 'xash3d-runtime', 'openjk-runtime', 'chocolate-doom-runtime', 'uhexen2-runtime', 'serioussam-runtime', 'quakespasm-runtime', 'ioquake3-runtime', 'dhewm3-runtime', 'yamagi-runtime', 'doom3bfg-runtime', 'rtcw-runtime')
        for module in modules:
            with self.subTest(module=module):
                gradle = (ROOT / module / 'build.gradle').read_text()
                self.assertIn("abiFilters 'arm64-v8a'", gradle)

    def test_runtime_provenance_manifests_exist_for_every_integrated_engine(self):
        manifests = (
            'gzdoom-runtime/src/main/assets/oagin-gzdoom-runtime.json',
            'fteqw-runtime/src/main/assets/fte/oagin-fteqw-runtime.json',
            'xash3d-runtime/src/main/assets/xash/oagin-xash3d-runtime.json',
            'openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json',
            'chocolate-doom-runtime/src/main/assets/chocolate/oagin-chocolate-doom-runtime.json',
            'uhexen2-runtime/src/main/assets/uhexen2/oagin-uhexen2-runtime.json',
            'serioussam-runtime/src/main/assets/serioussam/oagin-serioussam-runtime.json',
            'quakespasm-runtime/src/main/assets/quakespasm/oagin-quakespasm-runtime.json',
            'ioquake3-runtime/src/main/assets/ioquake3/oagin-ioquake3-runtime.json',
            'dhewm3-runtime/src/main/assets/dhewm3/oagin-dhewm3-runtime.json',
            'yamagi-runtime/src/main/assets/yamagi/oagin-yamagi-runtime.json',
            'doom3bfg-runtime/src/main/assets/doom3bfg/oagin-doom3bfg-runtime.json',
            'rtcw-runtime/src/main/assets/rtcw/oagin-rtcw-runtime.json',
        )
        for relative in manifests:
            with self.subTest(manifest=relative):
                data = json.loads((ROOT / relative).read_text())
                # NativeBuildAbi is the configured target; nativeBuildCompleted is the separate attestation.
                self.assertEqual(data.get('nativeBuildAbi'), 'arm64-v8a' if data.get('nativeBuildCompleted') or 'serioussam-runtime/' in relative or 'yamagi-runtime/' in relative else '')
                self.assertIsInstance(data.get('nativeBuildCompleted'), bool)

    def test_openjk_native_inventory_is_structurally_verified_but_device_test_pending(self):
        manifest = json.loads((ROOT / 'openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json').read_text())
        expected = {
            'libOJK2.so', 'libGL.so', 'libjagame.so', 'librdsp-vanilla.so', 'libopenjk_sp.so',
            'libjospgame.so', 'librdjosp-vanilla.so', 'libopenjo_sp.so',
            'libjampgame.so', 'libcgame.so', 'libui.so', 'librd-vanilla.so', 'libopenjk_mp.so',
            'libjk2mpgame_arm64.so', 'libcgame_arm64.so', 'libui_arm64.so',
            'libjk2mvmenu_arm64.so', 'libjk2mvmp.so', 'libc++_shared.so'
        }
        require_native = os.environ.get('OAGIN_REQUIRE_OPENJK_NATIVE') == '1'
        self.assertFalse(manifest['androidSdlHostVerified'])
        if require_native:
            self.assertTrue(manifest['nativeBuildCompleted'])
            self.assertTrue(manifest['native16kAligned'])
            self.assertEqual(manifest['nativeBuildAbi'], 'arm64-v8a')
            self.assertEqual(set(manifest['nativeLibrariesExpected']), expected)
            self.assertEqual(set(manifest['nativeLibrariesPackaged']), expected)
            for library in expected:
                self.assertTrue((ROOT / 'openjk-runtime/src/main/jniLibs/arm64-v8a' / library).is_file(), library)
        else:
            self.assertFalse(manifest['nativeBuildCompleted'])
            self.assertFalse(manifest['native16kAligned'])
            self.assertEqual(set(manifest['nativeLibrariesExpected']), expected)
            self.assertEqual(manifest['nativeLibrariesPackaged'], [])
    def test_apk_packaging_restores_only_previous_runtime_payloads_without_overwriting_fresh_manifests(self):
        for workflow in (
            '.github/workflows/android-arm64-per-engine.yml',
            '.github/workflows/android-arm64-package-verified.yml',
        ):
            with self.subTest(workflow=workflow):
                source = (ROOT / workflow).read_text(encoding='utf-8')
                self.assertNotIn('cp -a previous-engine-runtimes/. .', source)
                self.assertIn('restore_previous_runtime() {', source)
                self.assertIn('rm -rf "$current/src/main/jniLibs/arm64-v8a"', source)
                self.assertIn('cp -a "$previous/src/main/jniLibs/arm64-v8a" "$current/src/main/jniLibs/"', source)
                self.assertIn('cp -f "$previous/$manifest" "$current/$manifest"', source)
                self.assertIn(
                    'restore_previous_runtime xash3d-runtime src/main/assets/xash/oagin-xash3d-runtime.json',
                    source,
                )
                for module in ('fteqw-runtime', 'gzdoom-runtime', 'openjk-runtime'):
                    self.assertNotIn(f'restore_previous_runtime {module} ', source)
                self.assertIn('scripts/download_engine_release_artifact.py', source)
                self.assertNotIn('rm -rf "$module"', source)
                self.assertNotIn('cp -a "previous-engine-runtimes/$module" "$module"', source)
                # Only Xash3D is still taken from the older diagnostic bundle.
                # All other engines are restored from independent, checksummed per-engine assets.
                self.assertIn(
                    'restore_previous_runtime xash3d-runtime src/main/assets/xash/oagin-xash3d-runtime.json',
                    source,
                )
                for module in ('fteqw-runtime', 'gzdoom-runtime', 'openjk-runtime'):
                    self.assertNotIn(f'restore_previous_runtime {module} ', source)
                self.assertIn('scripts/download_engine_release_artifact.py', source)
        package_workflow = (ROOT / '.github/workflows/android-arm64-package-verified.yml').read_text(encoding='utf-8')
        self.assertIn('Restore thirteen independently built ARM64 engine artifacts', package_workflow)
        self.assertIn('Validate thirteen successful isolated engine run IDs', package_workflow)
        self.assertIn('"rtcw": "rtcw"', package_workflow)
        self.assertIn('Refresh RTCW Core audit mirror after C++ unification and hash attestation', package_workflow)
        self.assertIn('Save current ioquake3 OpenArena support-pack provenance', package_workflow)
        self.assertIn('Restore checked-out OpenArena support metadata after native artifact extraction', package_workflow)
        self.assertIn('androidSupportPackSha256', package_workflow)
        self.assertIn('pak7-android.pk3', package_workflow)

    def test_matrix_audit_reports_pending_runtimes_until_the_current_openjk_bundle_is_built(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / 'scripts/verify_arm64_runtime_matrix.py')],
            cwd=ROOT, text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        require_native = os.environ.get('OAGIN_REQUIRE_OPENJK_NATIVE') == '1'
        expected = 12 if require_native else 0
        self.assertIn(('PASS OpenJK:' if require_native else 'PENDING OpenJK:'), result.stdout)
        status = 'PASS ' if require_native else 'PENDING '
        for engine in ('GZDoom', 'FTEQW', 'Xash3D', 'Chocolate Doom', 'uHexen2',
                       'Serious Sam', 'QuakeSpasm', 'ioquake3', 'dhewm3', 'Yamagi Quake II'):
            self.assertIn(status + engine + ':', result.stdout)
        self.assertIn('Runtime matrix: {}/12'.format(expected), result.stdout)
        self.assertIn('PASS: SDL SONAMEs and Java/JNI packages are unique', result.stdout)
        self.assertNotIn('CONFLICT native SONAME', result.stdout)
    def test_runtime_matrix_checks_manifest_declared_library_name_collisions(self):
        source = (ROOT / 'scripts/verify_arm64_runtime_matrix.py').read_text()
        self.assertIn('declared_owners.setdefault(library, []).append(engine)', source)
        self.assertIn('for name, owners in sorted(declared_owners.items())', source)
        self.assertIn('CONFLICT declared native basename', source)
        self.assertIn('native-library basename collisions in declared inventories', source)
        self.assertIn('declared_ready.setdefault(library, []).append(completed and aligned and abi)', source)
        self.assertIn('DEFER libc++_shared.so declaration identity check until all owning runtimes are verified', source)

    def test_runtime_matrix_defers_libcxx_binary_collision_until_all_owners_are_ready(self):
        source = (ROOT / 'scripts/verify_arm64_runtime_matrix.py').read_text()
        self.assertIn('if name == "libc++_shared.so":', source)
        self.assertIn('declared_owner_names = declared_owners.get(name, [])', source)
        self.assertIn('len(ready) != len(declared_owner_names) or not all(ready)', source)
        self.assertIn(
            'DEFER libc++_shared.so binary collision check until all owning runtimes are verified and unified',
            source,
        )
        self.assertIn('if len(hashes) == 1:', source)
        self.assertIn('"libstdc++.so"', source)

    def test_strict_matrix_audit_requires_all_fourteen_runtimes(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / 'scripts/verify_arm64_runtime_matrix.py'), '--require-all'],
            cwd=ROOT, text=True, capture_output=True,
        )
        require_native = os.environ.get('OAGIN_REQUIRE_OPENJK_NATIVE') == '1'
        quake4_built = (ROOT / 'quake4-runtime/src/main/assets/quake4/oagin-quake4-runtime.json').is_file()
        bfg_manifest = json.loads((ROOT / 'doom3bfg-runtime/src/main/assets/doom3bfg/oagin-doom3bfg-runtime.json').read_text())
        bfg_built = bfg_manifest.get('nativeBuildCompleted') is True
        expected_verified = 14 if require_native and quake4_built and bfg_built else 13 if require_native and quake4_built else 12 if require_native else 0
        expected_code = 0 if require_native and quake4_built and bfg_built else 1
        self.assertEqual(result.returncode, expected_code, result.stdout + result.stderr)
        self.assertIn('Runtime matrix: {}/14'.format(expected_verified), result.stdout)
        self.assertIn('PASS: SDL SONAMEs and Java/JNI packages are unique', result.stdout)
        self.assertNotIn('CONFLICT native SONAME', result.stdout)
    def test_all_runtime_build_flow_fails_before_package_on_missing_dependencies(self):
        script = (ROOT / 'scripts/build_all_arm64_runtimes.sh').read_text()
        for engine_build in (
            'build_fteqw_native.sh', 'build_gzdoom_native.sh',
            'build_xash3d_upstream_android.sh', 'build_openjk_android.sh', 'build_chocolate_doom_android_arm64.sh',
            'build_uhexen2_android_arm64.sh', 'build_serioussam_android_arm64.sh', 'build_quakespasm_android_arm64.sh', 'build_ioquake3_android_arm64.sh', 'build_dhewm3_android_arm64.sh', 'build_yamagi_android_arm64.sh',
        ):
            self.assertIn(engine_build, script)
        self.assertIn('verify_arm64_runtime_matrix.py --require-all', script)
        self.assertLess(script.index('verify_arm64_runtime_matrix.py --require-all'), script.index(':app:assembleDebug'))
        self.assertIn('OAGIN_GZDOOM_COMMIT', script)
        self.assertIn('XASH3D_SOURCE_DIR', script)
        self.assertIn('GL4ES_SOURCE_DIR', script)
        self.assertIn('GL4ES_EXPECTED_COMMIT', script)


    def test_sdl_sonames_and_java_jni_packages_are_unique(self):
        aliases = {
            'GZDoom': ('libGZDM.so', 'GZDM', 'com.oagin.gzdoom.sdl'),
            'Xash3D': ('libXSH2.so', 'XSH2', 'org.libsdl.app'),
            'OpenJK': ('libOJK2.so', 'OJK2', 'com.oagin.openjk.sdl'),
            'Chocolate Doom': ('libCDSL.so', 'CDSL', 'com.oagin.chocdoom.sdl'),
            'uHexen2': ('libH2SL.so', 'H2SL', 'com.oagin.uhexen2.sdl'),
            'QuakeSpasm': ('libQS2S.so', 'QS2S', 'com.oagin.quakespasm.sdl'),
            'ioquake3': ('libQ3SL.so', 'Q3SL', 'com.oagin.ioquake3.sdl'),
            'dhewm3': ('libD3SL.so', 'D3SL', 'com.oagin.dhewm3.sdl'),
            'Yamagi Quake II': ('libYQ2S.so', 'YQ2S', 'com.oagin.yamagi.sdl'),
        }
        sonames = []
        packages = []
        for engine, manifest_path in (
            ('GZDoom', 'gzdoom-runtime/src/main/assets/oagin-gzdoom-runtime.json'),
            ('Xash3D', 'xash3d-runtime/src/main/assets/xash/oagin-xash3d-runtime.json'),
            ('OpenJK', 'openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json'),
            ('Chocolate Doom', 'chocolate-doom-runtime/src/main/assets/chocolate/oagin-chocolate-doom-runtime.json'),
            ('uHexen2', 'uhexen2-runtime/src/main/assets/uhexen2/oagin-uhexen2-runtime.json'),
            ('QuakeSpasm', 'quakespasm-runtime/src/main/assets/quakespasm/oagin-quakespasm-runtime.json'),
            ('ioquake3', 'ioquake3-runtime/src/main/assets/ioquake3/oagin-ioquake3-runtime.json'),
            ('dhewm3', 'dhewm3-runtime/src/main/assets/dhewm3/oagin-dhewm3-runtime.json'),
            ('Yamagi Quake II', 'yamagi-runtime/src/main/assets/yamagi/oagin-yamagi-runtime.json'),
        ):
            data = json.loads((ROOT / manifest_path).read_text())
            soname, loader, package = aliases[engine]
            self.assertEqual(data['sdlSoname'], soname)
            self.assertEqual(data['sdlLoadLibraryName'], loader)
            self.assertEqual(data['sdlJavaPackage'], package)
            sonames.append(soname)
            packages.append(package)
        self.assertEqual(len(sonames), len(set(sonames)))
        self.assertEqual(len(packages), len(set(packages)))

    def test_runtime_matrix_rejects_colliding_manifest_only_library_names(self):
        spec = importlib.util.spec_from_file_location(
            'verify_arm64_runtime_matrix_collision_fixture', ROOT / 'scripts/verify_arm64_runtime_matrix.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            (root / 'settings.gradle').write_text("include ':app'\n" + ''.join(
                f"include ':{item['module']}'\n" for item in module.ENGINES.values()), encoding='utf-8')
            (root / 'app').mkdir()
            (root / 'app/build.gradle').write_text("ndk { abiFilters 'arm64-v8a' }\n", encoding='utf-8')
            for engine, engine_spec in module.ENGINES.items():
                module_root = root / engine_spec['module']
                module_root.mkdir()
                (module_root / 'build.gradle').write_text("ndk { abiFilters 'arm64-v8a' }\n", encoding='utf-8')
                manifest_path = module_root / engine_spec['manifest']
                manifest_path.parent.mkdir(parents=True)
                source_manifest = ROOT / engine_spec['module'] / engine_spec['manifest']
                # Quake 4 is built in a separate job; source-only regression fixtures
                # must still exercise the collision check before that artifact exists.
                if engine == 'Quake 4' and not source_manifest.is_file():
                    continue
                shutil.copyfile(source_manifest, manifest_path)
                (module_root / engine_spec['library_dir']).mkdir(parents=True)
            fte_manifest_path = root / module.ENGINES['FTEQW']['module'] / module.ENGINES['FTEQW']['manifest']
            fte_manifest = json.loads(fte_manifest_path.read_text())
            fte_manifest['nativeLibrariesExpected'].append('libopenjk_sp.so')
            fte_manifest_path.write_text(json.dumps(fte_manifest), encoding='utf-8')
            output = io.StringIO()
            with mock.patch.object(module, 'ROOT', root), mock.patch.object(sys, 'argv', ['verify_arm64_runtime_matrix.py']), contextlib.redirect_stdout(output):
                result = module.main()
            self.assertEqual(result, 1)
            self.assertIn('CONFLICT declared native basename libopenjk_sp.so', output.getvalue())

    def test_engine_runtime_specs_use_the_engine_specific_sdl_loader_and_file_names(self):
        openjk = (ROOT / 'app/src/main/java/com/oagin/app/engine/openjk/OpenJkRuntimeSpec.java').read_text()
        xash_spec = (ROOT / 'app/src/main/java/com/oagin/app/engine/xash3d/Xash3dRuntimeSpec.java').read_text()
        xash_status = (ROOT / 'app/src/main/java/com/oagin/app/engine/xash3d/Xash3dRuntimeStatus.java').read_text()
        gzdoom = (ROOT / 'app/src/main/java/com/oagin/app/engine/gzdoom/GzdoomRuntimeSpec.java').read_text()
        uhexen = (ROOT / 'app/src/main/java/com/oagin/app/engine/uhexen2/UHexen2RuntimeSpec.java').read_text()
        quake = (ROOT / 'app/src/main/java/com/oagin/app/engine/quakespasm/QuakeSpasmRuntimeSpec.java').read_text()
        self.assertIn('"libOJK2.so"', openjk)
        self.assertNotIn('libSDL2.so', openjk)
        self.assertIn('{"XSH2", "xash"}', xash_spec)
        self.assertIn('found.contains("libXSH2.so")', xash_status)
        self.assertIn('"GZDM"', gzdoom)
        self.assertNotIn('"SDL2"', gzdoom)
        self.assertIn('"libH2SL.so"', uhexen)
        self.assertIn('"H2SL"', uhexen)
        self.assertIn('com.oagin.uhexen2.sdl', uhexen)
        self.assertIn('libQS2S.so', quake)
        self.assertIn('QS2S', quake)
        self.assertIn('com.oagin.quakespasm.sdl', quake)
        for engine_status, soname, loader, package in (
            ('openjk/OpenJkRuntimeStatus.java', 'libOJK2.so', 'OJK2', 'com.oagin.openjk.sdl'),
            ('xash3d/Xash3dRuntimeStatus.java', 'libXSH2.so', 'XSH2', 'org.libsdl.app'),
            ('gzdoom/GzdoomRuntimeStatus.java', 'libGZDM.so', 'GZDM', 'com.oagin.gzdoom.sdl'),
        ):
            status_source = (ROOT / 'app/src/main/java/com/oagin/app/engine' / engine_status).read_text()
            self.assertIn('"' + soname + '"', status_source)
            self.assertIn('"' + loader + '"', status_source)
            self.assertIn('"' + package + '"', status_source)

    def test_xash3d_sdl_placeholder_is_not_attested_as_an_imported_runtime(self):
        manifest = json.loads((ROOT / 'xash3d-runtime/src/main/assets/xash/oagin-xash3d-runtime.json').read_text())
        self.assertFalse(manifest['sdlJavaSourcesImported'])
        self.assertFalse(manifest['oaginActivityImported'])
        placeholder = (ROOT / 'xash3d-runtime/src/main/java/org/libsdl/app/SDLActivity.java').read_text()
        self.assertIn('Compile-only placeholder', placeholder)
        self.assertFalse(list((ROOT / 'xash3d-runtime/src/main/java/org/libsdl/app').glob('SDLFixture*.java')))
        activity = (ROOT / 'xash3d-runtime/src/main/java/su/xash/engine/XashActivity.java').read_text()
        self.assertIn('"XSH2", "xash"', activity)

    def test_xash3d_native_pipeline_rewrites_and_verifies_soname(self):
        build = (ROOT / 'scripts/build_xash3d_upstream_android.sh').read_text()
        verifier = (ROOT / 'scripts/verify_xash3d_native.sh').read_text()
        importer = (ROOT / 'scripts/import_xash3d_sdl_java.sh').read_text()
        self.assertIn('29.0.14206865', (ROOT / 'docs/VALIDATION_0.5.16.md').read_text())
        self.assertIn('--alias libXSH2.so', build)
        self.assertIn('verify_xash3d_native.sh', build)
        self.assertIn('write_xash3d_provenance.py', build)
        self.assertIn('return len(loads), decoded_needed, decoded_sonames', verifier)
        self.assertIn('DT_SONAME mismatch', verifier)
        self.assertIn('libXSH2.so', verifier)
        self.assertIn('"libstdc++.so"', verifier)
        self.assertIn('meta/system_libs.json', verifier)
        self.assertIn('Android system-STL stub', verifier)
        self.assertIn('"XSH2"', importer)
        self.assertLess(build.index('cp "$TMP"/*.so "$DEST"/'), build.index('verify_xash3d_native.sh" "$DEST"'))

    def test_gzdoom_import_pipeline_relocates_sdl_java_and_jni_packages(self):
        script = (ROOT / 'scripts/import_gzdoom_runtime.sh').read_text()
        self.assertIn('tools/relocate_sdl_java_package.py', script)
        self.assertIn('--from-package org.libsdl.app', script)
        self.assertIn('--to-package com.oagin.gzdoom.sdl', script)
        self.assertIn('--native-root "$RUNTIME/jni"', script)
        self.assertIn('libGZDM.so', (ROOT / 'gzdoom-runtime/src/main/assets/oagin-gzdoom-runtime.json').read_text())

    def test_gzdoom_importer_fails_closed_on_unrelocated_game_superclass(self):
        script = (ROOT / 'scripts/import_gzdoom_runtime.sh').read_text(encoding='utf-8')
        self.assertIn('com/oagin/gzdoom/sdl2012/SDLActivity.java', script)
        self.assertIn('new_reference = "com.oagin.gzdoom.sdl2012.SDLActivity"', script)
        self.assertIn('org.libsdl.app2012.SDLActivity', script)
        self.assertIn('refusing to build an APK', script)

    def test_sdl_package_relocator_moves_java_tree_and_rewrites_jni_symbols(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            java = root / 'java'
            native = root / 'jni'
            old = java / 'org/libsdl/app'
            old2012 = java / 'org/libsdl/app2012'
            old.mkdir(parents=True)
            old2012.mkdir(parents=True)
            native.mkdir()
            (old / 'SDLActivity.java').write_text(
                'package org.libsdl.app;\nimport org.libsdl.app.SDL;\nclass SDLActivity {}\n', encoding='utf-8')
            (old2012 / 'SDLActivity.java').write_text(
                'package org.libsdl.app2012;\nclass SDLActivity2012 {}\n', encoding='utf-8')
            game_package = java / 'com/msa/freedoom'
            game_package.mkdir(parents=True)
            (game_package / 'Game.kt').write_text(
                'package com.msa.freedoom\\n'
                'import org.libsdl.app2012.SDLActivity\\n'
                'class Game : SDLActivity()\\n', encoding='utf-8')
            (native / 'SDL_android.c').write_text(
                '#ifdef OPENTOUCH_SDL_EXTRA\n'
                '#define SDL_JAVA_PREFIX org_libsdl_app2012\n'
                '#else\n'
                '#define SDL_JAVA_PREFIX org_libsdl_app\n'
                '#endif\n'
                'Java_org_libsdl_app_SDLActivity_nativeInit\n'
                'FindClass("org/libsdl/app/SDLActivity")\n'
                'Java_org_libsdl_app2012_SDLActivity_nativeInit\n', encoding='utf-8')
            subprocess.run([
                sys.executable, str(ROOT / 'tools/relocate_sdl_java_package.py'),
                '--java-root', str(java), '--native-root', str(native),
                '--from-package', 'org.libsdl.app', '--to-package', 'com.oagin.gzdoom.sdl',
            ], check=True, text=True, capture_output=True)
            moved = java / 'com/oagin/gzdoom/sdl/SDLActivity.java'
            moved2012 = java / 'com/oagin/gzdoom/sdl2012/SDLActivity.java'
            self.assertTrue(moved.is_file())
            self.assertTrue(moved2012.is_file())
            self.assertIn('package com.oagin.gzdoom.sdl;', moved.read_text())
            self.assertIn('package com.oagin.gzdoom.sdl2012;', moved2012.read_text())
            game_text = (game_package / 'Game.kt').read_text()
            self.assertIn('import com.oagin.gzdoom.sdl2012.SDLActivity', game_text)
            self.assertIn('class Game : SDLActivity()', game_text)
            self.assertNotIn('org.libsdl.app2012', game_text)
            native_text = (native / 'SDL_android.c').read_text()
            self.assertIn('Java_com_oagin_gzdoom_sdl_SDLActivity_nativeInit', native_text)
            self.assertIn('com/oagin/gzdoom/sdl/SDLActivity', native_text)
            self.assertIn('Java_com_oagin_gzdoom_sdl2012_SDLActivity_nativeInit', native_text)
            self.assertIn('#define SDL_JAVA_PREFIX com_oagin_gzdoom_sdl2012', native_text)
            self.assertIn('#define SDL_JAVA_PREFIX com_oagin_gzdoom_sdl', native_text)
            self.assertNotIn('org_libsdl_app', native_text)
            self.assertNotIn('org.libsdl.app', native_text)

    def _run_combined_apk_verifier_fixture(
        self, tamper_asset=False, stale_gzdoom_super=False, stale_gzdoom_string=False,
        bundle_yamagi_library=False, bundle_yamagi_manifest=False,
    ):
        script = ROOT / 'scripts/verify_oagin_arm64_apk.py'
        spec = importlib.util.spec_from_file_location('verify_oagin_arm64_apk_fixture', script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            apk_path = root / 'fixture.apk'
            apk_entries = {}
            for engine, module_name in (
                ('GZDoom', 'gzdoom-runtime'), ('FTEQW', 'fteqw-runtime'),
                ('Xash3D', 'xash3d-runtime'), ('OpenJK', 'openjk-runtime'),
                ('Chocolate Doom', 'chocolate-doom-runtime'), ('uHexen2', 'uhexen2-runtime'),
                ('Serious Sam', 'serioussam-runtime'), ('QuakeSpasm', 'quakespasm-runtime'),
                ('ioquake3', 'ioquake3-runtime'), ('dhewm3', 'dhewm3-runtime'), ('Yamagi Quake II', 'yamagi-runtime'),
            ):
                library_name = 'lib' + engine.lower().replace(' ', '_') + '.so'
                library_data = (engine + '-native-fixture').encode()
                library_dir = root / module.LIBRARY_DIRS[engine]
                library_dir.mkdir(parents=True, exist_ok=True)
                (library_dir / library_name).write_bytes(library_data)
                asset_name = engine.lower() + '/fixture/engine.dat'
                asset_data = (engine + '-asset-fixture').encode()
                asset_dir = root / module.LIBRARY_DIRS[engine].replace('/jniLibs/arm64-v8a', '/assets')
                (asset_dir / asset_name).parent.mkdir(parents=True, exist_ok=True)
                (asset_dir / asset_name).write_bytes(asset_data)
                digest_lib = hashlib.sha256(library_data).hexdigest()
                digest_asset = hashlib.sha256(asset_data).hexdigest()
                manifest_path = root / module.MANIFESTS[engine]
                manifest_path.parent.mkdir(parents=True, exist_ok=True)
                manifest_path.write_text(json.dumps({
                    'nativeBuildCompleted': True,
                    'native16kAligned': True,
                    'nativeBuildAbi': 'arm64-v8a',
                    'nativeLibrariesExpected': [library_name],
                    'nativeLibrariesPackaged': [library_name],
                    'nativeLibrarySha256': {library_name: digest_lib},
                    'engineAssets': [asset_name],
                    'engineAssetSha256': {asset_name: digest_asset},
                }))
                # Yamagi is a Core-only native payload: retain its verified source
                # fixture for the manifest hash check, but never place its .so in the APK.
                if engine != 'Yamagi Quake II':
                    apk_entries['lib/arm64-v8a/' + library_name] = library_data
                apk_entries['assets/' + asset_name] = b'altered-asset' if tamper_asset and engine == 'FTEQW' else asset_data
            # The verifier checks the actual Game -> relocated SDLActivity
            # superclass relationship from DEX class_defs, not just string presence.
            game_super = ('Lorg/libsdl/app2012/SDLActivity;' if stale_gzdoom_super
                          else 'Lcom/oagin/gzdoom/sdl2012/SDLActivity;')
            extra_strings = (
                ["org.libsdl.app2012.SDLActivity"] if stale_gzdoom_string else []
            )
            if bundle_yamagi_library:
                apk_entries['lib/arm64-v8a/libYQ2S.so'] = b'forbidden-yamagi-native'
            if bundle_yamagi_manifest:
                apk_entries['assets/yamagi/oagin-yamagi-runtime.json'] = b'{}'
            apk_entries['classes.dex'] = make_gzdoom_test_dex(game_super, extra_strings)
            with zipfile.ZipFile(apk_path, 'w') as archive:
                for name, content in apk_entries.items():
                    archive.writestr(name, content)
            with mock.patch.object(module, 'ROOT', root), mock.patch.object(sys, 'argv', [str(script), str(apk_path)]):
                return module.main()


    def test_combined_apk_verifier_rejects_yamagi_native_core_library(self):
        with self.assertRaises(SystemExit) as error:
            self._run_combined_apk_verifier_fixture(bundle_yamagi_library=True)
        self.assertIn("Yamagi native libraries and provenance manifest must be supplied by the Engine Core",
                      str(error.exception))

    def test_combined_apk_verifier_rejects_yamagi_core_manifest_asset(self):
        with self.assertRaises(SystemExit) as error:
            self._run_combined_apk_verifier_fixture(bundle_yamagi_manifest=True)
        self.assertIn("Yamagi native libraries and provenance manifest must be supplied by the Engine Core",
                      str(error.exception))

    def test_combined_apk_verifier_checks_asset_hashes_as_well_as_library_hashes(self):
        self.assertEqual(self._run_combined_apk_verifier_fixture(), 0)

    def test_combined_apk_verifier_rejects_gzdoom_game_with_old_sdl_superclass(self):
        with self.assertRaises(SystemExit) as error:
            self._run_combined_apk_verifier_fixture(stale_gzdoom_super=True)
        self.assertIn("GZDoom Game has the wrong direct SDL superclass", str(error.exception))

    def test_combined_apk_verifier_rejects_reflective_old_sdl_class_name_string(self):
        with self.assertRaises(SystemExit) as error:
            self._run_combined_apk_verifier_fixture(stale_gzdoom_string=True)
        self.assertIn("stale upstream GZDoom SDL class-name strings in DEX", str(error.exception))

    def test_combined_apk_verifier_rejects_tampered_engine_asset(self):
        with self.assertRaises(SystemExit) as error:
            self._run_combined_apk_verifier_fixture(tamper_asset=True)
        self.assertIn('runtime support asset differs', str(error.exception))

    def test_combined_apk_verifier_requires_all_engine_manifests(self):
        source = (ROOT / 'scripts/verify_oagin_arm64_apk.py').read_text()
        self.assertIn('GZDoom', source)
        self.assertIn('FTEQW', source)
        self.assertIn('Xash3D', source)
        self.assertIn('OpenJK', source)
        self.assertIn('Serious Sam', source)
        self.assertIn('QuakeSpasm', source)
        self.assertIn('ioquake3', source)
        self.assertIn('dhewm3', source)
        self.assertIn('nativeBuildCompleted', source)
        self.assertIn('native16kAligned', source)
        self.assertIn('non-ARM64 .so', source)


    def test_uhexen2_source_preparation_is_pinned_and_exposes_sdl_main(self):
        script = subprocess.run(
            [sys.executable, str(ROOT / 'scripts/prepare_uhexen2_source.py'),
             '--root', str(ROOT / 'uhexen2-runtime/src/main/cpp/vendor/uhexen2-master'),
             '--archive', str(ROOT / 'third_party/sources/uhexen2-master.zip')],
            cwd=ROOT, text=True, capture_output=True,
        )
        self.assertEqual(script.returncode, 0, script.stdout + script.stderr)
        native = (ROOT / 'uhexen2-runtime/src/main/cpp/vendor/uhexen2-master/engine/hexen2/sys_unix.c').read_text()
        self.assertIn('int SDL_main (int argc, char **argv)', native)
        self.assertIn('OAGIN_ANDROID_BASEDIR_OVERRIDE', native)
        self.assertIn('host_parms->argv[arg]', native)

    def test_uhexen2_runtime_is_present_as_a_real_fail_closed_android_module(self):
        module = ROOT / 'uhexen2-runtime'
        gradle = (module / 'build.gradle').read_text()
        manifest = json.loads((module / 'src/main/assets/uhexen2/oagin-uhexen2-runtime.json').read_text())
        spec = (ROOT / 'app/src/main/java/com/oagin/app/engine/uhexen2/UHexen2RuntimeSpec.java').read_text()
        activity = (module / 'src/main/java/com/oagin/uhexen2/UHexen2Activity.java').read_text()
        self.assertIn("abiFilters 'arm64-v8a'", gradle)
        self.assertEqual(manifest['nativeLibrariesExpected'], ['libH2SL.so', 'libuhexen2.so'])
        self.assertFalse(manifest['nativeBuildCompleted'])
        self.assertTrue(manifest['upstreamSdl2PatchExperimental'])
        self.assertIn('hexen2-portals', spec)
        self.assertIn('getMainFunction', (module / 'src/main/java/com/oagin/uhexen2/sdl/SDLActivity.java').read_text())
        self.assertIn('"H2SL", "uhexen2"', activity)
        self.assertFalse(list((module / 'src/main/jniLibs/arm64-v8a').glob('*.so')) if (module / 'src/main/jniLibs/arm64-v8a').exists() else [])

    def test_uhexen2_module_contains_only_its_own_relocated_sdl_java_package(self):
        module = ROOT / 'uhexen2-runtime/src/main/java'
        packages = set()
        for source in module.rglob('*.java'):
            for line in source.read_text(encoding='utf-8').splitlines():
                if line.startswith('package '):
                    packages.add(line.removeprefix('package ').removesuffix(';'))
                    break
        self.assertEqual(packages, {'com.oagin.uhexen2', 'com.oagin.uhexen2.sdl'})
        self.assertFalse((module / 'com/oagin/chocdoom').exists())

    def test_uhexen2_shared_touch_profile_matches_the_upstream_default_bindings(self):
        activity = (ROOT / 'uhexen2-runtime/src/main/java/com/oagin/uhexen2/UHexen2Activity.java').read_text()
        defaults = (ROOT / 'uhexen2-runtime/src/main/cpp/vendor/uhexen2-master/gamecode/res/h2/default.cfg').read_text()
        self.assertIn('bind\t/\t\t+jump', defaults)
        self.assertIn('bind\tENTER\t\t"invuse"', defaults)
        self.assertIn('bind\tSPACE\t\t+crouch', defaults)
        self.assertIn('config.jumpKey = KeyEvent.KEYCODE_SLASH', activity)
        self.assertIn('config.useKey = KeyEvent.KEYCODE_ENTER', activity)
        self.assertIn('config.crouchKey = KeyEvent.KEYCODE_SPACE', activity)
        self.assertIn('extends SDLActivity', activity)
        self.assertIn('new OaginTouchControlsView.InputSink()', activity)

    def test_uhexen2_build_requires_pinned_ndk_and_verifies_api29_16k_elf(self):
        build = (ROOT / 'scripts/build_uhexen2_android_arm64.sh').read_text()
        verifier = (ROOT / 'scripts/verify_uhexen2_runtime.py').read_text()
        status = (ROOT / 'app/src/main/java/com/oagin/app/engine/uhexen2/UHexen2RuntimeStatus.java').read_text()
        self.assertIn('28.2.13676358', build)
        self.assertIn('--target=aarch64-linux-android29', build)
        self.assertIn('OAGIN_NDK_CLANG', build)
        self.assertIn('windows-x86_64', (ROOT / 'scripts/android_ndk_host.sh').read_text())
        self.assertIn('OAGIN_SDL_ANDROID_ACTIVITY=1', build)
        self.assertIn('max-page-size=16384', build)
        self.assertIn('nativeBuildCompleted', verifier)
        self.assertIn("'androidApi29Verified': True", verifier)
        self.assertIn('androidApi29Verified', status)

    def test_uhexen2_apk_verifier_checks_pinned_inventory_and_embedded_manifest(self):
        verifier = (ROOT / 'scripts/verify_uhexen2_apk.py').read_text()
        self.assertIn("'libH2SL.so', 'libuhexen2.so'", verifier)
        self.assertIn('assets/uhexen2/oagin-uhexen2-runtime.json', verifier)
        self.assertIn('nativeLibrarySha256', verifier)
        self.assertIn('DT_NEEDED', (ROOT / 'scripts/verify_uhexen2_runtime.py').read_text())


    def test_gzdoom_activity_and_exact_native_elf_inventory_contract(self):
        spec = ROOT / 'app/src/main/java/com/oagin/app/engine/gzdoom/GzdoomRuntimeSpec.java'
        status = ROOT / 'app/src/main/java/com/oagin/app/engine/gzdoom/GzdoomRuntimeStatus.java'
        spec_source = spec.read_text(encoding='utf-8')
        status_source = status.read_text(encoding='utf-8')
        self.assertIn('REQUIRED_NATIVE_LIBRARY_FILES', spec_source)
        self.assertIn('isValidNativeLibraryInventory', spec_source)
        self.assertIn('com.oagin.gzdoom.sdl2012.SDLActivity', spec_source)
        self.assertIn('arrayMatchesAsSet(manifest.optJSONArray("nativeLibrariesExpected"), GzdoomRuntimeSpec.REQUIRED_NATIVE_LIBRARY_FILES)', status_source)
        self.assertIn('Class.forName(GzdoomRuntimeSpec.SDL_ACTIVITY_CLASS', status_source)
        self.assertIn('gameActivity.getSuperclass() == sdlActivity', status_source)
        self.assertNotIn('Class.forName("org.libsdl.app2012.SDLActivity"', status_source)
        adapter = (ROOT / 'app/src/main/java/com/oagin/app/engine/gzdoom/GzdoomRuntimeAdapter.java').read_text(encoding="utf-8")
        self.assertIn('GZDOOM_ACTIVITY_PREFLIGHT', adapter)
        self.assertIn('GZDOOM_RUNTIME_BLOCKED', adapter)
        consumer_rules = (ROOT / 'gzdoom-runtime/consumer-rules.pro').read_text(encoding='utf-8')
        self.assertIn('com.oagin.gzdoom.sdl2012.**', consumer_rules)
        self.assertIn('com.oagin.gzdoom.sdl.NativeLib', consumer_rules)
        self.assertNotIn('org.libsdl.app2012', consumer_rules)

        if not shutil.which('javac') or not shutil.which('java'):
            self.skipTest('JDK is required for the GZDoom native inventory harness.')
        harness = ROOT / 'tests/java/GzdoomRuntimeInventoryHarness.java'
        with tempfile.TemporaryDirectory() as temporary:
            compile_result = subprocess.run(
                ['javac', '-d', temporary, str(spec), str(harness)],
                cwd=ROOT, text=True, capture_output=True,
            )
            self.assertEqual(compile_result.returncode, 0, compile_result.stdout + compile_result.stderr)
            run_result = subprocess.run(
                ['java', '-cp', temporary, 'GzdoomRuntimeInventoryHarness'],
                cwd=ROOT, text=True, capture_output=True,
            )
            self.assertEqual(run_result.returncode, 0, run_result.stdout + run_result.stderr)
            self.assertIn('PASS: GZDoom loader and eight-file ARM64 inventory', run_result.stdout)


if __name__ == '__main__':
    unittest.main()

