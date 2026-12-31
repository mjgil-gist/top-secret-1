"""Tier B transitions: resident attribute value extension.

A resident attribute record is ATTRIBUTE_HEADER (16 bytes) followed by
RESIDENT_ATTRIBUTE (8 bytes) followed by the value. `append_value` grows
RESIDENT_ATTRIBUTE.value_length and copies the new bytes right after the
existing value, inside the record_length envelope.
"""

from __future__ import annotations

HEADER_SIZE = 16
RECORD_LENGTH_OFFSET = 0x04
NON_RESIDENT_OFFSET = 0x08
VALUE_LENGTH_OFFSET = 0x10
VALUE_OFFSET_OFFSET = 0x14


class AttributeError_(ValueError):
    """Raised when a resident attribute transition is not allowed."""


def _u32(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 4], "big")


def _u16(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 2], "big")


def value(data: bytes) -> bytes:
    """Return the resident value slice declared by the record."""
    if len(data) < HEADER_SIZE + 8:
        raise AttributeError_("record is shorter than the attribute header and body")
    if data[NON_RESIDENT_OFFSET] != 0:
        raise AttributeError_("attribute is non-resident and has no inline value")
    length = _u32(data, VALUE_LENGTH_OFFSET)
    offset = _u16(data, VALUE_OFFSET_OFFSET)
    if offset + length > len(data):
        raise AttributeError_("declared value slice exceeds the record")
    return data[offset : offset + length]


def append_value(data: bytes, extra: bytes) -> bytes:
    """Append extra bytes to the resident value, updating value_length."""
    if data[NON_RESIDENT_OFFSET] != 0:
        raise AttributeError_("cannot extend a non-resident attribute inline")
    record_length = _u32(data, RECORD_LENGTH_OFFSET)
    value_length = _u32(data, VALUE_LENGTH_OFFSET)
    value_offset = _u16(data, VALUE_OFFSET_OFFSET)
    end = value_offset + value_length + len(extra)
    if end > record_length or end > len(data):
        raise AttributeError_(
            f"extended value ends at {end}, past record_length {record_length}"
        )
    out = bytearray(data)
    out[value_offset + value_length : end] = extra
    out[VALUE_LENGTH_OFFSET : VALUE_LENGTH_OFFSET + 4] = (
        value_length + len(extra)
    ).to_bytes(4, "big")
    return bytes(out)
