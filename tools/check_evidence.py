#!/usr/bin/env python3
"""TDD evidence gate.

Every entry in reports/tdd-evidence.json must name a test file that exists,
the tests it records, a red CI run (failure) and a distinct green CI run
(success) with different commit SHAs. Entries are the only accepted backing
for a `verified` status in the claim register.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

EVIDENCE_REL = "reports/tdd-evidence.json"
REQUIRED_KEYS = ("claim_id", "statement", "test_file", "tests", "red", "green")


def load_evidence(root: Path) -> dict:
    path = root / EVIDENCE_REL
    if not path.exists():
        return {"entries": []}
    return json.loads(path.read_text(encoding="utf-8"))


def check(root: Path) -> list[str]:
    findings: list[str] = []
    if not (root / EVIDENCE_REL).exists():
        return [f"{EVIDENCE_REL}: missing"]
    try:
        data = load_evidence(root)
    except json.JSONDecodeError as exc:
        return [f"{EVIDENCE_REL}: invalid JSON: {exc.msg}"]
    entries = data.get("entries")
    if not isinstance(entries, list) or not entries:
        return [f"{EVIDENCE_REL}: no entries"]
    seen: set[str] = set()
    for entry in entries:
        ident = entry.get("claim_id", "<blank>")
        where = f"{EVIDENCE_REL}:{ident}"
        for key in REQUIRED_KEYS:
            if not entry.get(key):
                findings.append(f"{where}: missing {key}")
        if ident in seen:
            findings.append(f"{where}: duplicate claim_id")
        seen.add(ident)
        test_file = entry.get("test_file", "")
        if test_file and not (root / test_file).is_file():
            findings.append(f"{where}: test file not found: {test_file}")
        for side in ("red", "green"):
            run = entry.get(side) or {}
            if run.get("outcome") not in ("failure", "success"):
                findings.append(f"{where}: {side}.outcome must be failure or success")
            if not run.get("run_url"):
                findings.append(f"{where}: {side}.run_url missing")
            if not run.get("sha"):
                findings.append(f"{where}: {side}.sha missing")
        red, green = entry.get("red") or {}, entry.get("green") or {}
        if red.get("outcome") != "failure":
            findings.append(f"{where}: red outcome must be failure")
        if green.get("outcome") != "success":
            findings.append(f"{where}: green outcome must be success")
        if red.get("sha") and red.get("sha") == green.get("sha"):
            findings.append(f"{where}: red and green must be different commits")
        if red.get("run_url") and red.get("run_url") == green.get("run_url"):
            findings.append(f"{where}: red and green must be different runs")
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args(argv)
    findings = check(Path(args.root).resolve())
    if findings:
        for item in findings:
            print(f"FAIL {item}")
        print(f"check_evidence: {len(findings)} finding(s)")
        return 1
    print("check_evidence: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
