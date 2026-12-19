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
import time

from . import events, ledger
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


_EVENT_FOR_STATUS = {"SUCCEEDED": "payment.succeeded",
                     "FAILED": "payment.failed",
                     "UNKNOWN": "payment.unknown"}


def transition(store, payment, to_status, reason, event_type=None):
    """State transition + history + outbox event. Callers wrap this in
    store.transaction() so all three commit (or roll back) together."""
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
    event_type = event_type or _EVENT_FOR_STATUS.get(to_status)
    if event_type:
        events.emit(store, event_type, payment["id"], payment["merchantId"],
                    payment.get("correlationId"),
                    {"paymentId": payment["id"], "status": to_status,
                     "amount": payment["amount"], "currency": payment["currency"],
                     "providerCode": payment.get("providerCode"),
                     "reason": reason})


def validate_payload(body):
    if not isinstance(body, dict):
        raise ApiError(400, "VALIDATION_ERROR", "JSON object body is required")
    amount = body.get("amount")
    if not isinstance(amount, int) or isinstance(amount, bool) \
            or amount <= 0 or amount > 10 ** 15:
        raise ApiError(400, "VALIDATION_ERROR",
                       "amount must be a positive integer (minor units, max 10^15)")
    currency = body.get("currency")
    if not isinstance(currency, str) or not re.fullmatch(r"[A-Z]{3}", currency):
        raise ApiError(400, "VALIDATION_ERROR", "currency must be a 3-letter uppercase code")
    reference = body.get("merchantReference")
    if not isinstance(reference, str) or not reference.strip() \
            or len(reference) > 200:
        raise ApiError(400, "VALIDATION_ERROR",
                       "merchantReference is required (max 200 characters)")
    description = body.get("description", "")
    if not isinstance(description, str) or len(description) > 1000:
        raise ApiError(400, "VALIDATION_ERROR",
                       "description must be a string (max 1000 characters)")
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


