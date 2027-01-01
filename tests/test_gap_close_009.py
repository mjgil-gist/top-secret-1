"""TDD: close the declared c-txf gap.

Gap: a transaction manager drives begin/commit/rollback over replayed log
frames. The manager owns a set of TXF_TRANSACTION records (version, tx_state,
tx_id, isolation_level, log_frame_lsn) and the LOG_FRAME stream of the closing
frames: begin creates an active record at the start LSN, commit appends a
commit frame (flags 1) and moves the record to committed, rollback appends a
rollback frame (flags 2) and moves the record to rolled back. Only an active
transaction may commit or roll back, frame LSNs increase strictly, and every
round-tripped record agrees with the replayed outcome of the frame stream.

Written before txf_ops.TransactionManager exists: these tests fail first and
pass only once implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import txf_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    txf_ops = None

import txn_replay  # noqa: E402


class TransactionManager(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(txf_ops, "tools/txf_ops.py must exist")
        if not hasattr(txf_ops, "TransactionManager"):
            self.fail("txf_ops.TransactionManager must exist")

    def test_begin_creates_an_active_record_at_the_start_lsn(self) -> None:
        manager = txf_ops.TransactionManager()
        record = manager.begin(7, 100)
        self.assertEqual(len(record), 24)
        self.assertEqual(txf_ops.state_of(record), "active")
        self.assertEqual(int.from_bytes(record[4:12], "big"), 7)
        self.assertEqual(int.from_bytes(record[16:24], "big"), 100)
        self.assertEqual(int.from_bytes(record[12:16], "big"), 0)

    def test_commit_appends_a_commit_frame_and_commits_the_record(self) -> None:
        manager = txf_ops.TransactionManager()
        manager.begin(7, 100)
        record = manager.commit(7, 120)
        self.assertEqual(txf_ops.state_of(record), "committed")
        frames = manager.frames()
        self.assertEqual(len(frames), 1)
        self.assertEqual(int.from_bytes(frames[0][18:20], "big"), 1)
        self.assertEqual(txn_replay.outcome(frames, record), "committed")
        self.assertEqual(txf_ops.consistent(record, txn_replay.outcome(frames, record)), [])

    def test_rollback_appends_a_rollback_frame_and_rolls_the_record_back(self) -> None:
        manager = txf_ops.TransactionManager()
        manager.begin(9, 100)
        record = manager.rollback(9, 140)
        self.assertEqual(txf_ops.state_of(record), "rolled_back")
        frames = manager.frames()
        self.assertEqual(int.from_bytes(frames[0][18:20], "big"), 2)
        self.assertEqual(txn_replay.outcome(frames, record), "rolled_back")

    def test_an_open_transaction_replays_as_active(self) -> None:
        manager = txf_ops.TransactionManager()
        record = manager.begin(5, 100)
        self.assertEqual(txn_replay.outcome(manager.frames(), record), "active")

    def test_committing_an_unknown_transaction_is_rejected(self) -> None:
        manager = txf_ops.TransactionManager()
        with self.assertRaises(txf_ops.TxError):
            manager.commit(42, 120)

    def test_a_closed_transaction_can_not_commit_again(self) -> None:
        manager = txf_ops.TransactionManager()
        manager.begin(7, 100)
        manager.commit(7, 120)
        with self.assertRaises(txf_ops.TxError):
            manager.commit(7, 130)

    def test_a_rolled_back_transaction_can_not_commit(self) -> None:
        manager = txf_ops.TransactionManager()
        manager.begin(7, 100)
        manager.rollback(7, 110)
        with self.assertRaises(txf_ops.TxError):
            manager.commit(7, 120)

    def test_frame_lsns_increase_strictly(self) -> None:
        manager = txf_ops.TransactionManager()
        manager.begin(1, 100)
        manager.begin(2, 105)
        manager.commit(1, 120)
        with self.assertRaises(txf_ops.TxError):
            manager.commit(2, 120)
        self.assertEqual(txf_ops.state_of(manager.commit(2, 121)), "committed")

    def test_every_transaction_round_trips_through_its_own_frame_stream(self) -> None:
        for closing in ("commit", "rollback"):
            manager = txf_ops.TransactionManager()
            manager.begin(1, 100)
            record = getattr(manager, closing)(1, 130)
            outcome = txn_replay.outcome(manager.frames(), record)
            self.assertEqual(outcome, "committed" if closing == "commit" else "rolled_back")
            self.assertEqual(txf_ops.consistent(record, outcome), [], record)

    def test_an_open_transaction_round_trips_as_active_with_empty_frames(self) -> None:
        manager = txf_ops.TransactionManager()
        record = manager.begin(1, 100)
        outcome = txn_replay.outcome(manager.frames(), record)
        self.assertEqual(outcome, "active")
        self.assertEqual(txf_ops.consistent(record, outcome), [], record)

    def test_the_same_transaction_id_can_not_be_begun_twice(self) -> None:
        manager = txf_ops.TransactionManager()
        manager.begin(7, 100)
        with self.assertRaises(txf_ops.TxError):
            manager.begin(7, 110)

    def test_a_begin_lsn_below_the_last_frame_lsn_is_rejected(self) -> None:
        manager = txf_ops.TransactionManager()
        manager.begin(1, 100)
        manager.commit(1, 120)
        with self.assertRaises(txf_ops.TxError):
            manager.begin(2, 110)


if __name__ == "__main__":
    unittest.main()
