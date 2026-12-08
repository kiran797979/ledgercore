import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from ledgercore.ledger import Ledger


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "ledger.db"
        self.ledger = Ledger(self.db)
        self.ledger.create_wallet("alice")
        self.ledger.create_wallet("bob")

    def test_double_entry_and_restart(self):
        self.ledger.transfer("treasury", "alice", 10000, "fund")
        first = self.ledger.transfer("alice", "bob", 2500, "pay")
        same = self.ledger.transfer("alice", "bob", 2500, "pay")
        self.assertEqual(first["id"], same["id"])
        reopened = Ledger(self.db)
        self.assertEqual(reopened.account("alice")["balance_cents"], 7500)
        self.assertEqual(reopened.account("bob")["balance_cents"], 2500)
        self.assertTrue(reopened.reconcile()["ok"])
        with self.assertRaises(ValueError):
            reopened.transfer("alice", "bob", 1, "pay")

    def test_concurrent_overspend_and_idempotency(self):
        self.ledger.transfer("treasury", "alice", 1000, "fund")
        def attempt(index):
            try:
                self.ledger.transfer("alice", "bob", 200, f"move-{index}")
                return True
            except ValueError as exc:
                self.assertEqual(str(exc), "insufficient funds")
                return False
        with ThreadPoolExecutor(max_workers=10) as pool:
            results = list(pool.map(attempt, range(10)))
        self.assertEqual(sum(results), 5)
        self.assertEqual(self.ledger.account("alice")["balance_cents"], 0)
        self.assertEqual(self.ledger.account("bob")["balance_cents"], 1000)
        self.assertTrue(self.ledger.reconcile()["ok"])

    def test_concurrent_duplicate_key(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            ids = list(pool.map(lambda _: self.ledger.transfer("treasury", "alice", 100, "duplicate")["id"], range(20)))
        self.assertEqual(len(set(ids)), 1)
        self.assertEqual(self.ledger.account("alice")["balance_cents"], 100)
        self.assertTrue(self.ledger.reconcile()["ok"])

    def test_validation_and_tamper_detection(self):
        for amount in (0, -1, 1.5, True):
            with self.assertRaises(ValueError):
                self.ledger.transfer("treasury", "alice", amount, "invalid")
        with self.assertRaises(ValueError):
            self.ledger.transfer("alice", "alice", 1, "self")
        with closing(sqlite3.connect(self.db)) as connection:
            with connection:
                connection.execute("UPDATE accounts SET balance_cents=99 WHERE id='alice'")
        self.assertFalse(self.ledger.reconcile()["ok"])


if __name__ == "__main__":
    unittest.main()
