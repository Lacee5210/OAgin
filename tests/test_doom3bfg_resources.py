from __future__ import annotations

import io
import struct
import unittest

from tools.doom3bfg_resources import (
    HEADER_SIZE,
    MAX_RESOURCE_ENTRIES,
    RESOURCE_FILE_MAGIC,
    ResourceFormatError,
    inspect_resource_stream,
)


def make_container(entries: list[tuple[str | bytes, bytes]]) -> bytearray:
    output = bytearray(b"\x00" * HEADER_SIZE)
    records: list[tuple[bytes, int, int]] = []
    for path, payload in entries:
        encoded = path.encode("utf-8") if isinstance(path, str) else path
        offset = len(output)
        output.extend(payload)
        records.append((encoded, offset, len(payload)))

    table = bytearray(struct.pack(">i", len(records)))
    for path, offset, length in records:
        # idFile::ReadString stores the string length through little-endian ReadInt.
        table.extend(struct.pack("<i", len(path)))
        table.extend(path)
        # idResourceCacheEntry::Read stores the data offset and length big-endian.
        table.extend(struct.pack(">ii", offset, length))

    table_offset = len(output)
    output.extend(table)
    output[:HEADER_SIZE] = struct.pack(
        ">Iii", RESOURCE_FILE_MAGIC, table_offset, len(table)
    )
    return output


class Doom3BfgResourceTests(unittest.TestCase):
    def inspect(self, data: bytes):
        return inspect_resource_stream(io.BytesIO(data), len(data))

    def test_valid_container_parses_big_endian_header_and_mixed_endian_records(self):
        data = make_container([
            ("materials\\base.mtr", b"mat"),
            ("sound/weapon.wav", b"sound-data"),
        ])
        result = self.inspect(data)
        self.assertEqual(len(result.entries), 2)
        self.assertEqual(result.entries[0].path, "materials/base.mtr")
        self.assertEqual(result.entries[1].path, "sound/weapon.wav")
        self.assertEqual(result.entries[0].length, 3)

    def test_bad_magic_is_rejected(self):
        data = make_container([("a.txt", b"a")])
        struct.pack_into(">I", data, 0, 0x50414B00)
        with self.assertRaisesRegex(ResourceFormatError, "wrong BFG resource magic"):
            self.inspect(data)

    def test_table_outside_file_is_rejected(self):
        data = make_container([("a.txt", b"a")])
        struct.pack_into(">i", data, 4, len(data) + 10)
        with self.assertRaisesRegex(ResourceFormatError, "directory extends past"):
            self.inspect(data)

    def test_truncated_table_is_rejected(self):
        data = make_container([("a.txt", b"a")])
        table_offset = struct.unpack_from(">i", data, 4)[0]
        struct.pack_into(">i", data, 8, 4)
        struct.pack_into(">i", data, table_offset, 1)
        with self.assertRaisesRegex(ResourceFormatError, "truncated string-length"):
            self.inspect(data)

    def test_negative_entry_count_is_rejected(self):
        data = make_container([])
        table_offset = struct.unpack_from(">i", data, 4)[0]
        struct.pack_into(">i", data, table_offset, -1)
        with self.assertRaisesRegex(ResourceFormatError, "negative entry count"):
            self.inspect(data)

    def test_excessive_entry_count_is_rejected_before_iteration(self):
        data = make_container([])
        table_offset = struct.unpack_from(">i", data, 4)[0]
        struct.pack_into(">i", data, table_offset, MAX_RESOURCE_ENTRIES + 1)
        with self.assertRaisesRegex(ResourceFormatError, "exceeds safety limit"):
            self.inspect(data)

    def test_internal_resource_keys_are_not_treated_as_os_paths(self):
        data = make_container([
            ("../escape.cfg", b"traversal-looking"),
            ("/root/file.cfg", b"absolute-looking"),
            ("C:\\Windows\\system.cfg", b"drive-looking"),
            ("foo//./bar", b"dot-and-empty-components"),
        ])
        result = self.inspect(data)
        self.assertEqual(
            [entry.path for entry in result.entries],
            [
                "../escape.cfg",
                "/root/file.cfg",
                "c:/windows/system.cfg",
                "foo//./bar",
            ],
        )

    def test_empty_and_non_utf8_resource_keys_are_preserved(self):
        data = make_container([
            ("", b"empty-key"),
            (b"\xffBAD", b"raw-byte-key"),
        ])
        result = self.inspect(data)
        self.assertEqual([entry.path for entry in result.entries], ["", "ÿbad"])

    def test_exact_duplicate_resource_paths_are_preserved(self):
        data = make_container([
            ("newfonts/microgrammadbolext/48.dat", b"first"),
            ("newfonts/microgrammadbolext/48.dat", b"second"),
        ])
        result = self.inspect(data)
        self.assertEqual(len(result.entries), 2)
        self.assertEqual(
            [entry.path for entry in result.entries],
            [
                "newfonts/microgrammadbolext/48.dat",
                "newfonts/microgrammadbolext/48.dat",
            ],
        )
        self.assertNotEqual(result.entries[0].offset, result.entries[1].offset)

    def test_case_fold_equivalent_resource_paths_are_preserved(self):
        data = make_container([
            ("Materials/Base.mtr", b"first"),
            ("materials/base.mtr", b"second"),
        ])
        result = self.inspect(data)
        self.assertEqual(len(result.entries), 2)
        self.assertEqual(
            [entry.path for entry in result.entries],
            ["materials/base.mtr", "materials/base.mtr"],
        )
        self.assertNotEqual(result.entries[0].offset, result.entries[1].offset)

    def test_resource_payload_past_file_is_rejected(self):
        data = make_container([("a.txt", b"a")])
        table_offset = struct.unpack_from(">i", data, 4)[0]
        path_len = struct.unpack_from("<i", data, table_offset + 4)[0]
        record_offset_field = table_offset + 4 + 4 + path_len
        struct.pack_into(">i", data, record_offset_field, len(data) + 1)
        with self.assertRaisesRegex(ResourceFormatError, "extends past end of file"):
            self.inspect(data)

    def test_resource_payload_overlapping_table_is_rejected(self):
        data = make_container([("a.txt", b"a")])
        table_offset = struct.unpack_from(">i", data, 4)[0]
        path_len = struct.unpack_from("<i", data, table_offset + 4)[0]
        record_offset_field = table_offset + 4 + 4 + path_len
        struct.pack_into(">i", data, record_offset_field, table_offset)
        with self.assertRaisesRegex(ResourceFormatError, "overlaps the directory table"):
            self.inspect(data)

    def test_file_symlink_is_rejected(self):
        import os
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / "target.resources"
            target.write_bytes(make_container([]))
            link = root / "link.resources"
            try:
                os.symlink(target, link)
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation is not supported on this host")
            with self.assertRaisesRegex(ResourceFormatError, "symbolic links are not allowed"):
                from tools.doom3bfg_resources import inspect_resource_file
                inspect_resource_file(link)

    def test_empty_resource_directory_is_structurally_valid(self):
        data = make_container([])
        result = self.inspect(data)
        self.assertEqual(result.entries, ())
        self.assertEqual(result.trailing_table_bytes, 0)


if __name__ == "__main__":
    unittest.main()
