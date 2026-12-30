"""TDD: MFT-style update-sequence (fixup) rules.

Written before tools/fixup.py exists: these tests must fail first and pass
only once the fixup rule is implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import fixup  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    fixup = None


SECTOR = 512
USA_OFFSET = 0x2A
USA_COUNT = 3  # USN + one saved value per sector (2 sectors)


def build_record(tail_a: bytes, tail_b: bytes, usn: int = 0x1234) -> bytes:
    data = bytearray(b"\x11" * (SECTOR * 2))
    data[USA_OFFSET : USA_OFFSET + 2] = usn.to_bytes(2, "little")
    data[USA_OFFSET + 2 : USA_OFFSET + 4] = tail_a
    data[USA_OFFSET + 4 : USA_OFFSET + 6] = tail_b
    data[SECTOR - 2 : SECTOR] = usn.to_bytes(2, "little")
    data[2 * SECTOR - 2 : 2 * SECTOR] = usn.to_bytes(2, "little")
    return bytes(data)


class FixupRules(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(fixup, "tools/fixup.py must exist")
        self.record = build_record(b"\xAA\xBB", b"\xCC\xDD")

    def test_verify_accepts_a_well_formed_update_sequence_array(self) -> None:
        fixup.verify(self.record, USA_OFFSET, USA_COUNT)

    def test_verify_rejects_a_corrupted_sector_tail(self) -> None:
        bad = bytearray(self.record)
        bad[SECTOR - 1] ^= 0xFF
        with self.assertRaises(fixup.FixupError):
            fixup.verify(bytes(bad), USA_OFFSET, USA_COUNT)

    def test_verify_rejects_a_count_that_does_not_match_the_sector_count(self) -> None:
        with self.assertRaises(fixup.FixupError):
            fixup.verify(self.record, USA_OFFSET, 2)

    def test_verify_rejects_an_array_that_does_not_fit_the_record(self) -> None:
        with self.assertRaises(fixup.FixupError):
            fixup.verify(self.record, len(self.record) - 2, USA_COUNT)

    def test_apply_restores_the_saved_sector_tails(self) -> None:
        restored = fixup.apply(self.record, USA_OFFSET, USA_COUNT)
        self.assertEqual(restored[SECTOR - 2 : SECTOR], b"\xAA\xBB")
        self.assertEqual(restored[2 * SECTOR - 2 : 2 * SECTOR], b"\xCC\xDD")
        fixup.verify(self.record, USA_OFFSET, USA_COUNT)

    def test_apply_restores_four_sector_record(self) -> None:
        data = bytearray(b"\x22" * (SECTOR * 4))
        usa_offset = 0x30
        usa_count = 5
        data[usa_offset : usa_offset + 2] = (0x7777).to_bytes(2, "little")
        for i in range(1, usa_count):
            saved = bytes([0x10 + i, 0x20 + i])
            data[usa_offset + 2 * i : usa_offset + 2 * i + 2] = saved
            tail = i * SECTOR - 2
            data[tail : tail + 2] = (0x7777).to_bytes(2, "little")
        raw = bytes(data)
        fixup.verify(raw, usa_offset, usa_count)
        restored = fixup.apply(raw, usa_offset, usa_count)
        self.assertEqual(restored[SECTOR - 2 : SECTOR], b"\x11\x21")


if __name__ == "__main__":
    unittest.main()
