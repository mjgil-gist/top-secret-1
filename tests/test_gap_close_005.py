"""TDD: close the declared c-reparse-points gap.

Gap: target resolution walking a generated chain fixture. A reparse chain is a
sequence of fixed 16-byte reparse records. Each record carries a NUL-padded
ASCII target; a target made only of digits names the next record of the chain,
any other target is the terminal target text. Resolution starts at record 0,
follows the index targets, rejects an out-of-range index, a cycle, a chain
that exceeds the hop limit, and ends (returning None) when it reaches a mount
point record.

Written before the chain walker and the chain fixture exist: these tests fail
first and pass only once implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import reparse_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    reparse_ops = None

import fixture_ops  # noqa: E402

TAG_SYMLINK = 2684354572
TAG_MOUNT_POINT = 2684354563
RECORD_SIZE = 16


def record(target: bytes, tag: int = TAG_SYMLINK) -> bytes:
    padded = target + b"\x00" * (8 - len(target))
    assert len(padded) == 8
    header = tag.to_bytes(4, "big") + (8).to_bytes(2, "big") + b"\x00\x00"
    return header + padded


def chain(*targets: bytes, tag: int = TAG_SYMLINK) -> bytes:
    return b"".join(record(t, tag) for t in targets)


class ReparseChainWalk(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(reparse_ops, "tools/reparse_ops.py must exist")
        if not hasattr(reparse_ops, "resolve_chain"):
            self.fail("reparse_ops.resolve_chain must exist")

    def test_the_generated_fixture_resolves_to_its_terminal_target(self) -> None:
        image = fixture_ops.generate(ROOT, "rprchain-001")
        self.assertEqual(len(image), 512)
        self.assertEqual(reparse_ops.resolve_chain(image), b"final")

    def test_a_two_link_chain_resolves_through_every_record(self) -> None:
        image = chain(b"1", b"2", b"end") + b"\x00" * 16
        self.assertEqual(reparse_ops.resolve_chain(image), b"end")

    def test_the_hops_taken_are_reported(self) -> None:
        image = chain(b"1", b"2", b"end") + b"\x00" * 16
        self.assertEqual(reparse_ops.hops(image), 3)

    def test_an_out_of_range_target_is_rejected(self) -> None:
        image = chain(b"9") + b"\x00" * (RECORD_SIZE * 3)
        with self.assertRaises(reparse_ops.ReparseError):
            reparse_ops.resolve_chain(image)

    def test_a_cycle_is_rejected(self) -> None:
        image = chain(b"1", b"0") + b"\x00" * (RECORD_SIZE * 2)
        with self.assertRaises(reparse_ops.ReparseError) as caught:
            reparse_ops.resolve_chain(image)
        self.assertIn("cycle", str(caught.exception))

    def test_a_chain_longer_than_the_hop_limit_is_rejected(self) -> None:
        image = chain(*[str(i + 1).encode() for i in range(6)] + [b"end"])
        with self.assertRaises(reparse_ops.ReparseError) as caught:
            reparse_ops.resolve_chain(image, max_hops=4)
        self.assertIn("hop limit", str(caught.exception))

    def test_a_mount_point_record_ends_the_walk_with_no_target(self) -> None:
        image = chain(b"1") + record(b"\x00" * 0, tag=TAG_MOUNT_POINT) + b"\x00" * 16
        self.assertIsNone(reparse_ops.resolve_chain(image))

    def test_an_empty_image_is_rejected(self) -> None:
        with self.assertRaises(reparse_ops.ReparseError):
            reparse_ops.resolve_chain(b"")

    def test_a_record_whose_header_does_not_use_the_chain_record_width_is_rejected(self) -> None:
        short = b"\x00" * 8
        with self.assertRaises(reparse_ops.ReparseError):
            reparse_ops.resolve_chain(chain(b"1", b"end") + short)


if __name__ == "__main__":
    unittest.main()
