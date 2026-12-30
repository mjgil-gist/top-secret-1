# Invariant registry

Stable IDs `INV-<AREA>-<NNN>` with executable checks or explicit pending
markers. Unknown byte ranges live in `unknowns.tsv`.

The `check` column holds the repository-relative path of the executable check
and `fixture` the pinned manifest it runs against; `pending` marks a clause
that is declared but not yet executable.

`INV-IDX-003` carries tier B and grades the overflow bound; the unit limit is
applied only when a caller supplies the header geometry.

Dashboard grading: explained counts (`known_bytes`, `meaning_known`,
`implemented`, `covered`) must not decrease and open counts (`pending`,
`uncovered`) must not increase; ratios and declared totals are informational.
Run `python3 tools/dashboard.py --explain` for the per-struct byte split.
