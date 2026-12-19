"""Chaos Arena / simulation engine bounded context (Release 4).

Experiments are persisted, merchant-scoped, deterministic and isolated:

- Lifecycle CREATED -> RUNNING <-> PAUSED -> STOPPED, plus reset (back to
  CREATED, generated state deleted) and replay (same seed + config + fault
  schedule re-run, outcome compared). Invalid transitions are 409.
- Traffic is generated synchronously in bounded batches from
  random.Random(seed). Each payment consumes a fixed set of draws
  (amount, currency, failure roll), so batch splits do not change the
  sequence and the same seed + config + faults reproduce the same
  outcome distribution.
- Isolation: at start we snapshot the whole runtime the experiment may
  touch (provider config incl. circuit-breaker state, consumer failure
  modes, cache outage). Faults mutate that runtime for real — they never
  touch existing payment state or bypass payment invariants — and
  stop/reset/replay restore the snapshot and clear the faults, even after
  a failure. Only one experiment may be RUNNING/PAUSED at a time (409
  otherwise), because providers are global in this lab: while an
  experiment runs, its provider faults can affect other merchants' new
  payments. That limitation is documented, not hidden.
- Safety bounds: traffic, amounts, latency, durations and spike sizes are
  all capped and validated; absurd values are 400.
"""
import json
import random
import re
import time

from . import events
from .errors import ApiError
from .payment import create_payment
from .provider import find_provider
from .util import new_id, now_iso

STATUSES = ("CREATED", "RUNNING", "PAUSED", "STOPPED")
FAULT_TYPES = ("OUTAGE", "LATENCY", "DUPLICATION", "CONSUMER_FAILURE",
               "CACHE_OUTAGE", "TRAFFIC_SPIKE", "PROVIDER_FAILURE_RATE")
MAX_TRAFFIC_PER_RUN = 500
MAX_BATCH = 200

_PROVIDER_FIELDS = ("enabled", "outage", "behaviour", "latency_ms", "timeout_ms",
                    "retry_max_attempts", "retry_backoff_ms", "transient_failures",
                    "breaker_failure_threshold", "breaker_reset_timeout_ms",
                    "breaker_state", "breaker_failure_count", "breaker_opened_at_ms")


# -- validation helpers ------------------------------------------------------
def _bad(message):
    raise ApiError(400, "VALIDATION_ERROR", message)


def _int(value, name, minimum, maximum):
    if not isinstance(value, int) or isinstance(value, bool) \
            or value < minimum or value > maximum:
        _bad(f"{name} must be an integer between {minimum} and {maximum}")
    return value


def validate_config(body):
    body = body or {}
    if not isinstance(body, dict):
        _bad("JSON object body is required")
    name = body.get("name")
    if not isinstance(name, str) or not name.strip() or len(name) > 120:
        _bad("name is required (max 120 characters)")
    seed = body.get("randomSeed", body.get("random_seed", 42))
    _int(seed, "randomSeed", -(2 ** 62), 2 ** 62)
    cfg = body.get("configuration") or {}
    if not isinstance(cfg, dict):
        _bad("configuration must be an object")
    # Accept config keys at top level too, for convenience.
    cfg = {**{k: body[k] for k in body if k not in ("name", "randomSeed",
                                                     "random_seed", "configuration")},
           **cfg}
    traffic_per_minute = cfg.get("trafficPerMinute", cfg.get("traffic_per_minute"))
    if traffic_per_minute is not None:
        _int(traffic_per_minute, "trafficPerMinute", 1, 600)
    traffic_count = cfg.get("trafficCount", cfg.get("traffic_count"))
    if traffic_count is None:
        traffic_count = min(traffic_per_minute, MAX_BATCH) \
            if traffic_per_minute else 20
    _int(traffic_count, "trafficCount", 1, MAX_BATCH)
    timeout_ms = cfg.get("providerTimeoutMs", cfg.get("provider_timeout_ms", 300))
    _int(timeout_ms, "providerTimeoutMs", 10, 5000)
    enabled = cfg.get("enabledProviders", cfg.get("enabled_providers",
                                                  ["MOCK_PROVIDER_A", "MOCK_PROVIDER_B"]))
    if not isinstance(enabled, list) or not enabled \
            or len(set(enabled)) != len(enabled) \
            or any(p not in ("MOCK_PROVIDER_A", "MOCK_PROVIDER_B") for p in enabled):
        _bad("enabledProviders must be a non-empty subset of "
             "[MOCK_PROVIDER_A, MOCK_PROVIDER_B]")
    amount_min = cfg.get("amountMinMinor", cfg.get("amount_min_minor", 100))
    amount_max = cfg.get("amountMaxMinor", cfg.get("amount_max_minor", 10000))
    _int(amount_min, "amountMinMinor", 1, 1_000_000)
    _int(amount_max, "amountMaxMinor", amount_min, 10_000_000)
    currencies = cfg.get("currencies", ["INR"])
    if not isinstance(currencies, list) or not 1 <= len(currencies) <= 5 \
            or len(set(currencies)) != len(currencies) \
            or any(not isinstance(c, str) or not re.fullmatch(r"[A-Z]{3}", c)
                   for c in currencies):
        _bad("currencies must be 1-5 unique 3-letter uppercase codes")
    config = {"trafficCount": traffic_count,
              "trafficPerMinute": traffic_per_minute,
              "providerTimeoutMs": timeout_ms,
              "enabledProviders": list(enabled),
              "amountMinMinor": amount_min, "amountMaxMinor": amount_max,
              "currencies": list(currencies)}
    return name.strip(), seed, config


