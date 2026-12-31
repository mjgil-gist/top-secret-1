#!/usr/bin/env python3
"""Completeness dashboard over schema bytes, value sets, invariants, transitions.

Metrics are computed from the machine-readable definitions only; anything not
explained by a definition is reported as unknown, never as complete. The
dashboard fails when any metric regresses below a committed baseline.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import claims as claims_mod  # noqa: E402
import idl  # noqa: E402

BASELINE_REL = "reports/baseline.json"
OVERRIDES_REL = "reports/overrides.json"
TRANSITION_FIXTURE_REL = "transitions/fixtures"


def _union_length(spans: list[tuple[int, int]]) -> int:
    total = 0
    cursor = -1
    for start, end in sorted(spans):
        start = max(start, cursor)
        if end > start:
            total += end - start
            cursor = end
    return total


def _subtract_spans(
    known: list[tuple[int, int]], unknown: list[tuple[int, int]]
) -> list[tuple[int, int]]:
    """Return the parts of `known` not covered by `unknown`."""
    out: list[tuple[int, int]] = []
    for start, end in known:
        pieces = [(start, end)]
        for u_start, u_end in unknown:
            next_pieces: list[tuple[int, int]] = []
            for p_start, p_end in pieces:
                if u_end <= p_start or u_start >= p_end:
                    next_pieces.append((p_start, p_end))
                    continue
                if p_start < u_start:
                    next_pieces.append((p_start, u_start))
                if u_end < p_end:
                    next_pieces.append((u_end, p_end))
            pieces = next_pieces
        out.extend(pieces)
    return out


def _overrides(root: Path) -> dict:
    path = root / OVERRIDES_REL
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _struct_breakdown(root: Path, structs: list[idl.Struct]) -> list[dict]:
    """Per-struct known/unknown split with the reasons each byte is unknown."""
    try:
        unknown_rows = idl.load_unknowns(root)
    except idl.SchemaError:
        unknown_rows = []
    rows: list[dict] = []
    for struct in structs:
        field_spans = [(f.offset, f.end) for f in struct.fields]
        unknown_spans = [(f.offset, f.end) for f in struct.fields
                         if f.provenance.startswith("UNK-")]
        tags = [f.provenance for f in struct.fields if f.provenance.startswith("UNK-")]
        for row in unknown_rows:
            if row.get("structure") != struct.name:
                continue
            try:
                start = int(row["offset"], 0)
                size = int(row["size"], 0)
            except (KeyError, ValueError):
                continue
            unknown_spans.append((start, start + size))
            if row.get("id") not in tags:
                tags.append(row.get("id", ""))
        known = _union_length(_subtract_spans(field_spans, unknown_spans))
        declared = struct.size
        gap = declared - _union_length(field_spans)
        rows.append({
            "struct": struct.name,
            "declared_bytes": declared,
            "known_bytes": known,
            "unknown_bytes": max(declared - known, 0),
            "undeclared_gap_bytes": max(gap, 0),
            "unknown_ids": sorted(t for t in tags if t),
        })
    return rows


def _schema_bytes(root: Path, structs: list[idl.Struct]) -> dict:
    """Known bytes are union(fields with known tags) minus union(unknown ranges).

    A byte is unknown when it is no declared field, when the declared field
    carries an UNK provenance tag, or when it falls inside a range registered
    in invariants/unknowns.tsv. Everything else is unknown; nothing is assumed.
    """
    try:
        unknown_rows = idl.load_unknowns(root)
    except idl.SchemaError:
        unknown_rows = []

    declared = sum(s.size for s in structs)
    known = 0
    for struct in structs:
        known_spans = [
            (f.offset, f.end)
            for f in struct.fields
            if not (idl.UNK_RE.match(f.provenance) and f.provenance)
            and f.provenance != "UNK"
        ]
        unknown_spans: list[tuple[int, int]] = []
        for f in struct.fields:
            if f.provenance.startswith("UNK-"):
                unknown_spans.append((f.offset, f.end))
        for row in unknown_rows:
            if row.get("structure") != struct.name:
                continue
            try:
                start = int(row["offset"], 0)
                size = int(row["size"], 0)
            except (KeyError, ValueError):
                continue
            unknown_spans.append((start, start + size))
        # known bytes = known spans minus unknown spans, clipped to the struct
        known_spans = _subtract_spans(known_spans, unknown_spans)
        known += _union_length(known_spans)

    unknown = max(declared - known, 0)
    return {
        "declared_bytes": declared,
        "known_bytes": known,
        "unknown_bytes": unknown,
        "known_ratio": round(known / declared, 4) if declared else 0.0,
    }


def _value_sets(root: Path) -> dict:
    path = root / "schema" / "enums.json"
    forced_unknown = set(_overrides(root).get("unknown_values", []))
    total = known = 0
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        for entry in data.get("enumerations", []):
            for value in entry.get("values", []):
                total += 1
                key = f"{entry.get('field', '')}={value.get('raw')}"
                if key in forced_unknown:
                    continue
                if value.get("meaning") not in (None, "", "UNK"):
                    known += 1
    return {
        "total_values": total,
        "meaning_known": known,
        "meaning_unknown": total - known,
        "known_ratio": round(known / total, 4) if total else 0.0,
    }


def _transitions(root: Path) -> dict:
    spec = root / "schema" / "transitions.json"
    expected = 0
    if spec.exists():
        expected = len(json.loads(spec.read_text(encoding="utf-8")).get("transitions", []))
    covered_ids: set[str] = set()
    fixture_dir = root / TRANSITION_FIXTURE_REL
    if fixture_dir.is_dir():
        for path in sorted(fixture_dir.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            for item in data.get("transitions", []):
                ident = item.get("id") if isinstance(item, dict) else item
                if ident:
                    covered_ids.add(str(ident))
    covered = len(covered_ids)
    return {
        "expected": expected,
        "covered": min(covered, expected),
        "uncovered": max(expected - min(covered, expected), 0),
        "covered_ratio": round(min(covered, expected) / expected, 4) if expected else 0.0,
    }


def _invariants(root: Path) -> dict:
    try:
        rows = idl.load_registry(root)
    except idl.SchemaError:
        rows = []
    total = len(rows)
    implemented = sum(1 for r in rows if r.get("check", "pending") != "pending")
    return {
        "total": total,
        "implemented": implemented,
        "pending": total - implemented,
        "implemented_ratio": round(implemented / total, 4) if total else 0.0,
    }


def _claims(root: Path) -> dict:
    report = claims_mod.evidence_report(root)
    report["verified_ratio"] = (
        round(report["verified"] / report["total"], 4) if report["total"] else 0.0
    )
    return report


# An item counts as covered only when a fixture-level flow exercises every
# struct it names.
COVERED_REQUIRES_FIXTURE = True


def _fixture_flows(root: Path) -> dict[str, str]:
    """Struct name -> fixture-level flow name, when tools/fixture_ops.py declares one."""
    try:
        import fixture_ops

        return fixture_ops.fixture_struct_flows()
    except Exception:
        return {}


def _roadmap(root: Path, struct_names: set[str], transition_ids: set[str]) -> dict:
    """Coverage matrix over the roadmap surface declared in schema/roadmap.json."""
    path = root / "schema" / "roadmap.json"
    if not path.exists():
        return {"items_total": 0, "items": [], "tiers": {}}
    data = json.loads(path.read_text(encoding="utf-8"))
    claims = {r["claim_id"]: r for r in claims_mod.load_claims(root)}
    struct_flows = _fixture_flows(root)
    items: list[dict] = []
    for item in data.get("items", []):
        covers = item.get("covers", {})
        structs = covers.get("structs", [])
        transitions = covers.get("transitions", [])
        missing_structs = [s for s in structs if s not in struct_names]
        missing_transitions = [t for t in transitions if t not in transition_ids]
        claim_ids = [cid for cid in claims
                     if cid.startswith("F-" + "") and any(
                         cid.startswith("F-" + s + ".") for s in structs)]
        claim_ids += [c for c in ("T-" + t for t in transitions) if c in claims]
        verified = sum(1 for c in claim_ids if claims[c].get("status") == "verified")
        if missing_structs or missing_transitions:
            status = "missing" if not structs and not transitions else "partial"
        elif claim_ids and verified < len(claim_ids):
            status = "partial"
        elif not claim_ids:
            status = "missing"
        else:
            status = "covered"
        flows = sorted({struct_flows[s] for s in structs if s in struct_flows})
        gaps = list(item.get("gaps", []))
        covered_by_fixture = bool(structs) and all(s in struct_flows for s in structs)
        if COVERED_REQUIRES_FIXTURE and status == "covered" and not covered_by_fixture:
            status = "partial"
        items.append({
            "id": item.get("id", ""),
            "tier": item.get("tier", ""),
            "title": item.get("title", ""),
            "status": status,
            "missing_structs": missing_structs,
            "missing_transitions": missing_transitions,
            "claims_verified": verified,
            "claims_total": len(claim_ids),
            "fixture_flows": flows,
            "covered_by_fixture": covered_by_fixture,
            "gaps": gaps,
        })
    tiers: dict[str, dict] = {}
    for tier in ("A", "B", "C"):
        members = [i for i in items if i["tier"] == tier]
        tiers[tier] = {
            "total": len(members),
            "covered": sum(1 for i in members if i["status"] == "covered"),
            "partial": sum(1 for i in members if i["status"] == "partial"),
            "missing": sum(1 for i in members if i["status"] == "missing"),
            "fixture_missing": sum(1 for i in members if not i.get("covered_by_fixture")),
            "gaps": sum(len(i.get("gaps", [])) for i in members),
        }
    return {
        "items_total": len(items),
        "items": items,
        "tiers": tiers,
        "gaps_total": sum(len(i.get("gaps", [])) for i in items),
    }


def compute(root: Path) -> dict:
    structs: list[idl.Struct] = []
    if (root / "schema").exists():
        structs, _ = idl.load_schema(root)
    try:
        unknown_ids = sorted(r.get("id", "") for r in idl.load_unknowns(root))
    except idl.SchemaError:
        unknown_ids = []
    transition_ids = set()
    tpath = root / "schema" / "transitions.json"
    if tpath.exists():
        transition_ids = {t.get("id", "") for t in
                          json.loads(tpath.read_text(encoding="utf-8")).get("transitions", [])}
    struct_names = {s.name for s in structs}
    return {
        "schema": _schema_bytes(root, structs),
        "value_sets": _value_sets(root),
        "invariants": _invariants(root),
        "transitions": _transitions(root),
        "claims": _claims(root),
        "roadmap": _roadmap(root, struct_names, transition_ids),
        "unknowns": {"count": len(unknown_ids), "ids": unknown_ids},
    }


def strict_findings(root: Path, metrics: dict) -> list[str]:
    """Items that keep the specification from being fully implemented."""
    findings: list[str] = []
    structs: list[idl.Struct] = []
    if (root / "schema").exists():
        structs, _ = idl.load_schema(root)
    for row in _struct_breakdown(root, structs):
        if row["undeclared_gap_bytes"]:
            findings.append(
                f"{row['struct']}: {row['undeclared_gap_bytes']} undeclared gap byte(s)"
            )
    unknowns = metrics.get("unknowns", {}).get("ids", [])
    if unknowns:
        findings.append(f"{len(unknowns)} declared unknown range(s): {', '.join(unknowns)}")
    value_sets = metrics.get("value_sets", {})
    if value_sets.get("meaning_unknown"):
        findings.append(f"{value_sets['meaning_unknown']} enumerated value(s) without meaning")
    if metrics.get("invariants", {}).get("pending"):
        findings.append(f"{metrics['invariants']['pending']} pending invariant(s)")
    if metrics.get("transitions", {}).get("uncovered"):
        findings.append(f"{metrics['transitions']['uncovered']} uncovered transition(s)")
    gaps = metrics.get("roadmap", {}).get("gaps_total", 0)
    if gaps:
        findings.append(f"{gaps} declared roadmap gap(s) beyond the covered flows")
    claims = metrics.get("claims", {})
    if claims.get("unverified"):
        findings.append(
            f"{claims['unverified']} claim(s) without red-then-green TDD evidence"
        )
    try:
        import tdd_index

        findings.extend(tdd_index.check(root))
    except Exception as exc:  # pragma: no cover - defensive
        findings.append(f"tdd index check failed: {exc}")
    return findings


def _flatten(metrics: dict) -> dict[str, float | int]:
    flat: dict[str, float | int] = {}
    for section, values in metrics.items():
        if isinstance(values, dict):
            for key, value in values.items():
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    flat[f"{section}.{key}"] = value
    return flat


# Grading policy:
#   * graded-up metrics must not decrease (explained counts);
#   * graded-down metrics must not increase (pending/uncovered counts);
#   * everything else (ratios, declared totals, unknown counts) is reported as
#     informational: those move whenever new surface is declared with its
#     unknowns recorded honestly, which is the intended behaviour.
GRADED_UP = {
    "schema.known_bytes",
    "value_sets.meaning_known",
    "invariants.implemented",
    "transitions.covered",
}
GRADED_DOWN = {"invariants.pending", "transitions.uncovered"}


def regressions(current: dict, baseline: dict) -> list[str]:
    cur, base = _flatten(current), _flatten(baseline)
    findings: list[str] = []
    for key, base_value in base.items():
        if key not in cur:
            findings.append(f"regression: metric {key} disappeared")
            continue
        cur_value = cur[key]
        if key in GRADED_DOWN:
            if cur_value > base_value:
                findings.append(f"regression: {key} {cur_value} > baseline {base_value}")
        elif key in GRADED_UP:
            if cur_value < base_value:
                findings.append(f"regression: {key} {cur_value} < baseline {base_value}")
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--update-baseline", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--explain", action="store_true",
                        help="per-struct known/unknown byte breakdown")
    parser.add_argument("--strict", action="store_true",
                        help="fail while any gap, unknown range, unknown value, pending "
                             "invariant or uncovered transition remains")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    metrics = compute(root)
    if args.update_baseline:
        out = root / BASELINE_REL
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(metrics, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"dashboard: wrote baseline {BASELINE_REL}")
        return 0
    if args.json:
        print(json.dumps(metrics, indent=2, sort_keys=True))
    elif args.explain:
        structs, _ = idl.load_schema(root) if (root / "schema").exists() else ([], [])
        print("struct\tdeclared\tknown\tunknown\tgap\tunknown_ids")
        for row in _struct_breakdown(root, structs):
            print(
                f"{row['struct']}\t{row['declared_bytes']}\t{row['known_bytes']}\t"
                f"{row['unknown_bytes']}\t{row['undeclared_gap_bytes']}\t"
                f"{','.join(row['unknown_ids']) or '-'}"
            )
    if args.strict:
        findings = strict_findings(root, metrics)
        if findings:
            for item in findings:
                print(f"INCOMPLETE {item}")
            print(f"dashboard: strict FAILED ({len(findings)} incompleteness item(s))")
            return 1
        print("dashboard: strict ok (specification fully specified)")
        return 0
    baseline_path = root / BASELINE_REL
    if not baseline_path.exists():
        print(f"dashboard: FAIL missing baseline {BASELINE_REL} (run --update-baseline)")
        return 1
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    findings = regressions(metrics, baseline)
    if findings:
        for item in findings:
            print(f"FAIL {item}")
        return 1
    if args.json:
        return 0
    print("dashboard: ok")
    for key, value in sorted(_flatten(metrics).items()):
        print(f"  {key} = {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
