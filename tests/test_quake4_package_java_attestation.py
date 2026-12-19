from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Quake4PackageJavaAttestationTests(unittest.TestCase):
    def test_app_bridge_hash_is_added_without_overwriting_core_hash(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            temp_root = Path(temporary)
            java_root = temp_root / "java"
            java_root.mkdir()
            (java_root / "SDL.java").write_text(
                "package com.oagin.quake4.sdl;\nfinal class SDL {}\n",
                encoding="utf-8",
            )
            (java_root / "SDLActivity.java").write_text(
                "package com.oagin.quake4.sdl;\nclass SDLActivity { void onSdlContentReady() {} }\n",
                encoding="utf-8",
            )
            core_hash = "a" * 64
            source_commit = "d08ede750ec471beb75e80ab021ac45d708546dc"
            manifest_path = temp_root / "oagin-quake4-runtime.json"
            manifest_path.write_text(
                json.dumps({"sdlJavaSourceSha256": core_hash, "sdlNativeSourceSha256": "b" * 64}),
                encoding="utf-8",
            )

            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts/attest_quake4_package_java.py"),
                    "--manifest", str(manifest_path),
                    "--java-root", str(java_root),
                    "--source-commit", source_commit,
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

            expected = hashlib.sha256()
            for java_file in sorted(java_root.rglob("*.java")):
                expected.update(java_file.relative_to(java_root).as_posix().encode("utf-8") + b"\0")
                expected.update(java_file.read_bytes() + b"\0")
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(data["sdlJavaSourceSha256"], core_hash)
            self.assertEqual(data["oaginPackageSdlJavaSourceSha256"], expected.hexdigest())
            self.assertEqual(data["oaginPackageSdlJavaSourceCommit"], source_commit)


if __name__ == "__main__":
    unittest.main()
