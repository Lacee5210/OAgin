import contextlib
import hashlib
import importlib.util
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]


class Arm64RuntimeMatrixTests(unittest.TestCase):
    def test_all_integrated_runtime_modules_are_arm64_restricted(self):
        app = (ROOT / 'app/build.gradle').read_text()
        self.assertIn("abiFilters 'arm64-v8a'", app)
        modules = ('gzdoom-runtime', 'fteqw-runtime', 'xash3d-runtime', 'openjk-runtime', 'chocolate-doom-runtime', 'uhexen2-runtime', 'serioussam-runtime', 'quakespasm-runtime', 'ioquake3-runtime', 'dhewm3-runtime', 'yamagi-runtime', 'jk2mv-runtime')
        for module in modules:
            with self.subTest(module=module):
                gradle = (ROOT / module / 'build.gradle').read_text()
                self.assertIn("abiFilters 'arm64-v8a'", gradle)

    def test_package_workflow_recovers_missing_dotfile_manifest_from_git_commit(self):
        workflow = (ROOT / '.github/workflows/android-arm64-package-verified.yml').read_text()
        self.assertIn('git sparse-checkout set --cone', workflow)
        self.assertIn('git lfs checkout', workflow)
        self.assertIn('GITHUB_SHA', workflow)
        self.assertIn('["git", "show"', workflow)
        self.assertIn('file=sys.stderr', workflow)
        self.assertIn('select-artifacts:\n    runs-on: [self-hosted, Linux, X64]', workflow)
        self.assertIn('package-arm64-apk:\n    name: Assemble and verify combined ARM64 APK', workflow)
        self.assertIn('needs: select-artifacts', workflow)
        self.assertIn("if: ${{ needs.select-artifacts.outputs.ready == 'true' }}", workflow)
        self.assertIn('runs-on: [self-hosted, Linux, X64]', workflow)
        self.assertNotIn('actions/setup-python@', workflow)
        self.assertIn('python3 --version', workflow)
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
            'jk2mv-runtime/src/main/assets/jk2mv/oagin-jk2mv-runtime.json',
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
            'libjampgame.so', 'libcgame.so', 'libui.so', 'librd-vanilla.so', 'libopenjk_mp.so', 'libc++_shared.so'
        }
        self.assertFalse(manifest['androidSdlHostVerified'])
        self.assertEqual(set(manifest['nativeLibrariesExpected']), expected)
        if manifest['nativeBuildCompleted']:
            self.assertTrue(manifest['native16kAligned'])
            self.assertEqual(manifest['nativeBuildAbi'], 'arm64-v8a')
            self.assertEqual(set(manifest['nativeLibrariesPackaged']), expected)
            self.assertEqual(set(manifest['nativeLibrarySha256']), expected)
            for library in expected:
                path = ROOT / 'openjk-runtime/src/main/jniLibs/arm64-v8a' / library
                self.assertTrue(path.is_file(), library)
                self.assertEqual(
                    hashlib.sha256(path.read_bytes()).hexdigest(),
                    manifest['nativeLibrarySha256'][library],
                )
        else:
            self.assertFalse(manifest['native16kAligned'])
            self.assertEqual(manifest['nativeLibrariesPackaged'], [])
    def test_openjk_build_is_persisted_without_relying_on_actions_artifact_storage(self):
        workflow = (ROOT / '.github/workflows/android-arm64-per-engine.yml').read_text(encoding='utf-8')
        persist = workflow.index('name: Persist verified OpenJK runtime in the source branch')
        persist_gzdoom = workflow.index('name: Persist verified GZDoom runtime and Android host in the source branch')
        upload = workflow.index("name: Upload this engine's native libraries, provenance and build log")
        recorder = workflow.index('name: Record verified engine artifact run ID')
        self.assertLess(persist, upload)
        self.assertLess(persist_gzdoom, upload)
        self.assertLess(upload, recorder)
        self.assertIn("if: success() && matrix.id == 'openjk'", workflow)
        self.assertIn('git add --sparse -f openjk-runtime/src/main/jniLibs/arm64-v8a/*.so', workflow)
        self.assertIn("if: success() && matrix.id == 'gzdoom'", workflow)
        self.assertIn('git add --sparse -f gzdoom-runtime/src/main', workflow)
        self.assertIn('git rebase --autostash "origin/${GITHUB_REF_NAME}"', workflow)
        self.assertIn("continue-on-error: ${{ matrix.id == 'openjk' || matrix.id == 'gzdoom' }}", workflow)
        self.assertIn("if: success() && matrix.id != 'openjk' && matrix.id != 'gzdoom'", workflow)
    def test_openjk_all_pending_selection_uses_committed_hash_attested_source(self):
        workflow = (ROOT / '.github/workflows/android-arm64-per-engine.yml').read_text(encoding='utf-8')
        self.assertIn('def openjk_source_payload_is_verified():', workflow)
        self.assertIn('def gzdoom_source_payload_is_verified():', workflow)
        self.assertIn('data.get("nativeBuildCompleted") is not True', workflow)
        self.assertIn('hashlib.sha256(path.read_bytes()).hexdigest()', workflow)
        self.assertIn('if item["id"] == "openjk":', workflow)
        self.assertIn('if item["id"] == "gzdoom":', workflow)
    def test_jk2mv_runtime_manifest_and_payloads_are_hash_attested(self):
        module = ROOT / 'jk2mv-runtime'
        manifest = json.loads((module / 'src/main/assets/jk2mv/oagin-jk2mv-runtime.json').read_text())
        self.assertTrue(manifest['nativeBuildCompleted'])
        self.assertTrue(manifest['native16kAligned'])
        self.assertEqual(manifest['nativeBuildAbi'], 'arm64-v8a')
        self.assertEqual(manifest['nativeLibrariesExpected'], ['libjk2mvmp.so'])
        self.assertEqual(manifest['nativeLibrariesPackaged'], ['libjk2mvmp.so'])
        self.assertTrue((module / 'src/main/jniLibs/arm64-v8a/libjk2mvmp.so').is_file())
        for relative in (
            'jk2mv/runtime/jk2mvmenu_arm64.so',
            'jk2mv/base/assetsmv.pk3',
        ):
            payload = module / 'src/main/assets' / relative
            self.assertTrue(payload.is_file(), relative)
            self.assertEqual(
                hashlib.sha256(payload.read_bytes()).hexdigest(),
                manifest['engineAssetSha256'][relative],
            )

    def test_apk_packaging_restores_only_previous_runtime_payloads_without_overwriting_fresh_manifests(self):
        for workflow in (
            '.github/workflows/android-arm64-per-engine.yml',
            '.github/workflows/android-arm64-package-verified.yml',
        ):
            with self.subTest(workflow=workflow):
                source = (ROOT / workflow).read_text(encoding='utf-8')
                self.assertNotIn('cp -a previous-engine-runtimes/. .', source)
                self.assertNotIn('rm -rf "$module"', source)
                self.assertNotIn('cp -a "previous-engine-runtimes/$module" "$module"', source)
        package_workflow = (ROOT / '.github/workflows/android-arm64-package-verified.yml').read_text(encoding='utf-8')
        restore_step = package_workflow.split(
            'name: Restore previous engine payloads and check all native modules', 1
        )[1].split('\n      - name:', 1)[0]
        self.assertIn('restore_previous_runtime() {', restore_step)
        self.assertIn('rm -rf "$current/src/main/jniLibs/arm64-v8a"', restore_step)
        self.assertIn('cp -a "$previous/src/main/jniLibs/arm64-v8a" "$current/src/main/jniLibs/"', restore_step)
        self.assertIn('cp -f "$previous/$manifest" "$current/$manifest"', restore_step)
        for module, manifest in (
            ('fteqw-runtime', 'src/main/assets/fte/oagin-fteqw-runtime.json'),
            ('xash3d-runtime', 'src/main/assets/xash/oagin-xash3d-runtime.json'),
        ):
            self.assertIn(f'restore_previous_runtime {module} {manifest}', restore_step)
        for module, manifest in (
            ('gzdoom-runtime', 'src/main/assets/oagin-gzdoom-runtime.json'),
            ('openjk-runtime', 'src/main/assets/openjk/oagin-openjk-runtime.json'),
        ):
            self.assertNotIn(f'restore_previous_runtime {module} {manifest}', restore_step)
        self.assertNotIn('name: Restore verified OpenJK Jedi Academy runtime', package_workflow)
        self.assertNotIn('name: Restore verified GZDoom runtime', package_workflow)
        self.assertIn('name: Verify source-branch OpenJK and JK2MV runtimes', package_workflow)
        self.assertIn('name: Verify source-branch GZDoom ARM64 runtime and host', package_workflow)
        self.assertNotIn('"openjk"', package_workflow.split('keys =', 1)[1].split('\n', 1)[0])
        self.assertNotIn('"gzdoom"', package_workflow.split('keys =', 1)[1].split('\n', 1)[0])

        self.assertIn('Save current ioquake3 OpenArena support-pack provenance', package_workflow)
        self.assertIn('Restore checked-out OpenArena support metadata after native artifact extraction', package_workflow)
        self.assertIn('androidSupportPackSha256', package_workflow)
        self.assertIn('pak7-android.pk3', package_workflow)
    def test_runtime_matrix_keeps_jk2mv_external_dependencies_separate_from_sdl_aliases(self):
        source = (ROOT / 'scripts/verify_arm64_runtime_matrix.py').read_text()
        self.assertIn('EXTERNAL_NATIVE_LIBRARIES = {', source)
        self.assertIn('"JK2MV": {"libOJK2.so", "libGL.so", "libc++_shared.so"}', source)
        self.assertIn('SDL_ALIASES = {', source)
        self.assertIn('if engine in SDL_ALIASES:', source)
        self.assertIn('alias, loader_name, java_package = SDL_ALIASES[engine]', source)

    def test_matrix_audit_reports_pending_runtimes_until_the_current_openjk_bundle_is_built(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / 'scripts/verify_arm64_runtime_matrix.py')],
            cwd=ROOT, text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        openjk = json.loads((ROOT / 'openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json').read_text())
        gzdoom = json.loads((ROOT / 'gzdoom-runtime/src/main/assets/oagin-gzdoom-runtime.json').read_text())
        openjk_ready = openjk.get('nativeBuildCompleted') is True and openjk.get('native16kAligned') is True
        gzdoom_ready = gzdoom.get('nativeBuildCompleted') is True and gzdoom.get('native16kAligned') is True
        expected = 1 + int(openjk_ready) + int(gzdoom_ready)
        self.assertIn(('PASS OpenJK:' if openjk_ready else 'PENDING OpenJK:'), result.stdout)
        self.assertIn(('PASS GZDoom:' if gzdoom_ready else 'PENDING GZDoom:'), result.stdout)
        self.assertIn('PASS JK2MV:', result.stdout)
        for engine in ('FTEQW', 'Xash3D', 'Chocolate Doom', 'uHexen2',
                       'Serious Sam', 'QuakeSpasm', 'ioquake3', 'dhewm3', 'Yamagi Quake II'):
            self.assertIn('PENDING ' + engine + ':', result.stdout)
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

    def test_strict_matrix_audit_requires_all_twelve_runtime_modules(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / 'scripts/verify_arm64_runtime_matrix.py'), '--require-all'],
            cwd=ROOT, text=True, capture_output=True,
        )
        openjk = json.loads((ROOT / 'openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json').read_text())
        gzdoom = json.loads((ROOT / 'gzdoom-runtime/src/main/assets/oagin-gzdoom-runtime.json').read_text())
        expected = 1 + int(openjk.get('nativeBuildCompleted') is True and openjk.get('native16kAligned') is True)
        expected += int(gzdoom.get('nativeBuildCompleted') is True and gzdoom.get('native16kAligned') is True)
        self.assertEqual(result.returncode, 0 if expected == 12 else 1, result.stdout + result.stderr)
        self.assertIn('Runtime matrix: {}/12'.format(expected), result.stdout)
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
            (native / 'SDL_android.c').write_text(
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
            native_text = (native / 'SDL_android.c').read_text()
            self.assertIn('Java_com_oagin_gzdoom_sdl_SDLActivity_nativeInit', native_text)
            self.assertIn('com/oagin/gzdoom/sdl/SDLActivity', native_text)
            self.assertIn('Java_com_oagin_gzdoom_sdl2012_SDLActivity_nativeInit', native_text)
            self.assertNotIn('org.libsdl.app', native_text)

    def _run_combined_apk_verifier_fixture(self, tamper_asset=False):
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
                ('JK2MV', 'jk2mv-runtime'),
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
                apk_entries['lib/arm64-v8a/' + library_name] = library_data
                apk_entries['assets/' + asset_name] = b'altered-asset' if tamper_asset and engine == 'FTEQW' else asset_data
            # The combined APK verifier now requires the actual GZDoom Android host
            # classes, so synthetic package fixtures must include their DEX descriptors.
            apk_entries['classes.dex'] = (
                b'Lcom/msa/freedoom/Game;'
                b'Lcom/oagin/gzdoom/sdl2012/SDLActivity;'
                b'Lcom/oagin/gzdoom/sdl/NativeLib;'
                b'Lcom/oagin/openjk/OpenJkActivity;'
                b'Lcom/oagin/openjk/OpenJkSdlActivity;'
                b'Lcom/oagin/openjk/OpenJkTouchControls;'
                b'Lcom/oagin/openjk/sdl/SDLActivity;'
            )
            with zipfile.ZipFile(apk_path, 'w') as archive:
                for name, content in apk_entries.items():
                    archive.writestr(name, content)
            with mock.patch.object(module, 'ROOT', root), mock.patch.object(sys, 'argv', [str(script), str(apk_path)]):
                return module.main()

    def test_combined_apk_verifier_checks_asset_hashes_as_well_as_library_hashes(self):
        self.assertEqual(self._run_combined_apk_verifier_fixture(), 0)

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
        self.assertIn('JK2MV', source)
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
        self.assertNotIn('Class.forName("org.libsdl.app2012.SDLActivity"', status_source)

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

