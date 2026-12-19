"""Event-driven bounded context (Release 3): transactional outbox + a
simulated Kafka-style bus. Honestly labelled: there is no Kafka or Redis
here — the *semantics* are real and tested (outbox atomicity, topics,
consumer groups with independent offsets/lag, at-least-once delivery,
idempotent consumers, bounded retry -> DLQ), the transport is SQLite tables
plus an in-process dispatcher. Path to real Kafka: docs/adr/0003.

Flow:
  payment/ledger state change + outbox row commit in ONE DB transaction
  -> dispatcher publishes outbox rows to topics, creating one delivery per
     subscribed consumer group
  -> each consumer processes its deliveries independently (own lag/offset),
     recording the event id in processed_events in the same transaction as
     its effect, so redelivery can never duplicate the effect
  -> a handler that keeps failing is retried a bounded number of times
     (one attempt per dispatch) and then dead-lettered with its error.

Correlation IDs propagate payment -> outbox event -> delivery -> consumer
effect records.
"""
import json
import threading

from .util import new_id, now_iso

TOPICS = {
    "payment-events": ["notification-worker", "analytics-worker"],
    "ledger-events": ["analytics-worker", "notification-worker"],
}
CONSUMERS = ["notification-worker", "analytics-worker"]
MAX_DELIVERY_ATTEMPTS = 3


def topic_for(event_type):
    return "ledger-events" if event_type.startswith("ledger.") else "payment-events"


def emit(store, event_type, aggregate_id, merchant_id, correlation_id, payload):
    """Write an outbox row. MUST be called inside the caller's DB
    transaction so the event exists iff the state change committed."""
    event_id = new_id()
    store.conn.execute(
        "INSERT INTO outbox_events(id, topic, event_type, aggregate_type, "
        "aggregate_id, merchant_id, payload_json, correlation_id, status, "
        "created_at) VALUES (?,?,?,?,?,?,?,?, 'PENDING', ?)",
        (event_id, topic_for(event_type), event_type, "payment", aggregate_id,
         merchant_id, json.dumps(payload), correlation_id, now_iso()))
    return event_id


def _event_dict(row):
    return {"id": row["id"], "seq": row["seq"], "topic": row["topic"],
            "type": row["event_type"], "aggregateId": row["aggregate_id"],
            "merchantId": row["merchant_id"],
            "payload": json.loads(row["payload_json"]),
            "correlationId": row["correlation_id"], "status": row["status"],
            "createdAt": row["created_at"], "publishedAt": row["published_at"]}


def list_events(store, merchant, event_type=None, status=None, limit=200):
    """Merchant-scoped: a merchant only ever sees its own events."""
    sql = "SELECT * FROM outbox_events WHERE merchant_id=?"
    params = [merchant["id"]]
    if event_type:
        sql += " AND event_type=?"
        params.append(event_type)
    if status:
        sql += " AND status=?"
        params.append(status)
    sql += " ORDER BY seq LIMIT ?"
    params.append(limit)
    with store.lock:
        return [_event_dict(r) for r in store.conn.execute(sql, params)]


# -- consumer failure injection (chaos) ------------------------------------
def set_consumer_failure(store, consumer, failing):
    with store.lock, store.transaction():
        store.conn.execute(
            "INSERT INTO consumer_controls(consumer_name, fail_mode) VALUES (?,?) "
            "ON CONFLICT(consumer_name) DO UPDATE SET fail_mode=excluded.fail_mode",
            (consumer, "always" if failing else "none"))


def _consumer_failing(store, consumer):
    row = store.conn.execute(
        "SELECT fail_mode FROM consumer_controls WHERE consumer_name=?",
        (consumer,)).fetchone()
    return bool(row) and row[0] == "always"


