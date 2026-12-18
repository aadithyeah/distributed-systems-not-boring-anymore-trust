# distributed-systems-not-boring-anymore-trust

**PayFlow Distributed Systems Lab — Build it. Break it. Understand it.**

A production-inspired payment orchestration simulator that doubles as a
distributed-systems learning environment: create real payments, inject real
failures, and learn why `UNKNOWN` is not `FAILED`.

## What this repo is (honest scope)

This is a **simple, working slice** of the full PayFlow PRD
(a 24-week Java 21 / Spring Boot / React / PostgreSQL / Kafka / Redis platform).
To make it runnable anywhere with zero setup, it is implemented in
**Python 3.12, standard library only** — no dependencies. **Phase 1**
(Payment Foundation + Chaos/Academy taste) and **Phase 2** (SQLite
persistence + double-entry ledger) are implemented. See
[docs/adr/0001-simple-python-phase1.md](docs/adr/0001-simple-python-phase1.md)
and [docs/adr/0002-sqlite-persistence-and-ledger.md](docs/adr/0002-sqlite-persistence-and-ledger.md)
for why, and the roadmap mapping below for what comes next.

Implemented and tested:

- Merchant registration → API key (only its SHA-256 hash is stored)
- Payments with **idempotency**: same key + same payload replays the original;
  same key + different payload → `409`; 50 concurrent duplicates → exactly
  one payment and one provider attempt
- Payment lifecycle `CREATED → PROCESSING → SUCCEEDED / FAILED / UNKNOWN`
  with auditable status history and rejected invalid transitions
- Two mock providers behind an adapter interface, priority routing to the
  highest-priority healthy provider; configurable success / failure / timeout
- **Timeout → `UNKNOWN`, never blindly retried** through another provider;
  explicit resolution endpoint
- Chaos fault injection (provider outage, latency) that really changes
  routing/latency for new payments, plus reset
- Academy missions (idempotency, UNKNOWN resolution, provider fallback) with
  XP awarded only when backend state proves the condition
- Single-page dashboard at `/` that calls the real API (incl. ledger view)
- Consistent JSON errors, correlation IDs, UUIDs, ISO-8601 UTC timestamps
- **Persistence (Phase 2):** everything lives in SQLite (`./payflow.db` by
  default) with versioned migrations, foreign keys, WAL; idempotency is
  enforced by a real `UNIQUE(merchant_id, idempotency_key)` constraint, and
  merchants/payments/provider config/faults/XP survive restarts
- **Double-entry ledger (Phase 2):** every `SUCCEEDED` payment settles
  exactly once — debit `provider_clearing:{provider}`, credit
  `merchant_payable:{merchant}` — balanced by construction, balances derived
  from entries, trial balance always zero; `FAILED`/`UNKNOWN` post nothing

Not implemented (later PRD phases): reconciliation imports, Kafka/Redis,
React frontend, AI Copilot, auth beyond API keys, webhooks, refunds,
payouts/settlement batches. Nothing here fakes those.

## Quickstart

Requires Python 3.10+. No installs.

```bash
python3 -m app            # http://127.0.0.1:8000  (dashboard at /)
                          # state persists in ./payflow.db across restarts
PAYFLOW_DB_PATH=/tmp/my.db python3 -m app        # or: python3 -m app --db-path /tmp/my.db
python3 -m unittest discover -s tests -v         # tests use temp DBs, never ./payflow.db
```

## API examples

```bash
# 1. Register a merchant (API key shown once)
curl -s -X POST localhost:8000/api/v1/merchants \
  -H 'Content-Type: application/json' -d '{"name":"Demo Merchant"}'
export KEY='<apiKey from the response>'

# 2. Create a payment (amount is in minor units: 4999 = 49.99)
curl -s -X POST localhost:8000/api/v1/payments \
  -H "Authorization: Bearer $KEY" -H 'Idempotency-Key: order-1-attempt-1' \
  -H 'Content-Type: application/json' \
  -d '{"amount":4999,"currency":"INR","merchantReference":"order-1","description":"First payment"}'
# Re-run the exact same command: you get the original payment back
# (200 + Idempotent-Replay: true), not a second charge.

# 3. Break it: knock out Provider A, watch new payments fall back to B
curl -s -X POST localhost:8000/api/v1/chaos/faults \
  -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
  -d '{"target":"MOCK_PROVIDER_A","faultType":"OUTAGE","parameters":{}}'

# 4. Or make Provider A slow: latency beyond its timeout => UNKNOWN
curl -s -X POST localhost:8000/api/v1/chaos/reset -H "Authorization: Bearer $KEY" -d '{}'
curl -s -X POST localhost:8000/api/v1/chaos/faults \
  -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
  -d '{"target":"MOCK_PROVIDER_A","faultType":"LATENCY","parameters":{"latency_ms":5000}}'
# Create a payment now: it lands in UNKNOWN with exactly one attempt.
# Resolve it explicitly (never auto-retry an ambiguous payment):
curl -s -X POST localhost:8000/api/v1/payments/<payment-id>/resolve \
  -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
  -d '{"outcome":"SUCCEEDED","reason":"Provider confirmed via status query"}'

# 5. Inspect state and mission progress / XP
curl -s localhost:8000/api/v1/payments -H "Authorization: Bearer $KEY"
curl -s localhost:8000/api/v1/providers -H "Authorization: Bearer $KEY"
curl -s localhost:8000/api/v1/missions/progress -H "Authorization: Bearer $KEY"

# 6. Ledger: what do we owe this merchant? (derived from entries)
curl -s localhost:8000/api/v1/ledger/balance -H "Authorization: Bearer $KEY"
# {"merchantId":"...","accountId":"merchant_payable:...",
#  "balances":[{"currency":"INR","payableMinor":4999}],
#  "trialBalance":[{"currency":"INR","debitMinor":4999,"creditMinor":4999,
#                   "balanced":true,"differenceMinor":0}]}
curl -s localhost:8000/api/v1/ledger/transactions -H "Authorization: Bearer $KEY"
curl -s localhost:8000/api/v1/ledger/accounts -H "Authorization: Bearer $KEY"
# Restart the server: merchant, payments and ledger are all still there.
```

