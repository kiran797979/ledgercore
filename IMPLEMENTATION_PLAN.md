# Implementation plan

1. Implement account creation and transfers in one SQLite transaction with integer-cent validation.
2. Record two equal/opposite entries per transfer and reject overdrafts for wallets.
3. Make transfer submissions idempotent under concurrent requests.
4. Reconcile stored balances against journal sums and detect tampering.
5. Add a loopback HTTP API, tests, docs, CI and a separate local Git repository.
