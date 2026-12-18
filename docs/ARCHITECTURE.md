# Architecture

PayFlow is organised around **business capabilities (bounded contexts)**,
not technical layers — the PRD's core architectural decision. This Phase 1
slice keeps those boundaries as Python modules inside one process (a modular
monolith), mirroring the future Spring modules.

## Bounded contexts → modules

| PRD bounded context | Module | Owns | Does not own |
|---|---|---|---|
| Merchant Management | `app/merchant.py` | Registration, API credentials (hashed), auth | Payment state |
| Payment Orchestration | `app/payment.py` | Lifecycle, attempts, idempotency, UNKNOWN rule, resolution | Provider internals |
| Provider Integration | `app/provider.py` | Adapter contract (`charge()`), mock providers, health, priority routing | Payment transitions |
| Simulation Engine | `app/chaos.py` | Fault injection (outage, latency), reset | Payment state — faults only change provider runtime behaviour |
| Game / Learning Engine | `app/academy.py` | Mission catalog, XP verified against stored state | Client-reported completion |
| (later) Ledger, Reconciliation, AI Copilot | — | Not in this slice | — |

Supporting modules: `app/store.py` (in-memory state), `app/http_server.py`
(routing/errors/correlation IDs), `app/dashboard.py` (UI), `app/errors.py`,
`app/util.py`.

## Key invariants

1. **UNKNOWN ≠ FAILED.** A provider timeout is ambiguous: the provider may
   have processed the payment. UNKNOWN payments are never blindly retried
   through another provider; they are resolved explicitly
   (`POST /payments/{id}/resolve`). In production, resolution comes from a
   provider status query / reconciliation, not a human guess.
2. **Idempotency is exactly-once per (merchant, key).** Same payload replays
   the original payment; different payload is a `409` conflict. Creation runs
   under one lock, so 50 concurrent duplicates produce one payment and one
   provider attempt (proven by test). The production equivalent is a unique
   DB constraint + transactional insert.
3. **State machine is enforced in the domain.** Only
   `CREATED → PROCESSING → SUCCEEDED|FAILED|UNKNOWN` and
   `UNKNOWN → SUCCEEDED|FAILED` are legal; every transition appends an
   auditable history record.
4. **Simulation never bypasses domain invariants.** Chaos faults mutate
   provider health/latency only; existing payments are untouched.
5. **XP is proved, not claimed.** Mission completion is computed from stored
   payment state and awarded idempotently.
6. **Secrets are hashed.** Only the SHA-256 hash of a merchant API key is
   stored; the raw key is returned once at registration.

## Request flow

```
Dashboard / curl
  → http_server (correlation ID, auth, JSON errors)
    → payment.create_payment (idempotency check under lock)
      → provider.route (highest-priority healthy provider)
        → provider.charge → SUCCEEDED | FAILED | TIMEOUT
      → transition + attempt + history recorded
      → TIMEOUT becomes UNKNOWN (no fallback attempt)
```

## Evolution path (per PRD)

Swap `store.py` for PostgreSQL schemas per context → introduce Kafka events
and workers → extract simulation and AI services → React frontend →
OpenTelemetry/Grafana → Docker/Azure. The module boundaries above are the
seams for each extraction.
