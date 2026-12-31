"""Tier B transitions: log frame replay ordering and restart points.

Each LOG_FRAME is 24 bytes: lsn u64 at 0, frame_kind u32 at 8, payload_len u32
at 12, crc u16 at 16, flags u16 at 18, reserved [u8;4]. Frame kind 1 is a
checkpoint marker. Replay consumes frames in strictly increasing LSN order and
resumes after the last checkpoint marker.
"""

from __future__ import annotations

FRAME_HEADER_SIZE = 24
LSN_OFFSET = 0
FRAME_KIND_OFFSET = 8
CHECKPOINT_MARKER = 1


class ReplayError(ValueError):
    """Raised when a log frame stream cannot be replayed."""


def _check(frame: bytes) -> None:
    if len(frame) < FRAME_HEADER_SIZE:
        raise ReplayError(
            f"frame of {len(frame)} bytes is shorter than the {FRAME_HEADER_SIZE}-byte header"
        )


def frame_lsn(frame: bytes) -> int:
    _check(frame)
    return int.from_bytes(frame[LSN_OFFSET : LSN_OFFSET + 8], "big")


def frame_kind(frame: bytes) -> int:
    _check(frame)
    return int.from_bytes(frame[FRAME_KIND_OFFSET : FRAME_KIND_OFFSET + 4], "big")


CRC_OFFSET = 16
CRC_SIZE = 2


def frame_checksum(frame: bytes) -> int:
    """Compute the folded byte sum of the frame outside the crc field."""
    body = frame[CRC_OFFSET + CRC_SIZE :] + frame[:CRC_OFFSET]
    return sum(body) & 0xFFFF


def verify_frame(frame: bytes) -> None:
    """Raise ReplayError when the frame crc does not match its contents."""
    _check(frame)
    stored = int.from_bytes(frame[CRC_OFFSET : CRC_OFFSET + CRC_SIZE], "big")
    computed = frame_checksum(frame)
    if stored != computed:
        raise ReplayError(f"frame crc {stored} != computed {computed}")


def replay_until_torn(frames: list[bytes]) -> tuple[list[bytes], int]:
    """Replay ordered frames and stop at the first frame with a bad checksum.

    Returns (applied frames, count of frames dropped after the torn frame).
    """
    ordered = replay(frames)
    applied: list[bytes] = []
    for index, frame in enumerate(ordered):
        try:
            verify_frame(frame)
        except ReplayError:
            return applied, len(ordered) - index
        applied.append(frame)
    return applied, 0


def replay(frames: list[bytes]) -> list[bytes]:
    """Return the frames in ascending LSN order; duplicate LSNs are rejected."""
    seen: set[int] = set()
    for frame in frames:
        lsn = frame_lsn(frame)
        if lsn in seen:
            raise ReplayError(f"duplicate log sequence number {lsn}")
        seen.add(lsn)
    return sorted(frames, key=frame_lsn)


def restart_point(frames: list[bytes]) -> int:
    """Return the LSN of the last checkpoint marker, or 0 when there is none."""
    markers = [frame_lsn(f) for f in frames if frame_kind(f) == CHECKPOINT_MARKER]
    return max(markers) if markers else 0


def frames_since(frames: list[bytes], checkpoint_lsn: int) -> list[bytes]:
    """Return the frames with an LSN strictly greater than checkpoint_lsn, ordered."""
    return [f for f in replay(frames) if frame_lsn(f) > checkpoint_lsn]
