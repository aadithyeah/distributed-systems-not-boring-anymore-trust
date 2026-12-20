# distributed-systems-not-boring-anymore-trust

**PayFlow Distributed Systems Lab — Build it. Break it. Understand it.**

A production-inspired payment orchestration simulator that doubles as a
distributed-systems learning environment: create real payments, inject real
failures, and learn why `UNKNOWN` is not `FAILED`.

## What this repo is (honest scope)

This is a **simple, working slice** of the full PayFlow PRD
(a 24-week Java 21 / Spring Boot / React / PostgreSQL / Kafka / Redis platform).
To make it runnable anywhere with zero setup, it is implemented in
**Python 3.12, standard library only** — no dependencies. **Phase 1** (Payment Foundation), **Phase 2** (SQLite persistence +
double-entry ledger), **Release 2 + 3** (circuit breaker/retries +
transactional outbox, simulated Kafka-style consumers/DLQ, TTL cache) and
**Release 4** (Chaos Arena: persisted, deterministic, replayable
experiments), **Release 5** (Academy campaign: 10-module curriculum,
19 backend-verified missions, levels/achievements/leaderboard,
Architecture Studio + Live Observatory) and **Release 6**
(reconciliation + settlement + rule-based Night Mentor, no AI API key),
the **Free-Roam World** (Raja Raja Chozhan exploring Periya Koil
to the beach; every mission/scenario/concept as in-world quests and
encounters, F-key glossary) and **Release 7** (hardening: Docker,
CI, security tests, load script, observability, rate limiting,
replication/consensus simulators, runbooks) are implemented, followed
by an **adversarial audit** (ADR 0009) that probed/fuzzed every
subsystem and fixed what it broke — 182 tests passing. **All phases
are complete locally** (GitHub `main` currently carries through
Release 6; the World, Release 7, audit and final verification are
queued for the owner's push approval). Criterion-by-criterion
evidence, including what is simulated or not done, is in
[docs/VERIFICATION.md](docs/VERIFICATION.md); design rationale is
in the ADRs in [docs/adr/](docs/adr/).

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
- **Circuit breaker + safe retries (Release 2):** per-provider breaker
  (CLOSED/OPEN/HALF_OPEN, persisted) skips dead providers so traffic falls
  back; bounded retries with backoff **only** for `CONNECTION_ERROR` (the
  provider never accepted the payment) — declines and timeouts/`UNKNOWN`
  are never retried
- **Transactional outbox + consumers (Release 3):** payment/ledger events
  commit in the same DB transaction as the state change; a dispatcher
  publishes them to `payment-events`/`ledger-events` topics consumed by
  `notification-worker` and `analytics-worker` groups with independent
  lag/offset, at-least-once delivery, idempotent handlers, bounded
  retry → DLQ. *Simulated Kafka semantics — no real Kafka; see
  [ADR 0003](docs/adr/0003-outbox-and-simulated-messaging.md)*
- **TTL cache (Release 3):** in-process Redis stand-in for provider config
  and merchant lookup, invalidated on config change; cache-outage fault
  degrades gracefully to the DB
- **Chaos Arena (Release 4):** persisted experiments
  (`CREATED → RUNNING ⇄ PAUSED → STOPPED`, reset, replay) with seeded
  deterministic traffic, a recorded fault schedule (outage, latency,
  duplication, consumer failure, cache outage, traffic spike, seeded
  provider failure-rate), snapshot/restore isolation so faults never
  leak, metrics + verification hooks derived from real state, and
  deterministic replay with an honest equality comparison. The dashboard
  wraps it in incident scenarios (🔥 Provider Meltdown, 🐌 The Slow
  Death, 👯 Duplicate Storm, …) with "what just happened" explanations,
  under a Starry Night theme (generated starfield, gold swirls, glassy
  cards — inline only, no external assets)
- **Academy campaign (Release 5):** a Starry Night voyage across the
  PRD's 10 modules — lessons (concept → observe → experiment →
  challenge), 14 incident-framed missions with prerequisites, XP/levels
  (Stargazer → Distributed Systems Sage), 13 achievements, streaks and
  a leaderboard. **XP is proved, never claimed:** submit evaluates
  stored backend state only, client payloads are ignored, awards are
  idempotent under concurrency, and the leaderboard exposes name/XP/
  level only. Architecture Studio (`GET /api/v1/architecture`) renders
  live runtime state, and the dashboard **Live Observatory** polls it
  every 1.5s — watch traffic reroute when Provider A dies, UNKNOWN
  payments hover in limbo, duplicates get absorbed, lag bars drain and
  breakers trip/recover, with star-burst mission celebrations
  (`prefers-reduced-motion` respected). See
  [ADR 0005](docs/adr/0005-academy-campaign-and-xp-integrity.md)
