"""TDD: cross-structure chain fixture (record -> attribute -> runlist -> index)
and the per-structure version matrix.

Written before corpus/generators/generate_chain.py, tools/chain_check.py,
the chain manifest and the struct coverage in schema/version_matrix.json
exist: these tests fail first and pass only once implemented.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import chain_check  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    chain_check = None

try:
    import version_matrix  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    version_matrix = None

CHAIN_MANIFEST = ROOT / "corpus" / "manifests" / "chain-001.json"


def reproduce_chain() -> bytes:
    manifest = json.loads(CHAIN_MANIFEST.read_text())
    generator = ROOT / manifest["generator"]["path"]
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "chain.bin"
        cmd = [sys.executable, str(generator), "--out", str(out), "--seed",
               str(manifest["seed"])]
        for key, value in sorted(manifest["parameters"].items()):
            cmd += ["--" + key.replace("_", "-"), str(value)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise AssertionError(proc.stderr)
        return out.read_bytes()


class ChainFixture(unittest.TestCase):
    def test_manifest_and_generator_exist(self) -> None:
        self.assertTrue(CHAIN_MANIFEST.is_file(), "chain-001.json missing")
        manifest = json.loads(CHAIN_MANIFEST.read_text())
        self.assertTrue((ROOT / manifest["generator"]["path"]).is_file())

    def test_chain_length_and_manifest_hash(self) -> None:
        manifest = json.loads(CHAIN_MANIFEST.read_text())
        data = reproduce_chain()
        self.assertEqual(len(data), 1024)
        import hashlib
        self.assertEqual(hashlib.sha256(data).hexdigest(),
                         manifest["outputs"][0]["sha256"])

    def test_chain_check_passes_on_the_fixture(self) -> None:
        self.assertIsNotNone(chain_check, "tools/chain_check.py must exist")
        findings = chain_check.verify(ROOT)
        self.assertEqual(findings, [], findings)

    def test_chain_check_reports_a_broken_index_reference(self) -> None:
        self.assertIsNotNone(chain_check)
        data = bytearray(reproduce_chain())
        # the trailing INDEX_ENTRY starts at used_size - 16; used_size sits at
        # MFT_RECORD_HEADER.used_size = 0x18..0x1C
        used = int.from_bytes(data[0x18:0x1C], "big")
        entry = used - 16
        data[entry] ^= 0xFF
        findings = chain_check.check_bytes(ROOT, bytes(data))
        self.assertTrue(any("file_reference" in f for f in findings), findings[:6])

    def test_chain_check_reports_a_broken_runlist(self) -> None:
        self.assertIsNotNone(chain_check)
        data = bytearray(reproduce_chain())
        # corrupt the run header so the runlist decoder sees a truncated entry
        pos = chain_check.runlist_offset(ROOT, bytes(data))
        data[pos] = 0x00
        findings = chain_check.check_bytes(ROOT, bytes(data))
        self.assertTrue(any("runlist" in f for f in findings), findings)


class VersionMatrixStructs(unittest.TestCase):
    def test_every_schema_struct_is_declared_by_version_2_0(self) -> None:
        self.assertIsNotNone(version_matrix, "tools/version_matrix.py must exist")
        import idl
        structs, _ = idl.load_schema(ROOT)
        missing = [s.name for s in structs
                   if not version_matrix.struct_supported(ROOT, 2, 0, s.name)]
        self.assertEqual(missing, [], missing)

    def test_unknown_struct_is_not_supported(self) -> None:
        self.assertIsNotNone(version_matrix)
        self.assertFalse(version_matrix.struct_supported(ROOT, 2, 0, "NOT_A_STRUCT"))

    def test_version_1_0_declares_only_the_foundation_structs(self) -> None:
        self.assertIsNotNone(version_matrix)
        self.assertTrue(version_matrix.struct_supported(ROOT, 1, 0, "HEADER"))
        self.assertFalse(version_matrix.struct_supported(ROOT, 1, 0, "USN_RECORD"))


if __name__ == "__main__":
    unittest.main()
