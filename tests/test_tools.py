"""Self-checks for the validation toolchain (positive and negative cases).

Negative cases run each gate against a temporary copy of the repository with a
deliberate defect, so a gate that silently stops working fails here.
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import check_provenance  # noqa: E402
import check_header_invariants  # noqa: E402
import check_index_invariants  # noqa: E402
import check_record_invariants  # noqa: E402
import check_registry  # noqa: E402
import check_run_invariants  # noqa: E402
import dashboard  # noqa: E402
import idl  # noqa: E402
import sanitize  # noqa: E402
import verify_corpus  # noqa: E402
import check_volume_invariants  # noqa: E402
import check_mft_invariants  # noqa: E402
import check_log_invariants  # noqa: E402
import check_sys_invariants  # noqa: E402
import acceptance  # noqa: E402

COPY_DIRS = ("schema", "invariants", "corpus", "tools", "reports", "transitions", "claims",
             "tests", "docs")


class Workspace:
    """Temporary copy of the repository surface under test."""

    def __init__(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "repo"
        for name in COPY_DIRS:
            shutil.copytree(ROOT / name, self.root / name)

    def close(self) -> None:
        self._tmp.cleanup()

    def edit(self, rel: str, old: str, new: str) -> None:
        path = self.root / rel
        text = path.read_text(encoding="utf-8")
        self.assert_in(old, text)
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    @staticmethod
    def assert_in(needle: str, haystack: str) -> None:
        if needle not in haystack:
            raise AssertionError(f"pattern not found for test setup: {needle!r}")

    def write(self, rel: str, text: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


class RepoGates(unittest.TestCase):
    def test_provenance_passes_on_repository(self) -> None:
        self.assertEqual(check_provenance.check(ROOT), [])

    def test_registry_passes_on_repository(self) -> None:
        self.assertEqual(check_registry.check(ROOT), [])

    def test_sanitize_passes_on_repository(self) -> None:
        self.assertEqual(sanitize.check(ROOT), [])

    def test_corpus_passes_on_repository(self) -> None:
        self.assertEqual(verify_corpus.check(ROOT), [])

    def test_dashboard_matches_baseline_on_repository(self) -> None:
        baseline = json.loads((ROOT / dashboard.BASELINE_REL).read_text(encoding="utf-8"))
        self.assertEqual(dashboard.regressions(dashboard.compute(ROOT), baseline), [])

    def test_header_invariants_pass_on_repository(self) -> None:
        self.assertEqual(check_header_invariants.main(["--root", str(ROOT)]), 0)

    def test_index_invariants_pass_on_repository(self) -> None:
        self.assertEqual(check_index_invariants.main(["--root", str(ROOT)]), 0)

    def test_run_invariants_pass_on_repository(self) -> None:
        self.assertEqual(check_run_invariants.main(["--root", str(ROOT)]), 0)

    def test_record_invariants_pass_on_repository(self) -> None:
        self.assertEqual(check_record_invariants.main(["--root", str(ROOT)]), 0)

    def test_volume_invariants_pass_on_repository(self) -> None:
        self.assertEqual(check_volume_invariants.main(["--root", str(ROOT)]), 0)

    def test_mft_invariants_pass_on_repository(self) -> None:
        self.assertEqual(check_mft_invariants.main(["--root", str(ROOT)]), 0)

    def test_log_invariants_pass_on_repository(self) -> None:
        self.assertEqual(check_log_invariants.main(["--root", str(ROOT)]), 0)

    def test_sys_invariants_pass_on_repository(self) -> None:
        self.assertEqual(check_sys_invariants.main(["--root", str(ROOT)]), 0)

    def test_acceptance_passes_on_repository(self) -> None:
        results = acceptance.run(ROOT)
        self.assertTrue(results)
        failed = [r["gate"] for r in results if not r["ok"]]
        self.assertEqual(failed, [])

    def test_dashboard_grades_ratios_not_absolute_unknowns(self) -> None:
        metrics = dashboard.compute(ROOT)
        self.assertGreater(metrics["schema"]["known_ratio"], 0)
        self.assertEqual(metrics["transitions"]["covered_ratio"], 1.0)
        self.assertEqual(metrics["invariants"]["implemented_ratio"], 1.0)

    def test_dashboard_main_exits_zero(self) -> None:
        self.assertEqual(dashboard.main(["--root", str(ROOT)]), 0)


class ProvenanceNegatives(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.addCleanup(self.ws.close)

    def test_rejects_unknown_tag(self) -> None:
        self.ws.edit("schema/format.idl", "; DOC  fixed signature", "; TRUSTME")
        findings = check_provenance.check(self.ws.root)
        self.assertTrue(any("invalid provenance tag" in f for f in findings), findings)

    def test_rejects_unregistered_unk_reference(self) -> None:
        self.ws.edit("schema/format.idl", "; DOC  fixed signature", "; UNK-9999")
        findings = check_provenance.check(self.ws.root)
        self.assertTrue(any("UNK-9999" in f for f in findings), findings)

    def test_rejects_bad_registry_provenance(self) -> None:
        self.ws.edit("invariants/registry.tsv", "\tDOC", "\tMAYBE")
        findings = check_provenance.check(self.ws.root)
        self.assertTrue(any("registry.tsv" in f for f in findings), findings)


class RegistryNegatives(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.addCleanup(self.ws.close)

    def test_rejects_malformed_id(self) -> None:
        self.ws.edit("invariants/registry.tsv", "INV-HDR-001", "INV-HDR-1")
        findings = check_registry.check(self.ws.root)
        self.assertTrue(any("malformed invariant id" in f for f in findings), findings)

    def test_rejects_duplicate_id(self) -> None:
        self.ws.edit("invariants/registry.tsv", "INV-HDR-002", "INV-HDR-001")
        findings = check_registry.check(self.ws.root)
        self.assertTrue(any("duplicate invariant id" in f for f in findings), findings)

    def test_rejects_bad_tier(self) -> None:
        self.ws.edit("invariants/registry.tsv", "\tA\t", "\tZ\t")
        findings = check_registry.check(self.ws.root)
        self.assertTrue(any("tier must be" in f for f in findings), findings)

    def test_rejects_area_prefix_mismatch(self) -> None:
        self.ws.edit("invariants/registry.tsv", "INV-HDR-001\tHDR", "INV-HDR-001\tIDX")
        findings = check_registry.check(self.ws.root)
        self.assertTrue(any("does not match id prefix" in f for f in findings), findings)

    def test_rejects_fixture_from_wrong_area(self) -> None:
        self.ws.edit(
            "invariants/registry.tsv",
            "INV-HDR-001\tHDR\tA\theader signature matches expected marker\t"
            "tools/check_header_invariants.py\tcorpus/manifests/hdr-001.json",
            "INV-HDR-001\tHDR\tA\theader signature matches expected marker\t"
            "tools/check_header_invariants.py\tcorpus/manifests/run-001.json",
        )
        findings = check_registry.check(self.ws.root)
        self.assertTrue(any("belongs to area RUN" in f for f in findings), findings)

    def test_rejects_fixture_declaring_unknown_structure(self) -> None:
        self.ws.edit("corpus/manifests/hdr-001.json", '"structure": "HEADER"', '"structure": "GHOST"')
        findings = check_registry.check(self.ws.root)
        self.assertTrue(any("not declared in schema" in f for f in findings), findings)

    def test_rejects_check_tool_not_referencing_id(self) -> None:
        self.ws.edit(
            "invariants/registry.tsv",
            "INV-HDR-001\tHDR\tA\theader signature matches expected marker\t"
            "tools/check_header_invariants.py",
            "INV-HDR-001\tHDR\tA\theader signature matches expected marker\t"
            "tools/check_index_invariants.py",
        )
        findings = check_registry.check(self.ws.root)
        self.assertTrue(any("does not reference INV-HDR-001" in f for f in findings), findings)

    def test_rejects_missing_check_path(self) -> None:
        self.ws.edit(
            "invariants/registry.tsv",
            "INV-HDR-001\tHDR\tA\theader signature matches expected marker\ttools/check_header_invariants.py",
            "INV-HDR-001\tHDR\tA\theader signature matches expected marker\ttools/missing.py",
        )
        findings = check_registry.check(self.ws.root)
        self.assertTrue(any("check path does not exist" in f for f in findings), findings)

    def _add_unknown(self, unk: str, offset: str, size: str, note: str) -> None:
        path = self.ws.root / "invariants" / "unknowns.tsv"
        path.write_text(
            path.read_text(encoding="utf-8")
            + f"{unk}\tHEADER\t{offset}\t{size}\t{note}\n",
            encoding="utf-8",
        )
        self.ws.edit(
            "schema/format.idl",
            "0x00   [u8; 3]   entry       ; DOC  entry prefix marker",
            f"0x00   [u8; 3]   entry       ; {unk}",
        )

    def test_rejects_out_of_bounds_unknown(self) -> None:
        self._add_unknown("UNK-9001", "0x01FF", "4", "out of bounds probe")
        findings = check_registry.check(self.ws.root)
        self.assertTrue(any("exceeds struct" in f for f in findings), findings)

    def test_rejects_unreferenced_unknown(self) -> None:
        path = self.ws.root / "invariants" / "unknowns.tsv"
        path.write_text(
            path.read_text(encoding="utf-8")
            + "UNK-9002\tHEADER\t0x0010\t4\tunreferenced probe\n",
            encoding="utf-8",
        )
        findings = check_registry.check(self.ws.root)
        self.assertTrue(any("not referenced from schema" in f for f in findings), findings)

    def test_rejects_overlapping_unknowns(self) -> None:
        self._add_unknown("UNK-9003", "0x0000", "3", "first probe")
        path = self.ws.root / "invariants" / "unknowns.tsv"
        path.write_text(
            path.read_text(encoding="utf-8")
            + "UNK-9004\tHEADER\t0x0001\t2\toverlapping probe\n",
            encoding="utf-8",
        )
        findings = check_registry.check(self.ws.root)
        self.assertTrue(any("overlaps" in f for f in findings), findings)


class SanitizeNegatives(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.addCleanup(self.ws.close)

    def test_rejects_email(self) -> None:
        self.ws.write("docs/probe.md", "contact: someone" + "@" + "example.invalid\n")
        findings = sanitize.check(self.ws.root)
        self.assertTrue(any("email-address" in f for f in findings), findings)

    def test_finding_never_echoes_content(self) -> None:
        marker = "someone" + "@" + "example.invalid"
        self.ws.write("docs/probe.md", f"contact: {marker}\n")
        for finding in sanitize.check(self.ws.root):
            self.assertNotIn(marker, finding)

    def test_rejects_binary_file(self) -> None:
        (self.ws.root / "docs").mkdir(exist_ok=True)
        (self.ws.root / "docs" / "blob.dat").write_bytes(b"\x00\x01\x02")
        findings = sanitize.check(self.ws.root)
        self.assertTrue(any("binary-content" in f for f in findings), findings)

    def test_rejects_absolute_path(self) -> None:
        self.ws.write("docs/probe.md", "built under /" + "home/alice/project\n")
        findings = sanitize.check(self.ws.root)
        self.assertTrue(any("absolute-user-path" in f for f in findings), findings)


class CorpusNegatives(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.addCleanup(self.ws.close)

    def test_rejects_tampered_generator_hash(self) -> None:
        self.ws.edit(
            "corpus/manifests/hdr-001.json",
            '"sha256": "0f8f550b4f99786224ac476b6ee8c2ea9bbaa7d7e2eb7437e253b34cec5892e5"',
            '"sha256": "' + "0" * 64 + '"',
        )
        findings = verify_corpus.check(self.ws.root)
        self.assertTrue(any("generator hash mismatch" in f for f in findings), findings)

    def test_rejects_tampered_output_hash(self) -> None:
        path = self.ws.root / "corpus" / "manifests" / "hdr-001.json"
        text = path.read_text(encoding="utf-8")
        path.write_text(
            text.replace(
                "8f1d6fe2e4e2e6f4ed072f3f59fa1b9be504e0068c56640197b1556e81da87f8",
                "1" * 64,
            ),
            encoding="utf-8",
        )
        findings = verify_corpus.check(self.ws.root)
        self.assertTrue(any("output hash mismatch" in f for f in findings), findings)

    def test_rejects_published_output(self) -> None:
        self.ws.edit(
            "corpus/manifests/hdr-001.json", '"published": false', '"published": true'
        )
        findings = verify_corpus.check(self.ws.root)
        self.assertTrue(any("published=false" in f for f in findings), findings)


class DashboardNegatives(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.addCleanup(self.ws.close)

    def test_reports_regression_when_known_bytes_shrink(self) -> None:
        self.ws.edit("schema/format.idl", "0x48   u64        identity    ; DOC",
                     "0x48   u64        identity    ; UNK-9999")
        findings = dashboard.regressions(dashboard.compute(self.ws.root),
                                         json.loads((self.ws.root / dashboard.BASELINE_REL)
                                                    .read_text(encoding="utf-8")))
        self.assertTrue(any("schema.known_bytes" in f for f in findings), findings)

    def test_improvement_in_unknown_bytes_is_not_a_regression(self) -> None:
        self.ws.edit("schema/format.idl", "; INF", "; DOC")
        findings = dashboard.regressions(dashboard.compute(self.ws.root),
                                         json.loads((self.ws.root / dashboard.BASELINE_REL)
                                                    .read_text(encoding="utf-8")))
        self.assertEqual(findings, [])

    def test_missing_baseline_fails(self) -> None:
        (self.ws.root / dashboard.BASELINE_REL).unlink()
        self.assertEqual(dashboard.main(["--root", str(self.ws.root)]), 1)

    def test_override_forces_value_unknown(self) -> None:
        path = self.ws.root / "reports" / "overrides.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        before = dashboard.compute(self.ws.root)["value_sets"]["meaning_known"]
        data["unknown_values"] = ["HEADER.record_code=-1"]
        path.write_text(json.dumps(data), encoding="utf-8")
        after = dashboard.compute(self.ws.root)["value_sets"]["meaning_known"]
        self.assertEqual(after, before - 1)

    def test_transition_fixture_counts_coverage(self) -> None:
        (self.ws.root / "transitions" / "fixtures" / "t.json").write_text(
            json.dumps({"transitions": ["T-001"]}), encoding="utf-8")
        (self.ws.root / "schema" / "transitions.json").write_text(
            json.dumps({"transitions": [{"id": "T-001"}]}), encoding="utf-8")
        metrics = dashboard.compute(self.ws.root)
        self.assertEqual(metrics["transitions"]["covered"], 1)
        self.assertEqual(metrics["transitions"]["expected"], 1)

    def test_update_baseline_rewrites_file(self) -> None:
        self.assertEqual(dashboard.main(["--root", str(self.ws.root), "--update-baseline"]), 0)
        self.assertEqual(dashboard.main(["--root", str(self.ws.root)]), 0)


class HeaderInvariantNegatives(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.addCleanup(self.ws.close)

    def _view(self, data: bytes) -> "check_header_invariants.View":
        structs, errors = idl.load_schema(self.ws.root)
        self.assertEqual(errors, [])
        struct = next(s for s in structs if s.name == "HEADER")
        return check_header_invariants.View(struct, data)

    def _baseline_bytes(self) -> bytes:
        return check_header_invariants._reproduce(
            self.ws.root, self.ws.root / "corpus" / "manifests" / "hdr-001.json"
        )

    def test_marker_mismatch_is_reported(self) -> None:
        data = bytearray(self._baseline_bytes())
        data[0x03] ^= 0xFF
        findings = check_header_invariants.check_inv_hdr_001(self._view(bytes(data)))
        self.assertTrue(any("INV-HDR-001" in f for f in findings), findings)

    def test_non_power_of_two_unit_size_is_reported(self) -> None:
        data = bytearray(self._baseline_bytes())
        data[0x0B:0x0D] = (0x0C).to_bytes(2, "big")
        findings = check_header_invariants.check_inv_hdr_002(self._view(bytes(data)))
        self.assertTrue(any("power of two" in f for f in findings), findings)

    def test_unit_size_below_group_size_is_reported(self) -> None:
        data = bytearray(self._baseline_bytes())
        data[0x0B:0x0D] = (4).to_bytes(2, "big")
        data[0x0D] = 8
        findings = check_header_invariants.check_inv_hdr_002(self._view(bytes(data)))
        self.assertTrue(any("< group_size" in f for f in findings), findings)

    def test_cli_fails_on_corrupted_input(self) -> None:
        data = bytearray(self._baseline_bytes())
        data[0x03] ^= 0xFF
        probe = self.ws.root / "scratch-probe.bin"
        probe.write_bytes(bytes(data))
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            rc = check_header_invariants.main(
                ["--root", str(self.ws.root), "--input", str(probe), "--only", "INV-HDR-001"]
            )
        self.assertEqual(rc, 1)

    def test_registry_points_checks_at_existing_tools(self) -> None:
        rows = idl.load_registry(self.ws.root)
        for row in rows:
            self.assertNotEqual(row["check"], "pending", row["id"])
            self.assertTrue((self.ws.root / row["check"]).is_file(), row["check"])
            self.assertTrue((self.ws.root / row["fixture"]).is_file(), row["fixture"])


class IndexInvariantNegatives(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.addCleanup(self.ws.close)
        structs, errors = idl.load_schema(self.ws.root)
        self.assertEqual(errors, [])
        self.struct = next(s for s in structs if s.name == "IDX_ENTRY")

    def _bytes(self, **overrides) -> bytes:
        base = check_index_invariants._reproduce(
            self.ws.root, self.ws.root / "corpus" / "manifests" / "idx-001.json"
        )
        data = bytearray(base)
        for name, value in overrides.items():
            f = self.struct.field_named(name)
            data[f.offset : f.end] = value.to_bytes(f.size, "big",
                                                     signed=f.type_repr.startswith("i"))
        return bytes(data)

    def _view(self, data: bytes):
        from layout import View
        return View(self.struct, data, root=self.ws.root)

    def test_zero_length_is_reported(self) -> None:
        findings = check_index_invariants.check_inv_idx_001(self._view(self._bytes(length_units=0)))
        self.assertTrue(any("INV-IDX-001" in f for f in findings), findings)

    def test_unknown_flag_value_is_reported(self) -> None:
        findings = check_index_invariants.check_inv_idx_002(self._view(self._bytes(flags=4)))
        self.assertTrue(any("INV-IDX-002" in f for f in findings), findings)

    def test_declared_flag_value_passes(self) -> None:
        self.assertEqual(
            check_index_invariants.check_inv_idx_002(self._view(self._bytes(flags=0))), []
        )

    def test_range_overflow_is_reported(self) -> None:
        from layout import View
        view = View(self.struct, self._bytes(lcn_start=(1 << 64) - 1, length_units=2),
                    root=self.ws.root)
        view.unit_limit = 64
        findings = check_index_invariants.check_inv_idx_003(view)
        self.assertTrue(any("INV-IDX-003" in f for f in findings), findings)

    def test_unit_limit_is_enforced(self) -> None:
        from layout import View
        view = View(self.struct, self._bytes(lcn_start=100, length_units=8),
                    root=self.ws.root, unit_limit=64)
        self.assertTrue(check_index_invariants.check_inv_idx_003(view))

    def test_registry_covers_index_area(self) -> None:
        rows = idl.load_registry(self.ws.root)
        self.assertEqual(sorted(r["id"] for r in rows if r["area"] == "IDX"),
                         ["INV-IDX-001", "INV-IDX-002", "INV-IDX-003", "INV-IDX-004",
                          "INV-IDX-005", "INV-IDX-006", "INV-IDX-007", "INV-IDX-008",
                          "INV-IDX-009", "INV-IDX-010", "INV-IDX-011", "INV-IDX-012",
                          "INV-IDX-013"])


class RunInvariantNegatives(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.addCleanup(self.ws.close)
        structs, errors = idl.load_schema(self.ws.root)
        self.assertEqual(errors, [])
        self.struct = next(s for s in structs if s.name == "RUN_ENTRY")

    def _view(self, **overrides):
        from layout import View
        data = bytearray(check_run_invariants._reproduce(
            self.ws.root, self.ws.root / "corpus" / "manifests" / "run-001.json"
        ))
        for name, value in overrides.items():
            f = self.struct.field_named(name)
            data[f.offset : f.end] = value.to_bytes(f.size, "big",
                                                    signed=f.type_repr.startswith("i"))
        return View(self.struct, bytes(data), root=self.ws.root)

    def test_unknown_run_kind_is_reported(self) -> None:
        findings = check_run_invariants.check_inv_run_001(self._view(run_kind=9))
        self.assertTrue(any("INV-RUN-001" in f for f in findings), findings)

    def test_zero_run_length_is_reported(self) -> None:
        findings = check_run_invariants.check_inv_run_002(self._view(run_length=0))
        self.assertTrue(any("INV-RUN-002" in f for f in findings), findings)

    def test_unknown_state_is_reported(self) -> None:
        findings = check_run_invariants.check_inv_run_003(self._view(state=7))
        self.assertTrue(any("INV-RUN-003" in f for f in findings), findings)

    def test_cluster_count_above_run_length_is_reported(self) -> None:
        findings = check_run_invariants.check_inv_run_004(self._view(run_length=4, cluster_count=5))
        self.assertTrue(any("INV-RUN-004" in f for f in findings), findings)

    def test_clean_fixture_passes_all_checks(self) -> None:
        results = check_run_invariants.run_all(self._view())
        self.assertTrue(all(v == [] for v in results.values()), results)

    def test_registry_covers_run_area(self) -> None:
        rows = idl.load_registry(self.ws.root)
        self.assertEqual(sorted(r["id"] for r in rows if r["area"] == "RUN"),
                         ["INV-RUN-001", "INV-RUN-002", "INV-RUN-003", "INV-RUN-004", "INV-RUN-005"])


class DashboardGrading(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.addCleanup(self.ws.close)

    def _baseline(self) -> dict:
        return json.loads((self.ws.root / dashboard.BASELINE_REL).read_text(encoding="utf-8"))

    def test_adding_declared_unknowns_is_not_a_regression(self) -> None:
        path = self.ws.root / "schema" / "enums.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["enumerations"].append({
            "field": "RUN_ENTRY.extra", "type": "u8",
            "values": [{"raw": 0, "meaning": "UNK"}],
        })
        path.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(dashboard.regressions(dashboard.compute(self.ws.root), self._baseline()), [])

    def test_pending_invariant_increase_is_a_regression(self) -> None:
        path = self.ws.root / "invariants" / "registry.tsv"
        text = path.read_text(encoding="utf-8").replace(
            "tools/check_run_invariants.py", "pending", 1)
        path.write_text(text, encoding="utf-8")
        findings = dashboard.regressions(dashboard.compute(self.ws.root), self._baseline())
        self.assertTrue(any("invariants.pending" in f for f in findings), findings)

    def test_explain_lists_every_struct(self) -> None:
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            dashboard.main(["--root", str(self.ws.root), "--explain"])
        out = buf.getvalue()
        for name in ("HEADER", "IDX_ENTRY", "RUN_ENTRY"):
            self.assertIn(name, out)
        self.assertIn("HEADER", out)


class RecordInvariantNegatives(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.addCleanup(self.ws.close)
        structs, errors = idl.load_schema(self.ws.root)
        self.assertEqual(errors, [])
        self.struct = next(s for s in structs if s.name == "RECORD")

    def _view(self, **overrides):
        from layout import View
        data = bytearray(check_record_invariants._reproduce(
            self.ws.root, self.ws.root / "corpus" / "manifests" / "rec-001.json"
        ))
        for name, value in overrides.items():
            f = self.struct.field_named(name)
            data[f.offset : f.end] = value.to_bytes(f.size, "big",
                                                    signed=f.type_repr.startswith("i"))
        return View(self.struct, bytes(data), root=self.ws.root)

    def test_unknown_record_type_is_reported(self) -> None:
        findings = check_record_invariants.check_inv_rec_001(self._view(record_type=9))
        self.assertTrue(any("INV-REC-001" in f for f in findings), findings)

    def test_zero_payload_size_is_reported(self) -> None:
        findings = check_record_invariants.check_inv_rec_002(self._view(payload_size=0))
        self.assertTrue(any("INV-REC-002" in f for f in findings), findings)

    def test_unknown_state_is_reported(self) -> None:
        findings = check_record_invariants.check_inv_rec_003(self._view(state=5))
        self.assertTrue(any("INV-REC-003" in f for f in findings), findings)

    def test_attr_offset_beyond_record_size_is_reported(self) -> None:
        findings = check_record_invariants.check_inv_rec_004(self._view(attr_offset=0xFFFE))
        self.assertTrue(any("INV-REC-004" in f for f in findings), findings)

    def test_clean_fixture_passes_all_checks(self) -> None:
        results = check_record_invariants.run_all(self._view())
        self.assertTrue(all(v == [] for v in results.values()), results)

    def test_registry_covers_record_area(self) -> None:
        rows = idl.load_registry(self.ws.root)
        self.assertEqual(sorted(r["id"] for r in rows if r["area"] == "REC"),
                         ["INV-REC-001", "INV-REC-002", "INV-REC-003", "INV-REC-004", "INV-REC-005"])


class VolumeInvariantNegatives(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.addCleanup(self.ws.close)
        structs, errors = idl.load_schema(self.ws.root)
        self.assertEqual(errors, [])
        self.struct = next(s for s in structs if s.name == "VOLUME_INFO")

    def _view(self, **overrides):
        from layout import View
        data = bytearray(check_volume_invariants._reproduce(
            self.ws.root, self.ws.root / "corpus" / "manifests" / "vol-001.json"
        ))
        for name, value in overrides.items():
            f = self.struct.field_named(name)
            data[f.offset : f.end] = value.to_bytes(f.size, "big",
                                                    signed=f.type_repr.startswith("i"))
        return View(self.struct, bytes(data), root=self.ws.root)

    def test_wrong_signature_is_reported(self) -> None:
        findings = check_volume_invariants.check_inv_vol_001(self._view())
        self.assertEqual(findings, [])

    def test_corrupted_signature_is_reported(self) -> None:
        from layout import View
        data = bytearray(check_volume_invariants._reproduce(
            self.ws.root, self.ws.root / "corpus" / "manifests" / "vol-001.json"))
        data[0] ^= 0xFF
        view = View(self.struct, bytes(data), root=self.ws.root)
        self.assertTrue(check_volume_invariants.check_inv_vol_001(view))

    def test_non_power_of_two_sector_is_reported(self) -> None:
        findings = check_volume_invariants.check_inv_vol_002(self._view(sector_size=600))
        self.assertTrue(any("INV-VOL-002" in f for f in findings), findings)

    def test_oversized_unit_is_reported(self) -> None:
        findings = check_volume_invariants.check_inv_vol_003(
            self._view(sector_size=4096, sectors_per_unit=64))
        self.assertTrue(any("exceeds maximum" in f for f in findings), findings)

    def test_non_power_of_two_unit_is_reported(self) -> None:
        findings = check_volume_invariants.check_inv_vol_003(self._view(sectors_per_unit=3))
        self.assertTrue(any("not a power of two" in f for f in findings), findings)

    def test_unknown_state_is_reported(self) -> None:
        findings = check_volume_invariants.check_inv_vol_004(self._view(state=6))
        self.assertTrue(any("INV-VOL-004" in f for f in findings), findings)

    def test_clean_fixture_passes_all_checks(self) -> None:
        results = check_volume_invariants.run_all(self._view())
        self.assertTrue(all(v == [] for v in results.values()), results)

    def test_registry_covers_volume_area(self) -> None:
        rows = idl.load_registry(self.ws.root)
        self.assertEqual(sorted(r["id"] for r in rows if r["area"] == "VOL"),
                         ["INV-VOL-001", "INV-VOL-002", "INV-VOL-003", "INV-VOL-004", "INV-VOL-005",
                          "INV-VOL-006", "INV-VOL-007"])


class AcceptanceGate(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.addCleanup(self.ws.close)

    def test_json_output_is_parseable_and_lists_every_gate(self) -> None:
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = acceptance.main(["--root", str(self.ws.root), "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertTrue(data["ok"])
        self.assertEqual(data["failed"], [])
        self.assertTrue(all(isinstance(item["ok"], bool) for item in data["gates"]))
        names = {item["gate"] for item in data["gates"]}
        self.assertIn("dashboard", names)
        self.assertIn("invariants:check_sys_invariants", names)

    def test_gate_list_includes_registry_check_tools(self) -> None:
        names = [name for name, _ in acceptance.build_gate_list(self.ws.root)]
        self.assertIn("invariants:check_volume_invariants", names)
        self.assertIn("dashboard", names)

    def test_acceptance_fails_when_a_gate_fails(self) -> None:
        self.ws.edit("schema/format.idl", "; DOC  fixed signature", "; NOPE")
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            rc = acceptance.main(["--root", str(self.ws.root)])
        self.assertEqual(rc, 1)


class MftInvariantNegatives(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.addCleanup(self.ws.close)
        structs, errors = idl.load_schema(self.ws.root)
        self.assertEqual(errors, [])
        self.struct = next(s for s in structs if s.name == "MFT_ENTRY")

    def _view(self, **overrides):
        from layout import View
        data = bytearray(check_mft_invariants._reproduce(
            self.ws.root, self.ws.root / "corpus" / "manifests" / "mft-001.json"
        ))
        for name, value in overrides.items():
            f = self.struct.field_named(name)
            data[f.offset : f.end] = value.to_bytes(f.size, "big",
                                                    signed=f.type_repr.startswith("i"))
        return View(self.struct, bytes(data), root=self.ws.root)

    def test_unknown_flags_is_reported(self) -> None:
        findings = check_mft_invariants.check_inv_mft_001(self._view(flags=9))
        self.assertTrue(any("INV-MFT-001" in f for f in findings), findings)

    def test_unknown_state_is_reported(self) -> None:
        findings = check_mft_invariants.check_inv_mft_002(self._view(state=5))
        self.assertTrue(any("INV-MFT-002" in f for f in findings), findings)

    def test_unaligned_attribute_offset_is_reported(self) -> None:
        findings = check_mft_invariants.check_inv_mft_003(self._view(attr_list_offset=41))
        self.assertTrue(any("not 8-byte aligned" in f for f in findings), findings)

    def test_attribute_offset_past_envelope_is_reported(self) -> None:
        findings = check_mft_invariants.check_inv_mft_003(self._view(attr_list_offset=64))
        self.assertTrue(any("leaves no room" in f for f in findings), findings)

    def test_used_size_beyond_envelope_is_reported(self) -> None:
        findings = check_mft_invariants.check_inv_mft_004(self._view(used_size=65))
        self.assertTrue(any("INV-MFT-004" in f for f in findings), findings)

    def test_clean_fixture_passes_all_checks(self) -> None:
        results = check_mft_invariants.run_all(self._view())
        self.assertTrue(all(v == [] for v in results.values()), results)

    def test_registry_covers_mft_area(self) -> None:
        rows = idl.load_registry(self.ws.root)
        self.assertEqual(sorted(r["id"] for r in rows if r["area"] == "MFT"),
                         ["INV-MFT-001", "INV-MFT-002", "INV-MFT-003", "INV-MFT-004", "INV-MFT-005",
                          "INV-MFT-006", "INV-MFT-007", "INV-MFT-008", "INV-MFT-009", "INV-MFT-010",
                          "INV-MFT-011", "INV-MFT-012", "INV-MFT-013"])

    def test_all_transition_ids_are_covered(self) -> None:
        import json as _json
        spec = _json.loads((self.ws.root / "schema" / "transitions.json").read_text())
        expected = {t["id"] for t in spec["transitions"]}
        covered = set()
        for path in (self.ws.root / "transitions" / "fixtures").glob("*.json"):
            covered.update(path.read_text() and _json.loads(path.read_text())["transitions"])
        self.assertTrue(expected.issubset(covered), expected - covered)


class SharedRunner(unittest.TestCase):
    def test_runner_reports_unknown_invariant(self) -> None:
        import invariant_runner
        from layout import View
        structs, _ = idl.load_schema(ROOT)
        struct = next(s for s in structs if s.name == "HEADER")
        data = check_header_invariants._reproduce(ROOT, ROOT / "corpus/manifests/hdr-001.json")
        view = View(struct, data, root=ROOT)
        results = invariant_runner.run_all(view, check_header_invariants.CHECKS, "INV-HDR-001")
        self.assertEqual(list(results), ["INV-HDR-001"])

    def test_runner_enum_lookup_reads_schema(self) -> None:
        import invariant_runner
        values = invariant_runner.enumerated(ROOT, "VOLUME_INFO.state")
        self.assertEqual(values, {0, 1, 2})

    def test_every_registry_check_tool_exits_zero(self) -> None:
        rows = idl.load_registry(ROOT)
        tools = sorted({r["check"] for r in rows if r["check"] != "pending"})
        self.assertTrue(tools)
        for ref in tools:
            import subprocess
            proc = subprocess.run([sys.executable, str(ROOT / ref)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, f"{ref}: {proc.stdout[-200:]}")


class LogInvariantNegatives(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.addCleanup(self.ws.close)
        structs, errors = idl.load_schema(self.ws.root)
        self.assertEqual(errors, [])
        self.struct = next(s for s in structs if s.name == "LOG_FRAME")

    def _view(self, **overrides):
        from layout import View
        data = bytearray(check_log_invariants._reproduce(
            self.ws.root, self.ws.root / "corpus" / "manifests" / "log-001.json"
        ))
        for name, value in overrides.items():
            f = self.struct.field_named(name)
            data[f.offset : f.end] = value.to_bytes(f.size, "big",
                                                    signed=f.type_repr.startswith("i"))
        return View(self.struct, bytes(data), root=self.ws.root)

    def test_unknown_frame_kind_is_reported(self) -> None:
        findings = check_log_invariants.check_inv_log_001(self._view(frame_kind=7))
        self.assertTrue(any("INV-LOG-001" in f for f in findings), findings)

    def test_unknown_flags_is_reported(self) -> None:
        findings = check_log_invariants.check_inv_log_002(self._view(flags=8))
        self.assertTrue(any("INV-LOG-002" in f for f in findings), findings)

    def test_zero_payload_len_is_reported(self) -> None:
        findings = check_log_invariants.check_inv_log_003(self._view(payload_len=0))
        self.assertTrue(any("INV-LOG-003" in f for f in findings), findings)

    def test_payload_beyond_window_is_reported(self) -> None:
        from layout import View
        view = View(self.struct, self._view(payload_len=64).data, root=self.ws.root,
                    unit_limit=32)
        self.assertTrue(check_log_invariants.check_inv_log_003(view))

    def test_zero_lsn_is_reported(self) -> None:
        findings = check_log_invariants.check_inv_log_004(self._view(lsn=0))
        self.assertTrue(any("INV-LOG-004" in f for f in findings), findings)

    def test_clean_fixture_passes_all_checks(self) -> None:
        results = check_log_invariants.run_all(self._view())
        self.assertTrue(all(v == [] for v in results.values()), results)

    def test_registry_covers_log_area(self) -> None:
        rows = idl.load_registry(self.ws.root)
        self.assertEqual(sorted(r["id"] for r in rows if r["area"] == "LOG"),
                         ["INV-LOG-001", "INV-LOG-002", "INV-LOG-003", "INV-LOG-004", "INV-LOG-005"])


class SysInvariantNegatives(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.addCleanup(self.ws.close)
        structs, errors = idl.load_schema(self.ws.root)
        self.assertEqual(errors, [])
        self.struct = next(s for s in structs if s.name == "SYS_INFO")

    def _view(self, **overrides):
        from layout import View
        data = bytearray(check_sys_invariants._reproduce(
            self.ws.root, self.ws.root / "corpus" / "manifests" / "sys-001.json"
        ))
        for name, value in overrides.items():
            f = self.struct.field_named(name)
            data[f.offset : f.end] = value.to_bytes(f.size, "big",
                                                    signed=f.type_repr.startswith("i"))
        return View(self.struct, bytes(data), root=self.ws.root)

    def test_corrupted_signature_is_reported(self) -> None:
        from layout import View
        data = bytearray(check_sys_invariants._reproduce(
            self.ws.root, self.ws.root / "corpus" / "manifests" / "sys-001.json"))
        data[0] ^= 0xFF
        self.assertTrue(check_sys_invariants.check_inv_sys_001(
            View(self.struct, bytes(data), root=self.ws.root)))

    def test_unknown_boot_mode_is_reported(self) -> None:
        findings = check_sys_invariants.check_inv_sys_002(self._view(boot_mode=9))
        self.assertTrue(any("INV-SYS-002" in f for f in findings), findings)

    def test_unknown_state_is_reported(self) -> None:
        findings = check_sys_invariants.check_inv_sys_003(self._view(state=4))
        self.assertTrue(any("INV-SYS-003" in f for f in findings), findings)

    def test_zero_unit_count_is_reported(self) -> None:
        findings = check_sys_invariants.check_inv_sys_004(self._view(unit_count=0))
        self.assertTrue(any("unit_count must be non-zero" in f for f in findings), findings)

    def test_record_count_above_unit_count_is_reported(self) -> None:
        findings = check_sys_invariants.check_inv_sys_004(
            self._view(unit_count=8, record_count=9))
        self.assertTrue(any("exceeds unit_count" in f for f in findings), findings)

    def test_clean_fixture_passes_all_checks(self) -> None:
        results = check_sys_invariants.run_all(self._view())
        self.assertTrue(all(v == [] for v in results.values()), results)

    def test_registry_covers_sys_area(self) -> None:
        rows = idl.load_registry(self.ws.root)
        self.assertEqual(sorted(r["id"] for r in rows if r["area"] == "SYS"),
                         ["INV-SYS-001", "INV-SYS-002", "INV-SYS-003", "INV-SYS-004", "INV-SYS-005"])

    def test_every_declared_area_is_exercised(self) -> None:
        rows = idl.load_registry(self.ws.root)
        areas = {r["area"] for r in rows}
        self.assertEqual(areas, check_registry.AREAS)


class StrictMode(unittest.TestCase):
    def test_strict_surfaces_declared_roadmap_gaps(self) -> None:
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = dashboard.main(["--root", str(ROOT), "--strict"])
        self.assertEqual(rc, 1)
        self.assertIn("declared roadmap gap", buf.getvalue())

    def test_strict_fails_when_an_unknown_range_returns(self) -> None:
        ws = Workspace()
        self.addCleanup(ws.close)
        path = ws.root / "invariants" / "unknowns.tsv"
        path.write_text(
            path.read_text(encoding="utf-8")
            + "UNK-9005\tHEADER\t0x0000\t3\tprobe\n",
            encoding="utf-8",
        )
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = dashboard.main(["--root", str(ws.root), "--strict"])
        self.assertEqual(rc, 1)
        self.assertIn("UNK-9005", buf.getvalue())

    def test_header_has_no_undeclared_gap(self) -> None:
        structs, _ = idl.load_schema(ROOT)
        rows = dashboard._struct_breakdown(ROOT, structs)
        self.assertTrue(all(r["undeclared_gap_bytes"] == 0 for r in rows), rows)

    def test_no_enumerated_value_is_left_unexplained(self) -> None:
        self.assertEqual(dashboard.compute(ROOT)["value_sets"]["meaning_unknown"], 0)

    def test_strict_findings_clears_only_with_verified_claims(self) -> None:
        metrics = dashboard.compute(ROOT)
        findings = dashboard.strict_findings(ROOT, metrics)
        self.assertEqual(len(findings), 1, findings)
        metrics["roadmap"]["gaps_total"] = 0
        self.assertEqual(dashboard.strict_findings(ROOT, metrics), [])
        metrics["claims"]["unverified"] = 1
        self.assertEqual(len(dashboard.strict_findings(ROOT, metrics)), 1)

    def test_strict_findings_lists_pending_uncovered_and_unverified(self) -> None:
        metrics = dashboard.compute(ROOT)
        metrics["roadmap"]["gaps_total"] = 0
        metrics["invariants"]["pending"] = 1
        metrics["transitions"]["uncovered"] = 2
        metrics["claims"]["unverified"] = 3
        findings = dashboard.strict_findings(ROOT, metrics)
        self.assertEqual(len(findings), 3, findings)


class HeaderRoundNegatives(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.addCleanup(self.ws.close)
        structs, errors = idl.load_schema(self.ws.root)
        self.assertEqual(errors, [])
        self.struct = next(s for s in structs if s.name == "HEADER")

    def _data(self) -> bytearray:
        return bytearray(check_header_invariants._reproduce(
            self.ws.root, self.ws.root / "corpus" / "manifests" / "hdr-001.json"))

    def _view(self, data: bytes):
        from layout import View
        return View(self.struct, data, root=self.ws.root)

    def test_nonzero_padding_is_reported(self) -> None:
        data = self._data()
        f = self.struct.field_named("pad_block")
        data[f.offset] = 1
        findings = check_header_invariants.check_inv_hdr_003(self._view(bytes(data)))
        self.assertTrue(any("pad_block" in f for f in findings), findings)

    def test_wrong_checksum_is_reported(self) -> None:
        data = self._data()
        f = self.struct.field_named("header_checksum")
        data[f.offset] ^= 0xFF
        findings = check_header_invariants.check_inv_hdr_004(self._view(bytes(data)))
        self.assertTrue(any("header_checksum" in f for f in findings), findings)

    def test_nonzero_reserved_tail_is_reported(self) -> None:
        from layout import View
        data = self._data()
        f = self.struct.field_named("reserved_tail")
        data[f.offset] = 0xAA
        self.assertTrue(check_header_invariants.check_inv_hdr_005(
            View(self.struct, bytes(data), root=self.ws.root)))

    def test_unknown_feature_bits_are_reported(self) -> None:
        data = self._data()
        f = self.struct.field_named("feature_bits")
        data[f.offset : f.end] = (9).to_bytes(4, "big")
        from layout import View
        findings = check_header_invariants.check_inv_hdr_006(
            View(self.struct, bytes(data), root=self.ws.root))
        self.assertTrue(any("feature_bits" in x for x in findings), findings)

    def test_header_has_no_unknown_bytes(self) -> None:
        structs, _ = idl.load_schema(self.ws.root)
        rows = dashboard._struct_breakdown(self.ws.root, structs)
        header = next(r for r in rows if r["struct"] == "HEADER")
        self.assertEqual(header["known_bytes"], 512)
        self.assertEqual(header["unknown_bytes"], 0)


class SchemaParser(unittest.TestCase):
    def test_type_sizes(self) -> None:
        self.assertEqual(idl.type_size("u8"), 1)
        self.assertEqual(idl.type_size("[u8; 3]"), 3)
        self.assertEqual(idl.type_size("[u64;2]"), 16)
        self.assertIsNone(idl.type_size("u128"))

    def test_unclosed_struct_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.idl"
            path.write_text("struct X @0x00 size 4 {\n  0x00 u8 a ; DOC\n", encoding="utf-8")
            with self.assertRaises(idl.SchemaError):
                idl.parse_idl(path)


if __name__ == "__main__":
    unittest.main()
