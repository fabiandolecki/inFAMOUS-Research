import hashlib
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from resource_identification import raw_mesh, path_hash


class ResourceIdentificationTests(unittest.TestCase):
    def test_hash_retains_leading_slash_and_uppercases(self):
        self.assertEqual(path_hash('/A32.xpp'), hashlib.md5(b'/A32.XPP').hexdigest())
        self.assertNotEqual(path_hash('/A32.xpp'), path_hash('A32.xpp'))

    def mesh(self, split=True, bad_index=False):
        stride = 12 if split else 26
        raw = bytearray(3 * stride + 6)
        expected = [(1., 2., 3.), (4., 5., 6.), (7., 8., 9.)]
        for i, p in enumerate(expected):
            struct.pack_into('>3f', raw, i * stride, *p)
        struct.pack_into('>3H', raw, 3 * stride, 0, 1, 5 if bad_index else 2)
        section = SimpleNamespace(split_streams=split, position_offset=0, vertex_count=3,
                                  index_offset=3*stride, triangle_count=1)
        return bytes(raw), SimpleNamespace(data_offset=0), section, expected

    def test_raw_xyz_is_not_axis_swapped_or_joint_transformed(self):
        raw, parsed, section, expected = self.mesh()
        positions, indices = raw_mesh(raw, parsed, section)
        self.assertEqual(positions, expected)
        self.assertEqual(indices, (0, 1, 2))

    def test_interleaved_stride(self):
        raw, parsed, section, expected = self.mesh(False)
        self.assertEqual(raw_mesh(raw, parsed, section)[0], expected)

    def test_rejects_out_of_range_index(self):
        raw, parsed, section, _ = self.mesh(bad_index=True)
        with self.assertRaises(ValueError):
            raw_mesh(raw, parsed, section)

    def test_rejects_truncated_data(self):
        raw, parsed, section, _ = self.mesh()
        with self.assertRaises(struct.error):
            raw_mesh(raw[:-1], parsed, section)


if __name__ == '__main__':
    unittest.main()
