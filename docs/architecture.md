# Architecture (abstract)

This repository is the clean output surface. It contains only:

- specification text and machine-readable schemas,
- invariant identifiers and test generators,
- deterministic manifests with hashes,
- sanitized, normalized observation records (`corpus/observations/`, pinned by an intake manifest, see `docs/observations.md` and `docs/observation-schemas.md`),
- validation tooling.

Evidence, reference environments, third-party implementation material, raw
inputs, and campaign state stay on a separate private host. Nothing crosses
into this repository except reviewed, sanitized records and generator
scripts. The repository must remain fully meaningful and runnable on its own.
