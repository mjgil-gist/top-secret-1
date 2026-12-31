"""Tier B transitions: attribute insertion into an MFT record attribute area.

`insert` appends one attribute record after the existing attribute list,
aligned to eight bytes, growing `used_size` while staying inside the record
allocation. The attribute list starts at `first_attr_offset`.
"""

from __future__ import annotations

ALIGN = 8
HEADER_SIZE = 16
USED_SIZE_OFFSET = 0x26


class AttrInsertError(ValueError):
    """Raised when an attribute cannot be inserted into the record."""


def insert(
    record: bytes,
    first_attr_offset: int,
    used_size: int,
    new_attribute: bytes,
    alloc_size: int | None = None,
) -> tuple[bytes, int]:
    """Insert new_attribute into the record, returning (record, new used_size)."""
    if alloc_size is None:
        alloc_size = len(record)
    if len(new_attribute) < HEADER_SIZE:
        raise AttrInsertError(
            f"attribute of {len(new_attribute)} bytes is shorter than the {HEADER_SIZE}-byte header"
        )
    if len(new_attribute) % ALIGN != 0:
        raise AttrInsertError(
            f"attribute length {len(new_attribute)} is not {ALIGN}-byte aligned"
        )
    if used_size < first_attr_offset:
        raise AttrInsertError("used_size precedes the first attribute offset")
    start = used_size + ((ALIGN - used_size % ALIGN) % ALIGN)
    end = start + len(new_attribute)
    if end > alloc_size or end > len(record):
        raise AttrInsertError(
            f"inserting {len(new_attribute)} bytes at {start} overruns allocation {alloc_size}"
        )
    out = bytearray(record)
    out[start:end] = new_attribute
    out[USED_SIZE_OFFSET : USED_SIZE_OFFSET + 2] = end.to_bytes(2, "big")
    return bytes(out), end
