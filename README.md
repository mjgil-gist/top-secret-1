# top-secret-1

An executable specification and conformance toolkit for a structured binary
storage format.

All documents in this repository are intentionally abstract. They describe
policy, structure, and process at a general level and omit identifying
details; the code and data definitions in this repository are the
authoritative representation of the specification surface being iterated on.

| path | contents |
|---|---|
| `schema/` | machine-readable layout definitions (single source of truth) |
| `invariants/` | stable invariant identifiers and unknown-range registry |
| `corpus/` | deterministic fixture generators and manifests (no blobs), plus the sanitized observation intake under `corpus/observations/` |
| `tools/` | validation, sanitization, and completeness utilities |
| `docs/` | abstract project policies |
| `tests/` | self-checks (positive and negative cases) for the toolchain gates |
| `reports/` | dashboard baseline and machine-readable overrides |
| `transitions/` | abstract transition fixtures (ids only, no blobs) |

Status: specification surface complete under the strict dashboard gate; validation toolchain, deterministic corpus
generators, invariant checks, completeness dashboard and single acceptance
gate in place.

Run the gates:

    python3 tools/check_provenance.py
    python3 tools/check_registry.py
    python3 tools/sanitize.py
    python3 tools/verify_corpus.py
    python3 tools/check_observations.py
    python3 tools/check_header_invariants.py
    python3 tools/check_index_invariants.py
    python3 tools/check_run_invariants.py
    python3 tools/check_record_invariants.py
    python3 tools/dashboard.py
    python3 tools/acceptance.py
    python3 -m unittest discover -s tests
