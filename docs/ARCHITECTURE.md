# Architecture

PayFlow is organised around **business capabilities (bounded contexts)**,
not technical layers — the PRD's core architectural decision. This slice
keeps those boundaries as Python modules inside one process (a modular
monolith), mirroring the future Spring modules.

## Bounded contexts → modules

| PRD bounded context | Module | Owns | Does not own |
|---|---|---|---|
| Merchant Management | `app/merchant.py` | Registration, API credentials (hashed), auth | Payment state |
| Payment Orchestration | `app/payment.py` | Lifecycle, attempts, idempotency, UNKNOWN rule, resolution | Provider internals |
| Provider Integration | `app/provider.py` | Adapter contract (`charge()`), mock providers, health, priority routing | Payment transitions |
| Simulation Engine | `app/chaos.py`, `app/experiments.py` | Fault injection, experiment lifecycle, seeded traffic, fault schedule, metrics, deterministic replay, snapshot/restore isolation | Payment state — faults only change provider/consumer/cache runtime behaviour |
| Game / Learning Engine | `app/content.py`, `app/academy.py` | Curriculum/mission/achievement catalog, campaign flow, XP/levels/leaderboard verified against stored state, Architecture Studio runtime view | Client-reported completion — payloads cannot award XP |
| Ledger & Financial Accounting | `app/ledger.py` | Double-entry payment settlement + merchant payout posting, derived balances, trial balance | Payment state, refunds/fees/FX (later) |
| Reconciliation & Settlement | `app/reconciliation.py` | Provider report import/matching, discrepancy records, proposed UNKNOWN resolutions, exactly-once payout | Auto-resolving UNKNOWN — proposals apply only explicitly |
| AI Copilot (rule-based mentor) | `app/mentor.py` | Concept explanations, Socratic/direct hints, incident analysis from stored state, design review | Modifying payments/ledger/XP, inventing facts, revealing secrets |
| Event Processing / Notifications | `app/events.py` | Transactional outbox, topics, consumer groups, lag, retry/DLQ, workers | Payment decisions — consumers only react to committed events |
| (cache) | `app/cache.py` | TTL cache for provider config + merchant lookup, stats | Being a dependency: outage degrades to DB |
| Free-Roam World / Glossary | `app/world.py`, `app/glossary.py`, `app/world_ui.py` | Map/zones/encounters/lamps, story quests (dialogue → real task → check → submit), 73-term glossary (ELI5/example/analogy), canvas game UI + minimap + generated audio | Awarding XP (backend proof only), teleporting, persisting API keys |
| Replication/Consensus Simulators | `app/simulators.py` | Deterministic tick-based replica-lag + leader-election/CAP teaching models (labelled simulated), merchant-scoped, evidence recorded for Academy proof | Real replication/consensus — never claimed; financial state |
| Observability & Abuse Controls | `app/ops.py` | Metrics, structured secret-free request logs, token-bucket rate limiting | Payloads/secrets in logs (fixed field list), distributed limiting |
| (later) LLM AI Copilot, bank rails | — | PRD target (FastAPI + model) | — |

Supporting modules: `app/world_ui.py` (world CSS/HTML/JS injected into
the dashboard), `app/store.py` (SQLite persistence: migrations,
foreign keys, WAL, unique constraints), `app/http_server.py`
(routing/errors/correlation IDs/security headers/rate-limit wiring),
`app/dashboard.py` (UI), `app/errors.py`, `app/util.py`.
Packaging/ops: `Dockerfile` + `docker-compose.yml` (non-root,
healthcheck, DB volume, no baked secrets), `.github/workflows/ci.yml`
(Python 3.11/3.12, secret scan, JS check, smoke),
`scripts/load_test.py`, runbooks in `docs/runbooks/`.

## Key invariants

