"""Tier B transitions: rename on a FILE_NAME_ATTRIBUTE record.

The record is the 66-byte FILE_NAME_ATTRIBUTE header followed by the UTF-16LE
name of name_length characters. `rename` replaces the name and updates
name_length while leaving the rest of the header untouched.
"""

from __future__ import annotations

HEADER_SIZE = 66
NAME_LENGTH_OFFSET = 0x40
MAX_NAME_CHARS = 255


class NameError_(ValueError):
    """Raised when a rename transition is not allowed."""


def _check(data: bytes) -> None:
    if len(data) < HEADER_SIZE:
        raise NameError_("record is shorter than the file name header")
    length = data[NAME_LENGTH_OFFSET]
    if HEADER_SIZE + 2 * length > len(data):
        raise NameError_(
            f"declared name of {length} characters exceeds the {len(data)}-byte record"
        )


def name(data: bytes) -> str:
    """Return the file name decoded from the declared UTF-16LE slice."""
    _check(data)
    length = data[NAME_LENGTH_OFFSET]
    raw = data[HEADER_SIZE : HEADER_SIZE + 2 * length]
    return raw.decode("utf-16-le")


def rename(data: bytes, new_name: str) -> bytes:
    """Return the record with the file name replaced."""
    _check(data)
    if not new_name:
        raise NameError_("the new name must not be empty")
    if len(new_name) > MAX_NAME_CHARS:
        raise NameError_(f"name of {len(new_name)} characters exceeds {MAX_NAME_CHARS}")
    encoded = new_name.encode("utf-16-le")
    out = bytearray(data[:HEADER_SIZE])
    out[NAME_LENGTH_OFFSET] = len(new_name)
    return bytes(out) + encoded