# -- persistence helpers -------------------------------------------------------
def _log(store, experiment_id, event_type, details=None):
    store.conn.execute(
        "INSERT INTO experiment_events(id, experiment_id, event_type, "
        "details_json, created_at) VALUES (?,?,?,?,?)",
        (new_id(), experiment_id, event_type,
         json.dumps(details or {}), now_iso()))


def _load(store, merchant, experiment_id):
    row = store.conn.execute(
        "SELECT * FROM experiments WHERE id=? AND merchant_id=?",
        (experiment_id, merchant["id"])).fetchone()
    if not row:
        raise ApiError(404, "NOT_FOUND", "Experiment not found")
    return row


def _faults(store, experiment_id, run_number=None, active_only=False):
    sql = "SELECT * FROM experiment_faults WHERE experiment_id=?"
    params = [experiment_id]
    if run_number is not None:
        sql += " AND run_number=?"
        params.append(run_number)
    if active_only:
        sql += " AND active=1"
    sql += " ORDER BY seq"
    return [dict(r) for r in store.conn.execute(sql, params)]


def _fault_dict(fault):
    return {"id": fault["id"], "target": fault["target"],
            "faultType": fault["fault_type"],
            "parameters": json.loads(fault["parameters_json"]),
            "runNumber": fault["run_number"],
            "injectedAtTrafficIndex": fault["injected_at_traffic_index"],
            "active": bool(fault["active"]),
            "createdAt": fault["created_at"], "clearedAt": fault["cleared_at"]}


def _experiment_dict(store, row):
    return {"id": row["id"], "merchantId": row["merchant_id"],
            "name": row["name"], "status": row["status"],
            "randomSeed": row["random_seed"],
            "configuration": json.loads(row["config_json"]),
            "runNumber": row["run_number"],
            "trafficGenerated": row["traffic_generated"],
            "faults": [_fault_dict(f) for f in
                       _faults(store, row["id"], row["run_number"])],
            "lastReplay": json.loads(row["last_replay_json"])
            if row["last_replay_json"] else None,
            "createdAt": row["created_at"], "updatedAt": row["updated_at"],
            "startedAt": row["started_at"], "stoppedAt": row["stopped_at"]}


def _update(store, experiment_id, **fields):
    fields["updated_at"] = now_iso()
    assignments = ", ".join(f"{k}=?" for k in fields)
    store.conn.execute(f"UPDATE experiments SET {assignments} WHERE id=?",
                       (*fields.values(), experiment_id))


# -- runtime snapshot / restore (isolation) ------------------------------------
def _snapshot_runtime(store):
    return {
        "providers": {code: {f: getattr(p, f) for f in _PROVIDER_FIELDS}
                      for code, p in store.providers.items()},
        "consumers": {c: ("always" if events._consumer_failing(store, c)
                          else "none") for c in events.CONSUMERS},
        "cacheOutage": bool(store.cache.outage),
    }


def _restore_runtime(store, snapshot):
    if not snapshot:
        return
    providers = store.providers
    for code, fields in snapshot["providers"].items():
        provider = providers.get(code)
        if provider:
            for field, value in fields.items():
                setattr(provider, field, value)
            store.save_provider(provider)
    for consumer, mode in snapshot["consumers"].items():
        events.set_consumer_failure(store, consumer, mode == "always")
    store.set_cache_outage(bool(snapshot["cacheOutage"]))


def _rebuild_runtime(store, row):
    """Baseline -> experiment config -> active faults, in injection order."""
    baseline = json.loads(row["baseline_json"]) if row["baseline_json"] else None
    _restore_runtime(store, baseline)
    config = json.loads(row["config_json"])
    providers = store.providers
    for code, provider in providers.items():
        if code in config["enabledProviders"]:
            provider.enabled = True
            provider.timeout_ms = config["providerTimeoutMs"]
        else:
            provider.enabled = False
        store.save_provider(provider)
    for fault in _faults(store, row["id"], row["run_number"], active_only=True):
        params = json.loads(fault["parameters_json"])
        if fault["fault_type"] == "OUTAGE":
            provider = find_provider(store.providers, fault["target"])
            provider.outage = True
            store.save_provider(provider)
        elif fault["fault_type"] == "LATENCY":
            provider = find_provider(store.providers, fault["target"])
            provider.latency_ms = params["latency_ms"]
            store.save_provider(provider)
        elif fault["fault_type"] == "CONSUMER_FAILURE":
            events.set_consumer_failure(store, fault["target"], True)
        elif fault["fault_type"] == "CACHE_OUTAGE":
            store.set_cache_outage(True)
        # DUPLICATION / PROVIDER_FAILURE_RATE / TRAFFIC_SPIKE act during
        # traffic generation, not as standing runtime state.