- **Reconciliation + settlement (Release 6):** import a provider
  settlement report (or generate the mock provider's, with injectable
  discrepancies: missing row, amount/status mismatch, duplicate,
  unknown reference) and match it row-by-row against internal payments
  and the ledger — matched / duplicate / missing_internally /
  missing_at_provider / amount, currency, status and provider
  mismatches, ledger gaps. `UNKNOWN` payments get a *proposed*
  resolution from provider evidence, applied explicitly exactly once
  through the normal resolve path (ledger posts in the same
  transaction); nothing is auto-resolved. Re-imports (report hash) and
  re-runs (state fingerprint) are idempotent. **Settlement** pays out
  the merchant payable (partial allowed) exactly once per idempotency
  key, never below zero, as a balanced ledger transaction
  (debit `merchant_payable`, credit `settlement_clearing`)
- **Night Mentor (Release 6):** a rule-based copilot substitute — no
  LLM, no API key. `POST /api/v1/copilot/explain|ask|hint|
  analyze-incident|evaluate-design`: fixed knowledge base, honest
  "I don't know" for unknown topics, incident findings quoted from
  your actual stored state (UNKNOWN count, breaker, lag/DLQ, trial
  balance, discrepancies), escalating Socratic/direct mission hints.
  It never modifies payments/ledger/XP and refuses prompt-injection
  requests (reveal keys, award XP, delete data). See
  [ADR 0006](docs/adr/0006-reconciliation-settlement-and-rule-based-mentor.md)
- **🎮 Free-Roam World:** click **Enter the World** — you are Raja
  Raja Chozhan (WASD/arrows, Shift run, E interact, touch joystick on
  mobile) free-roaming a Van Gogh Starry Night map: inner mandapam →
  courtyard & tank → out the gopuram to the temple vista → beach.
  GTA-style minimap (gold available / green done / grey locked /
  purple mentor; click a marker for its objective, no teleport),
  third-person follow camera, animated sky, diya lamps that heal,
  ambient snakes (they hiss and flee), peacocks, monkeys, cats,
  owl/bats, fireflies, and generated WebAudio ambience (crickets,
  waves at the beach, temple bell; M mutes). **Every mission is a
  story quest**: dialogue → a real task driving the real APIs → an
  understanding check (wrong answer = −1 ❤️, explanation + glossary
  link, retry; fainting respawns you at a lamp with no XP loss) →
  backend-verified submit. All 6 chaos scenarios are shrines; provider
  shrines, ledger keeper, reconciliation desk, payout counter, gate
  consumer queue (live lag), DLQ shrine (live count) and the Night
  Mentor are live encounters. Press **F** or the floating **?**
  anywhere for the glossary — 73 terms, each ELI5 + real PayFlow
  example + temple analogy + where to see it in the world; jargon in
  panels is clickable; Esc closes. Full mapping:
  [docs/CURRICULUM_MAP.md](docs/CURRICULUM_MAP.md); design:
  [ADR 0007](docs/adr/0007-free-roam-world-and-glossary.md)
