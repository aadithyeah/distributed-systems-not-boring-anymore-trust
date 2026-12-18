# ADR 0005: Academy campaign, XP integrity, live visualisation

Status: accepted (Release 5)

## Context

The PRD's Academy (Release 5) requires a structured curriculum, missions
with measurable success conditions, XP awarded only after backend
validation, persistent progress, achievements, leaderboards, and users
unable to manipulate their own XP or others' progress. The user also
directed that the game be genuinely immersive — real-time visuals, not
clone-and-read-docs — under the Starry Night theme, with best/worst/
edge-case handling and no logical loopholes.

## Decisions

1. **Content as validated data.** `app/content.py` holds the 10 PRD
   modules, one four-stage lesson each (concept → observe → experiment
   → challenge), 14 missions with prerequisites, 13 achievements and
   7 ranks. `validate_catalog()` runs at import and in tests: unique
   ids, known modules, existing prerequisites, no cycles, positive XP,
   monotonic rank thresholds. A bad content edit fails fast instead of
   soft-locking players.
2. **Proof from stored state only.** Verifiers read payments, ledger
   trial balance/balances, consumer lag/DLQ, experiments (replay
   verdict, spike survival) and a persisted `academy_evidence` table
   for transient events that would otherwise evaporate (duplicate
   delivery absorbed, DLQ landing, breaker opened/recovered, payment
   succeeded during cache outage). Evidence is recorded at the moment
   the backend observes the event, in the same transaction where one
   exists. Submit/start payloads are ignored entirely.
3. **Idempotent, race-safe awards.** `mission_awards` and
   `achievement_awards` primary keys + `INSERT OR IGNORE` under the
   store lock: concurrent submits award exactly once (tested with 10
   threads). Total XP is derived by summing awards; levels are a pure
   function of total XP.
4. **Prerequisites gate the campaign; legacy behaviour preserved.**
   The three original missions are prerequisite-free roots. The legacy
   `missions/progress` endpoint still auto-awards exactly those three;
   campaign missions award only on explicit start → submit. Locked or
   unstarted submits are `409`; unproved submits explain what is
   missing without revealing verifier internals.
5. **XP survives reset/restart deliberately.** Reset deletes generated
   experiment state, not history: proved XP and evidence persist.
   A few proofs are state-based and must be submitted while they exist
   (e.g. spike payments before reset) — documented in README.
6. **Leaderboard privacy.** Display name, XP, level, missions only —
   no merchant ids, keys, hashes or emails. Ties share a rank
   (competition ranking); limit is bounded 1–100.
7. **Architecture Studio + Live Observatory.** `GET /architecture`
   returns nodes/edges from actual runtime state (providers/breaker/
   cache labelled global; payments/consumers/ledger/experiments
   merchant-scoped). The dashboard polls it plus payments/profile
   every 1.5s and renders animated flow lines, rerouting highlights,
   an UNKNOWN limbo chip, lag bars, DLQ badges, breaker icons and
   star-burst mission/level-up celebrations. Inline only, no external
   assets, `prefers-reduced-motion` disables animation. Dynamic names
   are HTML-escaped before insertion.

## Consequences

- The campaign is completable end-to-end through real system actions;
  every mission was exercised in tests via the real API.
- Evidence recording adds small hooks in payment/events paths; each is
  a single idempotent insert and cannot affect payment correctness.
- Polling is a deliberate simplicity trade-off vs SSE/WebSockets
  (PRD §8.5 suggests SSE later); 1.5s polling of three cheap,
  merchant-scoped reads is fine for a local lab and keeps the
  zero-dependency promise. Remaining visual polish (per-payment
  packet animation, campaign map pathing) is a final-pass item.
