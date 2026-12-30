"""Claim register: which schema/enum/invariant/transition claims are evidenced.

A claim is any assertion the repository makes as true about the format surface
(a field definition, an enumerated meaning, an invariant, a transition). The
repository only reports a claim as known when it carries recorded red-then-green
TDD evidence from a CI run (a run where the new test failed before the
implementation and passed after it).

Register columns (tab-separated):

    claim_id  kind  ref  statement  status  red_run  green_run

* kind: field | enum | invariant | transition
* status: unverified | verified | rejected
* red_run / green_run: CI run URLs (empty while unverified)

The register is generated/refreshed by tools/claims_audit.py and gated by
tools/check_claims.py.
"""

from __future__ import annotations

import json
from pathlib import Path

CLAIMS_REL = "claims/claims.tsv"
COLUMNS = (
    "claim_id",
    "kind",
    "ref",
    "statement",
    "status",
    "red_run",
    "green_run",
)
STATUSES = {"unverified", "verified", "rejected"}


def register_path(root: Path) -> Path:
    return root / CLAIMS_REL


def load_claims(root: Path) -> list[dict]:
    path = register_path(root)
    if not path.exists():
        return []
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not lines:
        return []
    header = lines[0].split("\t")
    rows: list[dict] = []
    for line in lines[1:]:
        cells = line.split("\t")
        if len(cells) != len(header):
            cells += [""] * (len(header) - len(cells))
        rows.append(dict(zip(header, cells)))
    return rows


def write_claims(root: Path, rows: list[dict]) -> None:
    path = register_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["\t".join(COLUMNS)]
    for row in rows:
        lines.append("\t".join(row.get(c, "") for c in COLUMNS))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def statement_for_field(struct: str, field: str, provenance: str) -> str:
    return f"{struct}.{field} declared with provenance {provenance}"


def statement_for_enum(field: str, raw: int, meaning: str) -> str:
    return f"{field}={raw} means {meaning}"


def statement_for_invariant(ident: str, statement: str) -> str:
    return f"{ident}: {statement}"


def statement_for_transition(ident: str, statement: str) -> str:
    return f"{ident}: {statement}"


def evidence_report(root: Path) -> dict:
    rows = load_claims(root)
    verified = [r for r in rows if r.get("status") == "verified"]
    unverified = [r for r in rows if r.get("status") == "unverified"]
    rejected = [r for r in rows if r.get("status") == "rejected"]
    return {
        "total": len(rows),
        "verified": len(verified),
        "unverified": len(unverified),
        "rejected": len(rejected),
    }
