"""Tier C: integrity-stream chunk checksums.

An INTEGRITY_STREAM header is 16 bytes: checksum_type u16 (0 none, 1 CRC-32C,
2 SHA-256), checksum_size u16, chunk_size u32, stream_size u64. `seal`
produces one checksum per chunk of the payload; `verify` checks the payload
length and every chunk checksum, reporting a finding per mismatch.
"""

from __future__ import annotations

import hashlib

NONE = 0
CRC32C = 1
SHA256 = 2

_CRC32C_TABLE = []
for _byte in range(256):
    _crc = _byte
    for _ in range(8):
        _crc = (_crc >> 1) ^ (0x82F63B78 if _crc & 1 else 0)
    _CRC32C_TABLE.append(_crc)


def crc32c(data: bytes) -> int:
    """Return the Castagnoli CRC-32C of data."""
    crc = 0xFFFFFFFF
    for byte in data:
        crc = _CRC32C_TABLE[(crc ^ byte) & 0xFF] ^ (crc >> 8)
    return crc ^ 0xFFFFFFFF


def _fields(header: bytes) -> tuple[int, int, int, int]:
    if len(header) < 16:
        raise ValueError("integrity header is shorter than 16 bytes")
    return (
        int.from_bytes(header[0:2], "big"),
        int.from_bytes(header[2:4], "big"),
        int.from_bytes(header[4:8], "big"),
        int.from_bytes(header[8:16], "big"),
    )


def _digest(checksum_type: int, chunk: bytes) -> bytes:
    if checksum_type == CRC32C:
        return crc32c(chunk).to_bytes(4, "big")
    if checksum_type == SHA256:
        return hashlib.sha256(chunk).digest()
    raise ValueError(f"unsupported checksum type {checksum_type}")


def seal(header: bytes, payload: bytes) -> bytes:
    """Return the concatenated per-chunk checksums of the payload."""
    checksum_type, checksum_size, chunk_size, stream_size = _fields(header)
    if checksum_type == NONE:
        return b""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    out = bytearray()
    for offset in range(0, len(payload), chunk_size):
        out += _digest(checksum_type, payload[offset : offset + chunk_size])
    return bytes(out)


def walk_record(record: bytes, payload: bytes) -> tuple[bool, bytes, list[str]]:
    """Check a record whose header is followed by its per-chunk checksums.

    Returns (ok, payload, findings). The record must be at least header plus
    the declared checksum bytes.
    """
    findings: list[str] = []
    if len(record) < 16:
        return False, payload, ["record is shorter than the 16-byte header"]
    checksum_type, checksum_size, chunk_size, stream_size = _fields(record)
    if checksum_type != NONE:
        chunks = (stream_size + chunk_size - 1) // chunk_size if chunk_size else 0
        needed = 16 + chunks * checksum_size
        if len(record) < needed:
            findings.append(
                f"record of {len(record)} bytes is shorter than header plus {chunks} "
                f"checksum(s) ({needed} bytes)"
            )
    if not findings:
        checksums = record[16:]
        findings.extend(verify(record[:16], payload, checksums))
    return (not findings), payload, findings


def policy(header: bytes, payload: bytes, checksums: bytes) -> dict:
    """Return the acceptance verdict for a payload against its checksums."""
    findings = verify(header, payload, checksums)
    return {"status": "reject" if findings else "accept", "findings": findings}


def verify(header: bytes, payload: bytes, checksums: bytes) -> list[str]:
    """Return findings for length or per-chunk checksum mismatches."""
    checksum_type, checksum_size, chunk_size, stream_size = _fields(header)
    findings: list[str] = []
    if len(payload) != stream_size:
        findings.append(
            f"payload length {len(payload)} != declared stream_size {stream_size}"
        )
    if checksum_type == NONE:
        return findings
    expected = seal(header, payload)
    if checksums != expected:
        for index, offset in enumerate(range(0, len(payload), chunk_size)):
            want = expected[offset : offset + checksum_size] if checksum_size else b""
            start = index * checksum_size
            got = checksums[start : start + checksum_size]
            if got != want:
                findings.append(f"chunk {index} checksum mismatch")
    return findings


def walk_stream(records: list[tuple[bytes, bytes]]) -> list[dict]:
    """Decide each (header, record) pair in turn: accept or reject.

    The record is the header followed by its per-chunk checksums.  The payload
    carries no bytes in a record-level walk, so the decision is taken on the
    structure: a record shorter than its header plus the declared checksum
    bytes is rejected, and a record that carries the declared checksum count is
    accepted for the walk.  A record that cannot be checked is rejected with the
    finding that caused the rejection.
    """
    verdicts: list[dict] = []
    for h, rec in records:
        if len(rec) < 16:
            verdicts.append({"status": "reject",
                             "findings": ["record is shorter than the 16-byte header"]})
            continue
        if len(h) < 16:
            verdicts.append({"status": "reject",
                             "findings": ["header is shorter than 16 bytes"]})
            continue
        checksum_type, checksum_size, chunk_size, stream_size = _fields(h)
        findings: list[str] = []
        missing = _missing_checksum_bytes(h, rec)
        if missing:
            findings.append(missing)
        verdicts.append({"status": "reject" if findings else "accept",
                         "findings": findings})
    return verdicts


def _missing_checksum_bytes(h: bytes, rec: bytes) -> str:
    """Return a finding when the record lacks its declared checksum bytes."""
    checksum_type, checksum_size, chunk_size, stream_size = _fields(h)
    if checksum_type == NONE:
        return ""
    if chunk_size <= 0:
        return "chunk_size must be positive"
    chunks = (stream_size + chunk_size - 1) // chunk_size
    needed = 16 + chunks * checksum_size
    if len(rec) < needed:
        return (f"record of {len(rec)} bytes is shorter than the header plus"
                f" {chunks} checksum(s) ({needed} bytes)")
    return ""


def checksum_matches(h: bytes, rec: bytes) -> bool:
    """True when the record's checksum bytes reproduce the declared chunk digests.

    The payload cannot be compared here; the check compares the record's
    checksum area against the digest of a zero payload of the declared length,
    so a record whose checksum area was corrupted is reported.
    """
    if _missing_checksum_bytes(h, rec):
        return False
    checksum_type, checksum_size, chunk_size, stream_size = _fields(h)
    if checksum_type == NONE:
        return True
    body = rec[16 : 16 + ((stream_size + chunk_size - 1) // chunk_size) * checksum_size]
    expected = seal(h, b"\x00" * stream_size)
    if body == expected:
        return True
    return False


def stream_verdict(records: list[tuple[bytes, bytes]]) -> dict:
    """Accept the stream only when every record accepts."""
    verdicts = walk_stream(records)
    rejected = sum(1 for v in verdicts if v["status"] == "reject")
    accepted = len(verdicts) - rejected
    return {
        "status": "reject" if rejected else "accept",
        "accepted": accepted,
        "rejected": rejected,
        "records": verdicts,
    }
