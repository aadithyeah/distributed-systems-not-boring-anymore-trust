# Runbook: Consumer lag / DLQ backlog

**Signals:** `GET /api/v1/events/consumers` lag growing;
`GET /api/v1/events/dlq` non-empty; metrics `consumerLag` /
`deadLettered` gauges rising; one consumer `failing: true`.

**Diagnose:**
1. Which consumer, which topic, since when (lag vs processed).
2. DLQ entries: same event repeatedly (poison) or everything
   (consumer down)?
3. `unpublishedOutbox` > 0 means the dispatcher has not run —
   `POST /api/v1/events/dispatch` (or set `PAYFLOW_EVENT_WORKER=1`).

**Act:**
- Consumer down: clear the fault (`DELETE /api/v1/chaos/faults`),
  then dispatch; lag drains in order, handlers are idempotent so
  redelivery is safe.
- Poison message: leave it quarantined in the DLQ, fix the cause,
  then `POST /api/v1/events/redeliver` for that event + consumer.
- Verify: lag back to 0, DLQ stable, trial balance still balanced.

**Never:** delete DLQ rows to make the graph green — the DLQ is
evidence, and in a real system those events represent money movement
someone must account for.
