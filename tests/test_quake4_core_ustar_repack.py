from __future__ import annotations

import importlib.util
import io
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/repack_quake4_core_ustar.py"
SPEC = importlib.util.spec_from_file_location("repack_quake4_core_ustar", SCRIPT)
assert SPEC and SPEC.loader
repacker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(repacker)


class Quake4CoreUstarTests(unittest.TestCase):
    def make_source(self, path: Path, archive_format: int, with_link: bool = False) -> None:
        with tarfile.open(path, "w:gz", format=archive_format) as tar:
            item = tarfile.TarInfo("quake4-runtime/src/main/assets/baseoq4/pak0.pk4")
            payload = b"fixture"
            item.size = len(payload)
            if archive_format == tarfile.PAX_FORMAT:
                item.pax_headers = {"comment": "must be stripped"}
            tar.addfile(item, io.BytesIO(payload))
            if with_link:
                link = tarfile.TarInfo("quake4-runtime/src/main/assets/baseoq4/pak-copy.pk4")
                link.type = tarfile.SYMTYPE
                link.linkname = "pak0.pk4"
                tar.addfile(link)

    def test_pax_is_repacked_to_plain_ustar(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, payload, output = root / "source.tar.gz", root / "payload", root / "fixed.tar.gz"
            self.make_source(source, tarfile.PAX_FORMAT)
            repacker.extract_source(source, payload)
            repacker.write_ustar(payload, output)
            self.assertGreater(repacker.verify_ustar(output), 0)
            with tarfile.open(output, "r:gz") as tar:
                self.assertTrue(all(not m.pax_headers and (m.isfile() or m.isdir()) for m in tar))

    def test_safe_internal_file_link_is_materialized(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, payload = root / "source.tar.gz", root / "payload"
            self.make_source(source, tarfile.GNU_FORMAT, with_link=True)
            repacker.extract_source(source, payload)
            target = payload / "quake4-runtime/src/main/assets/baseoq4/pak-copy.pk4"
            self.assertTrue(target.is_file())
            self.assertFalse(target.is_symlink())
            self.assertEqual(target.read_bytes(), b"fixture")

    def test_identical_duplicate_hardlink_is_ignored_only_when_target_hash_matches(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.tar.gz"
            regular = "quake4-runtime/src/main/assets/quake4/oagin-quake4-runtime.json"
            target = "quake4-runtime/src/main/assets/quake4/canonical-manifest.json"
            payload = b"same manifest bytes"
            with tarfile.open(source, "w:gz", format=tarfile.GNU_FORMAT) as tar:
                first = tarfile.TarInfo(target)
                first.size = len(payload)
                tar.addfile(first, io.BytesIO(payload))
                second = tarfile.TarInfo(regular)
                second.size = len(payload)
                tar.addfile(second, io.BytesIO(payload))
                duplicate = tarfile.TarInfo(regular)
                duplicate.type = tarfile.LNKTYPE
                duplicate.linkname = target
                tar.addfile(duplicate)
            payload_root = root / "payload"
            repacker.extract_source(source, payload_root)
            self.assertEqual((payload_root / regular).read_bytes(), payload)

    def test_different_duplicate_hardlink_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.tar.gz"
            regular = "quake4-runtime/src/main/assets/quake4/oagin-quake4-runtime.json"
            target = "quake4-runtime/src/main/assets/quake4/canonical-manifest.json"
            with tarfile.open(source, "w:gz", format=tarfile.GNU_FORMAT) as tar:
                first = tarfile.TarInfo(target)
                first.size = 3
                tar.addfile(first, io.BytesIO(b"one"))
                second = tarfile.TarInfo(regular)
                second.size = 3
                tar.addfile(second, io.BytesIO(b"two"))
                duplicate = tarfile.TarInfo(regular)
                duplicate.type = tarfile.LNKTYPE
                duplicate.linkname = target
                tar.addfile(duplicate)
            with self.assertRaisesRegex(ValueError, "non-identical"):
                repacker.extract_source(source, root / "payload")

    def test_path_traversal_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.tar.gz"
            with tarfile.open(source, "w:gz", format=tarfile.USTAR_FORMAT) as tar:
                item = tarfile.TarInfo("../outside.txt")
                item.size = 1
                tar.addfile(item, io.BytesIO(b"x"))
            with self.assertRaisesRegex(ValueError, "unsafe"):
                repacker.extract_source(source, root / "payload")

    def test_external_link_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.tar.gz"
            with tarfile.open(source, "w:gz", format=tarfile.USTAR_FORMAT) as tar:
                item = tarfile.TarInfo("quake4-runtime/src/main/assets/baseoq4/escape.pk4")
                item.type = tarfile.SYMTYPE
                item.linkname = "../../../../../../../../etc/passwd"
                tar.addfile(item)
            with self.assertRaisesRegex(ValueError, "escapes"):
                repacker.extract_source(source, root / "payload")


if __name__ == "__main__":
    unittest.main()
