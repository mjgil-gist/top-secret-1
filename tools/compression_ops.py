"""Tier B transitions: compression unit rules on decoded runlists.

For a compressed attribute, dense and sparse runs are laid out in whole
compression units: every run length must be a multiple of the unit size in
clusters. `validate_runs` reports violations; `map_units` expands the runs to
one record per compression unit.
"""

from __future__ import annotations


class CompressionError(ValueError):
    """Raised when a runlist violates the compression unit rules."""


def unit_size(cluster_size: int, compression_unit: int) -> int:
    """Return the compression unit size in bytes (cluster_size * 2**unit)."""
    if cluster_size <= 0 or compression_unit < 0:
        raise CompressionError("cluster size must be positive and the unit exponent >= 0")
    return cluster_size << compression_unit


def validate_runs(entries: list[dict], unit_clusters: int) -> list[str]:
    """Report runs whose length is not a multiple of the compression unit."""
    if unit_clusters <= 0:
        raise CompressionError("compression unit in clusters must be positive")
    findings: list[str] = []
    for index, entry in enumerate(entries):
        length = int(entry.get("length", 0))
        if length % unit_clusters != 0:
            findings.append(
                f"run {index} length {length} is not aligned to a {unit_clusters}-cluster unit"
            )
    return findings


def map_units(entries: list[dict], unit_clusters: int) -> list[dict]:
    """Expand runs to one record per compression unit."""
    findings = validate_runs(entries, unit_clusters)
    if findings:
        raise CompressionError(findings[0])
    units: list[dict] = []
    start = 0
    for entry in entries:
        length = int(entry["length"])
        sparse = bool(entry.get("sparse"))
        lcn = entry.get("lcn")
        for offset in range(0, length, unit_clusters):
            units.append({
                "start_vcn": start + offset,
                "length": unit_clusters,
                "lcn": None if sparse or lcn is None else int(lcn) + offset,
                "sparse": sparse,
            })
        start += length
    return units
