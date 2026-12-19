"""Chaos Lab (simulation) bounded context: real runtime fault injection.

Faults mutate provider state (persisted, so they survive restart until
reset), so they affect actual routing and latency for new payments. They
never touch existing payment state — simulation commands must not bypass
payment domain invariants.
"""
from .errors import ApiError
from . import events
from .provider import find_provider
from .util import new_id, now_iso


def guard_no_foreign_experiment(store, merchant):
    """Global runtime (providers/consumers/cache) is shared lab state,
    but while another merchant's experiment is RUNNING/PAUSED its
    baseline/fault isolation must not be sabotaged from outside.
    The experiment owner may still use global controls (documented:
    stop/reset restores the baseline over manual changes)."""
    if not merchant:
        return
    row = store.conn.execute(
        "SELECT merchant_id FROM experiments "
        "WHERE status IN ('RUNNING','PAUSED') LIMIT 1").fetchone()
    if row and row[0] != merchant["id"]:
        raise ApiError(409, "EXPERIMENT_ACTIVE",
                       "Another merchant's experiment is active; global "
                       "chaos/provider controls are locked until it stops")


def inject_fault(store, body, merchant=None):
    if not isinstance(body, dict):
        raise ApiError(400, "VALIDATION_ERROR", "JSON object body is required")
    target = body.get("target") or body.get("providerCode") or body.get("provider")
    if target is not None and not isinstance(target, str):
        raise ApiError(400, "VALIDATION_ERROR", "target must be a string")
    raw_type = body.get("faultType")
    if not isinstance(raw_type, str):
        raise ApiError(400, "VALIDATION_ERROR", "faultType is required")
    fault_type = raw_type.upper()
    params = body.get("parameters") or {}
    if not isinstance(params, dict):
        raise ApiError(400, "VALIDATION_ERROR", "parameters must be an object")
    # Only declared parameters are stored/echoed: arbitrary nested junk
    # must not bloat fault records or experiment responses.
    if fault_type == "LATENCY":
        latency = params.get("latency_ms", params.get("latencyMs", 1000))
        if not isinstance(latency, int) or isinstance(latency, bool) \
                or latency < 0 or latency > 10000:
            raise ApiError(400, "VALIDATION_ERROR",
                           "parameters.latency_ms must be an integer "
                           "between 0 and 10000")
        params = {"latency_ms": latency}
    else:
        params = {}
    with store.lock:
        guard_no_foreign_experiment(store, merchant)
        # Release 3 targets: a consumer (handler failure -> retry/DLQ) or
        # the cache (outage -> graceful degradation to DB).
        if fault_type == "CONSUMER_FAILURE" and target in events.CONSUMERS:
            events.set_consumer_failure(store, target, True)
            fault = {"id": new_id(), "target": target, "faultType": fault_type,
                     "parameters": params, "createdAt": now_iso()}
            store.insert_fault(fault)
            return fault
        if fault_type == "CACHE_OUTAGE" and target in ("cache", "CACHE"):
            store.set_cache_outage(True)
            fault = {"id": new_id(), "target": "cache", "faultType": fault_type,
                     "parameters": params, "createdAt": now_iso()}
            store.insert_fault(fault)
            return fault
        provider = find_provider(store.providers, target) if target else None
        if not provider:
            raise ApiError(404, "NOT_FOUND", f"Unknown provider: {target}")
        if fault_type == "OUTAGE":
            provider.outage = True
        elif fault_type == "LATENCY":
            provider.latency_ms = params["latency_ms"]
        else:
            raise ApiError(400, "VALIDATION_ERROR", "faultType must be OUTAGE, LATENCY, CONSUMER_FAILURE or CACHE_OUTAGE")
        fault = {"id": new_id(), "target": provider.code, "faultType": fault_type,
                 "parameters": params, "createdAt": now_iso()}
        with store.transaction():
            store.save_provider(provider)
            store.insert_fault(fault)
        return fault


def reset_faults(store, merchant=None):
    with store.lock:
        guard_no_foreign_experiment(store, merchant)
    with store.lock, store.transaction():
        for provider in store.providers.values():
            provider.outage = False
            provider.latency_ms = 0
            provider.reset_breaker()
            store.save_provider(provider)
        for consumer in events.CONSUMERS:
            events.set_consumer_failure(store, consumer, False)
        cleared = store.clear_faults()
        # Keep experiment fault records honest if the global reset is used
        # while an experiment is armed (its stop/reset still restores the
        # baseline snapshot it captured at start).
        try:
            store.conn.execute(
                "UPDATE experiment_faults SET active=0, cleared_at=? "
                "WHERE active=1", (now_iso(),))
        except Exception:
            pass  # pre-Release-4 database without the table
    store.set_cache_outage(False)
    return {"cleared": cleared}
