"""TDD: header geometry fields backed by the observation intake (OBS provenance).

The public header struct's geometry fields are backed by the observation
records transferred from the private evidence campaign: the mkntfs matrix
observations record every fixture's boot geometry, and the mft/mftmirr LCN
observations record the first data run those header fields point at.

These tests fail first: the schema still tags those fields DOC until the
observation-backed provenance is applied, and they pass once each field is
tagged OBS and the observation records agree with it.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import idl  # noqa: E402

OBS_FIELDS = {
    "unit_size": "bytes_per_sector",
    "group_size": "sectors_per_cluster",
    "total_units": "total_sectors",
    "index_lcn": "mft_lcn",
    "mirror_lcn": "mftmirr_lcn",
    "record_code": "clusters_per_mft_record_raw",
    "block_code": "clusters_per_index_buffer_raw",
}


def _obs(rel: str) -> dict:
    path = ROOT / "corpus" / "observations" / rel
    return json.loads(path.read_text(encoding="utf-8"))


class HeaderObservationBacking(unittest.TestCase):
    def setUp(self) -> None:
        self.structs, errors = idl.load_schema(ROOT)
        self.assertEqual(errors, [])
        by_name = {s.name: s for s in self.structs}
        self.header = by_name["HEADER"]
        self.matrix = _obs("mkntfs_matrix/observations.json")["observations"]

    def test_header_geometry_fields_carry_observation_provenance(self) -> None:
        for name in OBS_FIELDS:
            field = self.header.field_named(name)
            self.assertIsNotNone(field, name)
            self.assertEqual(field.provenance, "OBS", name)

    def test_observed_boot_geometry_agrees_with_the_build_parameters(self) -> None:
        for fid, record in self.matrix.items():
            boot, params = record["boot"], record["params"]
            self.assertEqual(boot["bytes_per_sector"], params["sector_size"], fid)
            self.assertEqual(
                boot["bytes_per_sector"] * boot["sectors_per_cluster"],
                params["cluster_size"],
                fid,
            )
            self.assertEqual(
                boot["total_sectors"] * boot["bytes_per_sector"],
                boot["volume_bytes"],
                fid,
            )

    def test_observed_mft_locations_match_the_first_data_run(self) -> None:
        mft = _obs("mft_lcn_observations/mft_lcn.json")["fixtures"]
        mirror = _obs("mftmirr_lcn_observations/mftmirr_lcn.json")["fixtures"]
        for fid, record in self.matrix.items():
            self.assertEqual(record["boot"]["mft_lcn"], mft[fid]["first_run_lcn"], fid)
            self.assertEqual(
                record["boot"]["mftmirr_lcn"], mirror[fid]["first_run_lcn"], fid
            )

    def test_observed_record_code_matches_the_record_size(self) -> None:
        for fid, record in self.matrix.items():
            boot = record["boot"]
            raw = boot["clusters_per_mft_record_raw"]
            if raw < 0:
                self.assertEqual(boot["mft_record_bytes"], 1 << (-raw), fid)
            else:
                self.assertEqual(boot["mft_record_bytes"], raw * boot["cluster_bytes"], fid)

    def test_observed_block_code_is_a_signed_size_encoding(self) -> None:
        for fid, record in self.matrix.items():
            boot = record["boot"]
            raw = boot["clusters_per_index_buffer_raw"]
            self.assertIsInstance(raw, int, fid)
            self.assertGreaterEqual(raw, 0, fid)
            self.assertEqual(boot["index_buffer_bytes"], 4096, fid)


if __name__ == "__main__":
    unittest.main()