def _cleanup(store, row, reason):
    """Restore baseline + clear faults. Safe to call repeatedly."""
    baseline = json.loads(row["baseline_json"]) if row["baseline_json"] else None
    _restore_runtime(store, baseline)
    cursor = store.conn.execute(
        "UPDATE experiment_faults SET active=0, cleared_at=? "
        "WHERE experiment_id=? AND run_number=? AND active=1",
        (now_iso(), row["id"], row["run_number"]))
    _log(store, row["id"], "cleanup",
         {"reason": reason, "faultsCleared": cursor.rowcount,
          "baselineRestored": baseline is not None})
    return cursor.rowcount


def _expire_faults(store, row):
    now = time.time()
    expired = [f for f in _faults(store, row["id"], row["run_number"],
                                  active_only=True)
               if f["expires_at"] and f["expires_at"] <= now]
    if not expired:
        return row
    for fault in expired:
        store.conn.execute(
            "UPDATE experiment_faults SET active=0, cleared_at=? WHERE id=?",
            (now_iso(), fault["id"]))
        _log(store, row["id"], "fault_expired",
             {"faultId": fault["id"], "faultType": fault["fault_type"]})
    if row["status"] in ("RUNNING", "PAUSED"):
        _rebuild_runtime(store, _load_row(store, row["id"]))
    return _load_row(store, row["id"])


def _load_row(store, experiment_id):
    return store.conn.execute(
        "SELECT * FROM experiments WHERE id=?", (experiment_id,)).fetchone()


def _check_no_other_active(store, experiment_id):
    row = store.conn.execute(
        "SELECT id FROM experiments WHERE status IN ('RUNNING','PAUSED') "
        "AND id != ? LIMIT 1", (experiment_id,)).fetchone()
    if row:
        raise ApiError(409, "EXPERIMENT_CONFLICT",
                       "Another experiment is RUNNING/PAUSED; providers are "
                       "global in this lab, so experiments run one at a time")


# -- CRUD + lifecycle ------------------------------------------------------------
def create_experiment(store, merchant, body):
    name, seed, config = validate_config(body)
    experiment_id = new_id()
    with store.lock, store.transaction():
        store.conn.execute(
            "INSERT INTO experiments(id, merchant_id, name, status, random_seed, "
            "config_json, created_at, updated_at) VALUES (?,?,?,'CREATED',?,?,?,?)",
            (experiment_id, merchant["id"], name, seed, json.dumps(config),
             now_iso(), now_iso()))
        _log(store, experiment_id, "experiment_created",
             {"name": name, "randomSeed": seed, "configuration": config})
        return _experiment_dict(store, _load(store, merchant, experiment_id))


def list_experiments(store, merchant):
    with store.lock:
        rows = store.conn.execute(
            "SELECT * FROM experiments WHERE merchant_id=? "
            "ORDER BY created_at, rowid", (merchant["id"],)).fetchall()
        return [_experiment_dict(store, _expire_faults(store, r)) for r in rows]


def get_experiment(store, merchant, experiment_id):
    with store.lock:
        row = _expire_faults(store, _load(store, merchant, experiment_id))
        return _experiment_dict(store, row)


def _transition(store, merchant, experiment_id, action, body=None):
    body = body or {}
    with store.lock:
        row = _expire_faults(store, _load(store, merchant, experiment_id))
        status = row["status"]
        if action == "start":
            if status != "CREATED":
                raise ApiError(409, "INVALID_STATE",
                               f"Only CREATED experiments can start (current: {status})")
            _check_no_other_active(store, experiment_id)
            baseline = _snapshot_runtime(store)
            with store.transaction():
                _update(store, experiment_id, status="RUNNING",
                        baseline_json=json.dumps(baseline),
                        started_at=now_iso(), stopped_at=None)
                _log(store, experiment_id, "experiment_started",
                     {"runNumber": row["run_number"]})
            _rebuild_runtime(store, _load_row(store, experiment_id))
            result = _experiment_dict(store, _load_row(store, experiment_id))
            if body.get("generateTraffic") is True:
                config = json.loads(row["config_json"])
                result["traffic"] = _generate(
                    store, _load_row(store, experiment_id),
                    config["trafficCount"])
                result = {**_experiment_dict(store, _load_row(store, experiment_id)),
                          "traffic": result["traffic"]}
            return result
        if action == "pause":
            if status != "RUNNING":
                raise ApiError(409, "INVALID_STATE",
                               f"Only RUNNING experiments can pause (current: {status})")
            with store.transaction():
                _update(store, experiment_id, status="PAUSED")
                _log(store, experiment_id, "experiment_paused", {})
        elif action == "resume":
            if status != "PAUSED":
                raise ApiError(409, "INVALID_STATE",
                               f"Only PAUSED experiments can resume (current: {status})")
            _check_no_other_active(store, experiment_id)
            with store.transaction():
                _update(store, experiment_id, status="RUNNING")
                _log(store, experiment_id, "experiment_resumed", {})
            _rebuild_runtime(store, _load_row(store, experiment_id))
        elif action == "stop":
            if status == "STOPPED":
                raise ApiError(409, "INVALID_STATE", "Experiment is already STOPPED")
            _cleanup(store, row, "stop")
            with store.transaction():
                _update(store, experiment_id, status="STOPPED",
                        stopped_at=now_iso())
                _log(store, experiment_id, "experiment_stopped",
                     {"trafficGenerated": row["traffic_generated"]})
        else:  # pragma: no cover - routing guards actions
            raise ApiError(404, "NOT_FOUND", f"Unknown action {action}")
        return _experiment_dict(store, _load_row(store, experiment_id))


