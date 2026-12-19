# ADR 0009 — Adversarial audit: break it, fix it, pin it with tests

Status: accepted. Scope: every subsystem shipped through Release 7 +
Free-Roam World (153 tests at audit start). Method: live-server probe
scripts (malformed types, huge values, duplicate JSON keys, NaN,
deep nesting, keep-alive body smuggling, cross-merchant sabotage),
randomised simulator fuzzing (200 seeds × 200 operations), and code
review of money/idempotency/auth/state-machine paths. Every fix below
has a regression test in `tests/test_audit.py` (20 tests; suite now
173, all passing). No secrets were added or exposed; secret-pattern
grep is clean (pattern definitions in CI/tests are not secrets).

## Findings fixed

| # | Severity | Subsystem | Finding | Fix |
|---|---|---|---|---|
| 1 | High | Experiments + ledger | Reset/replay deleting experiment payments whose proceeds were already **settled** drove `merchant_payable` negative (trial balance still "balanced", hiding it). Known issue from Release 6, now closed. | `_delete_generated_state` refuses with `409 SETTLED_FUNDS` when deletion would drive any currency's payable below zero. Settled money cannot be un-generated. Reset still works when other balance covers it. |
| 2 | High | Reconciliation | An UNKNOWN payment whose provider row disagreed on status **and** amount/currency/provider still got a proposed resolution; applying it would post the full internal amount on contradictory evidence. | Proposals only when the row otherwise agrees exactly; `apply-resolutions` also refuses pre-existing contradictory discrepancies as conflicts. Run fingerprint now includes ledger state. |
| 3 | High | Consensus simulator | Fuzzing found **two leaders in the same term** (AP partition sides minting the same term; heartbeat term-mutation deposing nobody), including CP after heal races — breaks the core Raft invariant the simulator teaches. | Simulator-wide monotonic term allocation; equal/higher-term heartbeat deposes a rival leader. Fuzz (200×200) now clean; CP divergent writes remain 0. |
| 4 | Medium | Chaos faults | `LATENCY` latency unbounded (`10^12` ms accepted, bool accepted); non-string `faultType` → 500; non-object/arbitrary `parameters` stored and echoed (500 KB junk in experiment responses). | Latency bounded 0–10000, bool rejected, types validated (400 not 500), parameters whitelisted to declared keys in both chaos and experiment faults. |
| 5 | Medium | HTTP/JSON | Duplicate JSON keys parsed last-wins (`{"amount":100,"amount":999999}` charged 999999); `NaN`/`Infinity` constants accepted by the parser; 10000-deep nesting → 500 RecursionError (stack-dependent). | Strict JSON: duplicate keys and non-JSON constants rejected; explicit nesting cap (100) scanned outside strings. |
| 6 | Medium | HTTP plumbing | A body on GET was left unread: its bytes were parsed as the next request on the keep-alive connection (smuggling shape, 501 HTML reflecting raw input). Unsupported methods (TRACE/CONNECT/…) returned stdlib HTML reflecting the method. | Bodies on body-less methods are drained (bounded) or the connection closes; `send_error` answers sanitised JSON, unsupported methods are a clean 405. |
| 7 | Medium | Isolation | Any merchant could `chaos/reset`, inject global faults, or PATCH providers while **another merchant's** experiment was RUNNING/PAUSED, silently clearing its faults and breaking baseline isolation. | Global chaos/provider controls return `409 EXPERIMENT_ACTIVE` for non-owners while an experiment is active. The owner keeps documented manual control (baseline restore overwrites it). |
| 8 | Medium | Auth | Failed API-key auth was not rate-limited (online guessing); merchant `status` was never checked. | Per-IP failed-auth limiter (default 300/min, `PAYFLOW_AUTH_FAILURE_LIMIT_PER_MINUTE`, 429 + Retry-After; `X-Forwarded-For` never trusted). Non-ACTIVE merchants are rejected. |
| 9 | Medium | Crash recovery | A payment left `CREATED`/`PROCESSING` by a dead process stayed stuck forever; idempotent replay returned the zombie. | On startup such payments are parked in `UNKNOWN` with history + outbox event (ambiguous ≠ failed), resolvable explicitly. |
| 10 | Low | Input bounds | Payment `Idempotency-Key` unbounded (5000 chars stored); resolve `reason` non-string → 500, unbounded string stored; merchant names accepted CR/LF/NUL/bidi-override (log-injection/spoofing on leaderboard); mentor choice names unbounded and reflected. | Key ≤200, reason string ≤500, control/bidi characters rejected in names, choice names ≤64. |
| 11 | Low | Events | `redeliver` on an unpublished event returned 200 PENDING although no delivery existed; non-string consumer/eventId → 500. | Type-validated; 404 unless a delivery row actually exists. |
| 12 | Low | Replication simulator | `sessionVersion` negative/string silently coerced — a lagging replica could report a stale read as fresh (`stale:false` with `value:null`). Strong-read XP evidence recorded with no write at all. | `sessionVersion` validated; `stale` honestly reflects replica-vs-primary; strong-read evidence requires an actual write. |
| 13 | Low | Academy | Traffic-spike proof counted succeeded payments generated **before** the spike fault was injected. | Proof query requires `seq_index >= injected_at_traffic_index`. |
| 14 | Low | Dashboard | Registration response (including the full API key) was rendered into the dashboard output pane. | Output renderer masks `apiKey` values (`pf_live_…last4 (masked)`), matching the world UI. Key remains in memory only. |
| 15 | Low | Ops/DoS | Metrics route cardinality unbounded via arbitrary 404 paths; rate-limiter eviction scanned 10k buckets per new identity (CPU DoS at the cap); cache entries unbounded. | Route cap with `__other__` bucket; O(1) eviction; cache capped at 10k entries. |
| 16 | Low | Packaging | `.dockerignore` patterns did not cover nested `app/__pycache__`, nested DB/env files; load-test guard could be defeated by redirect to a remote host or non-http(s) scheme. | Depth patterns (`**/…`) added; load test refuses non-http(s) bases and never follows redirects. |
| 17 | Low | CLI | Invalid `PAYFLOW_PORT` crashed with a traceback. | Friendly argparse error; port range validated. |

