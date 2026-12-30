"""Runlist decoding for attribute data runs.

A runlist is a sequence of variable-width entries terminated by a zero header
byte. Each header byte carries two nibbles: the low nibble is the byte width
of the unsigned run length, the high nibble the byte width of the signed LCN
delta. A zero high nibble marks a sparse run (no on-disk cluster).

`decode` returns a list of {"length", "lcn", "sparse"} dictionaries.
"""

from __future__ import annotations


class RunlistError(ValueError):
    """Raised when a runlist is truncated or unterminated."""


def decode(data: bytes) -> list[dict]:
    """Decode a runlist starting at byte 0 of `data`."""
    entries: list[dict] = []
    pos = 0
    lcn = 0
    while True:
        if pos >= len(data):
            raise RunlistError("runlist is not terminated by a zero header byte")
        header = data[pos]
        pos += 1
        if header == 0:
            return entries
        length_size = header & 0x0F
        offset_size = header >> 4
        if length_size == 0:
            raise RunlistError("run entry has a zero length field width")
        if pos + length_size + offset_size > len(data):
            raise RunlistError("run entry is truncated")
        length = int.from_bytes(data[pos : pos + length_size], "little")
        pos += length_size
        if offset_size == 0:
            entries.append({"length": length, "lcn": None, "sparse": True})
            continue
        delta = int.from_bytes(
            data[pos : pos + offset_size], "little", signed=True
        )
        pos += offset_size
        lcn += delta
        entries.append({"length": length, "lcn": lcn, "sparse": False})
