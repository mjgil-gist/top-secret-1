# Governance (abstract)

- The specification is versioned together with a pinned environment matrix.
- Conformance levels: A (read-only structural subset), B (operational
  transitions), C (full fidelity).
- Completeness is measured by a dashboard over schema bytes, enumerated value
  sets, invariants, and transition coverage; unexplained items are reported as
  unknown, never as complete.
- Change proposals require provenance tags and a test or manifest reference.

- Roadmap items may declare gaps naming semantics they still lack beyond
  their covered fixture flow; the dashboard reports the gap total and the
  strict mode names it, so a covered item is not read as protocol-complete.
- `docs/tdd.md` is a generated index of the recorded red-then-green evidence
  (see the evidence file and its gate); regenerate it when evidence changes.
- Observation records enter the repository only through the pinned intake
  under `corpus/observations/` (manifest + agreement flags + documented schema
  ids, re-verified by `tools/check_observations.py`; see `docs/observations.md`).
  An intake record is evidence, not a claim: a field becomes `OBS` only through
  the same change proposal, red-then-green evidence and claim row as any other.
- Every recorded red or green CI run is re-audited against the observed
  workflow-run projection (`reports/run-audit.json`): a red run must have
  concluded `failure`, a green run `success`, at the recorded commit. The
  audit gate runs in acceptance and in both CI workflows; a claim whose run
  cannot be observed that way is not evidence.