- **🌌 Real 3D mode (default, 2D toggle kept):** WebGL third-person
  Periya Koil built with vendored Three.js (r149, MIT, served
  same-origin — still zero-install/offline; all geometry/textures
  procedural). Drag to orbit, wheel zoom, HQ/LQ quality toggle.
  Tiered vimana + gopuram, pillared mandapam with golden sanctum,
  Nandi + tank, beach/ocean/lighthouse, Van Gogh swirling sky +
  crescent moon, articulated Chozhan (gold mukut, red sash, white
  dhoti). **Lots to explore:** agraharam lane + market stalls, banyan,
  well, gardens, pier, secret garden, old shrine, lore stones,
  12 hidden golden lamps to find, vista discoveries, townsfolk with
  chatter, children, temple elephant, cows/dogs, bird flock, jumping
  fish, string lights, meteor events, photo mode (**C**). Playful
  micro-interactions everywhere: ring the bell, feed the elephant,
  splash the tank, light a diya, drum rhythm game, petal confetti.
  **Opening level — the Chola Vision** (`app/vision/*.js`): after the
  cutscene you start in a purpose-built night courtyard — wet reflective
  granite, carved colonnades, rows of diyas and brass lamp stands, the
  Brihadeeswara vimana with its glowing sanctum, a hand-painted Van Gogh
  sky, HDR bloom — and walk to the sanctum steps; **E** enters the main
  world. The 🌌 button replays it; `?shot=vision` is the QA camera.
  **Graphics-max (HQ):** bloom + indigo/gold grade + vignette post
  chain, carved 512px granite/vimana textures with bump, light pools
  and reflection streaks, god rays, garlands, hero rim light, pooled
  nearest-lamp lights, and a **dynamic Van Gogh sky shader** — swirls
  flow/rotate like a live wallpaper, stars twinkle and drift, cloud
  bands cross the pulsing moon (static under reduced-motion; LQ =
  direct render for weaker devices, auto-degrade if FPS drops). **Recommended for HQ:** Apple Silicon M-series (e.g. M3 Pro) or a discrete GPU — HQ runs full-res (DPR up to 2), 4096px shadow maps, stronger bloom, 16x anisotropic filtering, denser particles and more point lights; LQ + auto step-down keep weaker devices smooth. **Character style toggle (🧍/🎨):** true 3D models (default, any camera angle) or HD-2D painted sprite billboards (`app/static/sprites/<name>.png`, transparent; missing art falls back to models automatically).
  **Intro cinematic:** first entry plays `/static/intro.mp4` (concept
  cutscene) with Tamil title + skip, fading into the mandapam; 🎬
  replays it; reduced-motion/data-saver shows a play button instead
  of autoplaying. Design:
  [ADR 0011](docs/adr/0011-graphics-max-dynamic-sky-intro.md)
- **🗣️ Tamil voices:** NPCs and Chozhan speak classical-flavoured
  Tamil (Tamil script) with English subtitles — toggle
  த+EN / தமிழ் / EN. Voice is pre-generated clips (`app/static/voice/`, manifest-mapped;
  no TTS) — missing clips show text + subtitles only. M mutes voice too.
- **🎮 Interactive glossary:** press **F** — palm-leaf manuscript with
  Story | ELI5 | Example | Try it | Quiz tabs, Mentor bubble,
  hands-on widgets (tap-pay idempotency, breaker, CAP toggle, ledger
  scale, queue/DLQ…), flip-cards, micro-quizzes and 🏅 mastered
  stamps. Nothing is a wall of text. Design:
  [ADR 0010](docs/adr/0010-3d-world-interactive-glossary-tamil-voices.md)
