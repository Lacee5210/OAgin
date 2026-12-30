from __future__ import annotations

import importlib.util
import pathlib
import tarfile
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_packager():
    path = ROOT / "scripts/package_q2repro_core.py"
    spec = importlib.util.spec_from_file_location("q2repro_core_packager_fixture", path)
    if spec is None or spec.loader is None:
        raise AssertionError("Could not load Q2REPRO Core packager.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Q2ReproIntegrationTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_upstream_pins_and_android_hooks_are_explicit(self):
        prepare = self.read("tools/prepare_q2repro_android.py")
        build = self.read("scripts/build_q2repro_android_arm64.sh")
        self.assertIn("d9b759715e798cdba37200998607152480231850", prepare)
        self.assertIn("e4e233a5f38bd0a7c2c143916723386051241091", prepare)
        self.assertIn("17cdce41baa1032dee9e79cfe2f110a90f7b13e8", prepare)
        self.assertIn("SDL_main", prepare)
        self.assertIn("patch_android_dirent_compat", prepare)
        self.assertIn("DTTOIF", prepare)
        self.assertIn("OAGIN_Q2REPRO_GAME_LIBRARY", prepare)
        self.assertIn("SDL_GL_CONTEXT_MAJOR_VERSION, 3", prepare)
        self.assertIn("DEFGLPROFILE', 'es3.0'", prepare)
        self.assertIn("com_oagin_q2repro_sdl", prepare)
        self.assertIn("patch_android_sdl_touch_hud", prepare)
        self.assertIn("patch_wheel_missing_assets(source)", prepare)
        self.assertIn("relocate_sdl_jni_namespace(sdl_source)", prepare)
        self.assertNotIn("relocate_sdl_jni_namespace(sdl_source, args.java_destination)", prepare)
        self.assertIn("build_q2repro_targets.py", build)
        self.assertIn("if host_machine.system() != 'android'", prepare)
        self.assertIn("q2reproded", prepare)
        self.assertIn("shared_library('game' + cpu", prepare)
        self.assertIn("shared_library(\'game\' + cpu", prepare)
        self.assertNotIn("compile -C", build)
        self.assertNotIn("q2repro copy_game_dll", build)
        self.assertIn("28.2.13676358", build)
        self.assertIn("max-page-size=16384", build)
        self.assertIn("cmake -S \"$SDL_SOURCE\"", build)
        self.assertIn("--java-destination", build)
        self.assertIn(".oagin-source-archive.sha256", build)
        self.assertIn("SDL_ANDROID_JAR=OFF", build)
        self.assertIn("pkg-config --modversion sdl3", build)
        self.assertNotIn('subprojects download sdl3', build)
        self.assertIn("method: 'pkg-config'", prepare)
        self.assertIn("--wrap-mode=default", build)
        self.assertNotIn("--wrap-mode=forcefallback", build)
        self.assertNotIn("build_yamagi_android_arm64.sh", build)
        self.assertNotIn("build_quake4_android_arm64.sh", build)

    def test_missing_weapon_wheel_assets_never_expand_r_notexture_to_screen_size(self):
        prepare_path = ROOT / "tools/prepare_q2repro_android.py"
        spec = importlib.util.spec_from_file_location("q2repro_wheel_asset_fixture", prepare_path)
        if spec is None or spec.loader is None:
            self.fail("Could not load Q2REPRO Android preparer.")
        prepare = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(prepare)

        original = """static int get_wheel_draw_size(void)
{
    const int wheel_padding = 74;
    const int wheel_content_size = scr.wheel_size - wheel_padding;
    int real_hud_height = scr.hud_height / scr.hud_scale;
    int wheel_draw_size;
    if (wheel_content_size >= real_hud_height) {
        int wheel_size_div = (2 * wheel_content_size - 1) / real_hud_height;
        wheel_draw_size = scr.wheel_size / wheel_size_div;
    } else {
        int wheel_size_mul = real_hud_height / wheel_content_size;
        wheel_draw_size = scr.wheel_size * wheel_size_mul;
    }
    return wheel_draw_size * scr.hud_scale;
}

void CL_Wheel_Draw(void)
{
    R_DrawStretchPic(center_x - (wheel_draw_size / 2), center_y - (wheel_draw_size / 2), wheel_draw_size, wheel_draw_size, base_color, scr.wheel_circle);
    R_SetScale(1);
    int wheel_button_draw_size = (int)(scr.wheel_button_size / scr.hud_scale);
    R_DrawStretchPic((int)((center_x / scr.hud_scale) + cl.wheel.position[0] - (wheel_button_draw_size / 2)),
                     (int)((center_y / scr.hud_scale) + cl.wheel.position[1] - (wheel_button_draw_size / 2)),
                     wheel_button_draw_size,
                     wheel_button_draw_size,
                     COLOR_SETA_F(COLOR_WHITE, wheel_alpha * 0.5f), scr.wheel_button);
}

void CL_Wheel_Precache(void)
{
    scr.carousel_selected = R_RegisterPic("carousel/selected");
    scr.wheel_circle = R_RegisterPic("/gfx/weaponwheel.png");
    R_GetPicSize(&scr.wheel_size, &scr.wheel_size, scr.wheel_circle);
    scr.wheel_button = R_RegisterPic("/gfx/wheelbutton.png");
    R_GetPicSize(&scr.wheel_button_size, &scr.wheel_button_size, scr.wheel_button);
}
"""
        with tempfile.TemporaryDirectory(prefix="oagin-q2repro-wheel-assets-") as temporary:
            source = pathlib.Path(temporary)
            client = source / "src/client"
            client.mkdir(parents=True)
            wheel = client / "wheel.c"
            wheel.write_text(original, encoding="utf-8")

            prepare.patch_wheel_missing_assets(source)
            first = wheel.read_text(encoding="utf-8")
            self.assertIn("if (scr.wheel_circle)", first)
            self.assertIn("if (scr.wheel_button)", first)
            self.assertIn("scr.wheel_size = 512;", first)
            self.assertIn("scr.wheel_button_size = 24;", first)
            self.assertIn("scr.wheel_size > wheel_padding ? scr.wheel_size : 512", first)
            self.assertIn("if (scr.wheel_circle) {", first)
            self.assertIn("draw_wheel_fallback_circle(center_x, center_y, wheel_draw_size, wheel_alpha)", first)
            self.assertIn("draw_wheel_fallback_disc", first)
            self.assertIn("R_DrawFill32", first)
            self.assertIn("if (scr.wheel_button) {", first)
            self.assertIn("scr.wheel_button_size <= 32", first)
            self.assertIn("R_NOTEXTURE", first)
            self.assertIn("draw_wheel_fallback_circle", first)
            self.assertIn("pointer_x - 12", first)
            self.assertIn("wheel_draw_size = safe_wheel_size / wheel_size_div;", first)
            self.assertIn("wheel_draw_size = safe_wheel_size * wheel_size_mul;", first)

            prepare.patch_wheel_missing_assets(source)
            self.assertEqual(first, wheel.read_text(encoding="utf-8"))


    def test_q2repro_core_publish_path_avoids_codeload_actions_and_uses_gzip_asset_type(self):
        workflow = self.read(".github/workflows/build-q2repro-core.yml")
        self.assertNotIn("uses: actions/checkout@", workflow)
        self.assertNotIn("uses: actions/upload-artifact@", workflow)
        self.assertIn("scripts/publish_github_release.py", workflow)
        self.assertIn("--asset", workflow)
        self.assertIn("contents: write", workflow)

        publisher_path = ROOT / "scripts/publish_github_release.py"
        spec = importlib.util.spec_from_file_location("oagin_release_publisher_fixture", publisher_path)
        if spec is None or spec.loader is None:
            self.fail("Could not load the GitHub release publisher.")
        publisher = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(publisher)
        self.assertEqual(
            "application/gzip",
            publisher.asset_content_type(pathlib.Path("OAgin-ARM64-q2repro-12345.tar.gz")),
        )
        self.assertEqual(
            "application/vnd.android.package-archive",
            publisher.asset_content_type(pathlib.Path("OAgin-v0.5.125-Android-ARM64-debug.apk")),
        )
        self.assertEqual(
            "text/plain",
            publisher.asset_content_type(pathlib.Path("core.tar.gz.sha256")),
        )

    def test_android_bionic_dirent_type_mapping_is_patched_idempotently(self):
        prepare_path = ROOT / "tools/prepare_q2repro_android.py"
        spec = importlib.util.spec_from_file_location("q2repro_bionic_compat_fixture", prepare_path)
        if spec is None or spec.loader is None:
            self.fail("Could not load Q2REPRO Android preparer.")
        prepare = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(prepare)

        with tempfile.TemporaryDirectory(prefix="oagin-q2repro-bionic-dirent-") as temporary:
            source = pathlib.Path(temporary)
            system_dir = source / "src/unix"
            system_dir.mkdir(parents=True)
            system_file = system_dir / "system.c"
            system_file.write_text(
                "#include <sys/stat.h>\n"
                "#include <dirent.h>\n"
                "#include <errno.h>\n"
                "int main(int argc, char **argv)\n{\n return 0;\n}\n",
                encoding="utf-8",
            )

            prepare.patch_android_dirent_compat(source)
            first = system_file.read_text(encoding="utf-8")
            self.assertIn("#if defined(__ANDROID__) && !defined(DTTOIF)", first)
            for entry_type, file_type in (
                ("DT_REG", "S_IFREG"), ("DT_DIR", "S_IFDIR"),
                ("DT_LNK", "S_IFLNK"), ("DT_FIFO", "S_IFIFO"),
                ("DT_SOCK", "S_IFSOCK"), ("DT_CHR", "S_IFCHR"),
                ("DT_BLK", "S_IFBLK"),
            ):
                self.assertIn(f"(type) == {entry_type} ? {file_type}", first)

            prepare.patch_android_dirent_compat(source)
            self.assertEqual(first, system_file.read_text(encoding="utf-8"))

    def test_android_mvd_client_disabled_flag_is_defined_and_idempotent(self):
        prepare_path = ROOT / "tools/prepare_q2repro_android.py"
        spec = importlib.util.spec_from_file_location("q2repro_mvd_config_fixture", prepare_path)
        if spec is None or spec.loader is None:
            self.fail("Could not load Q2REPRO Android preparer.")
        prepare = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(prepare)

        with tempfile.TemporaryDirectory(prefix="oagin-q2repro-mvd-config-") as temporary:
            source = pathlib.Path(temporary)
            meson = source / "meson.build"
            meson.write_text(
                "config = configuration_data()\n"
                "if get_option('mvd-client')\n"
                "  common_src += [\n"
                "    'src/server/mvd/client.c',\n"
                "    'src/server/mvd/game.c',\n"
                "    'src/server/mvd/parse.c'\n"
                "  ]\n"
                "  config.set10('USE_MVD_CLIENT', true)\n"
                "endif\n",
                encoding="utf-8",
            )

            prepare.patch_android_mvd_client_config_default(source)
            first = meson.read_text(encoding="utf-8")
            self.assertIn(
                "config.set10('USE_MVD_CLIENT', get_option('mvd-client'))", first
            )
            self.assertLess(
                first.index("config.set10('USE_MVD_CLIENT', get_option('mvd-client'))"),
                first.index("if get_option('mvd-client')"),
            )
            self.assertNotIn("config.set10('USE_MVD_CLIENT', true)", first)
            self.assertEqual(1, first.count("config.set10('USE_MVD_CLIENT'"))

            prepare.patch_android_mvd_client_config_default(source)
            self.assertEqual(first, meson.read_text(encoding="utf-8"))

    def test_android_sdl_main_entrypoint_has_explicit_prototype(self):
        prepare_path = ROOT / "tools/prepare_q2repro_android.py"
        spec = importlib.util.spec_from_file_location("q2repro_sdl_main_fixture", prepare_path)
        if spec is None or spec.loader is None:
            self.fail("Could not load Q2REPRO Android preparer.")
        prepare = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(prepare)

        with tempfile.TemporaryDirectory(prefix="oagin-q2repro-sdl-main-") as temporary:
            source = pathlib.Path(temporary)
            system_dir = source / "src/unix"
            system_dir.mkdir(parents=True)
            system_file = system_dir / "system.c"
            system_file.write_text(
                "int main(int argc, char **argv)\n{\n return 0;\n}\n",
                encoding="utf-8",
            )
            prepare.patch_system_entrypoint(source)
            first = system_file.read_text(encoding="utf-8")
            self.assertIn("q_exported int SDL_main(int argc, char **argv);", first)
            self.assertIn("q_exported int SDL_main(int argc, char **argv)\n", first)
            prepare.patch_system_entrypoint(source)
            self.assertEqual(first, system_file.read_text(encoding="utf-8"))

    def test_sdl3_jni_relocation_is_idempotent_for_cached_sources(self):
        prepare_path = ROOT / "tools/prepare_q2repro_android.py"
        spec = importlib.util.spec_from_file_location("q2repro_prepare_fixture", prepare_path)
        if spec is None or spec.loader is None:
            self.fail("Could not load Q2REPRO Android preparer.")
        prepare = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(prepare)

        with tempfile.TemporaryDirectory(prefix="oagin-q2repro-sdl-jni-") as temporary:
            source = pathlib.Path(temporary)
            java_root = source / "android-project/app/src/main/java/org/libsdl/app"
            java_root.mkdir(parents=True)
            native_root = source / "src/core/android"
            native_root.mkdir(parents=True)
            java_file = java_root / "SDLActivity.java"
            native_file = native_root / "SDL_android.c"

            java_file.write_text("package org.libsdl.app;\nclass SDLActivity {}\n", encoding="utf-8")
            native_file.write_text(
                '#define SDL_JAVA_PREFIX org_libsdl_app\n'
                'register_methods(env, "org/libsdl/app/SDLActivity", methods, 1);\n',
                encoding="utf-8"
            )
            changed = prepare.relocate_sdl_jni_namespace(source)
            self.assertGreater(changed, 0)
            self.assertIn("com.oagin.q2repro.sdl", java_file.read_text(encoding="utf-8"))
            self.assertIn("com_oagin_q2repro_sdl", native_file.read_text(encoding="utf-8"))

            # A self-hosted runner reuses the already prepared source tree on retry.
            self.assertEqual(0, prepare.relocate_sdl_jni_namespace(source))

    def test_sdl3_touch_hud_patcher_updates_pinned_and_vendored_bridge(self):
        patch_path = ROOT / "tools/patch_sdl_android_activity.py"
        spec = importlib.util.spec_from_file_location("q2repro_sdl_touch_patcher_fixture", patch_path)
        if spec is None or spec.loader is None:
            self.fail("Could not load the SDL Android touch-HUD patcher.")
        patcher = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(patcher)

        prepare_path = ROOT / "tools/prepare_q2repro_android.py"
        prepare_spec = importlib.util.spec_from_file_location("q2repro_prepare_bridge_fixture", prepare_path)
        if prepare_spec is None or prepare_spec.loader is None:
            self.fail("Could not load Q2REPRO Android preparer.")
        prepare = importlib.util.module_from_spec(prepare_spec)
        prepare_spec.loader.exec_module(prepare)

        with tempfile.TemporaryDirectory(prefix="oagin-q2repro-touch-hud-") as temporary:
            root = pathlib.Path(temporary)
            upstream = root / "android-project/app/src/main/java/com/oagin/q2repro/sdl"
            vendored = root / "q2repro-runtime/src/main/java/com/oagin/q2repro/sdl"
            upstream.mkdir(parents=True)
            vendored.mkdir(parents=True)
            original = (
                "package com.oagin.q2repro.sdl;\\n"
                "class SDLActivity {\\n"
                "  void attach() { mLayout.addView(mSurface); }\\n"
                "  static boolean setRelativeMouseEnabled(boolean enabled) {\\n"
                "    return SDLActivity.getMotionListener().setRelativeMouseEnabled(enabled);\\n"
                "  }\\n"
                "}\\n"
            )
            for directory in (upstream, vendored):
                (directory / "SDLActivity.java").write_text(original, encoding="utf-8")

            patcher.patch(upstream / "SDLActivity.java")
            patcher.patch(vendored / "SDLActivity.java")
            prepare.verify_java_bridge_sources(upstream, vendored)
            patched = (vendored / "SDLActivity.java").read_text(encoding="utf-8")
            self.assertIn("OaginTouchControlsView.setGameplayModeForActiveView(enabled)", patched)
            self.assertIn("RelativeLayout.LayoutParams.MATCH_PARENT", patched)

    def test_vendored_sdl3_java_bridge_must_match_pinned_source(self):
        prepare_path = ROOT / "tools/prepare_q2repro_android.py"
        spec = importlib.util.spec_from_file_location("q2repro_prepare_bridge_fixture", prepare_path)
        if spec is None or spec.loader is None:
            self.fail("Could not load Q2REPRO Android preparer.")
        prepare = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(prepare)

        with tempfile.TemporaryDirectory(prefix="oagin-q2repro-sdl-java-") as temporary:
            root = pathlib.Path(temporary)
            upstream = root / "android-project/app/src/main/java/org/libsdl/app"
            vendored = root / "q2repro-runtime/src/main/java/com/oagin/q2repro/sdl"
            upstream.mkdir(parents=True)
            vendored.mkdir(parents=True)
            (upstream / "SDLActivity.java").write_text(
                "package com.oagin.q2repro.sdl;\nclass SDLActivity {}\n", encoding="utf-8"
            )
            (upstream / "SDL.java").write_text(
                "package com.oagin.q2repro.sdl;\nclass SDL {}\n", encoding="utf-8"
            )
            for source in upstream.glob("*.java"):
                (vendored / source.name).write_bytes(source.read_bytes())

            prepare.verify_java_bridge_sources(upstream, vendored)
            (vendored / "SDL.java").write_text(
                "package com.oagin.q2repro.sdl;\nclass SDL { int drift; }\n", encoding="utf-8"
            )
            with self.assertRaises(SystemExit):
                prepare.verify_java_bridge_sources(upstream, vendored)

    def test_android_preparer_excludes_desktop_meson_targets_idempotently(self):
        prepare_path = ROOT / "tools/prepare_q2repro_android.py"
        spec = importlib.util.spec_from_file_location("q2repro_prepare_target_fixture", prepare_path)
        if spec is None or spec.loader is None:
            self.fail("Could not load Q2REPRO Android preparer.")
        prepare = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(prepare)

        with tempfile.TemporaryDirectory(prefix="oagin-q2repro-meson-patch-") as temporary:
            source = pathlib.Path(temporary)
            meson = source / "meson.build"
            meson.write_text(
                "executable('q2reproded', common_src, server_src,\n  install: true,\n)\n"
                "shared_library('game' + cpu, game_src,\n  install: true,\n)\n",
                encoding="utf-8",
            )
            prepare.patch_android_default_targets(source)
            first = meson.read_text(encoding="utf-8")
            self.assertIn("if host_machine.system() != 'android'\nexecutable('q2reproded'", first)
            self.assertIn("if host_machine.system() != 'android'\nshared_library('game' + cpu", first)
            self.assertNotIn("build_by_default:", first)
            prepare.patch_android_default_targets(source)
            self.assertEqual(first, meson.read_text(encoding="utf-8"))

    def test_meson_default_graph_contains_only_q2repro_client_and_rerelease_copy(self):
        helper_path = ROOT / "tools/build_q2repro_targets.py"
        spec = importlib.util.spec_from_file_location("q2repro_target_builder_fixture", helper_path)
        if spec is None or spec.loader is None:
            self.fail("Could not load Q2REPRO Meson target helper.")
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)

        with tempfile.TemporaryDirectory(prefix="oagin-q2repro-meson-targets-") as temporary:
            source = pathlib.Path(temporary)
            root_definition = str(source / "meson.build")
            targets = [
                {"name": "q2repro", "defined_in": root_definition, "build_by_default": True},
                {"name": "copy_game_dll", "defined_in": root_definition, "build_by_default": True},
                {"name": "game_arm64", "defined_in": str(source / "subprojects/rerelease-game/meson.build"),
                 "build_by_default": True},
            ]
            self.assertEqual(
                builder.validate_default_target_plan(targets, source),
                ["q2repro", "copy_game_dll"],
            )
            for excluded in ("q2reproded", "game_arm64"):
                targets.append({
                    "name": excluded, "defined_in": root_definition, "build_by_default": False,
                })
                with self.assertRaises(SystemExit):
                    builder.validate_default_target_plan(targets, source)
                targets.pop()

    def test_q2repro_core_archive_is_strict_ustar(self):
        packager = load_packager()
        with tempfile.TemporaryDirectory(prefix="oagin-q2repro-package-") as temporary:
            root = pathlib.Path(temporary)
            payload = root / "payload"
            native = payload / "q2repro-runtime/src/main/jniLibs/arm64-v8a"
            native.mkdir(parents=True)
            (native / "libq2repro.so").write_bytes(b"engine")
            (native / "libOQ2SDL3.so").write_bytes(b"sdl")
            manifest = payload / "q2repro-runtime/src/main/assets/q2repro/oagin-q2repro-runtime.json"
            manifest.parent.mkdir(parents=True)
            manifest.write_text("{}", encoding="utf-8")
            archive = root / "core.tar.gz"
            packager.write_ustar(archive, payload)
            with tarfile.open(archive, "r:gz") as result:
                members = result.getmembers()
            self.assertTrue(members)
            for member in members:
                self.assertFalse(member.pax_headers, member.name)
                self.assertTrue(member.isfile() or member.isdir(), member.name)
                self.assertNotIn(".", member.name.rstrip("/").split("/"))
                self.assertNotIn("..", member.name.rstrip("/").split("/"))

    def test_q2repro_core_rejects_unsafe_archive_paths(self):
        packager = load_packager()
        for value in ("../escape", "/absolute", "a/../b", "a/./b", "a//b", r"a\b"):
            with self.subTest(value=value):
                with self.assertRaises(SystemExit):
                    packager.validate_path(value)

    def test_q2repro_core_manifest_never_bundles_game_data(self):
        packager = self.read("scripts/package_q2repro_core.py")
        self.assertIn('"commercialGameDataBundled": False', packager)
        self.assertIn('"requiredGameFiles": ["baseq2/pak0.pak"]', packager)
        self.assertNotIn('"pak1.pak"', packager)
        self.assertNotIn('"pak2.pak"', packager)

    def test_enhanced_catalog_uses_one_remaster_pak_and_separate_engine_id(self):
        catalog = self.read("app/src/main/java/com/oagin/app/catalog/GameCatalog.java")
        yamagi_spec = self.read("app/src/main/java/com/oagin/app/engine/yamagi/YamagiRuntimeSpec.java")
        self.assertIn('"quake2-enhanced"', catalog)
        self.assertIn('"q2repro"', catalog)
        self.assertIn('baseq2/pak0.pak', catalog)
        self.assertIn('rerelease/baseq2/pak0.pak', catalog)
        self.assertIn('arr("baseq2/pak1.pak")', catalog)
        adapter = self.read("app/src/main/java/com/oagin/app/engine/q2repro/Q2ReproRuntimeAdapter.java")
        activity = self.read("q2repro-runtime/src/main/java/com/oagin/q2repro/Q2ReproActivity.java")
        self.assertIn("File data = incoming;", adapter)
        self.assertIn('new File(data, "baseq2").getCanonicalFile()', adapter)
        self.assertIn('"com_rerelease", "1"', activity)
        self.assertIn('"pak1.pak"', yamagi_spec)
        self.assertIn('"pak2.pak"', yamagi_spec)

    def test_q2repro_touch_crouch_and_weapon_wheel_bindings_are_reasserted(self):
        activity = self.read("q2repro-runtime/src/main/java/com/oagin/q2repro/Q2ReproActivity.java")
        controls = self.read("oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginTouchControlsView.java")
        self.assertIn("writeMobileControlsConfig(user);", activity)
        self.assertIn('"+exec", "oagin-mobile-controls.cfg"', activity)
        self.assertIn('bind c +movedown\\n', activity)
        self.assertIn('bind F8 +wheel\\n', activity)
        self.assertIn("config.crouchKey = KeyEvent.KEYCODE_C;", activity)
        self.assertIn("config.weaponWheelKey = KeyEvent.KEYCODE_F8;", activity)
        self.assertIn("config.sprintOnFullForward = false;", activity)
        self.assertIn('addButton("WEAPON_WHEEL", "WHEEL", config.weaponWheelKey, 0,', controls)

    def test_q2repro_native_verifier_checks_arm64_16k_and_entrypoint(self):
        verifier = self.read("tools/verify_q2repro_native.py")
        self.assertIn("ELF64", verifier)
        self.assertIn("AArch64", verifier)
        self.assertIn("0x4000", verifier)
        self.assertIn("SDL_main", verifier)
        self.assertIn("GetGameAPI", verifier)
        self.assertIn("libOQ2SDL3.so", verifier)
        loader = self.read("q2repro-runtime/src/main/java/com/oagin/q2repro/Q2ReproCoreLoader.java")
        self.assertIn('"libOQ2Cxx.so", "libOQ2SDL3.so", "libq2repro.so", "libOQ2Game.so"', loader)
        self.assertNotIn('libraryEntries.optJSONObject(0)', loader)
        self.assertIn("libOQ2Cxx.so", verifier)


if __name__ == "__main__":
    unittest.main()