## Probed and found sound (no change)

- Money concurrency: concurrent payments/settlements/resolves/
  apply-resolutions/mission submits remain exactly-once (store lock +
  DB unique constraints); payable never negative via settlements;
  amounts/currencies strictly validated (bool/float/negative/huge
  rejected); trial balance balanced after chaos operations.
- Idempotency: cross-merchant and cross-endpoint key reuse is scoped
  (`UNIQUE(merchant_id, key)` per resource); same-key/different-payload
  races conflict; replay after state change returns the original.
- Isolation: cross-merchant reads of payments/attempts/history,
  ledger, experiments, imports, runs, settlements, simulators all
  404; leaderboard/architecture/world payloads carry no ids, keys or
  hashes; SQLi strings are data (parameterised everywhere); stored
  XSS names are escaped in dashboard/world/leaderboard rendering.
- State machines: illegal transitions (resolve terminal, pause
  stopped, submit locked/unstarted, settle twice) are 409;
  one-active-experiment holds under concurrency.
- Events: duplicate delivery absorbed, DLQ bounded (no poison loop),
  offsets never regress, outbox atomic with state/ledger.
- XP: payloads cannot award XP; concurrent submit awards once;
  evidence is merchant-scoped; quest understanding checks are
  client-side by design, but backend proof cannot be forged.
- Mentor/glossary: injection attempts cannot reveal keys or modify
  state (no such capability exists); unknown topics get an honest
  "I don't know"; answers quote stored state only.
- Persistence: migrations v1→v6 apply atomically with FK checks;
  restart durability and WAL verified by existing suites.

## Accepted risks (lab scope, documented)

- **Global runtime:** providers/consumers/cache are shared lab state.
  Any authenticated merchant can inject chaos or PATCH providers when
  no foreign experiment is active, and `events/dispatch` processes
  all merchants' deliveries (aggregate counts only, effects
  idempotent). This is the teaching-lab model, labelled in the UI;
  production would scope these per tenant / behind admin auth.
- **Single process per DB file:** the in-process lock plus SQLite
  constraints are the invariants. Running two servers on one DB file
  is unsupported (crash recovery would park the other's in-flight
  payments as UNKNOWN — safe for money, surprising operationally).
- **Unbounded list endpoints** (payments, ledger, imports, …) return
  full merchant-scoped lists; bounded by per-merchant rate limiting
  and lab scale. Pagination is the production path.
- **Content-Type** is not enforced on JSON bodies: auth is a bearer
  header (no cookies), so there is no CSRF surface to protect; strict
  JSON parsing still applies.
- **XP proof can predate mission start** and a manufactured
  reconciliation report can prove the detective mission — both are
  "the learner really ran the mechanism" by lab design.
- **Base image / CI actions** are tag-pinned, not digest-pinned;
  Docker build/run still to be confirmed on a Docker-capable machine.

## API-visible changes

- Experiment reset/replay may now return `409 SETTLED_FUNDS`.
- Global chaos/provider controls may return `409 EXPERIMENT_ACTIVE`
  during another merchant's experiment.
- Stricter validation returns 400 where some malformed inputs
  previously returned 201/500 (chaos latency >10000, duplicate JSON
  keys, oversized idempotency keys/reasons, control-char names).
  Well-formed clients are unaffected.
