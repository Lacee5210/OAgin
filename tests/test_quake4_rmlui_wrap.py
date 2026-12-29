from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATCHER_PATH = ROOT / "tools/patch_quake4_rmlui_wrap.py"
SPEC = importlib.util.spec_from_file_location("oagin_quake4_rmlui_wrap", PATCHER_PATH)
assert SPEC is not None and SPEC.loader is not None
PATCHER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PATCHER)


class Quake4RmlUiWrapTests(unittest.TestCase):
    def test_exact_upstream_archive_wrap_migrates_to_verified_git_commit(self):
        patched = PATCHER.patch_text(PATCHER.LEGACY_WRAP)
        self.assertEqual(patched, PATCHER.PATCHED_WRAP)
        self.assertIn("revision = ba95ffe8bfb6370efb2cdcca927eaad4710c5413", patched)
        self.assertIn("patch_directory = rmlui", patched)
        self.assertIn(
            "diff_files = rmlui/projection-geometry.patch, rmlui/positioned-overflow.patch, "
            "rmlui/focus-reveal-geometry.patch, rmlui/masked-hit-test.patch, "
            "rmlui/hidden-presentation-update.patch, rmlui/suppressed-presentation-render.patch",
            patched,
        )
        self.assertIn("dependency_names = rmlui", patched)
        self.assertNotIn("source_hash", patched)
        self.assertNotIn("codeload.github.com", patched)

    def test_patch_is_idempotent(self):
        with tempfile.TemporaryDirectory(prefix="oagin-q4-rmlui-wrap-") as directory:
            wrap = Path(directory) / "rmlui.wrap"
            wrap.write_text(PATCHER.LEGACY_WRAP, encoding="utf-8")
            self.assertTrue(PATCHER.patch(wrap))
            first = wrap.read_text(encoding="utf-8")
            self.assertFalse(PATCHER.patch(wrap))
            self.assertEqual(wrap.read_text(encoding="utf-8"), first)
            self.assertEqual(first, PATCHER.PATCHED_WRAP)

    def test_unknown_or_modified_upstream_wrap_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "Unexpected upstream"):
            PATCHER.patch_text(PATCHER.LEGACY_WRAP.replace("6.3", "6.2", 1))
        with self.assertRaisesRegex(ValueError, "Unexpected upstream"):
            PATCHER.patch_text(PATCHER.LEGACY_WRAP + "# unexpected\n")

    def test_symlinked_wrap_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix="oagin-q4-rmlui-wrap-link-") as directory:
            root = Path(directory)
            target = root / "target.wrap"
            target.write_text(PATCHER.LEGACY_WRAP, encoding="utf-8")
            link = root / "rmlui.wrap"
            link.symlink_to(target)
            with self.assertRaisesRegex(ValueError, "missing or unsafe"):
                PATCHER.patch(link)


if __name__ == "__main__":
    unittest.main()
