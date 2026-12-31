"""Tier C: USN journal operations over USN_RECORD entries.

USN_RECORD layout (60 bytes, big-endian): record_length u32 at 0, usn u64 at
24, reason u32 at 40, file_reference u64 at 8, parent_reference u64 at 16,
file_name_length u16 at 56, file_name_offset u16 at 58. A journal keeps the
records in strictly increasing USN order and supports lookups by file
reference and reason, plus truncation below a retention USN.
"""

from __future__ import annotations

RECORD_SIZE = 60
RECORD_LENGTH_OFFSET = 0
FILE_REFERENCE_OFFSET = 8
PARENT_REFERENCE_OFFSET = 16
USN_OFFSET = 24
REASON_OFFSET = 40


class JournalError(ValueError):
    """Raised when a USN record cannot be appended to the journal."""


def usn_of(record: bytes) -> int:
    return int.from_bytes(record[USN_OFFSET : USN_OFFSET + 8], "big")


def file_reference_of(record: bytes) -> int:
    return int.from_bytes(record[FILE_REFERENCE_OFFSET : FILE_REFERENCE_OFFSET + 8], "big")


def reason_of(record: bytes) -> int:
    return int.from_bytes(record[REASON_OFFSET : REASON_OFFSET + 4], "big")


def _check(record: bytes) -> None:
    if len(record) < RECORD_SIZE:
        raise JournalError(f"record of {len(record)} bytes is shorter than {RECORD_SIZE}")
    declared = int.from_bytes(record[RECORD_LENGTH_OFFSET : RECORD_LENGTH_OFFSET + 4], "big")
    if declared != len(record):
        raise JournalError(
            f"record_length {declared} does not match the {len(record)}-byte record"
        )


class Journal:
    """An in-memory USN journal with strictly increasing sequence numbers."""

    def __init__(self) -> None:
        self._records: list[bytes] = []

    def __len__(self) -> int:
        return len(self._records)

    def append(self, record: bytes) -> None:
        _check(record)
        usn = usn_of(record)
        if self._records and usn <= usn_of(self._records[-1]):
            raise JournalError(
                f"usn {usn} does not exceed the last usn {usn_of(self._records[-1])}"
            )
        self._records.append(record)

    def records(self) -> list[bytes]:
        return list(self._records)

    def by_file_reference(self, file_reference: int) -> list[bytes]:
        return [r for r in self._records if file_reference_of(r) == file_reference]

    def by_reason(self, reason: int) -> list[bytes]:
        return [r for r in self._records if reason_of(r) == reason]

    def to_bytes(self) -> bytes:
        """Serialize the journal as the concatenation of its records."""
        return b"".join(self._records)

    @classmethod
    def from_bytes(cls, raw: bytes) -> "Journal":
        """Load a journal from a serialized buffer; records must tile it exactly."""
        journal = cls()
        offset = 0
        while offset < len(raw):
            if len(raw) - offset < RECORD_SIZE:
                raise JournalError(
                    f"truncated record at offset {offset}: {len(raw) - offset} bytes remain")
            record = raw[offset : offset + RECORD_SIZE]
            journal.append(record)
            offset += RECORD_SIZE
        return journal

    def compact(self, retention_usn: int) -> int:
        """Drop records below retention_usn and return the number dropped."""
        return self.truncate_below(retention_usn)

    def truncate_below(self, retention_usn: int) -> int:
        """Drop records with a USN below retention_usn; return the count dropped."""
        kept = [r for r in self._records if usn_of(r) >= retention_usn]
        dropped = len(self._records) - len(kept)
        self._records = kept
        return dropped


def save_journal(path, journal: "Journal") -> None:
    """Write the journal's records to disk as one concatenated buffer."""
    data = journal.to_bytes()
    with open(path, "wb") as handle:
        handle.write(data)


def load_journal(path) -> "Journal":
    """Load a journal from disk; a missing file yields an empty journal."""
    from pathlib import Path

    target = Path(path)
    if not target.exists():
        return Journal()
    return Journal.from_bytes(target.read_bytes())


def retention_for(journal: "Journal", window: int) -> int:
    """Return the retention USN: the newest record minus the retention window."""
    records = journal.records()
    if not records:
        return 0
    newest = usn_of(records[-1])
    return max(newest - window, 0)
