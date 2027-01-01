"""Tier C: security descriptor validation and SDS table lookup.

A SECURITY_DESCRIPTOR is 16 bytes: revision u8 at 0 (must be 1), control u8
at 1 (0 none, 1 self-relative, 2 default owner), owner_offset u16 at 2,
group_offset u16 at 4, sacl_offset u16 at 6, dacl_offset u16 at 8, reserved
[2] at 10 (zero), sds_id u32 at 12 (non-zero).

`validate(record, record_size)` reports every field violation. `SdsTable`
indexes descriptors by their sds_id.
"""

from __future__ import annotations

HEADER_SIZE = 16
CONTROL_VALUES = {0, 1, 2}


def validate(record: bytes, record_size: int) -> list[str]:
    """Return findings for a descriptor inside a record of record_size bytes."""
    problems: list[str] = []
    if len(record) < HEADER_SIZE:
        return ["security descriptor is shorter than 16 bytes"]
    revision = record[0]
    control = record[1]
    if revision != 1:
        problems.append(f"revision {revision} is not 1")
    if control not in CONTROL_VALUES:
        problems.append(f"control {control} is not an enumerated value")
    for name, offset_at in (("owner_offset", 2), ("group_offset", 4),
                            ("sacl_offset", 6), ("dacl_offset", 8)):
        offset = int.from_bytes(record[offset_at : offset_at + 2], "big")
        if offset == 0:
            continue
        if offset < HEADER_SIZE:
            problems.append(f"{name} {offset} overlaps the descriptor header")
        elif offset > record_size:
            problems.append(
                f"{name} {offset} lies past the {record_size}-byte record")
    if any(record[10:12]):
        problems.append("reserved bytes are not zero-filled")
    sds_id = int.from_bytes(record[12:16], "big")
    if sds_id == 0:
        problems.append("sds_id must be non-zero")
    return problems


class SdsTable:
    """An index of security descriptors keyed by their sds_id."""

    def __init__(self, descriptors: list[bytes] | None = None) -> None:
        self._by_id: dict[int, bytes] = {}
        for descriptor in descriptors or []:
            if len(descriptor) < HEADER_SIZE:
                continue
            ident = int.from_bytes(descriptor[12:16], "big")
            self._by_id[ident] = descriptor

    def add(self, descriptor: bytes) -> None:
        if len(descriptor) < HEADER_SIZE:
            raise ValueError("security descriptor is shorter than 16 bytes")
        self._by_id[int.from_bytes(descriptor[12:16], "big")] = descriptor

    def get(self, sds_id: int) -> bytes | None:
        return self._by_id.get(sds_id)

    def __len__(self) -> int:
        return len(self._by_id)


def table_from_stream(stream: bytes, record_size: int) -> tuple[SdsTable, list[str]]:
    """Build an SdsTable from a stream of fixed-size records.

    Each record carries its SECURITY_DESCRIPTOR at offset 0 and padding up to
    the record size. Every descriptor is validated inside its record; a valid
    descriptor is indexed by its sds_id (a later record with the same id
    replaces the earlier one), an invalid one is skipped and reported with its
    record index. A trailing partial record is reported as well.
    """
    if record_size < HEADER_SIZE:
        raise ValueError(f"record_size {record_size} is smaller than the descriptor header")
    table = SdsTable()
    findings: list[str] = []
    count = len(stream) // record_size
    for index in range(count):
        block = stream[index * record_size : (index + 1) * record_size]
        problems = validate(block, record_size)
        if problems:
            findings.append(f"record {index}: " + "; ".join(problems))
            continue
        table.add(block[:HEADER_SIZE])
    trailing = len(stream) - count * record_size
    if trailing:
        findings.append(f"trailing {trailing} byte(s) short of a {record_size}-byte record")
    return table, findings
