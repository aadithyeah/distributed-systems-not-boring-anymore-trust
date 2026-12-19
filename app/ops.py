"""Observability + abuse controls (Release 7).

- Structured request logging: one JSON line per request with method,
  route template, status, duration and correlation id. NEVER logs
  headers, bodies, query strings, API keys or key hashes — the log
  line is built from a fixed field list, so there is no code path
  that can leak a secret into it (tested).
- Metrics: request counts by route/status class and latency buckets,
  plus lab gauges (payments by status, UNKNOWN count, consumer lag,
  DLQ depth, breaker states) read from stored state. Exposed at
  GET /api/v1/metrics (authenticated: operational detail is not
  public) — /health and /ready stay unauthenticated and leak-free.
- Rate limiting: token bucket per merchant (authenticated API) and
  per client IP (merchant registration, the unauthenticated write).
  Generous defaults so the game, tests and the load script are
  unaffected; configurable via environment; 429 + Retry-After.
  This is a lab-grade guardrail, not a distributed rate limiter —
  state is in-process and resets on restart (documented honestly).
"""
import json
import logging
import os
import threading
import time

logger = logging.getLogger("payflow.requests")

LATENCY_BUCKETS_MS = (5, 10, 25, 50, 100, 250, 500, 1000, 2500)


def _env_int(name, default):
    try:
        return int(os.environ.get(name, "") or default)
    except ValueError:
        return default


class RateLimiter:
    """Token bucket: `limit` tokens per minute, refilled continuously.

    limit <= 0 disables limiting (documented escape hatch for local
    load testing). Thread-safe; buckets are pruned so a flood of
    distinct identities cannot grow memory without bound.
    """

    MAX_BUCKETS = 10000

    def __init__(self, limit_per_minute):
        self.limit = limit_per_minute
        self._buckets = {}   # identity -> [tokens, last_refill_monotonic]
        self._lock = threading.Lock()

    def allow(self, identity, now=None):
        """Returns (allowed, retry_after_seconds)."""
        if self.limit <= 0:
            return True, 0
        now = time.monotonic() if now is None else now
        with self._lock:
            if len(self._buckets) >= self.MAX_BUCKETS \
                    and identity not in self._buckets:
                # Bound memory: evict the oldest-inserted bucket.
                # O(1) — scanning for the stalest on every new
                # identity would itself be a CPU DoS at the cap.
                del self._buckets[next(iter(self._buckets))]
            tokens, last = self._buckets.get(
                identity, [float(self.limit), now])
            refill = (now - last) * (self.limit / 60.0)
            tokens = min(float(self.limit), tokens + refill)
            if tokens >= 1.0:
                self._buckets[identity] = [tokens - 1.0, now]
                return True, 0
            self._buckets[identity] = [tokens, now]
            retry = max(1, int((1.0 - tokens) / (self.limit / 60.0)) + 1)
            return False, retry


class Metrics:
    """In-process request metrics. Counts only — no payloads, no ids
    beyond route templates (ids in paths are normalised away)."""

    def __init__(self):
        self._lock = threading.Lock()
        self.started_at = time.time()
        self.requests_total = 0
        self.by_route = {}        # "GET /api/v1/payments" -> count
        self.by_status_class = {}  # "2xx" -> count
        self.latency_buckets = {b: 0 for b in LATENCY_BUCKETS_MS}
        self.latency_over = 0
        self.rate_limited = 0

    def record(self, method, route, status, duration_ms):
        with self._lock:
            self.requests_total += 1
            key = f"{method} {route}"
            if key not in self.by_route and len(self.by_route) >= 500:
                # Bound cardinality: arbitrary 404 paths must not
                # grow metrics memory without limit.
                key = f"{method} __other__"
            self.by_route[key] = self.by_route.get(key, 0) + 1
            klass = f"{status // 100}xx"
            self.by_status_class[klass] = \
                self.by_status_class.get(klass, 0) + 1
            for bucket in LATENCY_BUCKETS_MS:
                if duration_ms <= bucket:
                    self.latency_buckets[bucket] += 1
                    break
            else:
                self.latency_over += 1
            if status == 429:
                self.rate_limited += 1

    def snapshot(self):
        with self._lock:
            return {
                "uptimeSeconds": round(time.time() - self.started_at, 1),
                "requestsTotal": self.requests_total,
                "requestsByRoute": dict(sorted(self.by_route.items())),
                "requestsByStatusClass": dict(self.by_status_class),
                "latencyBucketsMs": {
                    **{f"<={b}": c for b, c in
                       self.latency_buckets.items()},
                    ">2500": self.latency_over},
                "rateLimitedTotal": self.rate_limited,
            }


def route_template(path):
    """Normalise ids out of a path for metrics/logs: /payments/<id>
    becomes /payments/{id}. Keeps cardinality bounded and ids (which
    are not secrets, but are noise) out of logs."""
    parts = []
    for segment in path.split("/"):
        if len(segment) >= 20 and all(
                c.isalnum() or c in "-_" for c in segment) \
                and any(c.isdigit() for c in segment):
            parts.append("{id}")
        else:
            parts.append(segment)
    return "/".join(parts) or "/"


def log_request(method, path, status, duration_ms, correlation_id):
    """One structured JSON log line. Fixed fields only — by
    construction it cannot contain headers, bodies or secrets."""
    if not logger.isEnabledFor(logging.INFO):
        return
    logger.info(json.dumps({
        "event": "http_request",
        "method": method,
        "route": route_template(path),
        "status": status,
        "durationMs": round(duration_ms, 2),
        "correlationId": correlation_id,
    }))


def configure_logging():
    """Opt-in via PAYFLOW_LOG_REQUESTS=1 (default quiet for the game).
    Logs go to stdout so Docker/CI capture them."""
    if os.environ.get("PAYFLOW_LOG_REQUESTS") == "1" \
            and not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False


def lab_gauges(store, merchant):
    """Operational gauges from stored state (merchant-scoped where
    the underlying data is; providers/breakers are global lab state)."""
    from . import events as events_ctx
    with store.lock:
        payments = store.list_payments(merchant["id"])
        by_status = {}
        for payment in payments:
            by_status[payment["status"]] = \
                by_status.get(payment["status"], 0) + 1
        consumers = events_ctx.consumers_status(store, merchant)
        providers = {p.code: {"outage": p.outage,
                              "breakerState": p.breaker_state}
                     for p in store.providers.values()}
        return {
            "paymentsByStatus": by_status,
            "unknownPayments": by_status.get("UNKNOWN", 0),
            "consumerLag": sum(c["lag"]
                               for c in consumers["consumers"]),
            "deadLettered": sum(c["deadLettered"]
                                for c in consumers["consumers"]),
            "unpublishedOutbox": consumers["unpublishedOutbox"],
            "providers": providers,
        }
