# ADR 0002: SQLite persistence and a double-entry ledger (Phase 2)

**Status:** Accepted for Phase 2.

## Context

Phase 1 kept all state in memory: restarting wiped merchants and payments,
idempotency depended on one in-process lock, and there was no financial
record of what a succeeded payment meant. The PRD targets PostgreSQL with
Flyway migrations and a double-entry ledger in its financial phase.

## Decision

- **SQLite via stdlib `sqlite3`**, zero new dependencies. Default file
  `./payflow.db`, overridable with `--db-path` or `PAYFLOW_DB_PATH`.
  Ordered migrations in a `schema_migrations` table, foreign keys ON,
  WAL journaling for file-backed databases.
- **Constraints carry the invariants**, not application locks:
  `UNIQUE(merchant_id, idempotency_key)` on payments and
  `UNIQUE(payment_id, transaction_type)` on ledger transactions. A lost
  race surfaces as `IntegrityError` and is turned into a replay/conflict
  (idempotency) or an idempotent no-op (ledger posting).
- **Double-entry ledger** as its own bounded context (`app/ledger.py`).
  A `SUCCEEDED` payment (including resolution from `UNKNOWN`) settles
  exactly once, in the same DB transaction as the status transition:
  debit `provider_clearing:{provider_code}`, credit
  `merchant_payable:{merchant_id}`, in minor units of the payment currency.
  `FAILED`/`UNKNOWN` post nothing. Unbalanced postings are rejected.
  Balances and trial balance are derived from `ledger_entries`; there is
  no stored balance column.
- **Secrets rule:** no secrets committed anywhere (`.env*` gitignored
  except a value-free `.env.example`; `*.db` gitignored because it contains
  API-key hashes). Raw API keys are returned once at registration; only
  hashes are stored; neither appears in logs, errors, or other responses.

## Consequences

- State survives restarts; the lab now demonstrates durability, unique
  constraints, transactional settlement, and trial-balance integrity with
  tests for each (restart durability, direct duplicate-insert rejection,
  double-post idempotence, merchant isolation).
- SQLite is single-writer and payment creation still serialises on one
  in-process lock across the mock provider call. That is honest lab scope,
  not a production design.
- **Path to PostgreSQL (PRD target):** the schema is deliberately portable
  — same tables, constraints, and migration ordering map to Postgres +
  Flyway; `store.py` is the only module that speaks SQL dialect, and the
  bounded-context modules above it do not change. Multi-process writers,
  row locking, and removing the creation lock come with that move.
- Ledger scope is settlement only: payouts, refunds, fees, FX, and
  reconciliation imports remain later PRD phases.
