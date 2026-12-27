from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from cleanup_runner_yay_cache import metadata_references, parse_recipe_version, safe_child


class RunnerYayCacheCleanupTests(unittest.TestCase):
    def test_safe_child_accepts_only_descendants(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "cache"
            root.mkdir()
            child = root / "package" / "src"
            child.mkdir(parents=True)
            outside = Path(temporary) / "other"
            outside.mkdir()
            self.assertTrue(safe_child(root, child))
            self.assertFalse(safe_child(root, root))
            self.assertFalse(safe_child(root, outside))

    def test_safe_child_rejects_symlink_candidates(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "cache"
            root.mkdir()
            outside = Path(temporary) / "outside"
            outside.mkdir()
            link = root / "linked"
            link.symlink_to(outside, target_is_directory=True)
            self.assertFalse(safe_child(root, link))

    def test_metadata_reference_protects_current_sources(self):
        self.assertTrue(metadata_references("current.tar.gz", "source = https://host/current.tar.gz"))
        self.assertFalse(metadata_references("old.tar.gz", "source = https://host/current.tar.gz"))

    def test_untracked_source_cache_is_approved_but_unexpected_files_are_not(self):
        from cleanup_runner_yay_cache import untracked_item_is_approved

        self.assertTrue(untracked_item_is_approved("src/Project/file.cpp", (), ("pkgver=1", "")))
        self.assertTrue(untracked_item_is_approved("OldApp-1.0.tar.gz", ("OldApp-1.0.tar.gz",), ("", "")))
        self.assertTrue(untracked_item_is_approved("CurrentApp-2.0.tar.gz", (), ("source = CurrentApp-2.0.tar.gz", "")))
        self.assertFalse(untracked_item_is_approved("notes.txt", (), ("pkgver=1", "")))
        self.assertFalse(untracked_item_is_approved("custom/changes.patch", (), ("pkgver=1", "")))

    def test_recipe_version_parser(self):
        text = 'pkgname=demo\npkgver=1.2.3\npkgrel=4\n'
        self.assertEqual(parse_recipe_version(text), "1.2.3-4")
        self.assertIsNone(parse_recipe_version("pkgname=demo\n"))


if __name__ == "__main__":
    unittest.main()
