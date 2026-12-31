"""TDD: Tier B transitions — index insertion/split and attribute extension.

Written before tools/index_ops.py and tools/attr_ops.py exist: these tests
fail first and pass only once the operations are implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import index_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    index_ops = None

try:
    import attr_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    attr_ops = None

ENTRY_SIZE = 16


def entry(ref: int) -> bytes:
    """Build a 16-byte INDEX_ENTRY with the given file reference."""
    return ref.to_bytes(8, "big") + (0x20).to_bytes(2, "big") + b"\x00" * 6


def refs(node: bytes) -> list[int]:
    return [int.from_bytes(node[i : i + 8], "big")
            for i in range(0, len(node), ENTRY_SIZE)]


class IndexTransitions(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(index_ops, "tools/index_ops.py must exist")

    def test_insert_keeps_entries_sorted_by_file_reference(self) -> None:
        node = entry(10) + entry(30)
        updated = index_ops.insert(node, entry(20))
        self.assertEqual(refs(updated), [10, 20, 30])

    def test_insert_rejects_a_duplicate_file_reference(self) -> None:
        node = entry(10) + entry(30)
        with self.assertRaises(index_ops.DuplicateKeyError):
            index_ops.insert(node, entry(20 - 10))

    def test_insert_raises_when_the_node_is_full(self) -> None:
        node = entry(10) + entry(20)
        with self.assertRaises(index_ops.IndexFullError):
            index_ops.insert(node, entry(30), capacity=2)

    def test_split_returns_two_halves_and_the_median_separator(self) -> None:
        node = entry(10) + entry(20) + entry(30) + entry(40) + entry(50)
        left, separator, right = index_ops.split(node)
        self.assertEqual(refs(left), [10, 20])
        self.assertEqual(int.from_bytes(separator[:8], "big"), 30)
        self.assertEqual(refs(right), [40, 50])

    def test_split_keeps_the_last_entry_of_the_left_half_flagged(self) -> None:
        node = entry(10) + entry(20) + entry(30)
        left, separator, right = index_ops.split(node)
        self.assertEqual(refs(left), [10])
        self.assertEqual(refs(right), [30])
        self.assertEqual(len(separator), ENTRY_SIZE)

    def test_insert_then_split_round_trips_all_keys(self) -> None:
        node = entry(1) + entry(3) + entry(5)
        grown = index_ops.insert(node, entry(4))
        left, separator, right = index_ops.split(grown)
        keys = refs(left) + [int.from_bytes(separator[:8], "big")] + refs(right)
        self.assertEqual(keys, [1, 3, 4, 5])


class AttributeExtensionTransitions(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(attr_ops, "tools/attr_ops.py must exist")

    def _record(self, value: bytes, *, non_resident: int = 0,
                record_length: int = 64, value_offset: int = 24) -> bytes:
        buf = bytearray(record_length)
        buf[4:8] = record_length.to_bytes(4, "big")
        buf[8] = non_resident
        buf[16:20] = len(value).to_bytes(4, "big")
        buf[20:22] = value_offset.to_bytes(2, "big")
        buf[value_offset : value_offset + len(value)] = value
        return bytes(buf)

    def test_append_grows_the_value_length_and_writes_the_bytes(self) -> None:
        record = self._record(b"\xAA" * 4)
        updated = attr_ops.append_value(record, b"\xBB" * 4)
        self.assertEqual(int.from_bytes(updated[16:20], "big"), 8)
        self.assertEqual(updated[28:32], b"\xBB" * 4)
        self.assertEqual(attr_ops.value(updated), b"\xAA" * 4 + b"\xBB" * 4)

    def test_append_past_the_record_length_is_rejected(self) -> None:
        record = self._record(b"\xAA" * 4, record_length=32)
        with self.assertRaises(attr_ops.AttributeError_):
            attr_ops.append_value(record, b"\xBB" * 16)

    def test_append_to_a_non_resident_attribute_is_rejected(self) -> None:
        record = self._record(b"\xAA" * 4, non_resident=1)
        with self.assertRaises(attr_ops.AttributeError_):
            attr_ops.append_value(record, b"\xBB")

    def test_value_reads_the_declared_slice(self) -> None:
        record = self._record(b"hello")
        self.assertEqual(attr_ops.value(record), b"hello")

    def test_append_keeps_the_record_length_unchanged(self) -> None:
        record = self._record(b"\x01" * 4)
        updated = attr_ops.append_value(record, b"\x02" * 2)
        self.assertEqual(updated[4:8], record[4:8])


if __name__ == "__main__":
    unittest.main()
