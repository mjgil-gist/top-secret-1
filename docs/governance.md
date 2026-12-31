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