# -- handlers: effects are deduped by processed_events ----------------------
def _handle(store, consumer, event):
    """Apply one consumer's effect. Caller guarantees dedupe transaction."""
    payload = json.loads(event["payload_json"])
    if consumer == "notification-worker":
        message = (f"{event['event_type']} for payment "
                   f"{event['aggregate_id']}: status={payload.get('status')}")
        store.conn.execute(
            "INSERT INTO notifications(id, event_id, merchant_id, message, "
            "correlation_id, created_at) VALUES (?,?,?,?,?,?)",
            (new_id(), event["id"], event["merchant_id"], message,
             event["correlation_id"], now_iso()))
    elif consumer == "analytics-worker":
        store.conn.execute(
            "INSERT INTO analytics_counters(metric, count) VALUES (?,1) "
            "ON CONFLICT(metric) DO UPDATE SET count=count+1",
            (event["event_type"],))
    else:  # pragma: no cover - guarded by TOPICS
        raise ValueError(f"Unknown consumer {consumer}")


def _process_delivery(store, delivery):
    """One delivery attempt. Returns 'processed' | 'duplicate' | 'retry' | 'dlq'."""
    consumer, event_id = delivery["consumer_name"], delivery["event_id"]
    event = store.conn.execute(
        "SELECT * FROM outbox_events WHERE id=?", (event_id,)).fetchone()
    attempts = delivery["attempts"] + 1
    try:
        if _consumer_failing(store, consumer):
            raise RuntimeError(f"{consumer} handler failure (injected fault)")
        with store.transaction():
            cursor = store.conn.execute(
                "INSERT OR IGNORE INTO processed_events(consumer_name, event_id, "
                "correlation_id, processed_at) VALUES (?,?,?,?)",
                (consumer, event_id, event["correlation_id"], now_iso()))
            if cursor.rowcount == 0:
                outcome = "duplicate"      # at-least-once redelivery: no-op
                # Academy proof, in the same transaction as the dedupe.
                store.record_evidence(event["merchant_id"],
                                      "duplicate_delivery",
                                      f"{consumer}:{event_id}")
            else:
                _handle(store, consumer, event)
                outcome = "processed"
            store.conn.execute(
                "UPDATE consumer_deliveries SET status='PROCESSED', attempts=?, "
                "last_error=NULL, processed_at=? WHERE id=?",
                (attempts, now_iso(), delivery["id"]))
        return outcome
    except Exception as exc:  # handler failure: bounded retry, then DLQ
        status = "DLQ" if attempts >= MAX_DELIVERY_ATTEMPTS else "PENDING"
        store.conn.execute(
            "UPDATE consumer_deliveries SET status=?, attempts=?, last_error=? "
            "WHERE id=?", (status, attempts, str(exc), delivery["id"]))
        if status == "DLQ":
            store.record_evidence(event["merchant_id"], "dead_letter",
                                  delivery["id"])
        return "dlq" if status == "DLQ" else "retry"


def dispatch(store, limit=500):
    """Publish pending outbox rows, then attempt each pending delivery once.

    Deterministic (this is the test path); the optional background worker
    simply calls this on an interval. Returns aggregate counts only — no
    payment payloads — so dispatching never leaks another merchant's data.
    """
    summary = {"published": 0, "processed": 0, "duplicates": 0,
               "retried": 0, "deadLettered": 0}
    with store.lock:
        pending = store.conn.execute(
            "SELECT * FROM outbox_events WHERE status='PENDING' "
            "ORDER BY seq LIMIT ?", (limit,)).fetchall()
        for event in pending:
            with store.transaction():
                for consumer in TOPICS[event["topic"]]:
                    store.conn.execute(
                        "INSERT OR IGNORE INTO consumer_deliveries(id, "
                        "consumer_name, event_id, topic, status, attempts, "
                        "correlation_id, created_at) "
                        "VALUES (?,?,?,?,'PENDING',0,?,?)",
                        (new_id(), consumer, event["id"], event["topic"],
                         event["correlation_id"], now_iso()))
                store.conn.execute(
                    "UPDATE outbox_events SET status='PUBLISHED', published_at=? "
                    "WHERE id=?", (now_iso(), event["id"]))
            summary["published"] += 1
        deliveries = store.conn.execute(
            "SELECT * FROM consumer_deliveries WHERE status='PENDING' "
            "ORDER BY created_at, rowid LIMIT ?", (limit,)).fetchall()
        for delivery in deliveries:
            outcome = _process_delivery(store, delivery)
            summary[{"processed": "processed", "duplicate": "duplicates",
                     "retry": "retried", "dlq": "deadLettered"}[outcome]] += 1
    return summary