def start_experiment(store, merchant, experiment_id, body=None):
    return _transition(store, merchant, experiment_id, "start", body)


def pause_experiment(store, merchant, experiment_id):
    return _transition(store, merchant, experiment_id, "pause")


def resume_experiment(store, merchant, experiment_id):
    return _transition(store, merchant, experiment_id, "resume")


def stop_experiment(store, merchant, experiment_id):
    return _transition(store, merchant, experiment_id, "stop")


# -- fault injection -------------------------------------------------------------
def _validate_fault(store, body):
    if not isinstance(body, dict):
        _bad("JSON object body is required")
    raw_type = body.get("faultType") or body.get("fault_type") or ""
    if not isinstance(raw_type, str):
        _bad("faultType must be a string")
    fault_type = raw_type.upper()
    if fault_type == "MESSAGE_DUPLICATION":
        fault_type = "DUPLICATION"
    if fault_type not in FAULT_TYPES:
        _bad(f"faultType must be one of {FAULT_TYPES} "
             "(MESSAGE_DUPLICATION is accepted as an alias for DUPLICATION)")
    raw_params = body.get("parameters") or {}
    if not isinstance(raw_params, dict):
        _bad("parameters must be an object")
    params = dict(raw_params)
    target = body.get("target") or body.get("providerCode") or body.get("provider")
    if target is not None and not isinstance(target, str):
        _bad("target must be a string")
    duration = params.get("durationSeconds", params.get("duration_seconds"))
    if duration is not None:
        _int(duration, "parameters.durationSeconds", 1, 3600)
        params["durationSeconds"] = duration
    if fault_type in ("OUTAGE", "LATENCY", "PROVIDER_FAILURE_RATE"):
        provider = find_provider(store.providers, target) if target else None
        if not provider:
            raise ApiError(404, "NOT_FOUND", f"Unknown provider: {target}")
        target = provider.code
    if fault_type == "LATENCY":
        latency = params.get("latency_ms", params.get("latencyMs", 1000))
        _int(latency, "parameters.latency_ms", 0, 10000)
        params["latency_ms"] = latency
    elif fault_type == "PROVIDER_FAILURE_RATE":
        rate = params.get("failureRatePercent",
                          params.get("failure_rate_percent",
                                     params.get("ratePercent")))
        if rate is None or isinstance(rate, bool) \
                or not isinstance(rate, (int, float)) or not 0 <= rate <= 100:
            _bad("parameters.failureRatePercent must be a number between 0 and 100")
        params["failureRatePercent"] = rate
    elif fault_type == "CONSUMER_FAILURE":
        target = target or "notification-worker"
        if target not in events.CONSUMERS:
            _bad(f"target must be one of {events.CONSUMERS}")
    elif fault_type == "CACHE_OUTAGE":
        target = "cache"
    elif fault_type == "DUPLICATION":
        target = target or "events"
        copies = params.get("copies", 1)
        _int(copies, "parameters.copies", 1, 3)
        params["copies"] = copies
    elif fault_type == "TRAFFIC_SPIKE":
        target = target or "traffic"
        count = params.get("count", body.get("count", 10))
        _int(count, "parameters.count", 1, 100)
        params["count"] = count
    # Whitelist: only declared parameters persist. Arbitrary nested
    # junk must not bloat fault records / experiment responses.
    allowed = {"durationSeconds", "latency_ms", "failureRatePercent",
               "copies", "count"}
    params = {k: v for k, v in params.items() if k in allowed}
    return fault_type, target, params


def _inject(store, row, fault_type, target, params):
    """Record + apply one fault. Caller holds the lock; row is current."""
    fault_id = new_id()
    duration = params.get("durationSeconds")
    expires_at = time.time() + duration if duration else None
    with store.transaction():
        store.conn.execute(
            "INSERT INTO experiment_faults(id, experiment_id, run_number, target, "
            "fault_type, parameters_json, injected_at_traffic_index, active, "
            "expires_at, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (fault_id, row["id"], row["run_number"], target, fault_type,
             json.dumps(params), row["traffic_generated"], 1, expires_at,
             now_iso()))
        _log(store, row["id"], "fault_injected",
             {"faultId": fault_id, "faultType": fault_type, "target": target,
              "parameters": params,
              "atTrafficIndex": row["traffic_generated"]})
    if row["status"] in ("RUNNING", "PAUSED"):
        _rebuild_runtime(store, _load_row(store, row["id"]))
    fault = [f for f in _faults(store, row["id"], row["run_number"])
             if f["id"] == fault_id][0]
    result = _fault_dict(fault)
    if fault_type == "TRAFFIC_SPIKE":
        result["traffic"] = _generate(store, _load_row(store, row["id"]),
                                      params["count"])
    return result


