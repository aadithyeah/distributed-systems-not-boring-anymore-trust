# ADR 0004: Chaos Arena experiments — determinism, isolation, replay

Status: accepted (Release 4)

## Context

PRD §2.3/§6/§8.2 and Release 4 acceptance require experiments that can be
created, started, paused, fault-injected, observed (metrics/events),
stopped, reset and replayed — with fault injection changing *actual*
runtime behaviour, experiments isolated, metrics reflecting real outcomes,
cleanup after completion *and* failure, and replayability from recorded
inputs. The earlier chaos faults were global and unstructured: they leaked
until a manual reset and carried no schedule, seed or metrics.

## Decision

- **Persisted experiments** (migration v4): lifecycle
  `CREATED -> RUNNING <-> PAUSED -> STOPPED`, plus reset and replay.
  Invalid transitions are `409`. Everything is merchant-scoped; another
  merchant's experiment is `404`, never `403` (no existence leak).
- **Deterministic traffic.** Synchronous bounded batches generated from
  `random.Random(seed)`; each payment consumes a fixed set of draws
  (amount, currency, failure roll), so batch splits do not change the
  sequence. References and idempotency keys are deterministic per
  experiment/run/index. `trafficPerMinute` is accepted and validated as
  the target rate, but generation is deliberately synchronous/batched for
  reproducibility (documented in the README) rather than wall-clock paced.
- **Fault schedule.** Every fault records the traffic index at which it
  was injected. Fault types: `OUTAGE`, `LATENCY`, `DUPLICATION`
  (alias `MESSAGE_DUPLICATION`), `CONSUMER_FAILURE`, `CACHE_OUTAGE`,
  `TRAFFIC_SPIKE`, `PROVIDER_FAILURE_RATE` (seeded per-payment roll, so
  the same seed reproduces the same declines). Optional
  `durationSeconds` auto-expires a fault (checked lazily, runtime rebuilt).
- **Isolation via snapshot/restore.** At start, the experiment snapshots
  everything it may touch: provider config *including circuit-breaker
  state*, consumer failure modes, cache outage. Faults mutate that
  runtime for real — they never touch existing payment state or bypass
  payment invariants (UNKNOWN is still never retried). Stop, reset and
  replay restore the snapshot and clear faults, including after an
  exception mid-traffic or mid-replay (tested by fault-injecting the
  traffic generator itself). Only one experiment may be RUNNING/PAUSED at
  a time (`409 EXPERIMENT_CONFLICT`), because providers are global in
  this lab.
- **Replay.** From STOPPED: capture original metrics + fault schedule,
  delete the run's generated state, restore the *same baseline*, re-run
  the same seed/config re-injecting faults at the same traffic indices,
  end STOPPED with an honest comparison (`equal` only if status counts,
  totals and fallback count match).
- **Reset** deletes strictly the experiment's generated payments and
  everything hanging off them (attempts, history, outbox/deliveries/
  consumer effects incl. analytics counters, ledger postings), restoring
  balances and trial balance. Mission XP already earned is kept — it was
  proved, not claimed.
- **Metrics** are derived from stored state for the current run: status
  counts/rates, fallback count, attempts by provider/outcome, measured
  attempt latency avg/p95/max (`payment_attempts.latency_ms`, migration
  v4), breaker states, consumer lag/DLQ/unpublished scoped to the run's
  events, duplicate deliveries absorbed, ledger settled totals, and a
  `verification` block the Academy (Release 5) will use for missions.
- **Safety bounds everywhere**: traffic per batch/run, amounts,
  currencies, timeout, latency, failure rate, spike size, duplication
  copies, fault duration, name/seed ranges. Absurd values are `400`.
- **Immersive dashboard**: incident scenarios (Provider Meltdown, The
  Slow Death, Duplicate Storm, Consumer Collapse, Cache Blackout,
  Traffic Tsunami) with narrative framing, live status pill/animation,
  and "what just happened / what you learned" explanations derived from
  real metrics — under a Starry Night design system (deep indigo, gold
  swirls, generated starfield, glassy cards, design tokens in `:root`
  for later phases; no external assets; `prefers-reduced-motion`
  respected). The story campaign/levels/visualisation proper is
  Release 5; this establishes the theme and tone.

## Known limitations (honest)

- Providers/consumers/cache are global runtime in one process, so while
  an experiment runs its faults can affect other merchants' *new*
  payments. One-at-a-time experiments + snapshot/restore bound the blast
  radius; true per-tenant isolation needs the PRD's service extraction.
- Manual provider PATCHes or global chaos resets during an experiment
  are overwritten by the baseline restore on stop — the experiment owns
  the runtime while it runs.
- Replay reproduces *generation*, not manual interventions: resolving an
  UNKNOWN by hand, fault-expiry wall-clock timing, and circuit-breaker
  half-open timing can make a replay differ. The comparison reports that
  honestly (`equal: false`) instead of hiding it.
- Traffic is synchronous and serialised by the in-process lock; a large
  latency-fault batch can block other requests for its duration (bounded
  by the traffic/timeout caps).

## Consequences

Experiments are now the unit of learning: create, break, observe, clean
up, replay, prove it. Release 5 missions can verify outcomes
programmatically from `metrics.verification` instead of trusting the
client, and the dashboard theme/tokens carry forward.
