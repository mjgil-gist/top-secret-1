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


def walk_stream(records: list[bytes]) -> list[dict]:
    """Decide each record-level integrity record: accept or reject.

    A record is the 16-byte header, the declared stream bytes, and the
    per-chunk checksums of that stream. A record that is shorter than its
    header, shorter than its declared payload, or whose checksums do not match
    the payload is rejected with the findings that caused the rejection.
    """
    verdicts: list[dict] = []
    for rec in records:
        if len(rec) < 16:
            verdicts.append({"status": "reject",
                             "findings": ["record is shorter than the 16-byte header"]})
            continue
        h = rec[:16]
        checksum_type, checksum_size, chunk_size, stream_size = _fields(h)
        payload_start = 16
        payload_end = payload_start + stream_size
        if len(rec) < payload_end:
            verdicts.append({
                "status": "reject",
                "findings": [
                    f"record of {len(rec)} bytes is shorter than its declared"
                    f" payload of {stream_size} bytes"
                ],
            })
            continue
        payload = rec[payload_start:payload_end]
        checksums = rec[payload_end:]
        findings = verify(h, payload, checksums)
        verdicts.append({"status": "reject" if findings else "accept",
                         "findings": findings})
    return verdicts


def stream_verdict(records: list[bytes]) -> dict:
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