def inject_fault(store, merchant, experiment_id, body):
    with store.lock:
        row = _expire_faults(store, _load(store, merchant, experiment_id))
        if row["status"] == "STOPPED":
            raise ApiError(409, "INVALID_STATE",
                           "Cannot inject faults into a STOPPED experiment; "
                           "reset or replay it first")
        fault_type, target, params = _validate_fault(store, body)
        if fault_type == "TRAFFIC_SPIKE" and row["status"] != "RUNNING":
            raise ApiError(409, "INVALID_STATE",
                           "TRAFFIC_SPIKE generates traffic immediately and "
                           "requires a RUNNING experiment")
        return _inject(store, row, fault_type, target, params)


# -- deterministic traffic ---------------------------------------------------------
def _draws(seed, config, count):
    """First `count` deterministic payment specs for this seed/config."""
    rng = random.Random(seed)
    specs = []
    for _ in range(count):
        specs.append({
            "amount": rng.randint(config["amountMinMinor"],
                                  config["amountMaxMinor"]),
            "currency": rng.choice(config["currencies"]),
            "failureRoll": rng.random(),
        })
    return specs


def _generate(store, row, count):
    """Generate `count` payments. Caller holds lock; experiment RUNNING."""
    if row["status"] != "RUNNING":
        raise ApiError(409, "INVALID_STATE",
                       f"Traffic requires a RUNNING experiment (current: {row['status']})")
    _int(count, "count", 1, MAX_BATCH)
    if row["traffic_generated"] + count > MAX_TRAFFIC_PER_RUN:
        _bad(f"traffic would exceed the safety cap of {MAX_TRAFFIC_PER_RUN} "
             "payments per run")
    row = _expire_faults(store, row)
    config = json.loads(row["config_json"])
    specs = _draws(row["random_seed"], config,
                   row["traffic_generated"] + count)[row["traffic_generated"]:]
    active = _faults(store, row["id"], row["run_number"], active_only=True)
    rate_faults = [f for f in active if f["fault_type"] == "PROVIDER_FAILURE_RATE"]
    merchant = {"id": row["merchant_id"]}
    generated = []
    try:
        for offset, spec in enumerate(specs):
            index = row["traffic_generated"] + offset
            # Seeded failure-rate: deterministically decline via the target
            # provider for this payment only, then restore its behaviour.
            toggled = []
            for fault in rate_faults:
                rate = json.loads(fault["parameters_json"])["failureRatePercent"]
                if spec["failureRoll"] * 100 < rate:
                    provider = find_provider(store.providers, fault["target"])
                    toggled.append((provider.code, provider.behaviour))
                    provider.behaviour = "failure"
                    store.save_provider(provider)
            try:
                payment, _replayed = create_payment(
                    store, merchant,
                    {"amount": spec["amount"], "currency": spec["currency"],
                     "merchantReference": f"exp-{row['random_seed']}-{index}",
                     "description": f"Chaos Arena experiment {row['name']}"},
                    f"exp:{row['id']}:run{row['run_number']}:{index}",
                    correlation_id=f"exp-{row['id']}-run{row['run_number']}-{index}")
            finally:
                for code, behaviour in toggled:
                    provider = find_provider(store.providers, code)
                    provider.behaviour = behaviour
                    store.save_provider(provider)
            with store.transaction():
                store.conn.execute(
                    "INSERT OR IGNORE INTO experiment_payments(experiment_id, "
                    "payment_id, run_number, seq_index) VALUES (?,?,?,?)",
                    (row["id"], payment["id"], row["run_number"], index))
                _update(store, row["id"],
                        traffic_generated=row["traffic_generated"] + offset + 1)
            generated.append(payment)
    except Exception as exc:
        _log(store, row["id"], "traffic_error",
             {"error": str(exc), "generatedBeforeError": len(generated)})
        raise
    row = _load_row(store, row["id"])
    # Publish + consume this batch's events (deterministic dispatch).
    dispatch_summary = events.dispatch(store, limit=5000)
    duplication = [f for f in active if f["fault_type"] == "DUPLICATION"]
    duplicates = 0
    if duplication:
        copies = max(json.loads(f["parameters_json"]).get("copies", 1)
                     for f in duplication)
        payment_ids = [p["id"] for p in generated]
        if payment_ids:
            placeholders = ",".join("?" * len(payment_ids))
            event_ids = [r[0] for r in store.conn.execute(
                f"SELECT id FROM outbox_events WHERE aggregate_id IN "
                f"({placeholders})", payment_ids)]
            for _ in range(copies):
                for event_id in event_ids:
                    for consumer in events.CONSUMERS:
                        events.redeliver(store, merchant, consumer, event_id)
                summary = events.dispatch(store, limit=5000)
                duplicates += summary["duplicates"]
        _log(store, row["id"], "duplication_applied",
             {"runNumber": row["run_number"], "copies": copies,
              "duplicateDeliveries": duplicates,
              "eventsRedelivered": len(event_ids) if payment_ids else 0})
    by_status = {}
    for payment in generated:
        by_status[payment["status"]] = by_status.get(payment["status"], 0) + 1
    _log(store, row["id"], "traffic_generated",
         {"count": len(generated), "byStatus": by_status,
          "dispatch": dispatch_summary, "duplicateDeliveries": duplicates})
    return {"generated": len(generated), "byStatus": by_status,
            "paymentIds": [p["id"] for p in generated],
            "dispatch": dispatch_summary, "duplicateDeliveries": duplicates,
            "trafficGenerated": row["traffic_generated"]}


