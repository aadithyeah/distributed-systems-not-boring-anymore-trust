# ADR 0008 — Hardening, replication/consensus simulators, observability

Status: accepted (Release 7, local build pending push approval)

## Context
PRD Release 7 (public beta) asks for Docker-based setup, CI,
security tests, documented performance tests and repeatable
deployment. The curriculum also had two concept gaps the game could
only describe, not show: replication lag/consistency levels and
leader election/consensus/CAP. The standing constraints still hold:
zero dependencies, no secrets anywhere, simulated pieces labelled,
XP proved from stored state.

## Decision
- **Simulators** (`app/simulators.py`): deterministic tick-based
  models. Replication: primary + N replicas, per-replica lag,
  eventual/strong/read-your-writes reads, partition/heal.
  Consensus: terms, one vote per term, majority quorum to lead and
  commit in CP mode (minority writes refused), AP mode elects
  locally, diverges, and reconciles on heal with conflicts counted.
  Merchant-scoped in-memory whiteboards; *evidence* of proved
  behaviour persists in `academy_evidence` for mission XP.
- **Packaging**: Dockerfile (python:3.12-slim, non-root, healthcheck,
  DB on `/data` volume, no secrets baked), docker-compose with
  loopback-only port + read-only FS + dropped caps, `.dockerignore`
  excluding secrets/DBs. GitHub Actions CI: Python 3.11/3.12 matrix,
  full suite, secret-pattern scan, dashboard JS syntax check, boot
  smoke. No workflow secrets needed.
- **Observability** (`app/ops.py`): `/health` (liveness) and
  `/ready` (DB + migrations) unauthenticated and leak-free;
  authenticated `/api/v1/metrics` (route/status counts, latency
  buckets, lab gauges); structured JSON request logs behind
  `PAYFLOW_LOG_REQUESTS=1`, built from a fixed field list so keys
  cannot leak by construction.
- **Abuse controls**: token-bucket rate limiting per merchant
  (default 600/min) and per IP for registration (120/min), 429 +
  `Retry-After`, env-configurable, `0` disables for local load
  tests. Security headers + CSP, `no-store` on API responses,
  correlation-id sanitisation, bounded headers, chunked-encoding
  refusal, 405 method handling, traversal refusal, no CORS.

## Honest limitations
- The simulators are **teaching models, not Raft and not a
  replicated database**: RPCs complete within a tick, logs are value
  lists, state resets on restart (evidence/XP persist). They prove
  concepts (quorum intersection, stale windows, CAP price), not
  production behaviour. Real Kafka/Redis/PostgreSQL/Raft remain the
  PRD target and are never claimed.
- Rate limiting and metrics are in-process: correct for one lab
  instance, not a distributed limiter or a metrics pipeline.
- Docker/CI files are syntax- and content-validated locally; the
  authoring environment had no Docker daemon, so image build/run
  must be confirmed on a Docker-capable machine (CI will exercise
  the test suite; the image build itself is not in CI yet).
- Azure deployment from the PRD is not implemented; the container +
  volume shape is the portable unit a host needs.
- Load numbers are local-lab numbers (single process, SQLite WAL,
  one writer lock): they document behaviour, not capacity claims.

## Consequences
The lab is safe to hand to a stranger: one-command run (local or
Docker), CI guarding the secrets rule and the suite, runbooks for
the four classic incidents, and every curriculum concept now has a
place in the world where it can be *seen happening*.