- **Replication + consensus simulators (Release 7):** deterministic,
  tick-based teaching models, labelled `simulated: true` in every
  response — *not* Raft, *not* a real replicated database. Replica
  lag with eventual/strong/read-your-writes reads (see the stale
  read, then be saved by read-your-writes); leader election with
  terms and quorum commit; partition the cluster and choose your CAP
  price: CP refuses minority writes, AP diverges and reconciles on
  heal with conflicts counted. Dashboard section 11 + beach quests
  (🚣 Replica Boats, 🗼 Lighthouse Council, 🌊 Broken Bridge);
  mission proof is persisted evidence, simulator whiteboards reset
  on restart. See [ADR 0008](docs/adr/0008-hardening-simulators-and-observability.md)
- **Hardening (Release 7):** Docker image (non-root, healthcheck,
  DB on a volume, no secrets baked) + `docker compose up`; GitHub
  Actions CI (Python 3.11/3.12, full suite, secret-pattern scan,
  dashboard JS syntax check, boot smoke); security headers + CSP,
  `no-store` API responses, per-merchant/per-IP rate limiting
  (429 + Retry-After), bounded inputs, auth hardening; `/health` +
  `/ready` (leak-free), authenticated `/api/v1/metrics`, structured
  secret-free request logs (`PAYFLOW_LOG_REQUESTS=1`); runbooks,
  first-hour tutorial, public-beta checklist
- **Living Starry Night sky:** the dashboard starfield twinkles and
  drifts in parallax layers with an occasional shooting star
  (requestAnimationFrame, star/DPR caps, pauses when the tab is
  hidden; `prefers-reduced-motion` gets a static sky)

Not implemented (later PRD phases): real Kafka/Redis clusters, React
frontend, LLM AI Copilot (the rule-based mentor is the honest stand-in),
auth beyond API keys, webhooks, refunds, settlement *batches*/bank
rails. Nothing here fakes those — simulated pieces are labelled as
simulations.

## Quickstart

Requires Python 3.10+. No installs.

```bash
python3 -m app            # http://127.0.0.1:8000  (dashboard at /)
                          # state persists in ./payflow.db across restarts
PAYFLOW_DB_PATH=/tmp/my.db python3 -m app        # or: python3 -m app --db-path /tmp/my.db
python3 -m unittest discover -s tests -v         # tests use temp DBs, never ./payflow.db
docker compose up --build # containerised; DB on a named volume
python3 scripts/load_test.py                     # bounded load + idempotency storm
```

New here? [docs/TUTORIAL_FIRST_HOUR.md](docs/TUTORIAL_FIRST_HOUR.md)
walks the first hour quest by quest.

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

# 7. Events: dispatch the outbox to consumers, inspect lag / DLQ
curl -s -X POST localhost:8000/api/v1/events/dispatch -H "Authorization: Bearer $KEY" -d '{}'
curl -s localhost:8000/api/v1/events -H "Authorization: Bearer $KEY"
curl -s localhost:8000/api/v1/events/consumers -H "Authorization: Bearer $KEY"
curl -s localhost:8000/api/v1/events/dlq -H "Authorization: Bearer $KEY"
# Break a consumer: its deliveries retry (bounded) then dead-letter,
# while the other consumer group keeps flowing.
curl -s -X POST localhost:8000/api/v1/chaos/faults -H "Authorization: Bearer $KEY" \
  -H 'Content-Type: application/json' \
  -d '{"target":"notification-worker","faultType":"CONSUMER_FAILURE","parameters":{}}'

# 8. Reliability: breaker state rides along in the providers view.
# Configure via PATCH, e.g. open after 2 failures, half-open after 5s:
curl -s -X PATCH localhost:8000/api/v1/providers/MOCK_PROVIDER_A \
  -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
  -d '{"breaker_failure_threshold":2,"breaker_reset_timeout_ms":5000,"retry_max_attempts":3}'
