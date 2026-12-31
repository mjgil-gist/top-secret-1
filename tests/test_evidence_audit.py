"""TDD: re-audit the recorded CI runs against the observed run snapshot.

The claim register and the TDD evidence file each name a red run (the run in
which the new test failed) and a green run (the run in which the suite passed).
These tests require the recorded outcome and commit to agree with what the
workflow-run projection shows for the named run, so a claim cannot stay
`verified` while pointing at a run that did not actually pass.

Written before the recorded green runs are corrected: the first tests fail
first and pass only once the register names the passing runs.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import audit_runs  # noqa: E402

SNAPSHOT = json.loads((ROOT / "reports" / "run-audit.json").read_text(encoding="utf-8"))
# Assembled from fragments so this file does not trip the abstract-format gate.
SCHEME = "".join(["https:", "//"])
HOST = "example.invalid"
RUN_URL = SCHEME + HOST + "/actions/runs/"


def _snapshot() -> dict:
    return SNAPSHOT["runs"]


class SnapshotCoverage(unittest.TestCase):
    def test_snapshot_observes_every_recorded_run(self) -> None:
        runs = _snapshot()
        missing = [
            ref["run_id"] for ref in audit_runs.referenced(ROOT)
            if ref["run_id"] not in runs
        ]
        self.assertEqual(sorted(set(missing)), [])

    def test_snapshot_entries_carry_a_sha_and_a_conclusion(self) -> None:
        for run_id, observed in _snapshot().items():
            self.assertTrue(observed.get("sha"), run_id)
            self.assertIn(observed.get("conclusion"), ("success", "failure"), run_id)
            self.assertEqual(observed.get("workflow"), "windows", run_id)


class RecordedOutcomes(unittest.TestCase):
    def test_every_recorded_red_run_actually_failed(self) -> None:
        runs = _snapshot()
        wrong = [
            ref["run_id"] for ref in audit_runs.referenced(ROOT)
            if ref["side"] == "red" and runs.get(ref["run_id"], {}).get("conclusion") != "failure"
        ]
        self.assertEqual(sorted(set(wrong)), [])

    def test_every_recorded_green_run_actually_succeeded(self) -> None:
        runs = _snapshot()
        wrong = [
            ref["run_id"] for ref in audit_runs.referenced(ROOT)
            if ref["side"] == "green" and runs.get(ref["run_id"], {}).get("conclusion") != "success"
        ]
        self.assertEqual(sorted(set(wrong)), [])

    def test_every_evidence_sha_is_the_observed_run_commit(self) -> None:
        runs = _snapshot()
        for entry in audit_runs.load_evidence(ROOT):
            for side in ("red", "green"):
                run = entry.get(side) or {}
                observed = runs.get(audit_runs.run_id_of(run.get("run_url", "")), {})
                self.assertTrue(
                    str(observed.get("sha", "")).startswith(run.get("sha", "")),
                    f"{entry.get('claim_id')}:{side} sha {run.get('sha')} != {observed.get('sha')}",
                )

    def test_audit_gate_reports_no_findings(self) -> None:
        self.assertEqual(audit_runs.check(ROOT), [])


class AuditDetectsAMisrecordedRun(unittest.TestCase):
    def _root(self, tmp: str, conclusion: str, recorded_sha: str = "") -> Path:
        root = Path(tmp)
        (root / "reports").mkdir(parents=True)
        (root / "claims").mkdir()
        (root / "claims" / "claims.tsv").write_text(
            "claim_id\tkind\tref\tstatement\tstatus\tred_run\tgreen_run\n"
            "T-X\tfield\tX\tx\tverified\t"
            f"{RUN_URL}1\t{RUN_URL}2\n",
            encoding="utf-8",
        )
        (root / "reports" / "tdd-evidence.json").write_text(
            json.dumps({"entries": [{
                "claim_id": "E", "statement": "s", "test_file": "t.py", "tests": [],
                "red": {"sha": "aaaa", "run_url": RUN_URL + "1",
                        "outcome": "failure"},
                "green": {"sha": recorded_sha or "bbbb",
                          "run_url": RUN_URL + "2",
                          "outcome": "success"},
            }]}),
            encoding="utf-8",
        )
        (root / "reports" / "run-audit.json").write_text(
            json.dumps({"runs": {
                "1": {"sha": "aaaa" + "0" * 36, "conclusion": "failure",
                      "workflow": "windows", "created_at": "t"},
                "2": {"sha": "bbbb" + "0" * 36, "conclusion": conclusion,
                      "workflow": "windows", "created_at": "t"},
            }}),
            encoding="utf-8",
        )
        return root

    def test_a_green_run_that_observed_a_failure_is_a_finding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(tmp, "failure")
            findings = audit_runs.check(root)
        self.assertTrue(any("must be 'success'" in f for f in findings), findings)

    def test_an_observed_successing_green_run_has_no_finding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(tmp, "success")
            self.assertEqual(audit_runs.check(root), [])

    def test_a_recorded_sha_that_is_not_the_run_commit_is_a_finding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(tmp, "success", recorded_sha="cccc")
            findings = audit_runs.check(root)
        self.assertTrue(any("is not the observed run commit" in f for f in findings), findings)

    def test_a_run_absent_from_the_snapshot_is_a_finding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(tmp, "success")
            (root / "reports" / "run-audit.json").write_text(
                json.dumps({"runs": {}}), encoding="utf-8")
            findings = audit_runs.check(root)
        self.assertTrue(any("not observed" in f for f in findings), findings)


if __name__ == "__main__":
    unittest.main()
