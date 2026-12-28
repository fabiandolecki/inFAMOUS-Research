"""Synthetic format fixtures; no retail assets or emulator required."""

from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from inspect_game import parse_sfo


def fixture(kind=0x0204, payload=b"inFamous\0"):
    keys = b"TITLE\0"
    return (
        struct.pack("<4s4I", b"\0PSF", 0x101, 36, 42, 1)
        + struct.pack("<HHIII", 0, kind, len(payload), len(payload), 0)
        + keys + payload
    )


class MetadataTests(unittest.TestCase):
    def test_reads_title(self):
        self.assertEqual(parse_sfo(fixture()), {"TITLE": "inFamous"})

    def test_reads_integer(self):
        self.assertEqual(parse_sfo(fixture(0x0404, struct.pack("<I", 42))), {"TITLE": 42})

    def test_rejects_truncated_header(self):
        with self.assertRaises(ValueError):
            parse_sfo(b"\0PSF")

    def test_rejects_value_outside_file(self):
        with self.assertRaises(ValueError):
            parse_sfo(fixture()[:-1])

    def test_rejects_overlapping_index_and_key_table(self):
        damaged = bytearray(fixture())
        struct.pack_into("<I", damaged, 8, 20)
        with self.assertRaises(ValueError):
            parse_sfo(damaged)

    def test_rejects_unterminated_key(self):
        damaged = bytearray(fixture())
        damaged[41] = ord("X")
        with self.assertRaises(ValueError):
            parse_sfo(damaged)


if __name__ == "__main__":
    unittest.main()
