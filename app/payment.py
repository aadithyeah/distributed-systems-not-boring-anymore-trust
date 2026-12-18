"""Payment orchestration bounded context.

Central PRD rule: UNKNOWN is not FAILED. A provider timeout is ambiguous —
the provider may have taken the money — so an UNKNOWN payment is NEVER
blindly retried through another provider. It must be resolved explicitly
(in production: by querying the provider / reconciliation).

Phase 2: state is persisted in SQLite, idempotency is backed by
UNIQUE(merchant_id, idempotency_key), and a SUCCEEDED payment settles into
the double-entry ledger exactly once, in the same DB transaction as the
final status transition.
"""
import re
import sqlite3

from . import ledger
from .errors import ApiError, InvalidTransition
from .provider import route
from .util import fingerprint, new_id, now_iso

TRANSITIONS = {
    "CREATED": {"PROCESSING", "FAILED"},
    "PROCESSING": {"SUCCEEDED", "FAILED", "UNKNOWN"},
    "UNKNOWN": {"SUCCEEDED", "FAILED"},
    "SUCCEEDED": set(),
    "FAILED": set(),
}


def transition(store, payment, to_status, reason):
    if to_status not in TRANSITIONS[payment["status"]]:
        raise InvalidTransition(f"{payment['status']} -> {to_status} is not allowed")
    store.insert_history({
        "id": new_id(), "paymentId": payment["id"],
        "fromStatus": payment["status"], "toStatus": to_status,
        "reason": reason, "createdAt": now_iso(),
    })
    payment["status"] = to_status
    payment["updatedAt"] = now_iso()
    store.update_payment(payment)


def validate_payload(body):
    if not isinstance(body, dict):
        raise ApiError(400, "VALIDATION_ERROR", "JSON object body is required")
    amount = body.get("amount")
    if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
        raise ApiError(400, "VALIDATION_ERROR", "amount must be a positive integer (minor units)")
    currency = body.get("currency")
    if not isinstance(currency, str) or not re.fullmatch(r"[A-Z]{3}", currency):
        raise ApiError(400, "VALIDATION_ERROR", "currency must be a 3-letter uppercase code")
    reference = body.get("merchantReference")
    if not isinstance(reference, str) or not reference.strip():
        raise ApiError(400, "VALIDATION_ERROR", "merchantReference is required")
    description = body.get("description", "")
    if not isinstance(description, str):
        raise ApiError(400, "VALIDATION_ERROR", "description must be a string")
    return {"amount": amount, "currency": currency,
            "merchantReference": reference, "description": description}


def _replay_or_conflict(store, existing, existing_fingerprint, print_fingerprint):
    if existing_fingerprint != print_fingerprint:
        raise ApiError(409, "IDEMPOTENCY_CONFLICT",
                       "Idempotency-Key was already used with a different payload")
    existing["replayCount"] += 1
    existing["updatedAt"] = now_iso()
    store.update_payment(existing)
    return existing, True


def create_payment(store, merchant, body, idempotency_key):
    """Return (payment, replayed). Exactly one payment per idempotency key."""
    if not idempotency_key:
        raise ApiError(400, "VALIDATION_ERROR", "Idempotency-Key header is required")
    payload = validate_payload(body)
    print_fingerprint = fingerprint(payload)
    # Creation still runs under one in-process lock (serialising the mock
    # provider call), but correctness no longer depends on it alone: the
    # UNIQUE(merchant_id, idempotency_key) constraint is the real guard.
    with store.lock:
        existing, existing_fp = store.payment_by_idempotency(
            merchant["id"], idempotency_key)
        if existing:
            return _replay_or_conflict(store, existing, existing_fp, print_fingerprint)

        payment = {
            "id": new_id(), "merchantId": merchant["id"], **payload,
            "status": "CREATED", "providerCode": None, "providerReference": None,
            "fallbackUsed": False, "replayCount": 0, "resolvedFromUnknown": False,
            "createdAt": now_iso(), "updatedAt": now_iso(),
        }
        try:
            with store.transaction():
                store.insert_payment(payment, idempotency_key, print_fingerprint)
                store.insert_history({
                    "id": new_id(), "paymentId": payment["id"], "fromStatus": None,
                    "toStatus": "CREATED", "reason": "Payment created",
                    "createdAt": now_iso()})
        except sqlite3.IntegrityError:
            # Lost a race against another writer: the constraint held, so
            # replay/conflict against the payment that actually exists.
            existing, existing_fp = store.payment_by_idempotency(
                merchant["id"], idempotency_key)
            return _replay_or_conflict(store, existing, existing_fp, print_fingerprint)

        transition(store, payment, "PROCESSING", "Routing to provider")
        provider = route(store.providers)
        if provider is None:
            transition(store, payment, "FAILED", "No healthy provider available")
            return payment, False

        payment["providerCode"] = provider.code
        payment["fallbackUsed"] = provider.priority > 1
        store.update_payment(payment)
        attempt = {"id": new_id(), "paymentId": payment["id"],
                   "providerCode": provider.code, "status": "PENDING",
                   "providerReference": None, "error": None,
                   "startedAt": now_iso(), "finishedAt": None}
        store.insert_attempt(attempt)

        outcome, reference, error = provider.charge(payment)
        attempt.update(status=outcome, providerReference=reference,
                       error=error, finishedAt=now_iso())
        payment["providerReference"] = reference
        # Final transition + attempt + ledger settlement commit together:
        # a SUCCEEDED payment can never exist without its ledger posting.
        with store.transaction():
            store.update_attempt(attempt)
            if outcome == "TIMEOUT":
                # Ambiguous. Do NOT fall back to another provider, post nothing.
                transition(store, payment, "UNKNOWN",
                           "Provider timed out; outcome unknown, not retried")
            else:
                transition(store, payment, outcome,
                           error or "Provider confirmed success")
                if outcome == "SUCCEEDED":
                    ledger.post_payment_success(store, payment)
        return payment, False


def get_payment(store, merchant, payment_id):
    payment = store.get_payment_row(payment_id)
    if not payment or payment["merchantId"] != merchant["id"]:
        raise ApiError(404, "NOT_FOUND", "Payment not found")
    return payment


def resolve_payment(store, merchant, payment_id, body):
    outcome = (body or {}).get("outcome") or (body or {}).get("status")
    if outcome not in ("SUCCEEDED", "FAILED"):
        raise ApiError(400, "VALIDATION_ERROR", "outcome must be SUCCEEDED or FAILED")
    with store.lock:
        payment = get_payment(store, merchant, payment_id)
        if payment["status"] != "UNKNOWN":
            raise ApiError(409, "INVALID_STATE",
                           f"Only UNKNOWN payments can be resolved (current: {payment['status']})")
        with store.transaction():
            transition(store, payment, outcome,
                       (body or {}).get("reason") or "Resolved after provider investigation")
            payment["resolvedFromUnknown"] = True
            store.update_payment(payment)
            if outcome == "SUCCEEDED":
                ledger.post_payment_success(store, payment)
        return payment
