#!/usr/bin/env python3
"""Re-audit the recorded red/green CI runs against an observed run snapshot.

Every claim in `claims/claims.tsv` and every entry in
`reports/tdd-evidence.json` names a red CI run (the run in which the new test
failed) and a green CI run (the run in which the suite passed). A recorded
outcome is only evidence when the named run actually concluded that way.

`reports/run-audit.json` holds the observed conclusion of each referenced run
(as returned by the workflow-run API projection: run id -> commit sha,
conclusion, workflow, creation time). The gate compares the recorded register
against that snapshot and reports:

  * run recorded but absent from the snapshot
  * run recorded as a red run whose observed conclusion is not `failure`
  * run recorded as a green run whose observed conclusion is not `success`
  * a recorded commit sha that is not a prefix of the observed run commit
  * a red run and a green run that are the same run

`--fetch` refreshes the snapshot from the API projection for every referenced
run id, so the snapshot can be re-observed at any time.

The snapshot stores run ids and commit shas only; no run URL is written, so the
abstract-format gate stays satisfied.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import claims as claims_mod  # noqa: E402

SNAPSHOT_REL = "reports/run-audit.json"
EVIDENCE_REL = "reports/tdd-evidence.json"


def run_id_of(url: str) -> str:
    return (url or "").rstrip("/").rsplit("/", 1)[-1]


def load_snapshot(root: Path) -> dict:
    path = root / SNAPSHOT_REL
    if not path.exists():
        return {"runs": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def load_evidence(root: Path) -> list[dict]:
    path = root / EVIDENCE_REL
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8")).get("entries", [])


def referenced(root: Path) -> list[dict]:
    """Every recorded run reference: where, run id, side, recorded sha."""
    out: list[dict] = []
    for row in claims_mod.load_claims(root):
        if row.get("status") != "verified":
            continue
        ident = row.get("claim_id", "")
        for side, column in (("red", "red_run"), ("green", "green_run")):
            url = row.get(column, "")
            if not url:
                continue
            out.append({
                "where": f"claims:{ident}",
                "run_id": run_id_of(url),
                "side": side,
                "sha": "",
            })
    for entry in load_evidence(root):
        ident = entry.get("claim_id", "")
        for side in ("red", "green"):
            run = entry.get(side) or {}
            url = run.get("run_url", "")
            if not url:
                continue
            out.append({
                "where": f"evidence:{ident}",
                "run_id": run_id_of(url),
                "side": side,
                "sha": run.get("sha", "") or "",
            })
    return out


def check(root: Path) -> list[str]:
    findings: list[str] = []
    snapshot = load_snapshot(root).get("runs", {})
    for ref in referenced(root):
        run_id = ref["run_id"]
        observed = snapshot.get(run_id)
        where = f"{ref['where']}:{ref['side']} run {run_id}"
        if observed is None:
            findings.append(f"{where}: not observed in {SNAPSHOT_REL}")
            continue
        outcome = "failure" if ref["side"] == "red" else "success"
        if observed.get("conclusion") != outcome:
            findings.append(
                f"{where}: observed conclusion {observed.get('conclusion')!r}"
                f" but a {ref['side']} run must be {outcome!r}"
            )
        sha = ref.get("sha") or ""
        if sha and not str(observed.get("sha", "")).startswith(sha):
            findings.append(
                f"{where}: recorded commit {sha} is not the observed run commit"
            )
    for entry in load_evidence(root):
        red, green = entry.get("red") or {}, entry.get("green") or {}
        if red.get("run_url") and red.get("run_url") == green.get("run_url"):
            findings.append(
                f"evidence:{entry.get('claim_id', '')}: red and green are the same run"
            )
    return findings


def fetch(root: Path) -> dict:
    """Refresh the snapshot for every referenced run id from the API projection."""
    snapshot = load_snapshot(root)
    runs: dict = dict(snapshot.get("runs", {}))
    for run_id in sorted({ref["run_id"] for ref in referenced(root)}):
        proc = subprocess.run(
            [
                "gh", "api",
                f"/repos/{REPO}/actions/runs/{run_id}",
                "--jq",
                "{id: .id, sha: .head_sha, conclusion: .conclusion,"
                " workflow: .name, created_at: .created_at}",
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise SystemExit(f"run {run_id}: {proc.stderr.strip()}")
        data = json.loads(proc.stdout)
        runs[run_id] = {
            "sha": data.get("sha", ""),
            "conclusion": data.get("conclusion", ""),
            "workflow": data.get("workflow", ""),
            "created_at": data.get("created_at", ""),
        }
    snapshot["runs"] = runs
    snapshot.setdefault("note", (
        "Observed conclusions of every CI run referenced by the claim register and"
        " the TDD evidence file. Refreshed with tools/audit_runs.py --fetch."
    ))
    snapshot["source"] = "workflow run API projection (run id, commit sha, conclusion)"
    path = root / SNAPSHOT_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(snapshot, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return snapshot


REPO = "mjgil-gist/top-secret-1"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    if args.fetch:
        snap = fetch(root)
        print(f"audit_runs: observed {len(snap['runs'])} run(s)")
        return 0
    findings = check(root)
    for item in findings:
        print(f"FAIL {item}")
    if findings:
        print(f"audit_runs: {len(findings)} finding(s)")
        return 1
    print("audit_runs: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