curl -s localhost:8000/api/v1/cache/stats -H "Authorization: Bearer $KEY"
```

# 9. Chaos Arena: a deterministic, replayable experiment
curl -s -X POST localhost:8000/api/v1/experiments -H "Authorization: Bearer $KEY" \
  -H 'Content-Type: application/json' -d '{"name":"Provider Failure Challenge",
  "randomSeed":123456,"configuration":{"trafficCount":10,"providerTimeoutMs":100,
  "enabledProviders":["MOCK_PROVIDER_A","MOCK_PROVIDER_B"]}}'
# -> {"id":"<experiment-id>","status":"CREATED",...}
curl -s -X POST localhost:8000/api/v1/experiments/<id>/start -H "Authorization: Bearer $KEY" -d '{}'
curl -s -X POST localhost:8000/api/v1/experiments/<id>/faults -H "Authorization: Bearer $KEY" \
  -H 'Content-Type: application/json' \
  -d '{"target":"MOCK_PROVIDER_A","faultType":"OUTAGE","parameters":{}}'
curl -s -X POST localhost:8000/api/v1/experiments/<id>/traffic -H "Authorization: Bearer $KEY" -d '{"count":10}'
curl -s localhost:8000/api/v1/experiments/<id>/metrics -H "Authorization: Bearer $KEY"
# byStatus, success/unknown rates, fallbackCount, attempts, latency p95,
# consumer lag/DLQ, duplicateDeliveries, ledgerSettled, verification{...}
curl -s -X POST localhost:8000/api/v1/experiments/<id>/stop -H "Authorization: Bearer $KEY" -d '{}'
# Stop = cleanup: faults cleared, provider config restored to baseline.
curl -s -X POST localhost:8000/api/v1/experiments/<id>/replay -H "Authorization: Bearer $KEY" -d '{}'
# Same seed + config + fault schedule re-run; response compares outcomes
# (replay.equal) honestly. Reset deletes the generated payments/ledger.
```

Experiment endpoints: `POST/GET /api/v1/experiments`,
`GET /api/v1/experiments/{id}`, `POST .../start|pause|resume|stop|reset|replay`,
`POST .../faults`, `POST .../traffic`, `GET .../events`, `GET .../metrics`.
Config is safety-bounded (`trafficCount` 1–200, ≤500 payments/run,
`providerTimeoutMs` 10–5000, amount/currency ranges validated); fault
types: `OUTAGE`, `LATENCY`, `DUPLICATION` (alias `MESSAGE_DUPLICATION`),
`CONSUMER_FAILURE`, `CACHE_OUTAGE`, `TRAFFIC_SPIKE`,
`PROVIDER_FAILURE_RATE`, with optional `durationSeconds` auto-expiry.
Only one experiment runs at a time (providers are global — see
[ADR 0004](docs/adr/0004-chaos-arena-experiments.md)). Traffic generation
is synchronous in bounded batches for determinism; `trafficPerMinute`
is validated as the target rate, not wall-clock pacing.

```bash
# 10. Academy: campaign map, start a mission, do the real thing, submit.
#     The backend verifies its own records — your payload cannot claim XP.
curl -s localhost:8000/api/v1/courses -H "Authorization: Bearer <api_key>"
curl -s -X POST localhost:8000/api/v1/missions/first-light-payment/start \
  -H "Authorization: Bearer <api_key>" -d '{}'
curl -s -X POST localhost:8000/api/v1/missions/first-light-payment/submit \
  -H "Authorization: Bearer <api_key>" -d '{}'
# -> {"completed":true,"xpAwarded":50,"totalXp":50,"rank":{...},...}
curl -s localhost:8000/api/v1/users/me/progress -H "Authorization: Bearer <api_key>"
curl -s localhost:8000/api/v1/leaderboard -H "Authorization: Bearer <api_key>"
curl -s localhost:8000/api/v1/architecture -H "Authorization: Bearer <api_key>"
```

Academy endpoints: `GET /api/v1/courses`, `GET /api/v1/courses/{id}`,
`GET /api/v1/lessons/{id}`, `GET /api/v1/missions` (per-merchant
locked/available/completed), `POST /api/v1/missions/{id}/start|submit`
(locked/unstarted → `409`; unproved submit explains what is missing),
`GET /api/v1/users/me/progress|achievements|xp`,
`GET /api/v1/leaderboard?limit=` (1–100), `GET /api/v1/architecture`.
The legacy `GET|POST /api/v1/missions/progress` keeps its Phase 1
behaviour (auto-awards the original three missions when proved).

