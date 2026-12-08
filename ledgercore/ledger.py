"""Atomic SQLite wallet transfers with double-entry journal."""

from __future__ import annotations

import re
import sqlite3
import time
import uuid
import json
import logging
from contextlib import contextmanager
from pathlib import Path

LOG = logging.getLogger("ledgercore")


def check_id(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value):
        raise ValueError("ID must be 1-64 ASCII letters, digits, underscore or hyphen")
    return value


class Ledger:
    def __init__(self, database: Path):
        self.database = Path(database)
        self.database.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS accounts (
                    id TEXT PRIMARY KEY, balance_cents INTEGER NOT NULL DEFAULT 0,
                    allow_overdraft INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE IF NOT EXISTS transfers (
                    id TEXT PRIMARY KEY, idempotency_key TEXT UNIQUE NOT NULL,
                    source TEXT NOT NULL REFERENCES accounts(id),
                    destination TEXT NOT NULL REFERENCES accounts(id),
                    amount_cents INTEGER NOT NULL CHECK(amount_cents>0), created_at REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    transfer_id TEXT NOT NULL REFERENCES transfers(id),
                    account_id TEXT NOT NULL REFERENCES accounts(id),
                    delta_cents INTEGER NOT NULL CHECK(delta_cents<>0));
                CREATE INDEX IF NOT EXISTS idx_entries_account ON entries(account_id);
            """)
            connection.execute("INSERT OR IGNORE INTO accounts VALUES ('treasury',0,1)")

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.database, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def create_wallet(self, account_id: str) -> dict:
        check_id(account_id)
        if account_id == "treasury":
            raise ValueError("reserved account ID")
        with self.connect() as connection:
            try:
                connection.execute("INSERT INTO accounts (id) VALUES (?)", (account_id,))
            except sqlite3.IntegrityError as exc:
                raise ValueError("account already exists") from exc
        return self.account(account_id)

    def account(self, account_id: str) -> dict:
        check_id(account_id)
        with self.connect() as connection:
            row = connection.execute("SELECT id,balance_cents FROM accounts WHERE id=?", (account_id,)).fetchone()
            if row is None:
                raise KeyError(account_id)
            return dict(row)

    def transfer(self, source: str, destination: str, amount_cents: int,
                 idempotency_key: str) -> dict:
        check_id(source)
        check_id(destination)
        check_id(idempotency_key)
        if source == destination:
            raise ValueError("source and destination must differ")
        if isinstance(amount_cents, bool) or not isinstance(amount_cents, int) or not 1 <= amount_cents <= 10**12:
            raise ValueError("amount_cents must be an integer from 1 to 10^12")
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute("SELECT * FROM transfers WHERE idempotency_key=?", (idempotency_key,)).fetchone()
            if existing:
                if (existing["source"], existing["destination"], existing["amount_cents"]) != (source, destination, amount_cents):
                    raise ValueError("idempotency key already belongs to a different transfer")
                return dict(existing)
            rows = connection.execute("SELECT * FROM accounts WHERE id IN (?,?)", (source, destination)).fetchall()
            accounts = {row["id"]: row for row in rows}
            if source not in accounts or destination not in accounts:
                raise KeyError("account not found")
            if not accounts[source]["allow_overdraft"] and accounts[source]["balance_cents"] < amount_cents:
                raise ValueError("insufficient funds")
            transfer_id = str(uuid.uuid4())
            now = time.time()
            connection.execute("INSERT INTO transfers VALUES (?,?,?,?,?,?)",
                               (transfer_id, idempotency_key, source, destination, amount_cents, now))
            connection.execute("UPDATE accounts SET balance_cents=balance_cents-? WHERE id=?", (amount_cents, source))
            connection.execute("UPDATE accounts SET balance_cents=balance_cents+? WHERE id=?", (amount_cents, destination))
            connection.executemany("INSERT INTO entries (transfer_id,account_id,delta_cents) VALUES (?,?,?)",
                                   [(transfer_id, source, -amount_cents), (transfer_id, destination, amount_cents)])
        LOG.info(json.dumps({"event": "transfer_posted", "transfer_id": transfer_id,
                             "amount_cents": amount_cents}))
        return self.transfer_by_id(transfer_id)

    def transfer_by_id(self, transfer_id: str) -> dict:
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM transfers WHERE id=?", (transfer_id,)).fetchone()
            if row is None:
                raise KeyError(transfer_id)
            return dict(row)

    def reconcile(self) -> dict:
        with self.connect() as connection:
            accounts = connection.execute("""SELECT a.id,a.balance_cents,
                COALESCE(SUM(e.delta_cents),0) AS journal_cents
                FROM accounts a LEFT JOIN entries e ON e.account_id=a.id
                GROUP BY a.id ORDER BY a.id""").fetchall()
            bad_entries = connection.execute("""SELECT COUNT(*) FROM (
                SELECT t.id FROM transfers t LEFT JOIN entries e ON e.transfer_id=t.id
                GROUP BY t.id HAVING COUNT(e.id)<>2 OR COALESCE(SUM(e.delta_cents),0)<>0)""").fetchone()[0]
            total_balance = sum(row["balance_cents"] for row in accounts)
            mismatches = [dict(row) for row in accounts if row["balance_cents"] != row["journal_cents"]]
        return {"ok": not mismatches and bad_entries == 0 and total_balance == 0,
                "account_count": len(accounts), "total_balance_cents": total_balance,
                "bad_transfer_count": bad_entries, "mismatches": mismatches}
