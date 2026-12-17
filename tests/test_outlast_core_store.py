from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


class OutlastCoreStoreTests(unittest.TestCase):
    def test_native_payload_is_excluded_from_apk(self) -> None:
        gradle = read("outlast-runtime/build.gradle")
        self.assertIn("assets.srcDirs = ['src/main/assets/licenses']", gradle)
        self.assertIn("jniLibs.srcDirs = []", gradle)
        self.assertNotIn("src/main/assets/outlast", gradle)
        activity = read("outlast-runtime/src/main/java/com/oagin/outlast/OutlastActivity.java")
        self.assertIn("OutlastCoreLoader.load(this)", activity)

    def test_apk_bundles_only_the_sdl_zlib_license_from_runtime_assets(self) -> None:
        license_file = ROOT / "outlast-runtime/src/main/assets/licenses/SDL2-2.32.10-zlib-LICENSE.txt"
        self.assertTrue(license_file.is_file())
        content = license_file.read_text(encoding="utf-8")
        self.assertIn("Copyright (C) 1997-2025 Sam Lantinga", content)
        self.assertIn("This notice may not be removed or altered", content)

    def test_sdl_loads_installed_core_before_jni_setup(self) -> None:
        activity = read("outlast-runtime/src/main/java/com/oagin/outlast/OutlastActivity.java")
        sdl = read("outlast-runtime/src/main/java/com/oagin/outlast/sdl/SDLActivity.java")
        self.assertIn("public void loadLibraries()", activity)
        self.assertLess(sdl.index("loadLibraries();"), sdl.index("SDL.setupJNI();"))
        self.assertIn("System.load(libraries.get(name).getAbsolutePath())",
                      read("outlast-runtime/src/main/java/com/oagin/outlast/OutlastCoreLoader.java"))

    def test_core_loader_verifies_inventory_hash_and_order(self) -> None:
        loader = read("outlast-runtime/src/main/java/com/oagin/outlast/OutlastCoreLoader.java")
        self.assertIn("nativeLibrarySha256", loader)
        self.assertIn("sha256(library)", loader)
        self.assertIn("Outlast Core load order is invalid", loader)
        self.assertIn('"libSDL2.so"', loader)
        self.assertIn('"libmain.so"', loader)

    def test_status_uses_installed_core_not_apk_native_library_dir(self) -> None:
        status = read("app/src/main/java/com/oagin/app/engine/outlast/OutlastRuntimeStatus.java")
        self.assertIn("EngineCoreInstaller.readInstalled", status)
        self.assertIn("nativeLibrarySha256", status)
        self.assertNotIn("context.getApplicationInfo().nativeLibraryDir", status)
        self.assertNotIn("context.getAssets().open", status)

    def test_pointer_tagging_review_stays_fail_closed(self) -> None:
        for path in (
            "app/src/main/java/com/oagin/app/engine/outlast/OutlastRuntimeStatus.java",
            "outlast-runtime/src/main/java/com/oagin/outlast/OutlastCoreLoader.java",
        ):
            source = read(path)
            self.assertIn("nativeHeapPointerTaggingSecurityReviewRequired", source)
            self.assertIn("guestElfLoaderSecurityReviewRequired", source)
            self.assertIn("process-scoped", source)

    def test_guest_elf_loader_security_review_remains_fail_closed(self) -> None:
        for relative in (
            "app/src/main/java/com/oagin/app/engine/outlast/OutlastRuntimeStatus.java",
            "outlast-runtime/src/main/java/com/oagin/outlast/OutlastCoreLoader.java",
        ):
            source = read(relative)
            self.assertIn("guestElfLoaderSecurityReviewRequired", source)
            self.assertIn("address-space and W^X security review", source)

    def test_outlast_is_manual_only_in_engine_matrix(self) -> None:
        workflow = read(".github/workflows/android-arm64-per-engine.yml")
        self.assertIn("- outlast", workflow)
        self.assertIn('elif choice == "outlast"', workflow)
        self.assertIn('"ndk": "27.3.13750724"', workflow)
        selector = workflow[workflow.index('if choice == "all-pending":'):
                             workflow.index('elif choice == "doom3bfg":')]
        self.assertNotIn("outlast", selector)

    def test_per_engine_dispatcher_builds_only_outlast(self) -> None:
        script = read("scripts/build_one_android_arm64.sh")
        self.assertIn('outlast) EXPECTED_NDK="27.3.13750724" ;;', script)
        self.assertIn('bash "$ROOT/scripts/build_outlast_android_arm64.sh"', script)

    def test_release_and_test_gates_are_documented(self) -> None:
        doc = read("docs/OUTLAST_ANDROID_RUNTIME.md")
        self.assertIn("oagin-engine-outlast-50148407137", doc)
        self.assertIn("workflow #182", doc)
        self.assertIn("Whistleblower", doc)
        self.assertIn("pointer-tagging", doc)


if __name__ == "__main__":
    unittest.main()
