#!/usr/bin/env python3
"""Checks for edit boundaries, independent pictures and the local 16K measurements."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))

from detail_16k import select, suspect
from refine_16k import idr, validate_ranges

try:
    import compare_detail as compare
    import numpy as np
except ModuleNotFoundError as exc:
    if exc.name != 'numpy':
        raise
    compare = None


class Boundaries(unittest.TestCase):
    def setUp(self):
        self.packets = [
            dict(pts=1001*pts, flags=('K__' if i % 7 == 0 else '___'))
            for i, pts in enumerate([0, 3, 2, 1, 6, 5, 4, 7, 10, 9, 8, 13, 12, 11])
        ]

    def test_reorder_and_adjacent_replacements(self):
        self.assertEqual(select(self.packets, {'2': [], '8': []}), [[1, 7], [8, 14]])
        self.assertEqual(select(self.packets, {'6': []}), [[1, 7]])
        self.assertEqual(select(self.packets, {}), [])

    def test_no_open_picture_dependencies(self):
        for ranges in [[[2, 7]], [[0, 4]], [[7, 14], [1, 7]], [[2, 2]], [[0, 15]]]:
            with self.subTest(ranges=ranges), self.assertRaises(ValueError):
                validate_ranges(ranges, self.packets)

    def test_idr_requires_a_complete_independent_nal(self):
        def unit(kind):
            return b'\x00\x00\x00\x02'+bytes([kind << 1, 1])
        self.assertTrue(idr(unit(35)+unit(19)))
        self.assertTrue(idr(unit(20)))
        for data in [unit(21), unit(1), unit(19)[:-1], unit(20)+b'\0']:
            self.assertFalse(idr(data))
        with self.assertRaises(ValueError):
            idr(b'\x00\x00\x00\x01\x26')

    def test_review_thresholds_are_strict(self):
        row = dict(b4=13, b8=8, peak=37, over32=10)
        eight = dict(render_edges=600, supported_edges=550, largest_extra=6)
        sixteen = dict(render_edges=700, supported_edges=500, largest_extra=25)
        self.assertEqual(suspect(row, eight, sixteen), [])
        for field in row:
            with self.subTest(field=field):
                self.assertEqual(len(suspect({**row, field:row[field]+1}, eight, sixteen)), 1)
        self.assertEqual(len(suspect(row, eight, dict(sixteen, supported_edges=499, largest_extra=26))), 2)


@unittest.skipUnless(compare, 'Install NumPy for the grid measurements')
class Grids(unittest.TestCase):
    def test_dark_patch_and_bottom_rows(self):
        with patch.multiple(compare, H=12, W=16):
            a = np.full((12, 16), 160, np.uint8)
            b = a.copy()
            b[0:4, 8:12] = 20
            b[8:12, 4:8] = 0
            result = compare.stats(a, b)
            self.assertEqual((result['x'], result['y']), (4, 8))
            self.assertEqual((result['b4'], result['b8']), (160, 35))
            self.assertEqual(result['peak'], 160)
            self.assertEqual(result['over100'], 32)
            self.assertEqual(result['mean'], 25)
            self.assertEqual(result, compare.stats(b, a))
            self.assertEqual(compare.stats(a, a)['peak'], 0)


if __name__ == '__main__':
    unittest.main()
