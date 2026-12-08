"""Serve or demonstrate the local wallet ledger."""

import argparse
import json
import logging
import os
from pathlib import Path

from .ledger import Ledger
from .server import serve


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path(os.getenv("LEDGERCORE_DB", "data/ledger.db")))
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo")
    server = sub.add_parser("serve")
    server.add_argument("--port", type=int, default=int(os.getenv("LEDGERCORE_PORT", "8800")))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    ledger = Ledger(args.db)
    if args.command == "demo":
        for account in ("alice", "bob"):
            try:
                ledger.create_wallet(account)
            except ValueError:
                pass
        ledger.transfer("treasury", "alice", 10000, "demo-funding")
        ledger.transfer("alice", "bob", 2500, "demo-payment")
        print(json.dumps({"alice": ledger.account("alice"), "bob": ledger.account("bob"),
                          "reconciliation": ledger.reconcile()}, indent=2))
    else:
        serve(ledger, args.port)


if __name__ == "__main__":
    main()
