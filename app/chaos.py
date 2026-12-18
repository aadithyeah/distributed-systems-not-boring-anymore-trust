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


def inject_fault(store, body):
    body = body or {}
    target = body.get("target") or body.get("providerCode") or body.get("provider")
    fault_type = (body.get("faultType") or "").upper()
    params = body.get("parameters") or {}
    with store.lock:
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
            latency = params.get("latency_ms", params.get("latencyMs", 1000))
            if not isinstance(latency, int) or latency < 0:
                raise ApiError(400, "VALIDATION_ERROR", "parameters.latency_ms must be a non-negative integer")
            provider.latency_ms = latency
        else:
            raise ApiError(400, "VALIDATION_ERROR", "faultType must be OUTAGE, LATENCY, CONSUMER_FAILURE or CACHE_OUTAGE")
        fault = {"id": new_id(), "target": provider.code, "faultType": fault_type,
                 "parameters": params, "createdAt": now_iso()}
        with store.transaction():
            store.save_provider(provider)
            store.insert_fault(fault)
        return fault


def reset_faults(store):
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