def generate_traffic(store, merchant, experiment_id, body=None):
    body = body or {}
    with store.lock:
        row = _load(store, merchant, experiment_id)
        if row["status"] != "RUNNING":
            raise ApiError(409, "INVALID_STATE",
                           f"Traffic requires a RUNNING experiment "
                           f"(current: {row['status']})")
        config = json.loads(row["config_json"])
        count = body.get("count")
        if count is None:
            remaining = config["trafficCount"] - row["traffic_generated"]
            count = remaining if remaining > 0 else config["trafficCount"]
        return _generate(store, row, count)


# -- metrics / events log ------------------------------------------------------------
def _metrics(store, row):
    payments = store.conn.execute(
        "SELECT p.* FROM experiment_payments ep JOIN payments p "
        "ON p.id = ep.payment_id WHERE ep.experiment_id=? AND ep.run_number=? "
        "ORDER BY ep.seq_index", (row["id"], row["run_number"])).fetchall()
    total = len(payments)
    by_status = {s: 0 for s in ("SUCCEEDED", "FAILED", "UNKNOWN",
                                 "CREATED", "PROCESSING")}
    for payment in payments:
        by_status[payment["status"]] = by_status.get(payment["status"], 0) + 1
    fallback = sum(1 for p in payments if p["fallback_used"])
    attempts = []
    if payments:
        placeholders = ",".join("?" * len(payments))
        attempts = store.conn.execute(
            f"SELECT * FROM payment_attempts WHERE payment_id IN ({placeholders})",
            [p["id"] for p in payments]).fetchall()
    by_provider, by_outcome, latencies = {}, {}, []
    for attempt in attempts:
        by_provider[attempt["provider_code"]] = \
            by_provider.get(attempt["provider_code"], 0) + 1
        by_outcome[attempt["status"]] = by_outcome.get(attempt["status"], 0) + 1
        if attempt["latency_ms"] is not None:
            latencies.append(attempt["latency_ms"])
    latencies.sort()

    def percentile(pct):
        if not latencies:
            return None
        index = max(0, min(len(latencies) - 1,
                           int(round(pct / 100 * len(latencies))) - 1))
        return latencies[index]

    # Consumer lag / DLQ scoped to this run's events.
    lag = dead = unpublished = 0
    if payments:
        placeholders = ",".join("?" * len(payments))
        ids = [p["id"] for p in payments]
        unpublished = store.conn.execute(
            f"SELECT COUNT(*) FROM outbox_events WHERE aggregate_id IN "
            f"({placeholders}) AND status='PENDING'", ids).fetchone()[0]
        for status, key in (("PENDING", "lag"), ("DLQ", "dead")):
            count = store.conn.execute(
                f"SELECT COUNT(*) FROM consumer_deliveries d "
                f"JOIN outbox_events e ON e.id=d.event_id "
                f"WHERE e.aggregate_id IN ({placeholders}) AND d.status=?",
                (*ids, status)).fetchone()[0]
            if key == "lag":
                lag = count
            else:
                dead = count
    duplicates = 0
    for event in store.conn.execute(
            "SELECT details_json FROM experiment_events WHERE experiment_id=? "
            "AND event_type='duplication_applied'", (row["id"],)):
        details = json.loads(event[0])
        if details.get("runNumber", row["run_number"]) == row["run_number"]:
            duplicates += details.get("duplicateDeliveries", 0)
    settled = {}
    if payments:
        placeholders = ",".join("?" * len(payments))
        for r in store.conn.execute(
                f"SELECT currency, COUNT(*) AS n, SUM(amount_minor) AS total "
                f"FROM ledger_transactions WHERE payment_id IN ({placeholders}) "
                f"GROUP BY currency", [p["id"] for p in payments]):
            settled[r["currency"]] = {"transactions": r["n"],
                                       "amountMinor": r["total"]}

    def rate(n):
        return round(n / total, 4) if total else 0

    return {
        "experimentId": row["id"], "status": row["status"],
        "runNumber": row["run_number"], "randomSeed": row["random_seed"],
        "totalPayments": total, "byStatus": by_status,
        "successRate": rate(by_status["SUCCEEDED"]),
        "failureRate": rate(by_status["FAILED"]),
        "unknownRate": rate(by_status["UNKNOWN"]),
        "fallbackCount": fallback,
        "providerAttempts": len(attempts),
        "attemptsByProvider": by_provider, "attemptsByOutcome": by_outcome,
        "latencyMs": {"count": len(latencies),
                      "avg": round(sum(latencies) / len(latencies), 2)
                      if latencies else None,
                      "p95": percentile(95),
                      "max": latencies[-1] if latencies else None},
        "circuitBreakers": {code: p.to_dict()["circuitBreaker"]
                            for code, p in store.providers.items()},
        "consumerLag": lag, "deadLettered": dead,
        "unpublishedOutbox": unpublished,
        "duplicateDeliveries": duplicates,
        "ledgerSettled": settled,
        # Programmatic mission verification for the Academy (Release 5).
        "verification": {
            "fallbackObserved": fallback > 0,
            "unknownObserved": by_status["UNKNOWN"] > 0,
            "unknownRate": rate(by_status["UNKNOWN"]),
            "fallbackCount": fallback,
            "duplicationHandled": duplicates > 0,
            "consumerLag": lag, "deadLettered": dead,
            "successRate": rate(by_status["SUCCEEDED"]),
        },
    }


