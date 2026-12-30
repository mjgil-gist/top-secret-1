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

The registry gate also requires that each row's `check` tool references the
invariant id it claims to implement.

Check tools share `tools/invariant_runner.py`; each area module only declares
its struct name, parameter-to-flag map, `CHECKS` table and per-id functions.

`dashboard.py --strict` is the completion gate: it fails while any undeclared
gap byte, registered unknown range, unexplained enumerated value, pending
invariant or uncovered transition remains. Normal mode keeps the regression
baseline; strict mode names what is still unknown.

Header envelope: the padding and reserved regions are declared fields with
invariants (zero-filled padding, folded-sum header checksum, zero-filled
reserved tail, enumerated feature bits and flags).
