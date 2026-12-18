"""Chaos Lab (simulation) bounded context: real runtime fault injection.

Faults mutate provider state (persisted, so they survive restart until
reset), so they affect actual routing and latency for new payments. They
never touch existing payment state — simulation commands must not bypass
payment domain invariants.
"""
from .errors import ApiError
from .provider import find_provider
from .util import new_id, now_iso


def inject_fault(store, body):
    body = body or {}
    target = body.get("target") or body.get("providerCode") or body.get("provider")
    fault_type = (body.get("faultType") or "").upper()
    params = body.get("parameters") or {}
    with store.lock:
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
            raise ApiError(400, "VALIDATION_ERROR", "faultType must be OUTAGE or LATENCY")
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
            store.save_provider(provider)
        return {"cleared": store.clear_faults()}