1. **UNKNOWN ≠ FAILED.** A provider timeout is ambiguous: the provider may
   have processed the payment. UNKNOWN payments are never blindly retried
   through another provider; they are resolved explicitly
   (`POST /payments/{id}/resolve`). In production, resolution comes from a
   provider status query / reconciliation, not a human guess.
2. **Idempotency is exactly-once per (merchant, key).** Same payload replays
   the original payment; different payload is a `409` conflict. Since Phase 2
   this is enforced by `UNIQUE(merchant_id, idempotency_key)` in SQLite (a
   direct duplicate insert is rejected by the DB — proven by test), with the
   in-process lock only serialising the mock provider call. 50 concurrent
   duplicates still produce one payment and one provider attempt.
3. **State machine is enforced in the domain.** Only
   `CREATED → PROCESSING → SUCCEEDED|FAILED|UNKNOWN` and
   `UNKNOWN → SUCCEEDED|FAILED` are legal; every transition appends an
   auditable history record.
4. **Simulation never bypasses domain invariants.** Chaos faults mutate
   provider health/latency only; existing payments are untouched.
5. **XP is proved, not claimed.** Mission completion is computed from stored
   payment state and awarded idempotently.
6. **Secrets are hashed and never exposed.** Only the SHA-256 hash of a
   merchant API key is stored; the raw key is returned once at registration
   and neither key nor hash appears in logs, errors, or other responses.
   No secrets are committed anywhere (see README "Secrets rule").
7. **The ledger always balances.** Every settlement transaction has equal
   debits and credits per currency; unbalanced postings are rejected.
   A payment settles at most once (`UNIQUE(payment_id, transaction_type)`),
   in the same DB transaction as its `SUCCEEDED` transition, so a succeeded
   payment can never exist without its posting (or vice versa). Balances
   are derived from entries — there is no mutable balance column.
