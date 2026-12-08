# Validation — 2026-12-08

Windows, Python 3.12, SQLite standard library.

- `py -3.12 -m unittest discover -s tests -v`: **PASS, 5 tests**. Covered restart persistence, duplicate-key consistency under 20 concurrent submissions, ten concurrent overspend attempts, invalid amounts, tamper detection and loopback HTTP behavior.
- `py -3.12 -m ledgercore.cli --db data/demo.db demo`: **PASS**. Alice 7,500 cents, Bob 2,500 cents after a 10,000-cent treasury seed and a 2,500-cent transfer. Reconciliation `ok=true`, total balances zero, no bad transfers.
- TigerBeetle runtime and distributed fault testing were **NOT RUN**. This is a local simulated ledger, not a payment system.
