# ADR 0003: Transactional outbox + simulated Kafka/Redis semantics

Status: accepted (Release 2 reliability + Release 3 event-driven)

## Context

The PRD's Release 3 introduces Kafka (topics, consumer groups, retry/DLQ),
Redis (cache), background workers and OpenTelemetry, and Release 2 adds
circuit breakers and retry policies. This repo is a zero-dependency,
single-process Python lab: running real Kafka/Redis would break the
"clone and run anywhere" property that makes it useful for learning.

## Decision

Implement the **semantics** for real, simulate the **transport**, and label
the difference everywhere:

- **Transactional outbox (real).** Every payment/ledger state change writes
  an `outbox_events` row in the *same SQLite transaction* as the state
  change, history record and (for successes) ledger posting. An event
  exists if and only if the state change committed — proven by a rollback
  test. This is exactly the pattern used with Kafka in production; only
  the relay target differs.
- **Topics & consumer groups (simulated transport).** `payment-events` and
  `ledger-events` topics; `notification-worker` and `analytics-worker`
  consumer groups, each with independent deliveries, offset and lag.
  Deliveries are rows, not Kafka partitions: there is no partitioning,
  replication, rebalancing or cross-process consumption.
- **At-least-once + idempotent consumers (real).** Redelivery is a
  first-class operation (`POST /api/v1/events/redeliver`); each consumer
  records `(consumer, event_id)` in `processed_events` in the same
  transaction as its effect (notification row / analytics counter), so a
  duplicate delivery is a no-op. Proven by test.
- **Bounded retry → DLQ (real).** A failing handler (injectable via the
  `CONSUMER_FAILURE` chaos fault) is retried once per dispatch, up to
  `MAX_DELIVERY_ATTEMPTS`, then dead-lettered with its error, inspectable
  at `GET /api/v1/events/dlq`. One consumer group failing never blocks the
  other.
- **Cache (simulated Redis).** In-process TTL cache for provider config and
  merchant lookup, invalidated on config change, with hit/miss/error stats.
  A `CACHE_OUTAGE` chaos fault makes every cache operation fail over to
  SQLite — payments keep working, because a cache must be an optimisation,
  never a dependency.
- **Workers.** `POST /api/v1/events/dispatch` is the deterministic path
  (used by tests and the dashboard). An optional background dispatcher
  thread (`PAYFLOW_EVENT_WORKER=1`) calls the same code on an interval.
- **Reliability (Release 2).** Per-provider circuit breaker
  (CLOSED/OPEN/HALF_OPEN, config *and* state persisted) and bounded retries
  with backoff — but **only** for `CONNECTION_ERROR`, where the provider
  never accepted the payment. Declines are definitive and timeouts are
  ambiguous (`UNKNOWN`): neither is ever retried or fallen back from.
  This is the PRD's central safety rule, now enforced across retry,
  fallback and breaker paths alike.

## Path to real Kafka/Redis (PRD target)

The seams are deliberate: `app/events.py:emit()` is the only outbox writer,
so a Kafka relay replaces `dispatch()`'s publish step without touching
payment code; consumer handlers already assume at-least-once delivery and
dedupe by event id, which is the contract Kafka consumers need; the cache
interface (`get/set/invalidate/stats` + graceful degradation) maps onto a
Redis client with the same call sites. Correlation IDs already propagate
payment → event → consumer effect, ready to become trace context.

## Consequences

- Single-process ceiling: dispatcher and consumers share the SQLite writer
  lock with the API. Fine for a lab; the PRD's PostgreSQL + Kafka design is
  the production answer.
- Lag/offset are per-merchant views over global deliveries (merchant
  isolation), not Kafka consumer-group offsets in the strict sense.
- Breaker state is persisted, so an OPEN breaker survives restart until its
  reset timeout elapses or chaos reset clears it — deliberate, and tested.