def redeliver(store, merchant, consumer, event_id):
    """Simulate at-least-once redelivery of one event to one consumer."""
    if not isinstance(consumer, str) or not isinstance(event_id, str):
        return None
    with store.lock:
        event = store.conn.execute(
            "SELECT * FROM outbox_events WHERE id=? AND merchant_id=?",
            (event_id, merchant["id"])).fetchone()
        if not event or consumer not in CONSUMERS:
            return None
        cursor = store.conn.execute(
            "UPDATE consumer_deliveries SET status='PENDING' "
            "WHERE consumer_name=? AND event_id=?", (consumer, event_id))
        if cursor.rowcount == 0:
            # Unpublished event: no delivery exists yet to redeliver.
            return None
        return {"consumer": consumer, "eventId": event_id, "status": "PENDING"}


def consumers_status(store, merchant):
    """Per-consumer lag/processed/DLQ, scoped to this merchant's events."""
    result = []
    with store.lock:
        unpublished = store.conn.execute(
            "SELECT COUNT(*) FROM outbox_events WHERE merchant_id=? "
            "AND status='PENDING'", (merchant["id"],)).fetchone()[0]
        for consumer in CONSUMERS:
            rows = store.conn.execute(
                "SELECT d.status, COUNT(*) AS n, MAX(e.seq) AS max_seq "
                "FROM consumer_deliveries d "
                "JOIN outbox_events e ON e.id=d.event_id "
                "WHERE d.consumer_name=? AND e.merchant_id=? GROUP BY d.status",
                (consumer, merchant["id"])).fetchall()
            counts = {r["status"]: r["n"] for r in rows}
            offset = store.conn.execute(
                "SELECT COALESCE(MAX(e.seq),0) FROM consumer_deliveries d "
                "JOIN outbox_events e ON e.id=d.event_id "
                "WHERE d.consumer_name=? AND e.merchant_id=? "
                "AND d.status='PROCESSED'", (consumer, merchant["id"])).fetchone()[0]
            result.append({
                "consumer": consumer,
                "topics": [t for t, cs in TOPICS.items() if consumer in cs],
                "lag": counts.get("PENDING", 0),
                "processed": counts.get("PROCESSED", 0),
                "deadLettered": counts.get("DLQ", 0),
                "offset": offset,
                "failing": _consumer_failing(store, consumer)})
    return {"consumers": result, "unpublishedOutbox": unpublished,
            "cache": store.cache.stats()}


def list_dlq(store, merchant):
    with store.lock:
        rows = store.conn.execute(
            "SELECT d.*, e.event_type, e.aggregate_id, e.payload_json "
            "FROM consumer_deliveries d JOIN outbox_events e ON e.id=d.event_id "
            "WHERE d.status='DLQ' AND e.merchant_id=? ORDER BY d.created_at, d.rowid",
            (merchant["id"],)).fetchall()
    return [{"id": r["id"], "consumer": r["consumer_name"],
             "eventId": r["event_id"], "topic": r["topic"],
             "type": r["event_type"], "aggregateId": r["aggregate_id"],
             "attempts": r["attempts"], "error": r["last_error"],
             "correlationId": r["correlation_id"],
             "payload": json.loads(r["payload_json"])} for r in rows]


class BackgroundDispatcher:
    """Optional worker thread: dispatch on an interval (off by default so
    tests stay deterministic; enable with PAYFLOW_EVENT_WORKER=1)."""

    def __init__(self, store, interval_seconds=1.0):
        self.store, self.interval = store, interval_seconds
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True,
                                        name="payflow-event-dispatcher")

    def start(self):
        self._thread.start()
        return self

    def stop(self):
        self._stop.set()

    def _run(self):
        while not self._stop.wait(self.interval):
            try:
                dispatch(self.store)
            except Exception:
                pass  # worker must never take the API down; next tick retries
