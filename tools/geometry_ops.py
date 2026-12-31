"""Geometry constraints over the boot header and the volume-info geometry.

The boot header declares the unit size, the group size and the total unit
count of the volume; the volume-info declares the sector size, the sectors per
logical unit, the unit count and the offset of the record area. The two must
describe the same geometry:

  * the header total unit count equals the volume unit count
  * the unit is a whole number of groups (group size divides the unit size)
  * every unit reference (index, mirror, journal) lies inside the declared
    unit span [0, total_units)
  * the record area starts inside the volume byte span
    (record_offset < unit_count * logical unit size)
"""

from __future__ import annotations

from layout import View


def logical_unit(volume: View) -> int:
    """Logical unit size in bytes: sector size times sectors per unit."""
    return volume.integer("sector_size") * volume.integer("sectors_per_unit")


def geometry(header: View, volume: View) -> dict:
    """Both sides of the geometry, in bytes and in units."""
    unit_count = volume.integer("unit_count")
    unit = logical_unit(volume)
    return {
        "unit_size": header.integer("unit_size"),
        "group_size": header.integer("group_size"),
        "total_units": header.integer("total_units"),
        "sector_size": volume.integer("sector_size"),
        "sectors_per_unit": volume.integer("sectors_per_unit"),
        "logical_unit": unit,
        "unit_count": unit_count,
        "record_offset": volume.integer("record_offset"),
        "byte_span": unit_count * unit,
    }


def reference_in_span(header: View, lcn: int) -> bool:
    """True when a unit reference lies inside the declared unit span."""
    total_units = header.integer("total_units")
    return 0 <= lcn < total_units


def check(header: View, volume: View) -> list[str]:
    """Return findings for every geometry rule the two structs violate."""
    findings: list[str] = []
    total_units = header.integer("total_units")
    unit_count = volume.integer("unit_count")
    unit_size = header.integer("unit_size")
    group_size = header.integer("group_size")

    if total_units <= 0:
        findings.append("total_units must be positive")
    if total_units != unit_count:
        findings.append(
            f"total_units {total_units} does not equal the volume unit_count {unit_count}"
        )
    for field in ("index_lcn", "mirror_lcn", "journal_lcn"):
        value = header.integer(field)
        if not reference_in_span(header, value):
            findings.append(
                f"{field} {value} lies outside the declared unit span [0, {total_units})"
            )
    if group_size <= 0:
        findings.append(f"group_size {group_size} must be positive")
    elif unit_size <= 0 or unit_size % group_size:
        findings.append(
            f"group_size {group_size} does not divide the unit size {unit_size}"
        )
    span = unit_count * logical_unit(volume)
    record_offset = volume.integer("record_offset")
    if record_offset < 0 or record_offset >= span:
        findings.append(
            f"record_offset {record_offset} lies outside the volume byte span {span}"
        )
    return findings
