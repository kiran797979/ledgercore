# LedgerCore

LedgerCore is a **simulated** wallet ledger for studying double-entry transfers, idempotency and reconciliation. It uses integer cents, records equal and opposite journal entries, updates balances atomically in SQLite, rejects wallet overdrafts, and exposes a loopback HTTP API. It does not connect to payments or real money.

## Architecture

```mermaid
flowchart LR
    C[Local client] --> A[Loopback wallet API]
    A --> V[Input validation]
    V --> T[BEGIN IMMEDIATE transfer transaction]
    T --> B[Account balances]
    T --> J[Two immutable journal entries]
    B --> R[Reconciliation]
    J --> R
```

**Stack:** Python 3.12 standard library, SQLite WAL and HTTP server. No API keys or extra packages are required.

## Run

```powershell
py -3.12 -m ledgercore.cli --db data/ledger.db demo
py -3.12 -m ledgercore.cli --db data/ledger.db serve --port 8800
py -3.12 -m unittest discover -s tests -v
```

`LEDGERCORE_DB` and `LEDGERCORE_PORT` set defaults. The demo creates Alice and Bob, simulates treasury funding of 10,000 cents and a 2,500-cent transfer, then prints balances and reconciliation. Use a fresh database for a fresh demo; repeating the same idempotency keys returns the original transfers.

## API

- `POST /accounts` with `{"id":"alice"}` creates a zero-balance wallet.
- `GET /accounts/alice` returns current balance in cents.
- `POST /transfers` with `{"source":"alice","destination":"bob","amount_cents":2500,"idempotency_key":"pay-1"}` posts a transfer. Retry with the same key and identical fields returns the original transfer. A key reused with different fields is rejected.
- `GET /transfers/{id}` looks up a transfer.
- `GET /reconcile` checks every balance against journal deltas, the sum of all balances, and two balanced entries per transfer.

The server binds only to `127.0.0.1`. It has no authentication and is for local demonstration only.

## Correctness evidence

Five tests pass. With a 1,000-cent wallet and ten concurrent 200-cent attempts, exactly five posted; the rest were rejected for insufficient funds. Twenty concurrent retries of one idempotency key yielded one transfer and one credit. The journal reconciled after each run. A deliberate balance tamper was detected. These are local SQLite concurrency checks, not distributed fault-tolerance proofs.

## Limits and decisions

The `treasury` is an internal simulation account allowed to go negative; it supplies demo funds while keeping the sum of all balances at zero. Real systems need controlled issuance, permissions, audit trails, currency/precision rules, reversals, holds, settlement, disaster recovery and independent accounting review. SQLite does not provide TigerBeetle's distributed guarantees. Do not use this application for actual funds. See [CONTRIBUTIONS.md](CONTRIBUTIONS.md), [UPSTREAM.md](UPSTREAM.md) and [VALIDATION.md](VALIDATION.md).
