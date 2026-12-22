from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import tempfile
import tarfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/package_rtcw_core.py"
SPEC = importlib.util.spec_from_file_location("package_rtcw_core", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
PACKAGE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PACKAGE)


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
        self.assertIn("Cvar_VariableString", source_patcher)
        self.assertIn("oagin_core_dir", source_patcher)

    def test_runtime_manifest_is_not_bundled_in_the_host_module(self) -> None:
        gradle = (ROOT / "rtcw-runtime/build.gradle").read_text(encoding="utf-8")
        manifest = (ROOT / "rtcw-runtime/src/main/assets/rtcw/oagin-rtcw-runtime.json")
        data = json.loads(manifest.read_text(encoding="utf-8"))
        self.assertEqual(data["engineId"], "rtcw")
        self.assertFalse(data["nativeBuildCompleted"])
        self.assertIn("assets.srcDirs = []", gradle)


if __name__ == "__main__":
    unittest.main()
