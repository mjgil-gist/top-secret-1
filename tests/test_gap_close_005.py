"""TDD: close the declared c-version-matrix gap.

Gap: the version matrix declares a build table but has no per-build behaviour;
the matrix only carried (major, minor) rows. A build entry now names the
behaviour traits it has, and a lookup answers per build (build number),
falling back to the version row only when a build carries no trait table.

Behaviour traits are the abstract capability names the matrix already uses for
features; a build's traits are the features its declared version supports plus
the traits the build itself overrides. A build that is not declared in the
build table behaves as no build.

Written before the per-build behaviour table exists: these tests fail first
and pass only once implemented.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import version_matrix  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    version_matrix = None

MATRIX = ROOT / "schema" / "version_matrix.json"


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
