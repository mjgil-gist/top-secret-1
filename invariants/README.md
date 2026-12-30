# Invariant registry

Stable IDs `INV-<AREA>-<NNN>` with executable checks or explicit pending
markers. Unknown byte ranges live in `unknowns.tsv`.

The `check` column holds the repository-relative path of the executable check
and `fixture` the pinned manifest it runs against; `pending` marks a clause
that is declared but not yet executable.
