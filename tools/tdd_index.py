#!/usr/bin/env python3
"""Render docs/tdd.md from reports/tdd-evidence.json and check it is current.

The index is deterministic: entries sorted by claim_id, each showing the
claim id, statement, test file, tests, the red run (sha + URL + outcome) and
the green run (sha + URL + outcome).

Usage:
    python3 tools/tdd_index.py            # write docs/tdd.md
    python3 tools/tdd_index.py --check    # exit 1 when the document is stale
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

EVIDENCE_REL = "reports/tdd-evidence.json"
DOC_REL = "docs/tdd.md"

HEADER = """# TDD evidence index

Generated from `reports/tdd-evidence.json` by `tools/tdd_index.py`. Each entry
records the Windows GitHub Actions run where the new tests failed before the
implementation (red) and the run where the suite passed after it (green).
Do not edit by hand; regenerate with the tool.

"""


def _load(root: Path) -> dict:
    return json.loads((root / EVIDENCE_REL).read_text(encoding="utf-8"))


def render(root: Path) -> str:
    data = _load(root)
    lines = [HEADER.rstrip("\n"), ""]
    entries = sorted(data.get("entries", []), key=lambda e: e.get("claim_id", ""))
    lines.append(f"Entries: {len(entries)}")
    lines.append("")
    for entry in entries:
        red = entry.get("red", {})
        green = entry.get("green", {})
        lines.append(f"## {entry.get('claim_id', '')}")
        lines.append("")
        lines.append(f"- statement: {entry.get('statement', '')}")
        lines.append(f"- test file: `{entry.get('test_file', '')}`")
        lines.append(f"- tests: {len(entry.get('tests', []))}")
        lines.append(
            f"- red: {red.get('sha', '')} `{red.get('run_url', '')}` "
            f"({red.get('outcome', '')})"
        )
        lines.append(
            f"- green: {green.get('sha', '')} `{green.get('run_url', '')}` "
            f"({green.get('outcome', '')})"
        )
        claims = entry.get("claims", [])
        if claims:
            lines.append(f"- claims: {len(claims)}")
        for test in entry.get("tests", []):
            lines.append(f"  - `{test}`")
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def check(root: Path) -> list[str]:
    path = root / DOC_REL
    if not path.exists():
        return [f"{DOC_REL}: missing; run tools/tdd_index.py"]
    if not (root / EVIDENCE_REL).exists():
        return [f"{EVIDENCE_REL}: missing"]
    expected = render(root)
    actual = path.read_text(encoding="utf-8")
    if expected != actual:
        return [f"{DOC_REL}: stale; regenerate with tools/tdd_index.py"]
    return []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    if args.check:
        findings = check(root)
        for item in findings:
            print(f"FAIL {item}")
        print("tdd_index: ok" if not findings else "tdd_index: stale")
        return 1 if findings else 0
    out = root / DOC_REL
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(root), encoding="utf-8")
    print(f"tdd_index: wrote {DOC_REL}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
