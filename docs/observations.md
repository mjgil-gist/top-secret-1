# Observation intake (abstract)

The clean output surface carries sanitized, normalized observation records
under `corpus/observations/`. They are produced by the private evidence
campaign and transferred across the boundary in one pinned step.

## What is in the intake

- `corpus/observations/MANIFEST.json` — schema `observation-intake/1`. Pins
  the transfer: the upstream campaign commit, the export-manifest digest,
  the artifact count, and for every artifact its path, size, sha256 and
  declared schema id.
- the artifacts themselves — JSON observation reports, TSV projections, and
  no other file types. No raw images, binaries, symbol material, disassembly,
  or third-party source text are ever transferred.
- `docs/observation-schemas.md` — the documented schema id of every record
  and the meaning of its fields.

## Gate

`tools/check_observations.py` re-verifies the intake on every run:

- the manifest matches the files on disk (count, paths, sizes, sha256);
- no path escapes the intake directory and no file is unlisted;
- every declared schema id equals the `schema` field in the record and is
  documented in `docs/observation-schemas.md`;
- records that state an agreement outcome (`all_agree`, `all_equal`) agree,
  and `fixture_count` agrees with the `fixtures` collection;
- `generated_by` is a relative path and `generated_by_sha256` is a sha256.

The gate runs inside `tools/acceptance.py` and in both CI workflows.

## How observations back the specification

An observation record is evidence, not a claim. A field or rule is backed by
the intake when its provenance tag in `schema/format.idl` is `OBS`; changing
a tag is a change proposal like any other, so it needs the recorded
red-then-green evidence and the claim row that the rest of the surface
carries. An observation that is not (yet) tied to a field stays in the
intake and is reported by its schema id only; it is never silently promoted.