Other endpoints: `GET /health`, `GET /api/v1/payments/{id}`,
`GET /api/v1/payments/{id}/attempts`, `GET /api/v1/payments/{id}/history`,
`PATCH /api/v1/providers/{code}` (`enabled`, `behaviour` incl.
`connection_error`, `latency_ms`, `timeout_ms`, `retry_max_attempts`,
`retry_backoff_ms`, `transient_failures`, `breaker_failure_threshold`,
`breaker_reset_timeout_ms`, `resetBreaker`), `GET/DELETE /api/v1/chaos/faults`
(fault types: `OUTAGE`, `LATENCY`, `CONSUMER_FAILURE`, `CACHE_OUTAGE`),
`GET /api/v1/missions`, `GET /api/v1/ledger/accounts|transactions|balance`,
`GET /api/v1/events?type=&status=`, `POST /api/v1/events/dispatch`,
`POST /api/v1/events/redeliver`, `GET /api/v1/events/consumers`,
`GET /api/v1/events/dlq`, `GET /api/v1/cache/stats` (all merchant-scoped
where payment data is exposed). Optional background dispatcher:
`PAYFLOW_EVENT_WORKER=1 python3 -m app`.

Reconciliation, settlement and mentor:

```bash
# Generate the mock provider's report (optionally corrupted), import, run
curl -s "localhost:8000/api/v1/reconciliation/provider-report?provider=MOCK_PROVIDER_A&discrepancies=amount_mismatch" \
  -H "Authorization: Bearer <redacted>"
curl -s -X POST localhost:8000/api/v1/reconciliation/imports \
  -H "Authorization: Bearer <redacted>" -H 'Content-Type: application/json' \
  -d '{"provider":"MOCK_PROVIDER_A","source":"generated","rows":[...]}'
curl -s -X POST localhost:8000/api/v1/reconciliation/runs \
  -H "Authorization: Bearer <redacted>" -H 'Content-Type: application/json' \
  -d '{"importId":"<import-id>"}'
# Apply proposed UNKNOWN resolutions (exactly once; safe to repeat)
curl -s -X POST localhost:8000/api/v1/reconciliation/runs/<run-id>/apply-resolutions \
  -H "Authorization: Bearer <redacted>" -d '{}'
# Pay out part of the payable balance (idempotent, never overdraws)
curl -s -X POST localhost:8000/api/v1/settlements \
  -H "Authorization: Bearer <redacted>" -H 'Idempotency-Key: payout-1' \
  -H 'Content-Type: application/json' \
  -d '{"amountMinor":2000,"currency":"INR"}'
# Ask the Night Mentor (rule-based; facts from your stored state)
curl -s -X POST localhost:8000/api/v1/copilot/analyze-incident \
  -H "Authorization: Bearer <redacted>" -d '{}'
curl -s -X POST localhost:8000/api/v1/copilot/ask \
  -H "Authorization: Bearer <redacted>" -H 'Content-Type: application/json' \
  -d '{"question":"why is UNKNOWN not FAILED?"}'
```

