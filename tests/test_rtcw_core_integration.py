from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import tempfile
import tarfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/package_rtcw_core.py"
SPEC = importlib.util.spec_from_file_location("package_rtcw_core", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
PACKAGE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PACKAGE)

SOURCE_SCRIPT = ROOT / "scripts/package_rtcw_source_bundle.py"
SOURCE_SPEC = importlib.util.spec_from_file_location("package_rtcw_source_bundle", SOURCE_SCRIPT)
assert SOURCE_SPEC is not None and SOURCE_SPEC.loader is not None
SOURCE_PACKAGE = importlib.util.module_from_spec(SOURCE_SPEC)
SOURCE_SPEC.loader.exec_module(SOURCE_PACKAGE)

PREPARE_SCRIPT = ROOT / "tools/prepare_rtcw_android.py"
PREPARE_SPEC = importlib.util.spec_from_file_location("prepare_rtcw_android", PREPARE_SCRIPT)
assert PREPARE_SPEC is not None and PREPARE_SPEC.loader is not None
PREPARE = importlib.util.module_from_spec(PREPARE_SPEC)
PREPARE_SPEC.loader.exec_module(PREPARE)

APK_VERIFIER_SCRIPT = ROOT / "scripts/verify_oagin_arm64_apk.py"
APK_VERIFIER_SPEC = importlib.util.spec_from_file_location("verify_oagin_arm64_apk", APK_VERIFIER_SCRIPT)
assert APK_VERIFIER_SPEC is not None and APK_VERIFIER_SPEC.loader is not None
APK_VERIFIER = importlib.util.module_from_spec(APK_VERIFIER_SPEC)
APK_VERIFIER_SPEC.loader.exec_module(APK_VERIFIER)