def create_payment(store, merchant, body, idempotency_key, correlation_id=None):
    """Return (payment, replayed). Exactly one payment per idempotency key.

    Retry/fallback safety (Release 2): only CONNECTION_ERROR — where the
    provider never accepted the payment — is retried (bounded, with
    backoff) and may fall back to the next provider. A decline (FAILED) is
    definitive; a TIMEOUT is ambiguous -> UNKNOWN, never retried anywhere.
    Circuit breakers record every outcome; an OPEN breaker is skipped by
    routing so traffic falls back instead of hammering a dead provider.
    """
    if not isinstance(idempotency_key, str) or not idempotency_key.strip() \
            or len(idempotency_key) > 200:
        raise ApiError(400, "VALIDATION_ERROR",
                       "Idempotency-Key header is required "
                       "(max 200 characters)")
    payload = validate_payload(body)
    print_fingerprint = fingerprint(payload)
    with store.lock:
        existing, existing_fp = store.payment_by_idempotency(
            merchant["id"], idempotency_key)
        if existing:
            return _replay_or_conflict(store, existing, existing_fp, print_fingerprint)

        payment = {
            "id": new_id(), "merchantId": merchant["id"], **payload,
            "status": "CREATED", "providerCode": None, "providerReference": None,
            "fallbackUsed": False, "replayCount": 0, "resolvedFromUnknown": False,
            "correlationId": correlation_id or new_id(),
            "createdAt": now_iso(), "updatedAt": now_iso(),
        }
        try:
            with store.transaction():
                store.insert_payment(payment, idempotency_key, print_fingerprint)
                store.insert_history({
                    "id": new_id(), "paymentId": payment["id"], "fromStatus": None,
                    "toStatus": "CREATED", "reason": "Payment created",
                    "createdAt": now_iso()})
                events.emit(store, "payment.created", payment["id"],
                            merchant["id"], payment["correlationId"],
                            {"paymentId": payment["id"], "status": "CREATED",
                             "amount": payment["amount"],
                             "currency": payment["currency"]})
        except sqlite3.IntegrityError:
            existing, existing_fp = store.payment_by_idempotency(
                merchant["id"], idempotency_key)
            return _replay_or_conflict(store, existing, existing_fp, print_fingerprint)

        with store.transaction():
            transition(store, payment, "PROCESSING", "Routing to provider")

        tried = []
        while True:
            provider = route(store.providers, exclude=tried)
            if provider is None:
                with store.transaction():
                    transition(store, payment, "FAILED",
                               "No healthy provider available")
                return payment, False
            tried.append(provider.code)
            payment["providerCode"] = provider.code
            payment["fallbackUsed"] = provider.priority > 1 or len(tried) > 1
            store.update_payment(payment)

            outcome = reference = error = None
            for attempt_no in range(1, provider.retry_max_attempts + 1):
                attempt = {"id": new_id(), "paymentId": payment["id"],
                           "providerCode": provider.code, "status": "PENDING",
                           "providerReference": None, "error": None,
                           "startedAt": now_iso(), "finishedAt": None}
                store.insert_attempt(attempt)
                _started = time.monotonic()
                outcome, reference, error = provider.charge(payment)
                attempt.update(status=outcome, providerReference=reference,
                               error=error, finishedAt=now_iso(),
                               latencyMs=int((time.monotonic() - _started) * 1000))
                store.update_attempt(attempt)
                # Persist transient-failure countdown + breaker outcome.
                prev_circuit = provider.circuit_state
                prev_opened_at = provider.breaker_opened_at_ms
                if outcome == "SUCCEEDED":
                    provider.record_success()
                    if prev_circuit in ("OPEN", "HALF_OPEN"):
                        store.record_evidence(
                            merchant["id"], "breaker_recovered",
                            f"{provider.code}:{prev_opened_at}")
                else:
                    provider.record_failure()
                    if prev_circuit != "OPEN" and \
                            provider.circuit_state == "OPEN":
                        store.record_evidence(
                            merchant["id"], "breaker_opened",
                            f"{provider.code}:{provider.breaker_opened_at_ms}")
                store.save_provider(provider)
                if outcome != "CONNECTION_ERROR":
                    break
                if attempt_no < provider.retry_max_attempts:
                    time.sleep(provider.retry_backoff_ms / 1000 * attempt_no)
            if outcome == "CONNECTION_ERROR":
                # Never accepted by this provider: safe to fall back.
                continue

            payment["providerReference"] = reference
            # Final transition + outbox event + ledger settlement commit
            # together: a SUCCEEDED payment can never exist without its
            # ledger posting and its payment.succeeded event.
            with store.transaction():
                if outcome == "TIMEOUT":
                    transition(store, payment, "UNKNOWN",
                               "Provider timed out; outcome unknown, not retried")
                else:
                    transition(store, payment, outcome,
                               error or "Provider confirmed success")
                    if outcome == "SUCCEEDED":
                        ledger.post_payment_success(store, payment)
                        if store.cache.outage:
                            store.record_evidence(
                                merchant["id"], "cache_outage_payment",
                                payment["id"])
            return payment, False


def get_payment(store, merchant, payment_id):
    payment = store.get_payment_row(payment_id)
    if not payment or payment["merchantId"] != merchant["id"]:
        raise ApiError(404, "NOT_FOUND", "Payment not found")
    return payment


def resolve_payment(store, merchant, payment_id, body):
    if not isinstance(body, dict):
        raise ApiError(400, "VALIDATION_ERROR", "JSON object body is required")
    outcome = body.get("outcome") or body.get("status")
    if outcome not in ("SUCCEEDED", "FAILED"):
        raise ApiError(400, "VALIDATION_ERROR", "outcome must be SUCCEEDED or FAILED")
    reason = body.get("reason")
    if reason is not None and (not isinstance(reason, str)
                               or len(reason) > 500):
        raise ApiError(400, "VALIDATION_ERROR",
                       "reason must be a string (max 500 characters)")
    with store.lock:
        payment = get_payment(store, merchant, payment_id)
        if payment["status"] != "UNKNOWN":
            raise ApiError(409, "INVALID_STATE",
                           f"Only UNKNOWN payments can be resolved (current: {payment['status']})")
        with store.transaction():
            transition(store, payment, outcome,
                       reason or "Resolved after provider investigation",
                       event_type="payment.resolved")
            payment["resolvedFromUnknown"] = True
            store.update_payment(payment)
            if outcome == "SUCCEEDED":
                ledger.post_payment_success(store, payment)
                if store.cache.outage:
                    store.record_evidence(merchant["id"],
                                          "cache_outage_payment",
                                          payment["id"])
        return payment
