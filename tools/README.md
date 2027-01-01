# Tools

Validation, sanitization, and completeness utilities. Python 3 standard library
only; every gate takes `--root PATH` (default: this repository) and exits
non-zero on findings.

| tool | purpose |
|---|---|
| `acceptance.py` | single acceptance entry point: runs every gate and each registry-named check tool, prints one verdict per gate (`--json`, `--with-tests`) |
| `invariant_runner.py` | shared check-tool boilerplate: enum lookup, fixture reproduction, `run_all`, CLI |
| `idl.py` | parser for the schema layout definitions (shared, not a gate) |
| `check_provenance.py` | every schema field and invariant row carries a valid tag |
| `check_registry.py` | invariant IDs, conformance tiers, unknown-range registry |
| `sanitize.py` | abstract-format gate; reports location and rule only, never content |
| `verify_corpus.py` | re-runs generators and checks manifest hashes against the schema |
| `check_observations.py` | observation intake: manifest, hashes, documented schema ids and agreement state of `corpus/observations/` |
| `check_sys_invariants.py` | executable checks `INV-SYS-001`..`004` |
| `check_log_invariants.py` | executable checks `INV-LOG-001`..`004` |
| `check_mft_invariants.py` | executable checks `INV-MFT-001`..`004` |
| `check_volume_invariants.py` | executable checks `INV-VOL-001`..`004` |
| `check_record_invariants.py` | executable checks `INV-REC-001`..`004` |
| `check_run_invariants.py` | executable checks `INV-RUN-001`..`004`; enum sets from `schema/enums.json` |
| `check_index_invariants.py` | executable checks `INV-IDX-001`..`003`; flags validated against `schema/enums.json` |
| `layout.py` | shared struct byte view (field offsets, big-endian, signed by `i*` type) |
| `check_header_invariants.py` | executable checks `INV-HDR-001`, `INV-HDR-002` against a reproduced fixture (`--manifest`, `--input`, `--only`) |
| `spec_values.py` | shared machine-readable constants (marker signature, entry prefix) for generator and checks |
| `dashboard.py` | completeness metrics over schema bytes, value sets, invariants, transitions; fails on regressions against `reports/baseline.json` (`--update-baseline`, `--json`, `--explain` per-struct breakdown, `--strict` target gate) |

Local run:

    python3 tools/check_provenance.py
    python3 tools/check_registry.py
    python3 tools/sanitize.py
    python3 tools/verify_corpus.py
    python3 tools/check_header_invariants.py
    python3 tools/check_index_invariants.py
    python3 tools/check_run_invariants.py
    python3 tools/check_record_invariants.py
    python3 tools/dashboard.py            # --strict fails while any unknown remains
    python3 tools/acceptance.py     # add --with-tests for the full verdict
    python3 -m unittest discover -s tests