def metrics(store, merchant, experiment_id):
    with store.lock:
        row = _expire_faults(store, _load(store, merchant, experiment_id))
        return _metrics(store, row)


def list_experiment_events(store, merchant, experiment_id):
    with store.lock:
        _load(store, merchant, experiment_id)
        return [{"id": r["id"], "type": r["event_type"],
                 "details": json.loads(r["details_json"]),
                 "createdAt": r["created_at"]}
                for r in store.conn.execute(
                    "SELECT * FROM experiment_events WHERE experiment_id=? "
                    "ORDER BY seq", (experiment_id,))]


# -- reset / replay ------------------------------------------------------------------
def _delete_generated_state(store, row):
    """Delete this experiment's generated payments and everything hanging
    off them (attempts, history, outbox/deliveries/effects, ledger).
    Strictly scoped to experiment_payments rows."""
    payment_ids = [r[0] for r in store.conn.execute(
        "SELECT payment_id FROM experiment_payments WHERE experiment_id=?",
        (row["id"],))]
    if not payment_ids:
        return 0
    placeholders = ",".join("?" * len(payment_ids))
    # Money-integrity guard: deleting generated payments also deletes
    # their ledger credits. If the merchant already settled (paid out)
    # against that balance, deletion would drive merchant_payable
    # negative — settled money cannot be un-generated. Refuse (409)
    # instead of corrupting the payable; trial balance alone would
    # still "balance", which is exactly why this needs a guard.
    for r in store.conn.execute(
            f"SELECT currency, SUM(amount_minor) AS total FROM "
            f"ledger_transactions WHERE payment_id IN ({placeholders}) "
            f"AND transaction_type='PAYMENT_SETTLEMENT' GROUP BY currency",
            payment_ids):
        payable = store.conn.execute(
            "SELECT COALESCE(SUM(CASE WHEN direction='CREDIT' "
            "THEN amount_minor ELSE -amount_minor END),0) "
            "FROM ledger_entries WHERE account_id=? AND currency=?",
            (f"merchant_payable:{row['merchant_id']}",
             r["currency"])).fetchone()[0]
        if payable - r["total"] < 0:
            raise ApiError(
                409, "SETTLED_FUNDS",
                "Experiment payments were already settled/paid out; "
                "reset/replay would drive the payable balance negative. "
                "Settled funds cannot be un-generated.")
    with store.transaction():
        # Undo analytics-counter effects of processed experiment events.
        for r in store.conn.execute(
                f"SELECT e.event_type, COUNT(*) AS n FROM processed_events pe "
                f"JOIN outbox_events e ON e.id=pe.event_id "
                f"WHERE pe.consumer_name='analytics-worker' "
                f"AND e.aggregate_id IN ({placeholders}) GROUP BY e.event_type",
                payment_ids):
            store.conn.execute(
                "UPDATE analytics_counters SET count=count-? WHERE metric=?",
                (r["n"], r["event_type"]))
        store.conn.execute("DELETE FROM analytics_counters WHERE count<=0")
        store.conn.execute(
            f"DELETE FROM notifications WHERE event_id IN "
            f"(SELECT id FROM outbox_events WHERE aggregate_id IN ({placeholders}))",
            payment_ids)
        store.conn.execute(
            f"DELETE FROM processed_events WHERE event_id IN "
            f"(SELECT id FROM outbox_events WHERE aggregate_id IN ({placeholders}))",
            payment_ids)
        store.conn.execute(
            f"DELETE FROM consumer_deliveries WHERE event_id IN "
            f"(SELECT id FROM outbox_events WHERE aggregate_id IN ({placeholders}))",
            payment_ids)
        store.conn.execute(
            f"DELETE FROM outbox_events WHERE aggregate_id IN ({placeholders})",
            payment_ids)
        store.conn.execute(
            f"DELETE FROM ledger_entries WHERE transaction_id IN "
            f"(SELECT id FROM ledger_transactions WHERE payment_id IN "
            f"({placeholders}))", payment_ids)
        store.conn.execute(
            f"DELETE FROM ledger_transactions WHERE payment_id IN ({placeholders})",
            payment_ids)
        store.conn.execute(
            f"DELETE FROM payment_attempts WHERE payment_id IN ({placeholders})",
            payment_ids)
        store.conn.execute(
            f"DELETE FROM payment_history WHERE payment_id IN ({placeholders})",
            payment_ids)
        store.conn.execute(
            "DELETE FROM experiment_payments WHERE experiment_id=?", (row["id"],))
        store.conn.execute(
            f"DELETE FROM payments WHERE id IN ({placeholders})", payment_ids)
    return len(payment_ids)


