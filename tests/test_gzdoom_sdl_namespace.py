from __future__ import annotations

import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RELOCATOR = ROOT / "tools" / "relocate_sdl_java_package.py"
APK_VERIFIER = ROOT / "scripts" / "verify_oagin_arm64_apk.py"
OLD_ACTIVITY = "org/libsdl/app2012/SDLActivity"
NEW_ACTIVITY = "com/oagin/gzdoom/sdl2012/SDLActivity"


class GzdoomSdlNamespaceTests(unittest.TestCase):
    def test_relocator_patches_both_audit_copy_and_actual_ndk_source_tree(self):
        with tempfile.TemporaryDirectory(prefix="oagin-sdl-namespace-") as directory:
            root = Path(directory)
            java_root = root / "runtime-java"
            native_copy = root / "runtime-jni-copy"
            active_native = root / "upstream-jni-build-tree"
            for native_root in (native_copy, active_native):
                (native_root / "SDL_android.c").parent.mkdir(parents=True, exist_ok=True)
                (native_root / "SDL_android.c").write_text(
                    f'#define SDL_JAVA_PREFIX org_libsdl_app2012\n'
                    f'register_methods(env, "{OLD_ACTIVITY}", methods, count);\n',
                    encoding="utf-8",
                )

            native_java = java_root / "org" / "libsdl" / "app"
            native_java.mkdir(parents=True)
            (native_java / "NativeLib.java").write_text(
                "package org.libsdl.app;\npublic class NativeLib {}\n",
                encoding="utf-8",
            )
            activity_java = java_root / "org" / "libsdl" / "app2012"
            activity_java.mkdir(parents=True)
            (activity_java / "SDLActivity.java").write_text(
                "package org.libsdl.app2012;\npublic class SDLActivity {}\n",
                encoding="utf-8",
            )
            game_java = java_root / "com" / "msa" / "freedoom"
            game_java.mkdir(parents=True)
            (game_java / "Game.kt").write_text(
                "import org.libsdl.app2012.SDLActivity\nclass Game : SDLActivity()\n",
                encoding="utf-8",
            )

            result = subprocess.run(
                [
                    sys.executable,
                    str(RELOCATOR),
                    "--java-root", str(java_root),
                    "--native-root", str(native_copy),
                    "--extra-native-root", str(active_native),
                    "--from-package", "org.libsdl.app",
                    "--to-package", "com.oagin.gzdoom.sdl",
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            for native_root in (native_copy, active_native):
                source = (native_root / "SDL_android.c").read_text(encoding="utf-8")
                self.assertIn(NEW_ACTIVITY, source)
                self.assertIn("SDL_JAVA_PREFIX com_oagin_gzdoom_sdl2012", source)
                self.assertNotIn(OLD_ACTIVITY, source)
                self.assertNotIn("org_libsdl_app2012", source)

            relocated_activity = java_root / "com" / "oagin" / "gzdoom" / "sdl2012" / "SDLActivity.java"
            relocated_game = (game_java / "Game.kt").read_text(encoding="utf-8")
            self.assertTrue(relocated_activity.is_file())
            self.assertIn("import com.oagin.gzdoom.sdl2012.SDLActivity", relocated_game)
            self.assertFalse((java_root / "org" / "libsdl" / "app2012").exists())

    def test_sdl_java_prefix_macro_supports_plain_and_app2012_packages(self):
        rewrite_text = runpy.run_path(str(RELOCATOR))["rewrite_text"]
        plain = rewrite_text(
            "#define SDL_JAVA_PREFIX org_libsdl_app" + chr(10),
            "org.libsdl.app",
            "com.oagin.dhewm3.sdl",
        )
        opentouch = rewrite_text(
            "#define SDL_JAVA_PREFIX org_libsdl_app2012" + chr(10),
            "org.libsdl.app",
            "com.oagin.gzdoom.sdl",
        )
        self.assertIn("SDL_JAVA_PREFIX com_oagin_dhewm3_sdl", plain)
        self.assertNotIn("org_libsdl_app", plain)
        self.assertIn("SDL_JAVA_PREFIX com_oagin_gzdoom_sdl2012", opentouch)
        self.assertNotIn("org_libsdl_app", opentouch)

    def test_final_apk_native_verifier_requires_relocated_jni_and_rejects_legacy_lookup(self):
        verifier = runpy.run_path(str(APK_VERIFIER))["verify_gzdoom_native_sdl_namespace"]
        verifier(
            b"JNI registration: com/oagin/gzdoom/sdl2012/SDLActivity "
            b"Java_com_oagin_gzdoom_sdl2012_SDLActivity_nativeSetupJNI",
            "libGZDM.so",
        )
        with self.assertRaises(SystemExit):
            verifier(
                b"JNI registration: org/libsdl/app2012/SDLActivity "
                b"Java_org_libsdl_app2012_SDLActivity_nativeSetupJNI",
                "libGZDM.so",
            )
        with self.assertRaises(SystemExit):
            verifier(b"no SDL activity registration", "libGZDM.so")


if __name__ == "__main__":
    unittest.main()
