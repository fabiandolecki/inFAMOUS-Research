from pathlib import Path
import struct
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from rsx_capture_index import Reader, index_capture


def fixture(reference=12):
    # Empty tile map; one memory block; one payload; empty display map;
    # one replay command; a deliberately undecoded register-state tail.
    return (b'RRC\0\x06\0\0\0\x01\0\0\0' + b'\0' + b'\x01' +
            struct.pack('<IIQQ', 0x1000, 1, 10, 12) + b'\x01\x04ABCD' +
            struct.pack('<Q', 10) + b'\0\x01' + struct.pack('<II', 0x41808, 0) +
            b'\x01' + struct.pack('<QQQ', reference, 0, 0) + b'\0'*16)


class CaptureIndexTests(unittest.TestCase):
    def test_links_payload_block_and_command(self):
        result = index_capture(fixture())
        self.assertEqual(result['memory_blocks'][12]['data_state'], 10)
        self.assertEqual(result['payloads'][10]['bytes'], 4)
        self.assertEqual(result['commands'][0]['memory_refs'], [12])
        self.assertEqual(result['register_tail_bytes'], 16)

    def test_rejects_unknown_memory_reference(self):
        with self.assertRaisesRegex(ValueError, 'unknown memory'):
            index_capture(fixture(reference=99))

    def test_rejects_other_version(self):
        raw = bytearray(fixture()); raw[4] = 5
        with self.assertRaises(ValueError):
            index_capture(raw)

    def test_rejects_truncation(self):
        with self.assertRaises(ValueError):
            index_capture(fixture()[:30])

    def test_variable_length_boundaries(self):
        self.assertEqual(Reader(b'\xff\x7f').vle(), 16383)
        with self.assertRaises(ValueError):
            Reader(b'\xff'*5).vle()


if __name__ == '__main__':
    unittest.main()
