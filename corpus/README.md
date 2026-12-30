# Corpus

Deterministic generator scripts and manifests only; no binary artifacts.

- `generators/generate_index.py` writes one index-entry image.
- `generators/generate_run.py` writes one run-entry image.
- `generators/generate_record.py` writes one record image.
- `generators/generate_volume.py` writes one volume-info image.
- `generators/generate_mft.py` writes one mirror-table entry image.
- `generators/generate_log.py` writes one log-frame image.
- `generators/generate_sys.py` writes one system-info image.
- `generators/generate_header.py` writes a fixed-size header image whose bytes
  follow the declared struct; parameters and seed fully determine the output.
- `manifests/*.json` pin the generator hash, parameters, seed, output size and
  output hash. `published` is always `false`: blobs are reproduced on demand.
- `manifests/*.template.json` is the manifest shape reference and is not a pin.

Reproduce and verify:

    python3 tools/verify_corpus.py
