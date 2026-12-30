# Schema (single source of truth)

This directory holds the clean-room machine-readable layout definitions.
Every field carries a provenance tag and every unverified range is declared
with an `UNK-*` identifier.

Layout subset understood by `tools/idl.py`:

    struct NAME @0xBASE size N {
      0xOFF  TYPE  field_name  ; PROVENANCE
    }

- `TYPE` is a scalar width (`u8`..`i64`) or a fixed array `[u8; N]`.
- `PROVENANCE` is `DOC`, `OBS`, `INF`, or an `UNK-nnnn` identifier registered
  in `invariants/unknowns.tsv`.
- Unknown regions are registered in `invariants/unknowns.tsv` (currently none
  remain: every region is declared with a typed field and a matching rule).

Value sets and operational transitions are machine-readable companions:

- `enums.json` — enumerated values per field with their assigned meaning;
  values whose meaning is not yet assigned use `UNK`.
- `transitions.json` — abstract transition ids; coverage is recorded by
  `transitions/fixtures/*.json` naming those ids.