Also: `GET /api/v1/reconciliation/imports|runs`,
`GET /api/v1/reconciliation/runs/{id}` (+`/discrepancies`),
`GET /api/v1/settlements`,
`POST /api/v1/copilot/explain|hint|evaluate-design`
(all merchant-scoped; other merchants' payments never leak).

```bash
# 11. Simulators (Release 7, educational + deterministic)
curl -s -X POST localhost:8000/api/v1/simulators/replication/write \
  -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
  -d '{"value":"balance=100"}'
curl -s -X POST localhost:8000/api/v1/simulators/replication/read \
  -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
  -d '{"consistency":"eventual","replicaIndex":0}'   # stale: true
curl -s -X POST localhost:8000/api/v1/simulators/consensus/tick \
  -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
  -d '{"ticks":12}'                                  # elect a leader
curl -s localhost:8000/ready                         # leak-free readiness
curl -s localhost:8000/api/v1/metrics -H "Authorization: Bearer $KEY"
```

Local load-test snapshot (authoring machine, single process,
SQLite WAL): 200 payments @ concurrency 20 → 532 payments/s,
p50 37ms / p95 39ms / p99 40ms, 0 errors; 50-request duplicate
storm → exactly 1 payment; trial balance balanced. These are
lab-behaviour numbers, not capacity claims — payment creation
serialises on one writer lock by design (see Limitations).

## Ledger model

| Event | Debit | Credit |
|---|---|---|
| Payment `SUCCEEDED` (incl. resolved from `UNKNOWN`) | `provider_clearing:{provider_code}` | `merchant_payable:{merchant_id}` |
| Payment `FAILED` / `UNKNOWN` | — nothing posts — | |
| Merchant settlement (payout) | `merchant_payable:{merchant_id}` | `settlement_clearing:{merchant_id}` |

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
  experiments.py Chaos Arena: persisted experiments, seeded traffic,
                 fault schedule, metrics, deterministic replay
  content.py     Academy catalog: 10 modules, lessons, missions, achievements
  academy.py     Learning: campaign, proved XP, levels, leaderboard, topology
  ledger.py      Ledger: double-entry settlement, balances, trial balance
  reconciliation.py Reconciliation + settlement: report import/matching,
                 proposed UNKNOWN resolutions, exactly-once payout
  mentor.py      Night Mentor: rule-based copilot, state-grounded facts
  simulators.py  Replication + consensus/CAP teaching simulators
  ops.py         Metrics, secret-free structured logs, rate limiting
  world.py       Free-roam map/encounters/quests; world_ui.py game UI
  glossary.py    73-term glossary (ELI5/example/analogy)
  http_server.py HTTP routing, JSON errors, correlation IDs, hardening
  dashboard.py   Single-page UI (inline CSS/JS, no external assets)
  store.py       SQLite persistence: migrations, unique idempotency constraint
tests/test_api.py    Phase 1 suite (auth, lifecycle, 50-thread idempotency,
                     UNKNOWN/no-blind-retry, fallback, missions, dashboard)
tests/test_phase2.py Phase 2 suite (restart durability, DB unique constraint,
                     ledger posting/balance/isolation, no-secrets-in-responses)
tests/test_phase3.py Release 2+3 suite (breaker open/half-open, safe retries,
                     concurrent resolve, outbox atomicity, consumers/DLQ/lag,
                     duplicate delivery, cache hit/invalidation/outage)
tests/test_phase4.py Release 4 suite (experiment lifecycle/isolation/bounds,
                     determinism + replay equivalence, fault cleanup incl.
                     after mid-traffic exception, concurrency, persistence,
                     adversarial edge cases + earlier-phase regressions)
tests/test_phase5.py Release 5 suite (catalog integrity, mission flow/locking,
                     XP-claim rejection, concurrent submits, merchant
                     isolation, missions end-to-end, leaderboard privacy,
                     architecture state, restart durability)
tests/test_phase6.py Release 6 suite (reconciliation matching/discrepancies,
                     UNKNOWN proposed+applied exactly once, concurrent
                     runs/applies/settlements, settlement overdraw guard,
                     mentor state-grounding/injection refusal/hint
                     escalation, dashboard living-sky markers)
tests/test_world.py  World suite (glossary/curriculum coverage, quest
                     integrity, world endpoints, JS syntax)
tests/test_phase7.py Release 7 suite (simulator determinism/CAP,
                     security hardening, observability, rate limiting,
                     Docker/CI packaging, no-secrets)
tests/test_audit.py  Adversarial audit regressions (ADR 0009: settled-
                     reset guard, strict JSON, keep-alive smuggling,
                     foreign-experiment sabotage, simulator fuzz)
Dockerfile / docker-compose.yml / .github/workflows/ci.yml
scripts/load_test.py Bounded load + idempotency-storm checker
docs/runbooks/       Provider outage, DLQ backlog, UNKNOWN, DB restore
```

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Roadmap mapping to the PRD

| PRD phase | This repo |
|---|---|
| Phase 1 — Payment Foundation (merchants, payments, providers, idempotency, UNKNOWN) | ✅ Implemented (Python slice) |
| Chaos Arena (experiments, fault injection, replay, metrics) | ✅ Implemented (ADR 0004); dashboard incident scenarios + Starry Night theme |
| Academy (missions, XP) | ✅ 10-module campaign, 19 proved missions, levels, achievements, leaderboard (ADR 0005) |
| Persistence | 🟡 SQLite now (migrations, WAL, unique idempotency constraint); PostgreSQL/Flyway is the PRD target |
| Reliability (breaker, retries) + event-driven (outbox, consumers, DLQ, cache) | ✅ Semantics real, Kafka/Redis transport simulated (ADR 0003) |
| Ledger (double-entry) | ✅ Settlement posting, derived balances, trial balance |
| Reconciliation + settlement | ✅ Report import/matching, proposed UNKNOWN resolutions, exactly-once payout (ADR 0006) |
| React + TypeScript frontend, Architecture Studio | 🟡 Architecture Studio + Live Observatory in the inline dashboard; React is the PRD target |
| Java 21 + Spring Boot modular monolith | ⬜ Target stack; module boundaries here mirror it |
| AI Copilot (Python + FastAPI) | 🟡 Rule-based Night Mentor now (no API key, state-grounded); LLM copilot is the PRD target (ADR 0006) |
| Observability (OpenTelemetry/Grafana), Docker/Azure, GitHub Actions | 🟡 Docker + CI + /health//ready//metrics + structured logs + runbooks (Release 7, ADR 0008); Azure/Grafana/OTel are the PRD target |

## Limitations

- SQLite is a single-file, single-writer database: right for this lab,
  not a substitute for the PRD's PostgreSQL in production.
- Payment creation still holds one in-process lock across the mock provider
  call, so payments serialise within a process. The DB unique constraints
  (idempotency, one ledger posting per payment) are the real invariants.
- Ledger covers payment settlement + merchant payout: no refunds, fees,
  FX, or bank-rail settlement batches. Experiment reset/replay refuses
  (409 SETTLED_FUNDS) when deleting generated payments would drive a
  payable balance negative — settled money cannot be un-generated
  (adversarial audit, ADR 0009).
- Messaging is simulated in-process/SQLite: no partitioning, replication,
  rebalancing or cross-process consumers. The outbox, dedupe, lag and DLQ
  semantics are the real patterns; the transport is not Kafka. Same for
  the cache vs Redis. ADR 0003 maps the path to the real systems.
- Experiments share the global provider/consumer/cache runtime while
  running (one at a time, snapshot/restore on cleanup); replay reproduces
  generation, not manual interventions or wall-clock fault expiry.
- The mentor is deterministic rules over a fixed knowledge base: it
  cannot answer outside its topics (and says so), and its incident
  analysis is only as deep as the stored signals it reads.
- Academy proof is state-based, so a few missions must be submitted
  while their proof exists (e.g. traffic-spike payments before an
  experiment reset deletes them); awarded XP and recorded evidence
  themselves survive resets/restarts deliberately.
- Simulators are deterministic teaching models: RPCs complete
  within a tick, state is an in-memory whiteboard (evidence/XP
  persist). They prove concepts, not production behaviour — real
  Kafka/Redis/PostgreSQL/Raft are never claimed.
- Rate limiting/metrics/logs are in-process (one lab instance);
  Docker/CI files are content-validated, image build/run still to
  be confirmed on a Docker-capable machine; no Azure deployment.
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