8. **Events commit with state.** Payment/ledger transitions write outbox
   rows in the same DB transaction; consumers are idempotent
   (`processed_events` dedupe in the effect's transaction), retry a bounded
   number of times, then dead-letter. Correlation IDs propagate
   payment → event → consumer effect. Transport is simulated (ADR 0003);
   the semantics are not.
9. **Retries respect ambiguity.** Only `CONNECTION_ERROR` (provider never
   accepted) is retried or fallen back from. Declines are final; timeouts
   become `UNKNOWN` and stop. Circuit breakers (persisted) skip dead
   providers and half-open with a single trial.
10. **Experiments are deterministic and isolated.** Same seed + config +
   fault schedule replays to the same outcome (compared honestly);
   baseline snapshot/restore means faults never leak past stop/reset,
   even after a mid-traffic failure. One experiment runs at a time
   because providers are global (ADR 0004).
11. **XP is proved, never claimed (Release 5).** Mission/achievement
    completion is evaluated only from stored state (payments, ledger,
    events/DLQ, experiments, persisted `academy_evidence` for transient
    events like duplicate absorption and breaker recovery). Submit
    payloads are ignored; awards are PK-idempotent under concurrency;
    prerequisites gate start/submit; the leaderboard exposes name/XP/
    level only. XP/evidence survive experiment reset and restart.
12. **Reconciliation proposes, humans dispose (Release 6).** Provider
    reports are matched against internal payments/ledger; every
    disagreement is a persisted discrepancy. UNKNOWN payments get a
    proposed resolution from provider evidence, applied explicitly
    through the normal resolve path exactly once (ledger in the same
    transaction). Re-import (report hash) and re-run (state
    fingerprint) are idempotent; other merchants' payments are
    `missing_internally`, never leaked.
13. **Settlement never overdraws.** Payout checks the derived payable
    balance and posts DEBIT `merchant_payable` / CREDIT
    `settlement_clearing` in one transaction under the store lock,
    exactly once per idempotency key (`UNIQUE(merchant_id,
    idempotency_key)`, `UNIQUE(settlement_id)` on the ledger txn).
    Concurrent settlements serialise; total paid out never exceeds
    the payable.
14. **The mentor cannot lie or act.** Rule-based, fixed knowledge
    base, unknown topics refused honestly, every system fact read
    from stored state at answer time, prompt-injection refused, and
    its only write is hint-level bookkeeping. Financial state is
    read-only to it (ADR 0006).
15. **Durability.** Merchants, payments, attempts, history, provider config,
   chaos faults, mission awards and ledger entries survive a restart
   (SQLite file, WAL). Providers are seeded with `INSERT OR IGNORE` so
   user-modified config is never reset. Experiments, their faults,
   events and generated-payment links persist too — an experiment left
   RUNNING across a restart can still be stopped and cleaned up.

16. **Simulator honesty.** Replication/consensus simulators are
    deterministic teaching models labelled `simulated: true`; CP
    minority writes are refused, AP divergence is reconciled with
    conflicts counted — safety claims match the model, and real
    Raft/Kafka/Redis are never claimed.
17. **Logs/metrics cannot leak secrets.** Structured logs use a
    fixed field list (method, route template, status, duration,
    correlation id); metrics count routes/status classes only.
    `/health`/`/ready` are unauthenticated and leak-free; operational
    detail (`/api/v1/metrics`) requires auth.
18. **Abuse is bounded.** Per-merchant + per-IP token-bucket rate
    limits (429 + Retry-After), bounded bodies/headers, security
    headers/CSP, no CORS. Limits are lab guardrails, env-tunable.

## Request flow

```
Dashboard / curl
  → http_server (correlation ID, auth, JSON errors)
    → payment.create_payment (idempotency: DB lookup + unique constraint)
      → provider.route (highest-priority healthy provider)
        → provider.charge → SUCCEEDED | FAILED | TIMEOUT
      → transition + attempt + history persisted
      → SUCCEEDED also posts ledger settlement in the same DB transaction
      → TIMEOUT becomes UNKNOWN (no fallback attempt, no ledger posting)
      → every transition writes an outbox event in the same transaction
  → reconciliation.import_report / create_run (match provider truth vs
      internal state; UNKNOWN -> proposed resolution)
    → apply_resolutions (explicit, exactly once, via payment resolve)
  → reconciliation.create_settlement (balance check + ledger payout,
      one transaction, idempotency-keyed)
  → mentor.* (read-only state snapshot + fixed knowledge base)
  → events.dispatch (API call or background worker)
      → publishes to payment-events / ledger-events topics
      → notification-worker + analytics-worker consume independently
        (own lag/offset, dedupe, bounded retry -> DLQ)
```

## Dashboard theme

Starry Night design tokens (`:root` in `app/dashboard.py`): deep indigo
night sky, gold/amber swirl accents, generated starfield (inline canvas),
glassy cards, incident-scenario framing with metric-derived explanations.
No external assets/fonts; `prefers-reduced-motion` disables animation.
Release 5 inherits these tokens for the Academy campaign map, XP bar,
achievement cards, Architecture Studio topology and the Live
Observatory — a 1.5s-polling animated scene (flow lines, rerouting,
UNKNOWN limbo chip, lag bars, breaker icons, star-burst celebrations)
driven by real `/architecture` + payments + profile state. Release 6
adds Reconciliation/Settlement and Night Mentor sections, and the
starfield is a living sky: stars twinkle and drift in parallax layers
with an occasional shooting star (requestAnimationFrame, star count
and devicePixelRatio capped, pauses when the tab is hidden;
`prefers-reduced-motion` renders a static sky with no loop).

## Evolution path (per PRD)

SQLite (Phase 2) → PostgreSQL schemas per context (same tables/constraints,
see ADR 0002) → swap simulated bus/cache for Kafka/Redis behind the same
`emit()`/cache seams (ADR 0003) → extract simulation and
AI services → React frontend → OpenTelemetry/Grafana → Docker/Azure. The
module boundaries above are the seams for each extraction.
