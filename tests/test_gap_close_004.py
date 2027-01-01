"""TDD: close the declared c-dedup gap.

Gap: the chunk store is backed by the pinned dedup fixture rather than by
synthetic records. A fixture-backed store loads the pinned DEDUP_CHUNK_RECORD
image (chunk_offset, chunk_length, hash_algorithm, hash_prefix) and serves
lookups against it: a chunk matches only when its digest prefix equals the
recorded prefix under the recorded algorithm, and the stored record is the
pinned image itself.

Written before the fixture-backed store exists: these tests fail first and
pass only once implemented.
"""

from __future__ import annotations

import hashlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import dedup_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    dedup_ops = None

import fixture_ops  # noqa: E402

MANIFEST = ROOT / "corpus" / "manifests" / "ded-001.json"


def pinned_record() -> bytes:
    return fixture_ops.generate(ROOT, "ded-001")


class FixtureBackedChunkStore(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(dedup_ops, "tools/dedup_ops.py must exist")
        if not hasattr(dedup_ops, "FixtureChunkStore"):
            self.fail("dedup_ops.FixtureChunkStore must exist")
        self.record = pinned_record()
        self.store = dedup_ops.FixtureChunkStore(self.record)

    def test_the_store_serves_the_pinned_record_fields(self) -> None:
        self.assertEqual(self.store.chunk_offset, 0)
        self.assertEqual(self.store.chunk_length, 4096)
        self.assertEqual(self.store.hash_algorithm, 0)

    def test_the_stored_record_is_the_pinned_image(self) -> None:
        self.assertEqual(self.store.record, self.record)

    def test_a_chunk_matching_the_recorded_prefix_is_served(self) -> None:
        chunk = b"\x00" * 4096
        prefix = hashlib.sha256(chunk).digest()[:8]
        record = bytearray(self.record)
        record[16:24] = prefix
        store = dedup_ops.FixtureChunkStore(bytes(record))
        self.assertTrue(store.serves(chunk))
        self.assertEqual(store.lookup(chunk), bytes(record))

    def test_a_chunk_that_does_not_match_the_recorded_prefix_is_not_served(self) -> None:
        chunk = b"\x00" * 4096
        record = bytearray(self.record)
        record[16:24] = b"\x01" * 8
        store = dedup_ops.FixtureChunkStore(bytes(record))
        self.assertFalse(store.serves(chunk))
        self.assertIsNone(store.lookup(chunk))

    def test_a_chunk_of_the_recorded_length_other_than_the_record_length_is_rejected(self) -> None:
        chunk = b"\x00" * 4096
        prefix = hashlib.sha256(chunk).digest()[:8]
        record = bytearray(self.record)
        record[16:24] = prefix
        store = dedup_ops.FixtureChunkStore(bytes(record))
        self.assertFalse(store.serves(b"\x00" * 512))

    def test_the_manifest_chunk_length_agrees_with_the_store(self) -> None:
        import json

        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        self.assertEqual(self.store.chunk_length,
                         int(manifest["parameters"]["chunk_length"]))
        self.assertEqual(self.store.hash_algorithm,
                         int(manifest["parameters"]["hash_algorithm"]))

    def test_a_short_record_is_rejected(self) -> None:
        with self.assertRaises(dedup_ops.DedupError):
            dedup_ops.FixtureChunkStore(self.record[:16])

    def test_an_unknown_algorithm_record_is_rejected_at_load(self) -> None:
        record = bytearray(self.record)
        record[12:16] = (99).to_bytes(4, "big")
        with self.assertRaises(dedup_ops.DedupError):
            dedup_ops.FixtureChunkStore(bytes(record))


if __name__ == "__main__":
    unittest.main()
