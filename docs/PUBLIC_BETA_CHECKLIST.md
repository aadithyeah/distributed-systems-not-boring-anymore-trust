# Public-beta checklist (Release 7)

Status key: ✅ done in this repo · 🟡 partial/honest stand-in ·
⬜ not done (needs real infrastructure or a human decision).

## Run it anywhere
- ✅ Zero-dependency local run (`python3 -m app`), Python 3.10+
- ✅ Docker image (non-root, healthcheck, DB on a volume, no secrets
  baked) + `docker compose up` — *syntax-validated; build/run to be
  confirmed on a machine with Docker (see README limitations)*
- ✅ GitHub Actions CI: full suite on Python 3.11/3.12, secret scan,
  dashboard JS syntax check, boot smoke
- ⬜ Hosted public demo (needs a host + TLS; SQLite file must live
  on a persistent volume — see ADR 0008)

## Correctness & safety
- ✅ 150+ automated tests incl. concurrency (idempotency storm,
  concurrent resolve/settlement/submit), adversarial edge cases
- ✅ Secrets rule enforced: keys hashed, shown once, never logged;
  `.env*`/`*.db` gitignored; CI secret-pattern scan
- ✅ Security headers/CSP, rate limiting, bounded inputs, auth
  hardening, error responses leak nothing
- ✅ Ledger invariants: balanced trial balance, exactly-once
  posting, settlement never overdraws
- 🟡 Auth is bearer API keys over HTTP locally — TLS is required
  anywhere beyond localhost; no user accounts/OAuth

## Learning completeness
- ✅ 19 backend-verified missions, 18 achievements, 10 modules,
  73-term glossary (ELI5 + example + analogy), free-roam world
  mapping every mission/scenario/concept (tested coverage)
- ✅ Replication + consensus/CAP simulators (labelled simulated)
- ✅ Rule-based mentor grounded in stored state (no LLM key)
- ⬜ Real Kafka/Redis/PostgreSQL/Raft — simulated semantics only,
  path documented in ADRs; never claimed otherwise

## Operations
- ✅ `/health` + `/ready`, authenticated `/api/v1/metrics`,
  structured secret-free request logs (opt-in), correlation IDs
- ✅ Runbooks: provider outage, DLQ backlog, UNKNOWN stuck,
  DB backup/restore
- ✅ Load-test script (bounded, localhost-guarded) with documented
  local numbers in README
- ⬜ Alerting/dashboards (Grafana/OTel), multi-instance deployment,
  automated backups — production concerns beyond this lab's scope

## Before inviting the public
- ⬜ Confirm Docker build/run on a clean machine
- ⬜ Decide hosting + TLS + persistent volume; set rate limits for
  the expected audience
- ⬜ A human plays the full campaign start-to-finish on a phone
- ⬜ Repository description/topics/screenshots for discoverability
