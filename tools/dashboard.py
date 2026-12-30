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


def compute(root: Path) -> dict:
    structs: list[idl.Struct] = []
    if (root / "schema").exists():
        structs, _ = idl.load_schema(root)
    try:
        unknown_ids = sorted(r.get("id", "") for r in idl.load_unknowns(root))
    except idl.SchemaError:
        unknown_ids = []
    return {
        "schema": _schema_bytes(root, structs),
        "value_sets": _value_sets(root),
        "invariants": _invariants(root),
        "transitions": _transitions(root),
        "unknowns": {"count": len(unknown_ids), "ids": unknown_ids},
    }


def _flatten(metrics: dict) -> dict[str, float | int]:
    flat: dict[str, float | int] = {}
    for section, values in metrics.items():
        if isinstance(values, dict):
            for key, value in values.items():
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    flat[f"{section}.{key}"] = value
    return flat


# Metrics where a lower value is better: an improvement must not be reported
# as a regression, and a worsening is reported.
LOWER_IS_BETTER = {
    "invariants.pending",
    "transitions.uncovered",
}

# Informational counters: they grow whenever the specification declares more
# surface, so they are reported but never graded as regressions. Unknown
# coverage is graded through the ratios (which only fall when the ratio of
# explained items actually drops).
INFORMATIONAL = {"unknowns.count"}


def regressions(current: dict, baseline: dict) -> list[str]:
    cur, base = _flatten(current), _flatten(baseline)
    findings: list[str] = []
    for key, base_value in base.items():
        if key in INFORMATIONAL:
            continue
        if key not in cur:
            findings.append(f"regression: metric {key} disappeared")
            continue
        cur_value = cur[key]
        if key in LOWER_IS_BETTER:
            if cur_value > base_value:
                findings.append(f"regression: {key} {cur_value} > baseline {base_value}")
        elif cur_value < base_value:
            findings.append(f"regression: {key} {cur_value} < baseline {base_value}")
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--update-baseline", action="store_true")
    parser.add_argument("--json", action="store_true")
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
    print("dashboard: ok")
    for key, value in sorted(_flatten(metrics).items()):
        print(f"  {key} = {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
