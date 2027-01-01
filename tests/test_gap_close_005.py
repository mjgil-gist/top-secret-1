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

import json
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
import version_matrix  # noqa: E402

MATRIX = ROOT / "schema" / "version_matrix.json"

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


class BuildBehaviourTable(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(version_matrix, "tools/version_matrix.py must exist")
        if not hasattr(version_matrix, "build_traits"):
            self.fail("version_matrix.build_traits must exist")
        self.matrix = json.loads(MATRIX.read_text(encoding="utf-8"))

    def test_the_matrix_declares_a_trait_list_for_every_build(self) -> None:
        for entry in self.matrix.get("builds", []):
            self.assertIn("traits", entry, entry.get("build"))
            self.assertIsInstance(entry["traits"], list, entry.get("build"))

    def test_every_build_trait_is_a_declared_version_feature(self) -> None:
        known = {f for v in self.matrix["versions"] for f in v.get("features", [])}
        for entry in self.matrix.get("builds", []):
            for trait in entry.get("traits", []):
                self.assertIn(trait, known, entry.get("build"))

    def test_a_declared_build_resolves_its_traits(self) -> None:
        traits = version_matrix.build_traits(ROOT, 1000)
        self.assertIn("usn_journal", traits)
        self.assertIn("dedup", traits)
        self.assertNotIn("header_geometry", traits)

    def test_an_undeclared_build_has_no_traits(self) -> None:
        self.assertEqual(version_matrix.build_traits(ROOT, 4242), ())

    def test_traits_are_a_subset_of_the_version_features_of_the_build(self) -> None:
        for entry in self.matrix.get("builds", []):
            version = version_matrix.build_version(ROOT, int(entry["build"]))
            self.assertIsNotNone(version, entry["build"])
            features = set(version_matrix.resolve(ROOT, version[0], version[1]))
            for trait in version_matrix.build_traits(ROOT, int(entry["build"])):
                self.assertIn(trait, features, entry["build"])

    def test_build_behaviour_answers_per_build(self) -> None:
        self.assertTrue(version_matrix.behaviour(ROOT, 1000, "usn_journal"))
        self.assertFalse(version_matrix.behaviour(ROOT, 1000, "header_geometry"))
        self.assertEqual(version_matrix.behaviour(ROOT, 4242, "usn_journal"), False)

    def test_build_behaviour_agrees_with_the_build_trait_table(self) -> None:
        for entry in self.matrix.get("builds", []):
            build = int(entry["build"])
            traits = set(version_matrix.build_traits(ROOT, build))
            for trait in traits:
                self.assertTrue(version_matrix.behaviour(ROOT, build, trait))

    def test_a_build_trait_is_checked_per_build_not_only_per_version(self) -> None:
        table = {int(e["build"]): set(e.get("traits", []))
                 for e in self.matrix.get("builds", [])}
        self.assertTrue(table)
        for build, traits in table.items():
            resolved = set(version_matrix.build_traits(ROOT, build))
            self.assertEqual(resolved, traits, build)


if __name__ == "__main__":
    unittest.main()
