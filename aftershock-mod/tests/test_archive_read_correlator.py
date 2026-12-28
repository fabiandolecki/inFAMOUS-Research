from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from archive_read_correlator import overlaps


class ReadIntervalTests(unittest.TestCase):
    def test_half_open_boundaries(self):
        self.assertFalse(overlaps(0, 10, 10, 20))
        self.assertFalse(overlaps(20, 3, 10, 20))
        self.assertTrue(overlaps(9, 2, 10, 20))
        self.assertTrue(overlaps(10, 10, 10, 20))

    def test_invalid_intervals(self):
        for values in [(-1, 10, 0, 5), (0, 0, 0, 5), (0, 1, 5, 4)]:
            with self.assertRaises(ValueError):
                overlaps(*values)


if __name__ == '__main__':
    unittest.main()
