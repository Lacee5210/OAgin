import hashlib
import json
import pathlib
import subprocess
import tempfile
import unittest
import zipfile


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/verify_xash3d_apk.sh"


class Xash3dCombinedApkVerifierTests(unittest.TestCase):
    def make_apk(self, include_xash=True):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        apk_path = pathlib.Path(temporary.name) / "combined.apk"
        libraries = {
            "libXSH2.so": b"xash sdl host",
            "libxash.so": b"xash engine",
        }
        if not include_xash:
            libraries.pop("libxash.so")
        # A combined APK includes native payloads from other engine modules too.
        other_engine_libraries = {
            "libCDSL.so": b"chocolate doom sdl",
            "libOJK2.so": b"openjk sdl",
            "libc++_shared.so": b"common cxx runtime",
        }
        hashes = {
            name: hashlib.sha256(payload).hexdigest()
            for name, payload in libraries.items()
        }
        manifest = {
            "schemaVersion": 2,
            "nativeBuildCompleted": True,
            "nativeBuildAbi": "arm64-v8a",
            "native16kAligned": True,
            "nativeLibrariesExpected": ["libXSH2.so", "libxash.so"],
            "nativeLibrariesPackaged": ["libXSH2.so", "libxash.so"],
            "nativeLibrarySha256": hashes,
            "commercialGameDataBundled": False,
        }
        dex = (
            b"Lsu/xash/engine/XashActivity;"
            b"Lorg/libsdl/app/SDLActivity;"
        )
        with zipfile.ZipFile(apk_path, "w") as archive:
            archive.writestr(
                "assets/xash/oagin-xash3d-runtime.json",
                json.dumps(manifest),
            )
            archive.writestr("classes.dex", dex)
            for name, payload in {**libraries, **other_engine_libraries}.items():
                archive.writestr("lib/arm64-v8a/" + name, payload)
        return apk_path

    def test_xash_verifier_accepts_xash_payload_inside_eleven_engine_apk(self):
        apk = self.make_apk()
        result = subprocess.run(
            ["bash", str(SCRIPT), str(apk)],
            cwd=ROOT,
            check=False,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("PASS APK ARM64 library inventory", result.stdout)

    def test_xash_verifier_rejects_missing_xash_library(self):
        apk = self.make_apk(include_xash=False)
        result = subprocess.run(
            ["bash", str(SCRIPT), str(apk)],
            cwd=ROOT,
            check=False,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing one or more Xash3D libraries", result.stdout)


if __name__ == "__main__":
    unittest.main()
