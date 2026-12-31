"""TDD: Tier B transitions — bitmap allocation/deallocation and hard links.

Written before tools/bitmap_ops.py and tools/link_ops.py exist: these tests
fail first and pass only once the operations are implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import bitmap_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    bitmap_ops = None

try:
    import link_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    link_ops = None


class BitmapTransitions(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(bitmap_ops, "tools/bitmap_ops.py must exist")

    def _bitmap(self, clusters: int) -> bytes:
        return bytes((clusters + 7) // 8)

    def test_allocate_returns_first_free_clusters_and_marks_them(self) -> None:
        data = self._bitmap(16)
        allocated, after = bitmap_ops.allocate(data, 16, 3)
        self.assertEqual(allocated, [0, 1, 2])
        self.assertEqual(after[0], 0b00000111)
        again, after2 = bitmap_ops.allocate(after, 16, 2)
        self.assertEqual(again, [3, 4])
        self.assertEqual(after2[0], 0b00011111)

    def test_deallocate_frees_the_clusters_for_reallocation(self) -> None:
        data = self._bitmap(16)
        _, used = bitmap_ops.allocate(data, 16, 5)
        freed = bitmap_ops.deallocate(used, 16, [1, 4])
        self.assertEqual(freed[0], 0b00001101)
        again, _ = bitmap_ops.allocate(freed, 16, 2)
        self.assertEqual(again, [1, 4])

    def test_allocate_raises_when_the_bitmap_is_full(self) -> None:
        data = self._bitmap(8)
        used = bitmap_ops.allocate(data, 8, 8)[1]
        with self.assertRaises(bitmap_ops.NoSpaceError):
            bitmap_ops.allocate(used, 8, 1)

    def test_deallocate_rejects_a_cluster_that_is_already_free(self) -> None:
        data = self._bitmap(8)
        with self.assertRaises(bitmap_ops.BitmapError):
            bitmap_ops.deallocate(data, 8, [0])

    def test_deallocate_rejects_an_out_of_range_cluster(self) -> None:
        data = self._bitmap(8)
        used = bitmap_ops.allocate(data, 8, 1)[1]
        with self.assertRaises(bitmap_ops.BitmapError):
            bitmap_ops.deallocate(used, 8, [8])

    def test_allocate_rejects_a_cluster_count_that_does_not_fit_the_data(self) -> None:
        with self.assertRaises(bitmap_ops.BitmapError):
            bitmap_ops.allocate(b"\x00", 64, 1)

    def test_free_clusters_ignores_trailing_padding_bits(self) -> None:
        data = self._bitmap(10)
        self.assertEqual(bitmap_ops.free_clusters(data, 10), 10)
        _, used = bitmap_ops.allocate(data, 10, 10)
        self.assertEqual(bitmap_ops.free_clusters(used, 10), 0)


class HardLinkTransitions(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(link_ops, "tools/link_ops.py must exist")

    def _record(self, count: int) -> bytes:
        return link_ops.set_link_count(bytes(48), count)

    def test_add_link_increments_the_hard_link_count(self) -> None:
        record = self._record(1)
        updated = link_ops.add_link(record)
        self.assertEqual(link_ops.link_count(updated), 2)

    def test_remove_link_decrements_and_reports_the_last_link(self) -> None:
        record = self._record(1)
        updated, last = link_ops.remove_link(record)
        self.assertEqual(link_ops.link_count(updated), 0)
        self.assertTrue(last)

    def test_remove_link_on_a_multi_link_record_is_not_last(self) -> None:
        record = self._record(3)
        updated, last = link_ops.remove_link(record)
        self.assertEqual(link_ops.link_count(updated), 2)
        self.assertFalse(last)

    def test_remove_link_rejects_a_record_without_links(self) -> None:
        with self.assertRaises(link_ops.LinkError):
            link_ops.remove_link(self._record(0))

    def test_add_link_rejects_a_record_that_is_not_an_in_use_record(self) -> None:
        with self.assertRaises(link_ops.LinkError):
            link_ops.add_link(self._record(0))

    def test_link_count_round_trips_through_the_header_offset(self) -> None:
        record = self._record(0x1234)
        self.assertEqual(link_ops.link_count(record), 0x1234)
        self.assertEqual(record[48 - 30 : 48 - 28], (0x1234).to_bytes(2, "big"))


if __name__ == "__main__":
    unittest.main()
