# LedgerCore interview guide

1. Why store amounts as integer cents instead of floating-point values?
2. Why must the idempotency lookup and transfer update share one transaction?
3. What does `BEGIN IMMEDIATE` prevent under concurrent SQLite writers?
4. How does reconciliation detect a balance mutation or unbalanced journal entry?
5. What would reversals, holds, multiple currencies and distributed failures require?
