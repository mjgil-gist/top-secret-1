"""Tier C: encrypted-file metadata boundary span.

An EFS_HEADER is 16 bytes: efs_marker [u8;4] (fixed signature), version u16,
key_size_bits u16, cipher_suite u32, data_length u32. The encrypted span begins
right after the header and covers data_length bytes; the length must be a
positive multiple of eight and the marker must match.
"""

from __future__ import annotations

HEADER_SIZE = 16
MARKER = b"EFS1"
ALIGN = 8


class EfsError(ValueError):
    """Raised when an EFS boundary header is not valid."""


def enforce(record: bytes) -> bytes:
    """Validate the record ends exactly at the encrypted span; return the span."""
    start, end = span(record)
    if end > len(record):
        raise EfsError(
            f"record of {len(record)} bytes is shorter than the encrypted span end {end}"
        )
    if end < len(record):
        raise EfsError(
            f"record has {len(record) - end} trailing bytes after the encrypted span"
        )
    return record[start:end]


def walk(record: bytes) -> bytes:
    """Return the encrypted span bytes of a record that starts with the header."""
    start, end = span(record)
    if end > len(record):
        raise EfsError(
            f"record of {len(record)} bytes is shorter than the encrypted span end {end}"
        )
    return record[start:end]


def span(header: bytes) -> tuple[int, int]:
    """Return (start, end) of the encrypted span described by the header."""
    if len(header) < HEADER_SIZE:
        raise EfsError("efs header is shorter than 16 bytes")
    if header[0:4] != MARKER:
        raise EfsError(f"efs marker {header[0:4]!r} does not match {MARKER!r}")
    data_length = int.from_bytes(header[12:16], "big")
    if data_length <= 0 or data_length % ALIGN != 0:
        raise EfsError(f"data_length {data_length} is not a positive multiple of {ALIGN}")
    return HEADER_SIZE, HEADER_SIZE + data_length


def walk_records(records: list[bytes]) -> list[dict]:
    """Apply the EFS boundary rule to every record of a walk.

    A record that starts with the EFS marker is encrypted: the record must be
    exactly header plus the declared encrypted span, and the walk yields that
    span. A record that does not start with the marker is plain and passes
    through unchanged. A record that starts with the marker but violates the
    boundary rule is rejected with its findings.
    """
    verdicts: list[dict] = []
    for record in records:
        if not record.startswith(MARKER):
            verdicts.append({"status": "plain", "value": record, "findings": []})
            continue
        try:
            start, end = span(record)
        except EfsError as exc:
            verdicts.append({"status": "reject", "value": None,
                             "findings": [str(exc)]})
            continue
        if end > len(record):
            verdicts.append({"status": "reject", "value": None,
                             "findings": [f"record of {len(record)} bytes is shorter"
                                          f" than the encrypted span end {end}"]})
            continue
        if end < len(record):
            verdicts.append({"status": "reject", "value": None,
                             "findings": [f"record has {len(record) - end} trailing"
                                          f" bytes after the encrypted span"]})
            continue
        verdicts.append({"status": "encrypted", "value": record[start:end],
                         "findings": []})
    return verdicts


def walk_record_list(records: list[bytes]) -> list[dict]:
    """Return the status, value and findings of every record in the walk."""
    return [{"status": v["status"], "value": v["value"], "findings": v["findings"]}
            for v in walk_records(records)]


def walk_accepts(records: list[bytes]) -> bool:
    """True when no record of the walk is rejected by the boundary rule."""
    return not any(v["status"] == "reject" for v in walk_records(records))
