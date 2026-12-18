# distributed-systems-not-boring-anymore-trust

**PayFlow Distributed Systems Lab — Build it. Break it. Understand it.**

A production-inspired payment orchestration simulator that doubles as a
distributed-systems learning environment: create real payments, inject real
failures, and learn why `UNKNOWN` is not `FAILED`.

## What this repo is (honest scope)

This is a **simple, working Phase 1 slice** of the full PayFlow PRD
(a 24-week Java 21 / Spring Boot / React / PostgreSQL / Kafka / Redis platform).
To make it runnable anywhere with zero setup, this slice is implemented in
**Python 3.12, standard library only** — no dependencies, no database, state
is in-memory. It implements the PRD's Phase 1 Payment Foundation plus a taste
of the Chaos Lab and Academy. See
[docs/adr/0001-simple-python-phase1.md](docs/adr/0001-simple-python-phase1.md)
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
- Single-page dashboard at `/` that calls the real API
- Consistent JSON errors, correlation IDs, UUIDs, ISO-8601 UTC timestamps

Not implemented (later PRD phases): persistence, ledger/double-entry,
reconciliation imports, Kafka/Redis, React frontend, AI Copilot, auth beyond
API keys, webhooks, refunds. Nothing here fakes those.

## Quickstart

Requires Python 3.10+. No installs.

```bash
python3 -m app            # http://127.0.0.1:8000  (dashboard at /)
python3 -m unittest discover -s tests -v
```

## API examples

```bash
# 1. Register a merchant (API key shown once)
curl -s -X POST localhost:8000/api/v1/merchants \
  -H 'Content-Type: application/json' -d '{"name":"Demo Merchant"}'
export KEY=pf_live_...   # from the response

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
```

Other endpoints: `GET /health`, `GET /api/v1/payments/{id}`,
`GET /api/v1/payments/{id}/attempts`, `GET /api/v1/payments/{id}/history`,
`PATCH /api/v1/providers/{code}` (`enabled`, `behaviour`, `latency_ms`,
`timeout_ms`), `GET/DELETE /api/v1/chaos/faults`, `GET /api/v1/missions`.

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
  http_server.py HTTP routing, JSON errors, correlation IDs
  dashboard.py   Single-page UI (inline CSS/JS, no external assets)
  store.py       In-memory store + the lock that makes idempotency exact
tests/test_api.py  unittest suite (auth, lifecycle, 50-thread idempotency,
                   UNKNOWN/no-blind-retry, fallback, missions, dashboard)
```

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Roadmap mapping to the PRD

| PRD phase | This repo |
|---|---|
| Phase 1 — Payment Foundation (merchants, payments, providers, idempotency, UNKNOWN) | ✅ Implemented (Python slice) |
| Chaos Arena (outage, latency experiments) | 🟡 First two experiments |
| Academy (missions, XP) | 🟡 First 3 missions, state-verified XP |
| Persistence (PostgreSQL, Flyway), Redis, Kafka events | ⬜ Next: swap `store.py` for Postgres; unique constraint on `(merchant_id, idempotency_key)` |
| Ledger (double-entry), reconciliation | ⬜ Later phase per PRD |
| React + TypeScript frontend, Architecture Studio | ⬜ Dashboard is the placeholder |
| Java 21 + Spring Boot modular monolith | ⬜ Target stack; module boundaries here mirror it |
| AI Copilot (Python + FastAPI) | ⬜ Not started |
| Observability (OpenTelemetry/Grafana), Docker/Azure, GitHub Actions | ⬜ Correlation IDs are the seed |

## Limitations

- In-memory state: restarting the server wipes merchants and payments.
- Payment creation holds one lock across the mock provider call — correct and
  simple, but it serialises payments; production would use DB constraints.
- Mock providers only; no real money, no PCI scope, do not use in production.
- API keys are bearer secrets over plain HTTP locally; use TLS anywhere else.

## Licence

MIT — see [LICENSE](LICENSE).