def reset_experiment(store, merchant, experiment_id):
    with store.lock:
        row = _load(store, merchant, experiment_id)
        _cleanup(store, row, "reset")
        deleted = _delete_generated_state(store, row)
        with store.transaction():
            store.conn.execute(
                "DELETE FROM experiment_faults WHERE experiment_id=?",
                (experiment_id,))
            _update(store, experiment_id, status="CREATED",
                    run_number=row["run_number"] + 1, traffic_generated=0,
                    baseline_json=None, last_replay_json=None,
                    started_at=None, stopped_at=None)
            _log(store, experiment_id, "experiment_reset",
                 {"deletedPayments": deleted})
        return _experiment_dict(store, _load_row(store, experiment_id))


def replay_experiment(store, merchant, experiment_id):
    """Re-run the last run deterministically: same seed, config and fault
    schedule (faults re-injected at the same traffic indices), starting
    from the same baseline snapshot. Ends STOPPED with a comparison."""
    with store.lock:
        row = _load(store, merchant, experiment_id)
        if row["status"] != "STOPPED":
            raise ApiError(409, "INVALID_STATE",
                           "Only STOPPED experiments can be replayed "
                           f"(current: {row['status']})")
        if row["traffic_generated"] == 0:
            raise ApiError(409, "INVALID_STATE",
                           "Nothing to replay: the last run generated no traffic")
        _check_no_other_active(store, experiment_id)
        original = _metrics(store, row)
        schedule = _faults(store, experiment_id, row["run_number"])
        total = row["traffic_generated"]
        baseline = row["baseline_json"]
        deleted = _delete_generated_state(store, row)
        with store.transaction():
            _update(store, experiment_id, status="RUNNING",
                    run_number=row["run_number"] + 1, traffic_generated=0,
                    started_at=now_iso(), stopped_at=None)
            _log(store, experiment_id, "replay_started",
                 {"fromRun": row["run_number"], "totalTraffic": total,
                  "deletedPayments": deleted,
                  "faultsInSchedule": len(schedule)})
        _rebuild_runtime(store, _load_row(store, experiment_id))
        try:
            for fault in schedule:
                row = _load_row(store, experiment_id)
                index = fault["injected_at_traffic_index"]
                if index > row["traffic_generated"]:
                    _generate(store, row, index - row["traffic_generated"])
                _inject(store, _load_row(store, experiment_id),
                        fault["fault_type"], fault["target"],
                        json.loads(fault["parameters_json"]))
            row = _load_row(store, experiment_id)
            if row["traffic_generated"] < total:
                _generate(store, row, total - row["traffic_generated"])
        except Exception:
            # Cleanup must work after failure too: restore + stop, then raise.
            row = _load_row(store, experiment_id)
            _cleanup(store, row, "replay_failure")
            with store.transaction():
                _update(store, experiment_id, status="STOPPED",
                        stopped_at=now_iso())
                _log(store, experiment_id, "replay_failed", {})
            raise
        row = _load_row(store, experiment_id)
        replayed = _metrics(store, row)
        comparison = {
            "originalRun": original["runNumber"],
            "replayRun": replayed["runNumber"],
            "originalByStatus": original["byStatus"],
            "replayByStatus": replayed["byStatus"],
            "originalFallbackCount": original["fallbackCount"],
            "replayFallbackCount": replayed["fallbackCount"],
            "equal": original["byStatus"] == replayed["byStatus"]
            and original["totalPayments"] == replayed["totalPayments"]
            and original["fallbackCount"] == replayed["fallbackCount"],
        }
        _cleanup(store, row, "replay_complete")
        with store.transaction():
            _update(store, experiment_id, status="STOPPED",
                    stopped_at=now_iso(),
                    last_replay_json=json.dumps(comparison))
            _log(store, experiment_id, "replay_completed", comparison)
        result = _experiment_dict(store, _load_row(store, experiment_id))
        result["replay"] = comparison
        result["metrics"] = _metrics(store, _load_row(store, experiment_id))
        return result
