import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import verify_nfsmw_pc_upstream_contract as contract


class NfsmwPcUpstreamContractTests(unittest.TestCase):
    def make_source(self, root):
        cpp = root / "android/app/src/main/cpp"
        java = root / "android/app/src/main/java/com/nfsmw/androidevolved"
        cpp.mkdir(parents=True)
        java.mkdir(parents=True)

        methods = "\n".join(
            "extern \"C\" JNIEXPORT void JNICALL "
            "Java_com_nfsmw_androidevolved_GameActivity_" + name + "(JNIEnv*, jclass) {}"
            for name in sorted(contract.EXPECTED_JNI_METHODS)
        )
        (cpp / "main.cpp").write_text(
            "void android_main(android_app* app) { app->onAppCmd = onCommand; "
            "ALooper_pollOnce(0, nullptr, nullptr, nullptr); }\n"
            + methods
            + '\nvoid boot() { start(std::string(kGameRoot) + "/speed.exe"); }\n',
            encoding="utf-8",
        )
        folders = ", ".join('"' + name + '"' for name in contract.EXPECTED_GAME_DIRECTORIES)
        (cpp / "game_data.h").write_text(
            'constexpr const char* kGameRoot = "/storage/emulated/0/nfsmw";\n'
            "inline void checkGameData() { for (const char* name : {" + folders + "}) {} }\n",
            encoding="utf-8",
        )
        (cpp / "CMakeLists.txt").write_text(
            "add_library(nfsmw_android SHARED main.cpp)\n"
            'target_link_options(nfsmw_android PRIVATE "-uANativeActivity_onCreate")\n'
            "target_link_libraries(nfsmw_android PRIVATE native_app_glue android)\n",
            encoding="utf-8",
        )
        (java / "GameActivity.java").write_text(
            "public final class GameActivity extends NativeActivity { "
            'static { System.loadLibrary("nfsmw_android"); } }\n',
            encoding="utf-8",
        )
        manifest = root / "android/app/src/main/AndroidManifest.xml"
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(
            '<meta-data android:name="android.app.lib_name" '
            'android:value="nfsmw_android" />\n',
            encoding="utf-8",
        )

    def test_pinned_nativeactivity_contract_passes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_source(root)
            self.assertEqual(contract.inspect_source_tree(root), [])

    def test_missing_jni_callback_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_source(root)
            main = root / "android/app/src/main/cpp/main.cpp"
            main.write_text(
                main.read_text(encoding="utf-8").replace(
                    "Java_com_nfsmw_androidevolved_GameActivity_nativeKey",
                    "Java_com_nfsmw_androidevolved_GameActivity_keyRenamed",
                ),
                encoding="utf-8",
            )
            errors = contract.inspect_source_tree(root)
            self.assertTrue(any("nativeKey" in error for error in errors))

    def test_changed_game_root_and_new_native_api_require_reaudit(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_source(root)
            game_data = root / "android/app/src/main/cpp/game_data.h"
            game_data.write_text(
                game_data.read_text(encoding="utf-8").replace(
                    "/storage/emulated/0/nfsmw", "/sdcard/nfsmw"
                ),
                encoding="utf-8",
            )
            main = root / "android/app/src/main/cpp/main.cpp"
            main.write_text(
                main.read_text(encoding="utf-8")
                + "\nextern \"C\" JNIEXPORT void JNICALL "
                  "Java_com_nfsmw_androidevolved_GameActivity_nativeNewApi(JNIEnv*, jclass) {}\n",
                encoding="utf-8",
            )
            errors = contract.inspect_source_tree(root)
            self.assertTrue(any("game-root contract changed" in error for error in errors))
            self.assertTrue(any("nativeNewApi" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
