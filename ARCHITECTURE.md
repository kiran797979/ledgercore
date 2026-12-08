# Architecture inspection

TigerBeetle is a specialized distributed financial transactions database. LedgerCore is a much smaller local exercise: SQLite account balances, immutable transfer/entry rows, atomic transfer updates, idempotency keys, reconciliation, a loopback wallet API and concurrency tests. No previous LedgerCore implementation existed; baseline test **NOT RUN**. It uses integer cents and simulated funds only.
