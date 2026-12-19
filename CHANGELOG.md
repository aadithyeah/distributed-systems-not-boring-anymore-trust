# Changelog

All notable changes to the PayFlow Distributed Systems Lab.
Format loosely follows Keep a Changelog; versions are PRD phases.

## [3D World] — real 3D, lively exploration, Tamil voices (local, pending push)
### Added
- WebGL third-person Periya Koil (vendored Three.js r149 MIT,
  same-origin/offline, procedural everything), 2D fallback toggle,
  orbit/zoom camera with collision, quality toggle.
- Exploration layer: agraharam/market, banyan, well, pier, secret
  garden, old shrine, lore stones, 12 hidden golden lamps, vistas,
  townsfolk/children/elephant/cows/dogs/birds/fish, dynamic events,
  photo mode, playful micro-interactions + petal celebrations.
- Interactive glossary: story/misconception/quiz/widget per term,
  manuscript tabs, 10 hands-on widgets, mastered stamps.
- Classical Tamil dialogue + subtitles + pre-generated voice clips (no TTS) with
  language/voice toggles (ADR 0010). 182 tests passing.

## [Final verification] — all phases complete locally (pending push)
- Criterion-by-criterion audit vs the PRD in docs/VERIFICATION.md:
  45/49 acceptance criteria met, 3 partial (rule-based mentor not
  LLM, Docker image unexecuted, CI awaiting push), 1 not met
  (Azure, out of scope). Fresh-clone quickstart + first-hour path
  verified live; 173 tests passing; secret grep clean.

## [Adversarial audit] — edge-case hardening (local, pending push)
- Fuzzed/probed every subsystem (auth, idempotency, ledger,
  breaker, outbox/DLQ, experiments, XP, world, mentor); fixed what
  broke with regression tests (ADR 0009). 173 tests total.

## [Release 7] — Hardening (local, pending push)
### Added
- Replication simulator (primary + replicas, lag, eventual/strong/
  read-your-writes, partition/heal) and consensus simulator
  (leader election, terms, quorum commit, CP/AP partition behaviour,
  deterministic tick stepping) — labelled simulated, merchant-scoped,
  dashboard panel + beach quests.
- 3 missions (Replica Boats, Lighthouse Council, CAP Choice;
  19 total) + 3 achievements, proved by persisted simulator evidence.
- Docker image (non-root, healthcheck, volume) + docker-compose;
  GitHub Actions CI (Python 3.11/3.12, secret scan, JS check, smoke).
- Observability: `/ready`, authenticated `/api/v1/metrics`,
  structured secret-free request logging (`PAYFLOW_LOG_REQUESTS=1`).
- Rate limiting per merchant + per IP for registration
  (429 + Retry-After, env-configurable).
- `scripts/load_test.py` (stdlib, bounded, localhost-guarded).
- Runbooks, first-hour tutorial, public-beta checklist,
  CONTRIBUTING, SECURITY, ADR 0008.
### Security
- Security headers + CSP, no-store API responses, correlation-id
  sanitisation, bounded headers, chunked-encoding refusal,
  method-tampering 405s, path-traversal refusal, non-object JSON
  bodies rejected, auth header hardening.

## [Free-Roam World] — the game (local, pending push)
- Raja Raja Chozhan free-roaming Periya Koil → beach (canvas,
  third-person follow camera, GTA minimap, WASD/touch), every
  mission a story quest with health stakes, ambient animals/lamps/
  generated night audio, F-key 73-term glossary.

## [Release 6] — Reconciliation, settlement, Night Mentor
- Provider-report import/matching/discrepancies, proposed UNKNOWN
  resolutions applied exactly once, exactly-once settlement payout,
  rule-based mentor grounded in stored state, living Starry Night sky.

## [Release 5] — Academy campaign
- 10-module curriculum, backend-verified missions/XP/ranks/
  achievements/leaderboard, Architecture Studio + Live Observatory.

## [Release 4] — Chaos Arena
- Persisted deterministic experiments, fault schedule, replay with
  honest equality, incident scenarios, Starry Night dashboard.

## [Releases 2+3] — Reliability + event-driven
- Circuit breaker, safe retries, transactional outbox, consumer
  groups/lag/DLQ, TTL cache with graceful degradation.

## [Phase 2] — Persistence + ledger
- SQLite migrations, double-entry ledger, derived balances,
  trial balance, restart durability.

## [Phase 1] — Payment foundation
- Merchants + hashed API keys, idempotent payments, mock providers,
  routing/fallback, timeout → UNKNOWN, chaos faults, missions.