Other endpoints: `GET /health`, `GET /api/v1/payments/{id}`,
`GET /api/v1/payments/{id}/attempts`, `GET /api/v1/payments/{id}/history`,
`PATCH /api/v1/providers/{code}` (`enabled`, `behaviour`, `latency_ms`,
`timeout_ms`), `GET/DELETE /api/v1/chaos/faults`, `GET /api/v1/missions`,
`GET /api/v1/ledger/accounts|transactions|balance` (merchant-scoped).

## Ledger model

| Event | Debit | Credit |
|---|---|---|
| Payment `SUCCEEDED` (incl. resolved from `UNKNOWN`) | `provider_clearing:{provider_code}` | `merchant_payable:{merchant_id}` |
| Payment `FAILED` / `UNKNOWN` | — nothing posts — | |

Amounts are minor units in the payment's currency. Posting is idempotent
per payment (`UNIQUE(payment_id, transaction_type)`), unbalanced postings
are rejected, and there is no stored balance column — balances and the
trial balance are computed from `ledger_entries` every time.

Errors are consistent: `{"error":{"code":"...","message":"..."},"correlationId":"..."}`
with `X-Correlation-Id` / `X-Request-Id` headers on every response.

## Architecture

Modular monolith, organised by bounded context (not by controller/service):

```
app/
  merchant.py    Merchant context: registration, hashed API keys, auth
  payment.py     Payment orchestration: lifecycle, idempotency, UNKNOWN rule
  provider.py    Provider integration: adapter contract, mocks, routing
  chaos.py       Simulation: outage/latency fault injection
  academy.py     Learning: missions + XP verified against backend state
  ledger.py      Ledger: double-entry settlement, balances, trial balance
  http_server.py HTTP routing, JSON errors, correlation IDs
  dashboard.py   Single-page UI (inline CSS/JS, no external assets)
  store.py       SQLite persistence: migrations, unique idempotency constraint
tests/test_api.py    Phase 1 suite (auth, lifecycle, 50-thread idempotency,
                     UNKNOWN/no-blind-retry, fallback, missions, dashboard)
tests/test_phase2.py Phase 2 suite (restart durability, DB unique constraint,
                     ledger posting/balance/isolation, no-secrets-in-responses)
```

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Roadmap mapping to the PRD

| PRD phase | This repo |
|---|---|
| Phase 1 — Payment Foundation (merchants, payments, providers, idempotency, UNKNOWN) | ✅ Implemented (Python slice) |
| Chaos Arena (outage, latency experiments) | 🟡 First two experiments |
| Academy (missions, XP) | 🟡 First 3 missions, state-verified XP |
| Persistence | 🟡 SQLite now (migrations, WAL, unique idempotency constraint); PostgreSQL/Flyway is the PRD target |
| Redis, Kafka events | ⬜ Next distributed-systems phase |
| Ledger (double-entry) | ✅ Settlement posting, derived balances, trial balance |
| Reconciliation imports | ⬜ Later phase per PRD |
| React + TypeScript frontend, Architecture Studio | ⬜ Dashboard is the placeholder |
| Java 21 + Spring Boot modular monolith | ⬜ Target stack; module boundaries here mirror it |
| AI Copilot (Python + FastAPI) | ⬜ Not started |
| Observability (OpenTelemetry/Grafana), Docker/Azure, GitHub Actions | ⬜ Correlation IDs are the seed |

## Limitations

- SQLite is a single-file, single-writer database: right for this lab,
  not a substitute for the PRD's PostgreSQL in production.
- Payment creation still holds one in-process lock across the mock provider
  call, so payments serialise within a process. The DB unique constraints
  (idempotency, one ledger posting per payment) are the real invariants.
- Ledger covers settlement only: no payouts, refunds, fees, or FX.
- Mock providers only; no real money, no PCI scope, do not use in production.
- API keys are bearer secrets over plain HTTP locally; use TLS anywhere else.

## Secrets rule (standing)

**Never add or commit any secrets** — not in `.env.local`, not anywhere in
code — and code must never expose secrets: API keys are returned only once
at merchant registration, only their SHA-256 hash is stored, and neither
keys nor hashes appear in logs, errors, the dashboard, or other responses.
`.gitignore` covers `.env`, `.env.local` and `.env.*`; only a value-free
`.env.example` (placeholder names, no values) may be committed. Database
files (`*.db`) are gitignored too — they contain API-key hashes.

## Licence

MIT — see [LICENSE](LICENSE).
