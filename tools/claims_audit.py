#!/usr/bin/env python3
"""Build or refresh the claim register from the machine-readable surface.

Every schema field, enumerated value, invariant row and transition yields one
claim. New claims start as `unverified`; an existing row keeps its recorded
evidence unless the statement changed (then it drops back to unverified).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import claims as claims_mod  # noqa: E402
import idl  # noqa: E402


def build_rows(root: Path) -> list[dict]:
    previous = {r["claim_id"]: r for r in claims_mod.load_claims(root)}
    rows: list[dict] = []

    def emit(claim_id: str, kind: str, ref: str, statement: str) -> None:
        old = previous.get(claim_id)
        if old and old.get("statement") == statement and old.get("status") in ("verified",
                                                                               "rejected"):
            rows.append(old)
            return
        rows.append({
            "claim_id": claim_id,
            "kind": kind,
            "ref": ref,
            "statement": statement,
            "status": "unverified",
            "red_run": "",
            "green_run": "",
        })

    structs, _ = idl.load_schema(root)
    for struct in structs:
        for field in struct.fields:
            emit(
                f"F-{struct.name}.{field.name}",
                "field",
                f"{struct.name}.{field.name}",
                claims_mod.statement_for_field(struct.name, field.name, field.provenance),
            )

    enums_path = root / "schema" / "enums.json"
    if enums_path.exists():
        data = json.loads(enums_path.read_text(encoding="utf-8"))
        for entry in data.get("enumerations", []):
            field = entry.get("field", "")
            for value in entry.get("values", []):
                raw = value.get("raw")
                meaning = value.get("meaning", "")
                emit(
                    f"V-{field}={raw}",
                    "enum",
                    f"{field}={raw}",
                    claims_mod.statement_for_enum(field, raw, meaning),
                )

    try:
        registry = idl.load_registry(root)
    except idl.SchemaError:
        registry = []
    for row in registry:
        emit(
            f"I-{row.get('id', '')}",
            "invariant",
            row.get("id", ""),
            claims_mod.statement_for_invariant(row.get("id", ""), row.get("statement", "")),
        )

    transitions_path = root / "schema" / "transitions.json"
    if transitions_path.exists():
        data = json.loads(transitions_path.read_text(encoding="utf-8"))
        for item in data.get("transitions", []):
            emit(
                f"T-{item.get('id', '')}",
                "transition",
                item.get("id", ""),
                claims_mod.statement_for_transition(item.get("id", ""), item.get("statement", "")),
            )

    return rows


def apply_evidence(root: Path, rows: list[dict]) -> int:
    """Mark claims listed in reports/tdd-evidence.json as verified."""
    import json as _json

    path = root / "reports" / "tdd-evidence.json"
    if not path.exists():
        return 0
    data = _json.loads(path.read_text(encoding="utf-8"))
    evidence = {}
    for entry in data.get("entries", []):
        red = entry.get("red") or {}
        green = entry.get("green") or {}
        if not red.get("run_url") or not green.get("run_url"):
            continue
        for ident in entry.get("claims", []):
            evidence[ident] = (red["run_url"], green["run_url"])
    changed = 0
    for row in rows:
        pair = evidence.get(row["claim_id"])
        if pair and row.get("status") != "verified":
            row["status"] = "verified"
            row["red_run"], row["green_run"] = pair
            changed += 1
    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--summary", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    rows = build_rows(root)
    apply_evidence(root, rows)
    claims_mod.write_claims(root, rows)
    if args.summary:
        print(json.dumps(claims_mod.evidence_report(root), sort_keys=True))
    print(f"claims_audit: wrote {len(rows)} claims to {claims_mod.CLAIMS_REL}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
