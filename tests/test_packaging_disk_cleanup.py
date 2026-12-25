from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLEANUP = ROOT / "scripts/cleanup_arm64_packaging_workspace.py"


class PackagingDiskCleanupTests(unittest.TestCase):
    def _init_fixture(self, root: Path) -> None:
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        (root / "settings.gradle").write_text("rootProject.name = 'fixture'\n", encoding="utf-8")
        (root / "app").mkdir()
        (root / "app/build.gradle").write_text("plugins {}\n", encoding="utf-8")
        (root / ".github/workflows").mkdir(parents=True)
        (root / ".github/workflows/android-arm64-package-verified.yml").write_text("name: fixture\n", encoding="utf-8")
        subprocess.run(
            ["git", "-C", str(root), "add", "settings.gradle", "app/build.gradle",
             ".github/workflows/android-arm64-package-verified.yml"],
            check=True,
        )

    def test_removes_only_untracked_package_scratch_and_preserves_engine_caches(self):
        with tempfile.TemporaryDirectory(prefix="oagin-package-clean-") as temp:
            root = Path(temp)
            self._init_fixture(root)

            disposable = (
                "third_party/GZDoom-Android-2026/source.bin",
                ".cache/openjk/SDL2-2.32.10.tar.gz",
                "previous-engine-runtimes/xash3d/libxash.so",
            )
            for relative in disposable:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"temporary package input")

            engine_cache = root / ".cache/doom3bfg-build/CMakeCache.txt"
            engine_cache.parent.mkdir(parents=True, exist_ok=True)
            engine_cache.write_text("KEEP_NATIVE_ENGINE_CACHE=1\n", encoding="utf-8")
            quake4_cache = root / ".cache/quake4-build/CMakeCache.txt"
            quake4_cache.parent.mkdir(parents=True, exist_ok=True)
            quake4_cache.write_text("KEEP_QUAKE4_CACHE=1\n", encoding="utf-8")
            native_payload = root / "quake4-runtime/src/main/jniLibs/arm64-v8a/libquake4.so"
            native_payload.parent.mkdir(parents=True, exist_ok=True)
            native_payload.write_bytes(b"verified native runtime")

            result = subprocess.run(
                [
                    sys.executable, str(CLEANUP), "--root", str(root),
                    "--minimum-free-gib", "0",
                ],
                text=True, capture_output=True, timeout=20,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            for relative in disposable:
                self.assertFalse((root / relative).exists(), relative)
            self.assertTrue(engine_cache.is_file())
            self.assertTrue(quake4_cache.is_file())
            self.assertTrue(native_payload.is_file())
            self.assertIn("Preserved: Android SDK/NDK", result.stdout)
            self.assertIn("Allowlisted package scratch size:", result.stdout)

    def test_refuses_to_delete_tracked_package_path(self):
        with tempfile.TemporaryDirectory(prefix="oagin-package-clean-tracked-") as temp:
            root = Path(temp)
            self._init_fixture(root)
            tracked = root / "previous-engine-runtimes/important.txt"
            tracked.parent.mkdir(parents=True)
            tracked.write_text("tracked", encoding="utf-8")
            subprocess.run(
                ["git", "-C", str(root), "add", "previous-engine-runtimes/important.txt"],
                check=True,
            )
            result = subprocess.run(
                [
                    sys.executable, str(CLEANUP), "--root", str(root),
                    "--minimum-free-gib", "0",
                ],
                text=True, capture_output=True, timeout=20,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("refusing to delete tracked files", result.stderr)
            self.assertTrue(tracked.is_file())


if __name__ == "__main__":
    unittest.main()
