from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.patch_quake4_android_empty_rpath import MARKER, patch


class Quake4AndroidEmptyRpathTests(unittest.TestCase):
    def write_fixture(self, directory: Path, link_args: str) -> Path:
        path = directory / "build.ninja"
        path.write_text(
            "ninja_required_version = 1.8\n"
            "build libquake4.so: cpp_LINKER objects\n"
            f" LINK_ARGS = {link_args}\n"
            "build librenderer-gles_arm64.so: cpp_LINKER renderer_objects\n"
            " LINK_ARGS = -Wl,-rpath, -Wl,--start-group renderer.a -Wl,--end-group\n",
            encoding="utf-8",
        )
        return path

    def test_removes_only_empty_rpath_from_quake4_link_edge(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = self.write_fixture(
                Path(temporary),
                "-Wl,--as-needed -Wl,-rpath, -Wl,--start-group liba.a libb.a "
                "-Wl,-z,relro -Wl,-z,defs libopenal.so -Wl,--end-group",
            )
            self.assertTrue(patch(path))
            text = path.read_text(encoding="utf-8")
            self.assertIn(MARKER, text)
            q4 = text.split("build libquake4.so:", 1)[1].split("build librenderer-gles_arm64.so:", 1)[0]
            renderer = text.split("build librenderer-gles_arm64.so:", 1)[1]
            self.assertNotIn("-Wl,-rpath,", q4)
            self.assertIn("-Wl,--start-group", q4)
            self.assertIn("-Wl,--end-group", q4)
            self.assertLess(q4.index("-Wl,--start-group"), q4.index("-Wl,--end-group"))
            # The patch must not rewrite unrelated targets in the same Meson build.
            self.assertIn("-Wl,-rpath,", renderer)

    def test_patch_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = self.write_fixture(
                Path(temporary),
                "-Wl,-rpath, -Wl,--start-group liba.a -Wl,--end-group",
            )
            self.assertTrue(patch(path))
            first = path.read_bytes()
            self.assertFalse(patch(path))
            self.assertEqual(first, path.read_bytes())

    def test_fails_closed_when_empty_rpath_is_missing(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = self.write_fixture(
                Path(temporary),
                "-Wl,--start-group liba.a -Wl,--end-group",
            )
            with self.assertRaisesRegex(ValueError, "exactly one empty -Wl,-rpath"):
                patch(path)

    def test_fails_closed_when_linker_group_is_unbalanced(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = self.write_fixture(
                Path(temporary),
                "-Wl,-rpath, -Wl,--end-group",
            )
            with self.assertRaisesRegex(ValueError, "exactly one ordered start/end pair"):
                patch(path)

    def test_rejects_multiple_quake4_link_edges(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = self.write_fixture(
                Path(temporary),
                "-Wl,-rpath, -Wl,--start-group liba.a -Wl,--end-group",
            )
            original = path.read_text(encoding="utf-8")
            path.write_text(original + "build libquake4.so: cpp_LINKER duplicate\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "exactly one libquake4.so build edge"):
                patch(path)


if __name__ == "__main__":
    unittest.main()