class RtcwCorePackageTests(unittest.TestCase):
    def test_core_archive_is_strict_ustar_and_preserves_explicit_names(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "payload"
            source.mkdir()
            (source / "libRTCWSL.so").write_bytes(b"fixture")
            (source / "nested").mkdir()
            (source / "nested" / "license.txt").write_text("notice", encoding="utf-8")
            output = root / "core.tar.gz"

            PACKAGE.write_core_archive(output, [(source, "rtcw/payload")])

            with tarfile.open(output, "r:gz") as archive:
                names = {member.name for member in archive.getmembers()}
                self.assertIn("rtcw/payload/libRTCWSL.so", names)
                self.assertIn("rtcw/payload/nested/license.txt", names)
                self.assertTrue(all(not member.pax_headers for member in archive.getmembers()))
                self.assertTrue(all(member.isfile() or member.isdir() for member in archive.getmembers()))

    def test_core_archive_rejects_traversal_and_absolute_names(self) -> None:
        for path in ("../escape", "rtcw/../escape", "/absolute", "C:/absolute", r"rtcw\\escape"):
            with self.subTest(path=path):
                with self.assertRaises(SystemExit):
                    PACKAGE.validate_relative_path(path)

    def test_manifest_validation_pins_all_upstream_revisions_and_attestations(self) -> None:
        hashes = {name: "a" * 64 for name in PACKAGE.EXPECTED}
        manifest = {
            "schemaVersion": 1,
            "engineId": "rtcw",
            "upstreamCommit": PACKAGE.RTCW_COMMIT,
            "iortcwCommit": PACKAGE.IORTCW_COMMIT,
            "sdlCommit": PACKAGE.SDL_COMMIT,
            "gl4esCommit": PACKAGE.GL4ES_COMMIT,
            "sourceRevision": "3drtcw:" + PACKAGE.RTCW_COMMIT,
            "nativeBuildAbi": "arm64-v8a",
            "nativeBuildNdkVersion": PACKAGE.NDK_VERSION,
            "nativeBuildCompleted": True,
            "native16kAligned": True,
            "androidApi29BuildVerified": True,
            "androidActivityImported": True,
            "androidSdlHostVerified": True,
            "androidSdlJavaPackageVerified": "com.oagin.rtcw.sdl",
            "commercialGameDataBundled": False,
            "nativeLibrarySha256": hashes,
            "nativeLibrariesExpected": list(PACKAGE.EXPECTED),
            "nativeLibrariesPackaged": list(PACKAGE.EXPECTED),
        }
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "manifest.json"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            result = PACKAGE.load_and_validate_manifest(path, 123456789)
        self.assertTrue(result["nativeLibrariesPackagedVerified"])
        self.assertTrue(result["nativeCorePackage"])
        self.assertFalse(result["nativeCorePackageIncludesGameData"])
        self.assertEqual(result["coreBuildNumber"], 123456789)

    def test_source_bundle_dereferences_internal_symlinks_for_ustar(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source"
            source.mkdir()
            (source / "target.txt").write_text("upstream target", encoding="utf-8")
            (source / "link.txt").symlink_to("target.txt")
            (source / "prebuilt.dll").write_bytes(b"binary")
            (source / "prebuilt.a").write_bytes(b"archive")
            destination = root / "copied"
            SOURCE_PACKAGE.copy_tree(source, destination)

            self.assertFalse((destination / "link.txt").is_symlink())
            self.assertFalse((destination / "prebuilt.dll").exists())
            self.assertFalse((destination / "prebuilt.a").exists())
            self.assertEqual((destination / "link.txt").read_text(encoding="utf-8"), "upstream target")
            archive = root / "source.tar.gz"
            SOURCE_PACKAGE.write_ustar(archive, destination)
            with tarfile.open(archive, "r:gz") as bundle:
                member = bundle.getmember("rtcw-source/link.txt")
                self.assertTrue(member.isfile())
                self.assertEqual(bundle.extractfile(member).read(), b"upstream target")

    def test_source_bundle_rejects_symlink_outside_upstream_tree(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source"
            source.mkdir()
            outside = root / "outside.txt"
            outside.write_text("not part of source", encoding="utf-8")
            (source / "escape.txt").symlink_to(outside)
            with self.assertRaises(SystemExit):
                SOURCE_PACKAGE.copy_tree(source, root / "copied")

    def test_upstream_android_0002_non_conflicting_hunks_are_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source_root = Path(temporary)
            sys_main = source_root / "engine/iortcw/SP/code/sys/sys_main.c"
            sys_main.parent.mkdir(parents=True)
            sys_main.write_text(
                '#include "sys_local.h"\n'
                '/* OAGIN_RTCW_PRIVATE_PATHS */\n'
                'void Sys_Print( const char *msg )\n'
                '{\n'
                '\tCON_LogWrite( msg );\n'
                '\tCON_Print( msg );\n'
                '}\n'
                'void Sys_InitSignals( void )\n'
                '{\n'
                '\tsignal( SIGILL, Sys_SigHandler );\n'
                '\tsignal( SIGFPE, Sys_SigHandler );\n'
                '\tsignal( SIGSEGV, Sys_SigHandler );\n'
                '\tsignal( SIGTERM, Sys_SigHandler );\n'
                '}\n',
                encoding="utf-8",
            )
            PREPARE.patch_android_runtime_hunks(source_root)
            first = sys_main.read_text(encoding="utf-8")
            PREPARE.patch_android_runtime_hunks(source_root)
            second = sys_main.read_text(encoding="utf-8")

            self.assertEqual(first, second)
            self.assertEqual(second.count("android/log.h"), 1)
            self.assertEqual(second.count('__android_log_write( ANDROID_LOG_INFO, "rtcw", msg );'), 1)
            self.assertEqual(second.count("#ifndef __ANDROID__"), 1)
            self.assertIn("OAGIN_RTCW_PRIVATE_PATHS", second)

    def test_private_paths_are_required_from_validated_oagin_launch_arguments(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source_root = Path(temporary)
            sys_main = source_root / "engine/iortcw/SP/code/sys/sys_main.c"
            sys_main.parent.mkdir(parents=True)
            sys_main.write_text(
                "int main( int argc, char **argv )\n"
                "{\n"
                "\tchar commandLine[ MAX_STRING_CHARS ] = { 0 };\n"
                "\t/* argv is concatenated above this point. */\n"
                "\tCON_Init( );\n"
                "\tCom_Init( commandLine );\n"
                "}\n",
                encoding="utf-8",
            )
            PREPARE.patch_android_paths(source_root)
            first = sys_main.read_text(encoding="utf-8")
            PREPARE.patch_android_paths(source_root)
            second = sys_main.read_text(encoding="utf-8")

            self.assertEqual(first, second)
            self.assertEqual(second.count("OAGIN_RTCW_PRIVATE_PATHS"), 1)
            self.assertIn('strstr( commandLine, "+set fs_basepath " )', second)
            self.assertIn('strstr( commandLine, "+set fs_homepath " )', second)
            self.assertIn("return 1;", second)
            self.assertNotIn("SDL_AndroidGetExternalStoragePath", second)

        launch_plan = (
            ROOT / "app/src/main/java/com/oagin/app/engine/rtcw/RtcwLaunchPlan.java"
        ).read_text(encoding="utf-8")
        self.assertIn('"fs_basepath", root.getAbsolutePath()', launch_plan)
        self.assertIn('"fs_homepath", home.getAbsolutePath()', launch_plan)
        preparer = (ROOT / "tools/prepare_rtcw_android.py").read_text(encoding="utf-8")
        self.assertLess(
            preparer.index("patch_android_paths(source_root)"),
            preparer.index("patch_android_runtime_hunks(source_root)"),
        )

    def test_unrecognized_android_external_storage_block_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source_root = Path(temporary)
            sys_main = source_root / "engine/iortcw/SP/code/sys/sys_main.c"
            sys_main.parent.mkdir(parents=True)
            original = (
                "#ifdef __ANDROID__\n"
                "\tconst char *path = SDL_AndroidGetExternalStoragePath( );\n"
                "#endif\n"
                "\tCON_Init( );\n"
                "\tCom_Init( commandLine );\n"
            )
            sys_main.write_text(original, encoding="utf-8")

            with self.assertRaises(SystemExit) as error:
                PREPARE.patch_android_paths(source_root)

            self.assertIn("does not match the reviewed 3DRTCW 0002 hunk", str(error.exception))
            self.assertEqual(original, sys_main.read_text(encoding="utf-8"))

    def test_android_gamepad_patch_is_idempotent_and_keeps_chat_text_input(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source_root = Path(temporary)
            input_file = source_root / "engine/iortcw/SP/code/sdl/sdl_input.c"
            input_file.parent.mkdir(parents=True)
            tab = "\t"
            nl = "\n"
            content = (
                "static void IN_InitJoystick( void )\n{\n"
                + tab + "int i = 0;\n"
                + tab + "int total = 0;\n"
                + tab + 'char buf[16384] = "";\n'
                + "    for (i = 0; i < total; i++)\n    {\n"
                + tab + tab + "Q_strcat(buf, sizeof(buf), SDL_JoystickNameForIndex(i));\n"
                + tab + tab + 'Q_strcat(buf, sizeof(buf), "\\n");\n'
                + "    }\n"
                + tab + "stick = SDL_JoystickOpen( in_joystickNo->integer );\n\n"
                + tab + "if (stick == NULL) {\n"
                + tab + tab + 'Com_DPrintf( "No joystick opened: %s\\n", SDL_GetError() );\n'
                + tab + tab + "return;\n"
                + tab + "}\n\n"
                + tab + "if (SDL_IsGameController(in_joystickNo->integer))\n"
                + tab + tab + "gamepad = SDL_GameControllerOpen(in_joystickNo->integer);\n\n"
                + tab + 'Com_DPrintf( "Joystick %d opened\\n", in_joystickNo->integer );\n'
                + tab + 'Com_DPrintf( "Name:       %s\\n", SDL_JoystickNameForIndex(in_joystickNo->integer) );\n'
                + tab + 'Com_DPrintf( "Axes:       %d\\n", SDL_JoystickNumAxes(stick) );\n'
                + tab + 'Com_DPrintf( "Hats:       %d\\n", SDL_JoystickNumHats(stick) );\n'
                + tab + 'Com_DPrintf( "Buttons:    %d\\n", SDL_JoystickNumButtons(stick) );\n'
                + tab + 'Com_DPrintf( "Balls:      %d\\n", SDL_JoystickNumBalls(stick) );\n'
                + tab + 'Com_DPrintf( "Use Analog: %s\\n", in_joystickUseAnalog->integer ? "Yes" : "No" );\n'
                + tab + 'Com_DPrintf( "Is gamepad: %s\\n", gamepad ? "Yes" : "No" );\n'
                + "}\n"
                + "switch (event.type) {\n"
                + tab * 3 + "case SDL_MOUSEBUTTONDOWN:\n"
                + tab * 4 + "break;\n"
                + "}\n"
                + "void IN_Frame( void )\n{\n"
                + tab + "IN_ActivateMouse( cls.glconfig.isFullscreen );\n"
                + tab + "IN_ProcessEvents( );\n}\n"
                + "void IN_Init( void *windowData )\n{\n"
                + tab + "SDL_StartTextInput( );\n}\n"
            )
            input_file.write_text(content, encoding="utf-8")
            PREPARE.patch_android_gamepad_input(source_root)
            PREPARE.patch_android_touch_input(source_root)
            first = input_file.read_text(encoding="utf-8")
            PREPARE.patch_android_gamepad_input(source_root)
            PREPARE.patch_android_touch_input(source_root)
            second = input_file.read_text(encoding="utf-8")

            self.assertEqual(first, second)
            self.assertIn("OAGIN_RTCW_ANDROID_GAMEPAD_SELECTION", second)
            self.assertIn("SDL_IsGameController(joyIndex)", second)
            self.assertIn("SDL_GameControllerOpen(joyIndex)", second)
            self.assertIn("SDL_IsTextInputActive( )", second)
            self.assertIn("KEYCATCH_CONSOLE | KEYCATCH_MESSAGE", second)
            frame_start = second.index("void IN_Frame( void )")
            init_start = second.index("void IN_Init( void *windowData )")
            self.assertLess(frame_start, init_start)
            frame = second[frame_start:init_start]
            init = second[init_start:]
            self.assertIn("SDL_StartTextInput( );", frame)
            self.assertIn("#ifndef __ANDROID__", init)
            self.assertIn("SDL_StartTextInput( );", init)
            self.assertEqual(frame.count("SDL_StartTextInput( );"), 1)
            self.assertEqual(init.count("SDL_StartTextInput( );"), 1)
            self.assertEqual(init.count("#ifndef __ANDROID__"), 1)
            self.assertIn("SDL_FINGERDOWN", second)
            self.assertIn("SDL_FINGERMOTION", second)
            self.assertIn("SDL_FINGERUP", second)
            self.assertIn("CL_TouchEvent(", second)
            self.assertIn("cl_gamepadPresent = ( gamepad != NULL );", frame)
            self.assertIn("CL_TouchFrame( );", frame)
            self.assertIn('SDL_SetHint( SDL_HINT_TOUCH_MOUSE_EVENTS, "0" );', init)
            self.assertIn("OAGIN_RTCW_ANDROID_TOUCH_INPUT", init)

            # Simulate the persistent runner cache after an earlier patch run:
            # the functional changes exist, but the newer OAgin markers do not.
            legacy = second.replace(
                tab + "/* OAGIN_RTCW_ANDROID_GAMEPAD_SELECTION */\n", ""
            ).replace(
                tab + "/* OAGIN_RTCW_ANDROID_GAMEPAD_TEXT_INPUT */\n", ""
            )
            self.assertNotIn("OAGIN_RTCW_ANDROID_GAMEPAD_SELECTION", legacy)
            self.assertNotIn("OAGIN_RTCW_ANDROID_GAMEPAD_TEXT_INPUT", legacy)
            input_file.write_text(legacy, encoding="utf-8")
            PREPARE.patch_android_gamepad_input(source_root)
            adopted = input_file.read_text(encoding="utf-8")
            self.assertEqual(adopted.count("OAGIN_RTCW_ANDROID_GAMEPAD_SELECTION"), 1)
            self.assertEqual(adopted.count("OAGIN_RTCW_ANDROID_GAMEPAD_TEXT_INPUT"), 1)
            self.assertEqual(adopted.count("joyIndex = in_joystickNo->integer;"), 1)
            self.assertEqual(adopted.count("qboolean wantText ="), 1)
            self.assertEqual(adopted.count("SDL_StartTextInput( );"), 2)

    def test_native_vm_loader_adds_strict_core_sonames_without_upstream_patch(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source_root = Path(temporary)
            vm = source_root / "engine/iortcw/SP/code/qcommon/vm.c"
            vm.parent.mkdir(parents=True)
            vm.write_text(
                """void VM_Create(void) {
    Q_strncpyz(vm->name, module, sizeof(vm->name));
    do {
        Q_strncpyz(vm->name, module, sizeof(vm->name));
        break;
    } while (0);
}
""",
                encoding="utf-8",
            )
            PREPARE.patch_native_module_names(source_root)
            first = vm.read_text(encoding="utf-8")
            PREPARE.patch_native_module_names(source_root)
            second = vm.read_text(encoding="utf-8")

            self.assertEqual(first, second)
            self.assertIn("OAGIN_RTCW_NATIVE_MODULE_NAMES", second)
            for soname in ("libRTCWCG.so", "libRTCWQG.so", "libRTCWUI.so"):
                self.assertIn(soname, second)
            self.assertNotIn('"lib%s.so"', second)
            self.assertEqual(second.count("Q_strncpyz(vm->name, module, sizeof(vm->name));"), 2)
            initial_assignment = second.index("Q_strncpyz(vm->name, module, sizeof(vm->name));")
            android_loader = second.index("OAGIN_RTCW_NATIVE_MODULE_NAMES")
            load_loop = second.index("do {")
            second_assignment = second.index(
                "Q_strncpyz(vm->name, module, sizeof(vm->name));",
                initial_assignment + 1,
            )
            self.assertLess(initial_assignment, android_loader)
            self.assertLess(android_loader, load_loop)
            self.assertLess(load_loop, second_assignment)

    def test_bootstrap_calls_the_exact_pinned_source_guard(self) -> None:
        bootstrap = (ROOT / "scripts/bootstrap_rtcw_android_dependencies.sh").read_text(encoding="utf-8")
        self.assertIn("rtcw_dependencies_are_pinned() {", bootstrap)
        self.assertIn("if rtcw_dependencies_are_pinned; then", bootstrap)
        pinned_guard = bootstrap.index("if rtcw_dependencies_are_pinned; then")
        reset_helper = bootstrap.index("reset_pinned_checkout() {")
        patch_loop = bootstrap.index('for patch_file in "$SOURCE_ROOT"/engine/patches/*.patch; do')
        iortcw_reset = bootstrap.index(
            'reset_pinned_checkout "$SOURCE_ROOT/engine/iortcw" "$IORTCW_COMMIT"'
        )
        sdl_reset = bootstrap.index(
            'reset_pinned_checkout "$SOURCE_ROOT/engine/SDL" "$SDL_COMMIT"'
        )
        gl4es_reset = bootstrap.index(
            'reset_pinned_checkout "$SOURCE_ROOT/engine/gl4es" "$GL4ES_COMMIT"'
        )
        self.assertLess(pinned_guard, iortcw_reset)
        self.assertLess(reset_helper, iortcw_reset)
        self.assertLess(iortcw_reset, sdl_reset)
        self.assertLess(sdl_reset, gl4es_reset)
        self.assertLess(gl4es_reset, patch_loop)
        self.assertIn('git -C "$repository" reset --hard "$pinned_commit"', bootstrap)
        self.assertIn('before="$(git -C "$repository" rev-parse HEAD', bootstrap)
        self.assertIn('after="$(git -C "$repository" rev-parse HEAD)"', bootstrap)
        self.assertNotIn('git -C "$repository" clean', bootstrap)
        self.assertIn("0002-android-main.patch", bootstrap)
        self.assertIn("0003-native-game-modules.patch", bootstrap)
        self.assertIn("0005-pick-game-controller.patch", bootstrap)
        self.assertIn("0006-touch.patch", bootstrap)
        self.assertIn("0007-gamepad-menu.patch", bootstrap)
        self.assertIn("--apply-gamepad-input-only", bootstrap)
        menu_case = bootstrap.index("0007-gamepad-menu.patch)")
        restore_input = bootstrap.index(
            'git -C "$IORTCW_DIR" checkout "$IORTCW_COMMIT" -- "$IORTCW_INPUT"',
            menu_case,
        )
        verify_input = bootstrap.index(
            'git -C "$IORTCW_DIR" rev-parse "$IORTCW_COMMIT:$IORTCW_INPUT"',
            menu_case,
        )
        early_prepare = bootstrap.index("--apply-gamepad-input-only", menu_case)
        menu_patch_apply = bootstrap.index(
            'apply_patch_idempotently "$IORTCW_DIR" "$patch_file"',
            menu_case,
        )
        self.assertLess(restore_input, verify_input)
        self.assertLess(verify_input, early_prepare)
        self.assertLess(early_prepare, menu_patch_apply)
        self.assertIn('parser.add_argument(\n        "--apply-gamepad-input-only"', 
                      (ROOT / "tools/prepare_rtcw_android.py").read_text(encoding="utf-8"))
        self.assertIn("apply_patch_file_idempotently", bootstrap)
        self.assertIn('git -C "$repository" ls-files --error-unmatch', bootstrap)
        self.assertIn('git -C "$repository" hash-object "$target"', bootstrap)
        self.assertIn('[[ "$actual_blob" == fc4d70f* ]]', bootstrap)
        self.assertIn("Copyright (C) 2026 3DRTCW contributors", bootstrap)
        self.assertIn("SP/code/client/cl_touch.c", bootstrap)
        self.assertNotIn("apply_pinned_touch_source_idempotently", bootstrap)
        self.assertNotIn("rtcW_dependencies_are_pinned", bootstrap)

    def test_manifest_validation_rejects_an_unpinned_dependency(self) -> None:
        manifest = {
            "schemaVersion": 1,
            "engineId": "rtcw",
            "upstreamCommit": "0" * 40,
        }
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "manifest.json"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaises(SystemExit):
                PACKAGE.load_and_validate_manifest(path, 1)

    def test_apk_host_build_does_not_package_native_core_libraries(self) -> None:
        gradle = (ROOT / "rtcw-runtime/build.gradle").read_text(encoding="utf-8")
        build = (ROOT / "scripts/build_rtcw_android_arm64.sh").read_text(encoding="utf-8")
        activity = (ROOT / "rtcw-runtime/src/main/java/com/oagin/rtcw/RtcwSdlActivity.java").read_text(encoding="utf-8")
        source_patcher = (ROOT / "tools/prepare_rtcw_android.py").read_text(encoding="utf-8")

        self.assertIn("jniLibs.srcDirs = []", gradle)
        self.assertIn("assets.srcDirs = []", gradle)
        self.assertIn("must not embed native Engine Core libraries", build)
        self.assertIn("RtcwCoreLoader.load(getApplicationContext())", activity)
        self.assertIn("OAGIN_RTCW_CORE_DIRECTORY", source_patcher)
        rtcw_build = (ROOT / "scripts/build_rtcw_android_arm64.sh").read_text(encoding="utf-8")
        self.assertIn(":rtcw-runtime:testDebugUnitTest", rtcw_build)
        self.assertIn(":rtcw-runtime:assembleRelease", rtcw_build)
        self.assertNotIn(":rtcw-runtime:testReleaseUnitTest", rtcw_build)
        self.assertIn("Cvar_VariableString", source_patcher)
        self.assertIn("oagin_core_dir", source_patcher)
        apk_verifier = (ROOT / "scripts/verify_oagin_arm64_apk.py").read_text(encoding="utf-8")
        self.assertIn('"Return to Castle Wolfenstein": ".cache/rtcw/native-output/arm64-v8a/oagin-rtcw-runtime.json"', apk_verifier)
        self.assertIn('NATIVE_LIBRARY_DIRS["Return to Castle Wolfenstein"] = ".cache/rtcw/native-output/arm64-v8a"', apk_verifier)
        self.assertIn('"Return to Castle Wolfenstein",', apk_verifier)
        self.assertIn("if engine not in CORE_ONLY_NATIVE_ENGINES:", apk_verifier)
        self.assertIn('name.startswith("assets/rtcw/")', apk_verifier)
        self.assertIn("RTCW native libraries and provenance assets are excluded from the APK", apk_verifier)
        package_workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        self.assertIn("-POAGIN_USE_VERIFIED_OPENJK_JNILIBS=true", package_workflow)
        self.assertIn(":app:assembleDebug", package_workflow)
        self.assertIn('scripts/verify_oagin_arm64_apk.py "$APK" --require-quake4 --require-doom3bfg --require-core-host', package_workflow)
        self.assertIn("RTCW_CORE_ONLY_LIBRARIES", apk_verifier)
        self.assertIn("verify_rtcw_dex_hierarchy(dex_blobs)", apk_verifier)

    def test_rtcw_checkout_uses_shallow_oagin_history_only_for_rtcw(self) -> None:
        workflow = (ROOT / ".github/workflows/android-arm64-per-engine.yml").read_text(encoding="utf-8")
        self.assertIn("fetch-depth: ${{ matrix.id == 'rtcw' && 1 || 0 }}", workflow)
        self.assertIn("lfs: false", workflow)
        rtcw_build = (ROOT / "scripts/build_rtcw_android_arm64.sh").read_text(encoding="utf-8")
        self.assertNotIn("git describe", rtcw_build)
        self.assertNotIn("git log", rtcw_build)

    def test_combined_apk_verifier_keeps_rtcw_core_optional_but_checks_it_when_built(self) -> None:
        relative = APK_VERIFIER.MANIFESTS["Return to Castle Wolfenstein"]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            selected = APK_VERIFIER.select_runtime_manifests(root)
            self.assertNotIn("Return to Castle Wolfenstein", selected)

            manifest_path = root / relative
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_text(json.dumps({
                "nativeBuildCompleted": False,
            }), encoding="utf-8")
            selected = APK_VERIFIER.select_runtime_manifests(root)
            self.assertNotIn("Return to Castle Wolfenstein", selected)

            manifest_path.write_text(json.dumps({
                "nativeBuildCompleted": True,
            }), encoding="utf-8")
            selected = APK_VERIFIER.select_runtime_manifests(root)
            self.assertIn("Return to Castle Wolfenstein", selected)

    def test_combined_apk_verifier_requires_rtcw_java_host_and_core_exclusion(self) -> None:
        verifier = APK_VERIFIER_SCRIPT.read_text(encoding="utf-8")
        self.assertIn("def verify_rtcw_dex_hierarchy", verifier)
        self.assertIn("verify_rtcw_dex_hierarchy(dex_blobs)", verifier)
        self.assertIn("Lcom/oagin/rtcw/RtcwLaunchActivity;", verifier)
        self.assertIn("Lcom/oagin/rtcw/RtcwSdlActivity;", verifier)
        self.assertIn("Lcom/oagin/rtcw/sdl/SDLActivity;", verifier)
        self.assertIn('name.startswith("assets/rtcw/")', verifier)
        self.assertIn("RTCW_CORE_ONLY_LIBRARIES", verifier)

    def test_rtcw_dex_hierarchy_verifier_accepts_only_the_namespaced_sdl_host(self) -> None:
        launch = "Lcom/oagin/rtcw/RtcwLaunchActivity;"
        activity = "Lcom/oagin/rtcw/RtcwSdlActivity;"
        sdl = "Lcom/oagin/rtcw/sdl/SDLActivity;"
        classes = {
            launch: "Landroid/app/Activity;",
            activity: sdl,
            sdl: "Landroid/app/Activity;",
        }
        with mock.patch.object(
            APK_VERIFIER,
            "parse_dex_class_hierarchy",
            return_value=(classes, set(), set()),
        ):
            APK_VERIFIER.verify_rtcw_dex_hierarchy([("classes.dex", b"fixture")])

        invalid = dict(classes)
        invalid[activity] = "Lorg/libsdl/app/SDLActivity;"
        with mock.patch.object(
            APK_VERIFIER,
            "parse_dex_class_hierarchy",
            return_value=(invalid, set(), set()),
        ):
            with self.assertRaises(SystemExit):
                APK_VERIFIER.verify_rtcw_dex_hierarchy([("classes.dex", b"fixture")])

    def test_rtcw_native_and_combined_apk_builds_remain_separate(self) -> None:
        build = (ROOT / "scripts/build_rtcw_android_arm64.sh").read_text(encoding="utf-8")
        workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        self.assertIn(":rtcw-runtime:testDebugUnitTest", build)
        self.assertIn(":rtcw-runtime:assembleRelease", build)
        self.assertNotIn(":app:assembleDebug", build)
        self.assertNotIn("unify_android_cxx_runtime.py", build)
        self.assertEqual(workflow.count("q2repro-runtime rtcw-runtime"), 2)
        self.assertIn("Assemble combined ARM64 debug APK", workflow)
        self.assertIn('scripts/verify_oagin_arm64_apk.py "$APK" --require-quake4 --require-doom3bfg --require-core-host', workflow)

    def test_runtime_manifest_is_not_bundled_in_the_host_module(self) -> None:
        gradle = (ROOT / "rtcw-runtime/build.gradle").read_text(encoding="utf-8")
        manifest = (ROOT / "rtcw-runtime/src/main/assets/rtcw/oagin-rtcw-runtime.json")
        data = json.loads(manifest.read_text(encoding="utf-8"))
        self.assertEqual(data["engineId"], "rtcw")
        self.assertFalse(data["nativeBuildCompleted"])
        self.assertIn("assets.srcDirs = []", gradle)


    def test_published_rtcw_core_is_preserved_during_isolated_engine_and_package_handoff(self) -> None:
        runs = json.loads((ROOT / ".oagin-engine-artifact-runs.json").read_text(encoding="utf-8"))
        marker = (ROOT / ".oagin-build-engine-matrix").read_text(encoding="utf-8")
        selected_engine = next((line.split("=", 1)[1] for line in marker.splitlines()
                                if line.startswith("engine=")), "")
        package_workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        downloader = (ROOT / "scripts/download_engine_release_artifact.py").read_text(encoding="utf-8")
        cxx = (ROOT / "tools/unify_android_cxx_runtime.py").read_text(encoding="utf-8")
        attest = (ROOT / "scripts/attest_arm64_native_hashes.py").read_text(encoding="utf-8")

        self.assertEqual(51065013897, runs["rtcw"])
        self.assertIn(selected_engine, ("openjk", "quake4", "fteqw", "package"))
        if selected_engine == "fteqw":
            self.assertIn("reason=2026-12-29-quake1-rotation-fix-force-patched-gles-disable-vulkan-priority-path", marker)
        if selected_engine == "openjk":
            self.assertIn("reason=2027-01-02-jk2mv-menu-module-nativeLibraryDir-loader-fix-verified-openjk-core", marker)
        self.assertIn("Validate thirteen successful isolated engine run IDs", package_workflow)
        self.assertIn("Restore thirteen independently built ARM64 engine artifacts", package_workflow)
        self.assertEqual(2, package_workflow.count('"rtcw": "rtcw"'))
        self.assertIn("rtcw-runtime/src/main/jniLibs/arm64-v8a/libRTCWSL.so", package_workflow)
        self.assertIn('"rtcw": (', downloader)
        self.assertIn('rtcw/arm64-v8a/', downloader)
        self.assertIn("RTCW_CACHE_DIRECTORY", downloader)
        self.assertIn('"Return to Castle Wolfenstein": ("rtcw-runtime"', cxx)
        self.assertIn('"Return to Castle Wolfenstein": ("rtcw-runtime"', attest)


if __name__ == "__main__":
    unittest.main()
