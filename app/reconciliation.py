"""Reconciliation + settlement bounded context (Release 6).

The provider's settlement report is the provider's version of the truth.
Reconciliation compares it, row by row, against internal payments and
the ledger, and records every disagreement as a persisted discrepancy:

  matched              row and internal payment agree completely
  duplicate            same payment/reference appears again in the report
  missing_internally   provider settled something we never recorded
  missing_at_provider  we recorded a terminal/UNKNOWN payment the
                       provider report never mentions
  amount_mismatch / currency_mismatch / status_mismatch
  provider_mismatch    row references a payment routed elsewhere
  ledger_missing / ledger_unexpected  ledger disagrees with status

UNKNOWN payments are the point: when the provider report says an
UNKNOWN payment actually SUCCEEDED (or FAILED), reconciliation records
a *proposed* resolution. Nothing is auto-resolved — a human (or the
dashboard button) must POST apply-resolutions, which resolves through
the existing payment path exactly once and posts the ledger in the
same transaction. Re-importing the same report (same hash) and
re-running against unchanged internal state are idempotent.

Settlement pays out the merchant-payable balance (partial allowed),
exactly once per idempotency key, never below zero: the derived
balance is checked inside the same transaction that posts
DEBIT merchant_payable / CREDIT settlement_clearing.
"""
import hashlib
import json
import re
import sqlite3

from . import ledger
from .errors import ApiError
from .payment import resolve_payment
from .util import fingerprint, new_id, now_iso

MAX_REPORT_ROWS = 500
REPORT_STATUSES = ("SUCCEEDED", "FAILED")
DISCREPANCY_INJECTIONS = ("missing", "amount_mismatch", "status_mismatch",
                          "duplicate", "unknown_reference")


def _validate_provider(store, code):
    if not isinstance(code, str) or code not in store.providers:
        raise ApiError(400, "VALIDATION_ERROR",
                       "provider must be a known provider code")
    return code


def _validate_rows(rows):
    if not isinstance(rows, list):
        raise ApiError(400, "VALIDATION_ERROR", "rows must be a list")
    if len(rows) > MAX_REPORT_ROWS:
        raise ApiError(400, "VALIDATION_ERROR",
                       f"rows is capped at {MAX_REPORT_ROWS} per import")
    cleaned = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ApiError(400, "VALIDATION_ERROR", f"rows[{i}] must be an object")
        reference = row.get("providerReference")
        payment_id = row.get("paymentId")
        for field, value in (("providerReference", reference),
                             ("paymentId", payment_id)):
            if value is not None and (not isinstance(value, str)
                                      or not value.strip()
                                      or len(value) > 200):
                raise ApiError(400, "VALIDATION_ERROR",
                               f"rows[{i}].{field} must be a non-empty "
                               "string (max 200 characters)")
        if not reference and not payment_id:
            raise ApiError(400, "VALIDATION_ERROR",
                           f"rows[{i}] needs providerReference or paymentId")
        amount = row.get("amountMinor", row.get("amount"))
        if not isinstance(amount, int) or isinstance(amount, bool) \
                or amount <= 0 or amount > 10 ** 15:
            raise ApiError(400, "VALIDATION_ERROR",
                           f"rows[{i}].amountMinor must be a positive "
                           "integer (minor units, max 10^15)")
        currency = row.get("currency")
        if not isinstance(currency, str) \
                or not re.fullmatch(r"[A-Z]{3}", currency):
            raise ApiError(400, "VALIDATION_ERROR",
                           f"rows[{i}].currency must be a 3-letter "
                           "uppercase code")
        status = row.get("status")
        if status not in REPORT_STATUSES:
            raise ApiError(400, "VALIDATION_ERROR",
                           f"rows[{i}].status must be one of {REPORT_STATUSES}")
        cleaned.append({"providerReference": reference,
                        "paymentId": payment_id,
                        "amountMinor": amount, "currency": currency,
                        "status": status})
    return cleaned


def _import_dict(store, row, replayed=False):
    rows = [{"providerReference": r["provider_reference"],
             "paymentId": r["payment_id"],
             "amountMinor": r["amount_minor"], "currency": r["currency"],
             "status": r["status"]}
            for r in store.conn.execute(
                "SELECT * FROM recon_import_rows WHERE import_id=? "
                "ORDER BY seq", (row["id"],))]
    return {"id": row["id"], "merchantId": row["merchant_id"],
            "providerCode": row["provider_code"],
            "reportHash": row["report_hash"], "rowCount": row["row_count"],
            "source": row["source"], "createdAt": row["created_at"],
            "replayed": replayed, "rows": rows}


def import_report(store, merchant, body):
    """Import a provider settlement report. Returns (import, replayed).

    Idempotent by report hash: importing the identical report again
    returns the original import and writes nothing.
    """
    if not isinstance(body, dict):
        raise ApiError(400, "VALIDATION_ERROR", "JSON object body is required")
    provider_code = _validate_provider(
        store, body.get("provider") or body.get("providerCode"))
    rows = _validate_rows(body.get("rows"))
    source = body.get("source", "upload")
    if source not in ("upload", "generated"):
        raise ApiError(400, "VALIDATION_ERROR",
                       "source must be 'upload' or 'generated'")
    report_hash = hashlib.sha256(json.dumps(
        {"provider": provider_code, "rows": rows},
        sort_keys=True).encode()).hexdigest()
    with store.lock, store.transaction():
        existing = store.conn.execute(
            "SELECT * FROM recon_imports WHERE merchant_id=? AND report_hash=?",
            (merchant["id"], report_hash)).fetchone()
        if existing:
            return _import_dict(store, existing, replayed=True), True
        import_id = new_id()
        try:
            store.conn.execute(
                "INSERT INTO recon_imports(id, merchant_id, provider_code, "
                "report_hash, row_count, source, created_at) "
                "VALUES (?,?,?,?,?,?,?)",
                (import_id, merchant["id"], provider_code, report_hash,
                 len(rows), source, now_iso()))
        except sqlite3.IntegrityError:
            existing = store.conn.execute(
                "SELECT * FROM recon_imports WHERE merchant_id=? "
                "AND report_hash=?", (merchant["id"], report_hash)).fetchone()
            return _import_dict(store, existing, replayed=True), True
        for row in rows:
            store.conn.execute(
                "INSERT INTO recon_import_rows(id, import_id, "
                "provider_reference, payment_id, amount_minor, currency, "
                "status) VALUES (?,?,?,?,?,?,?)",
                (new_id(), import_id, row["providerReference"],
                 row["paymentId"], row["amountMinor"], row["currency"],
                 row["status"]))
        created = store.conn.execute(
            "SELECT * FROM recon_imports WHERE id=?", (import_id,)).fetchone()
        return _import_dict(store, created), False


def list_imports(store, merchant):
    with store.lock:
        rows = store.conn.execute(
            "SELECT * FROM recon_imports WHERE merchant_id=? "
            "ORDER BY created_at, rowid", (merchant["id"],)).fetchall()
        return [_import_dict(store, r) for r in rows]


def provider_report(store, merchant, provider_code, discrepancies=()):
    """Generate a mock provider settlement report from stored attempts.

    The provider's truth for a TIMEOUT attempt is SUCCEEDED — the
    provider processed it, the response was lost; that is exactly the
    ambiguity reconciliation exists to resolve. Optional discrepancy
    injection (demo/chaos) corrupts the report in declared ways.
    """
    _validate_provider(store, provider_code)
    unknown = [d for d in discrepancies if d not in DISCREPANCY_INJECTIONS]
    if unknown:
        raise ApiError(400, "VALIDATION_ERROR",
                       f"unknown discrepancy injection(s): {unknown}; "
                       f"allowed: {list(DISCREPANCY_INJECTIONS)}")
    with store.lock:
        payments = [p for p in store.list_payments(merchant["id"])
                    if p["providerCode"] == provider_code
                    and p["status"] in ("SUCCEEDED", "FAILED", "UNKNOWN")]
    rows = []
    for payment in payments:
        rows.append({
            "providerReference": payment["providerReference"]
                                 or f"{provider_code.lower()}_recon_"
                                    f"{payment['id'][:12]}",
            "paymentId": payment["id"],
            "amountMinor": payment["amount"],
            "currency": payment["currency"],
            # Provider truth: a timed-out charge was processed.
            "status": "SUCCEEDED" if payment["status"] == "UNKNOWN"
                      else payment["status"]})
    injected = []
    for kind in discrepancies:
        if kind == "unknown_reference":
            rows.append({
                "providerReference": f"{provider_code.lower()}_ghost_"
                                     f"{new_id()[:12]}",
                "paymentId": None, "amountMinor": 100,
                "currency": rows[0]["currency"] if rows else "INR",
                "status": "SUCCEEDED"})
            injected.append(kind)
        elif not rows:
            continue  # nothing to corrupt; honestly not injected
        elif kind == "missing":
            rows.pop(0)
            injected.append(kind)
        elif kind == "amount_mismatch":
            rows[0] = {**rows[0], "amountMinor": rows[0]["amountMinor"] + 1}
            injected.append(kind)
        elif kind == "status_mismatch":
            rows[0] = {**rows[0], "status": "FAILED"
                       if rows[0]["status"] == "SUCCEEDED" else "SUCCEEDED"}
            injected.append(kind)
        elif kind == "duplicate":
            rows.append(dict(rows[0]))
            injected.append(kind)
    return {"providerCode": provider_code, "rows": rows,
            "count": len(rows), "discrepanciesInjected": injected,
            "note": "Mock provider truth: UNKNOWN payments report as "
                    "SUCCEEDED (processed, response lost)."}


# -- matching engine -----------------------------------------------------------
def _discrepancy_dict(row):
    return {"id": row["id"], "runId": row["run_id"],
            "paymentId": row["payment_id"],
            "providerReference": row["provider_reference"],
            "type": row["discrepancy_type"],
            "providerAmountMinor": row["provider_amount_minor"],
            "internalAmountMinor": row["internal_amount_minor"],
            "providerCurrency": row["provider_currency"],
            "internalCurrency": row["internal_currency"],
            "providerStatus": row["provider_status"],
            "internalStatus": row["internal_status"],
            "proposedResolution": row["proposed_resolution"],
            "resolvedAt": row["resolved_at"],
            "createdAt": row["created_at"]}


def _run_dict(store, row, replayed=False):
    discrepancies = [_discrepancy_dict(r) for r in store.conn.execute(
        "SELECT * FROM recon_discrepancies WHERE run_id=? ORDER BY seq",
        (row["id"],))]
    return {"id": row["id"], "merchantId": row["merchant_id"],
            "importId": row["import_id"],
            "providerCode": row["provider_code"], "status": row["status"],
            "summary": json.loads(row["summary_json"]),
            "discrepancies": discrepancies,
            "createdAt": row["created_at"], "appliedAt": row["applied_at"],
            "replayed": replayed}


def _get_import(store, merchant, import_id):
    row = store.conn.execute(
        "SELECT * FROM recon_imports WHERE id=? AND merchant_id=?",
        (import_id, merchant["id"])).fetchone()
    if not row:
        raise ApiError(404, "NOT_FOUND", "Reconciliation import not found")
    return row


def _get_run(store, merchant, run_id):
    row = store.conn.execute(
        "SELECT * FROM recon_runs WHERE id=? AND merchant_id=?",
        (run_id, merchant["id"])).fetchone()
    if not row:
        raise ApiError(404, "NOT_FOUND", "Reconciliation run not found")
    return row


def create_run(store, merchant, body):
    """Match an imported report against internal state. Returns
    (run, replayed). Idempotent while internal state is unchanged:
    the run fingerprint covers the report hash plus every relevant
    payment's status/amount/currency/reference, so a re-run after a
    resolution legitimately produces a fresh run."""
    if not isinstance(body, dict) or not body.get("importId"):
        raise ApiError(400, "VALIDATION_ERROR", "importId is required")
    with store.lock, store.transaction():
        imported = _get_import(store, merchant, body["importId"])
        provider_code = imported["provider_code"]
        rows = _import_dict(store, imported)["rows"]
        payments = store.list_payments(merchant["id"])
        relevant = sorted(
            (p["id"], p["status"], p["amount"], p["currency"],
             p["providerCode"], p["providerReference"]) for p in payments)
        ledger_state = sorted(r[0] for r in store.conn.execute(
            "SELECT payment_id FROM ledger_transactions WHERE merchant_id=? "
            "AND transaction_type='PAYMENT_SETTLEMENT' AND payment_id "
            "IS NOT NULL", (merchant["id"],)))
        run_fingerprint = hashlib.sha256(json.dumps(
            {"report": imported["report_hash"], "payments": relevant,
             "ledger": ledger_state},
            sort_keys=True, default=str).encode()).hexdigest()
        existing = store.conn.execute(
            "SELECT * FROM recon_runs WHERE merchant_id=? "
            "AND run_fingerprint=?", (merchant["id"], run_fingerprint)).fetchone()
        if existing:
            return _run_dict(store, existing, replayed=True), True

        by_id = {p["id"]: p for p in payments}
        by_reference = {p["providerReference"]: p for p in payments
                        if p["providerReference"]}
        ledger_payments = {r[0] for r in store.conn.execute(
            "SELECT payment_id FROM ledger_transactions WHERE merchant_id=? "
            "AND transaction_type='PAYMENT_SETTLEMENT' AND payment_id "
            "IS NOT NULL", (merchant["id"],))}
        discrepancies, matched, seen = [], 0, set()

        def add(type_, payment, row, proposed=None):
            discrepancies.append({
                "type": type_,
                "paymentId": payment["id"] if payment else None,
                "providerReference": row["providerReference"] if row else
                                     (payment["providerReference"]
                                      if payment else None),
                "providerAmountMinor": row["amountMinor"] if row else None,
                "internalAmountMinor": payment["amount"] if payment else None,
                "providerCurrency": row["currency"] if row else None,
                "internalCurrency": payment["currency"] if payment else None,
                "providerStatus": row["status"] if row else None,
                "internalStatus": payment["status"] if payment else None,
                "proposedResolution": proposed})

        for row in rows:
            payment = None
            if row["paymentId"]:
                payment = by_id.get(row["paymentId"])
            if payment is None and row["providerReference"]:
                payment = by_reference.get(row["providerReference"])
            if payment is None:
                # Unknown to us — including another merchant's payment:
                # existence of other merchants' payments never leaks.
                add("missing_internally", None, row)
                continue
            if payment["id"] in seen:
                add("duplicate", payment, row)
                continue
            seen.add(payment["id"])
            row_clean = True
            if payment["providerCode"] != provider_code:
                add("provider_mismatch", payment, row)
                row_clean = False
            if row["amountMinor"] != payment["amount"]:
                add("amount_mismatch", payment, row)
                row_clean = False
            if row["currency"] != payment["currency"]:
                add("currency_mismatch", payment, row)
                row_clean = False
            if row["status"] != payment["status"]:
                # Only propose a resolution when the provider row
                # otherwise agrees exactly: resolving on a row whose
                # amount/currency/provider also disagrees would post
                # the full internal amount on contradictory evidence.
                proposed = row["status"] \
                    if payment["status"] == "UNKNOWN" and row_clean else None
                add("status_mismatch", payment, row, proposed)
                row_clean = False
            if payment["status"] == "SUCCEEDED" \
                    and payment["id"] not in ledger_payments:
                add("ledger_missing", payment, row)
                row_clean = False
            if payment["status"] != "SUCCEEDED" \
                    and payment["id"] in ledger_payments:
                add("ledger_unexpected", payment, row)
                row_clean = False
            if row_clean:
                matched += 1
        for payment in payments:
            if payment["providerCode"] == provider_code \
                    and payment["status"] in ("SUCCEEDED", "FAILED",
                                              "UNKNOWN") \
                    and payment["id"] not in seen:
                add("missing_at_provider", payment, None)

        by_type = {}
        for d in discrepancies:
            by_type[d["type"]] = by_type.get(d["type"], 0) + 1
        summary = {"totalRows": len(rows), "matched": matched,
                   "discrepancyCount": len(discrepancies),
                   "byType": by_type,
                   "proposedResolutions": sum(
                       1 for d in discrepancies if d["proposedResolution"])}
        run_id = new_id()
        try:
            store.conn.execute(
                "INSERT INTO recon_runs(id, merchant_id, import_id, "
                "provider_code, run_fingerprint, status, summary_json, "
                "created_at) VALUES (?,?,?,?,?,'COMPLETED',?,?)",
                (run_id, merchant["id"], imported["id"], provider_code,
                 run_fingerprint, json.dumps(summary), now_iso()))
        except sqlite3.IntegrityError:
            existing = store.conn.execute(
                "SELECT * FROM recon_runs WHERE merchant_id=? "
                "AND run_fingerprint=?",
                (merchant["id"], run_fingerprint)).fetchone()
            return _run_dict(store, existing, replayed=True), True
        for d in discrepancies:
            store.conn.execute(
                "INSERT INTO recon_discrepancies(id, run_id, merchant_id, "
                "payment_id, provider_reference, discrepancy_type, "
                "provider_amount_minor, internal_amount_minor, "
                "provider_currency, internal_currency, provider_status, "
                "internal_status, proposed_resolution, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (new_id(), run_id, merchant["id"], d["paymentId"],
                 d["providerReference"], d["type"],
                 d["providerAmountMinor"], d["internalAmountMinor"],
                 d["providerCurrency"], d["internalCurrency"],
                 d["providerStatus"], d["internalStatus"],
                 d["proposedResolution"], now_iso()))
        if discrepancies:
            store.record_evidence(merchant["id"],
                                  "reconciliation_discrepancy", run_id)
        created = store.conn.execute(
            "SELECT * FROM recon_runs WHERE id=?", (run_id,)).fetchone()
        return _run_dict(store, created), False


def list_runs(store, merchant):
    with store.lock:
        rows = store.conn.execute(
            "SELECT * FROM recon_runs WHERE merchant_id=? "
            "ORDER BY created_at, rowid", (merchant["id"],)).fetchall()
        return [_run_dict(store, r) for r in rows]


def get_run(store, merchant, run_id):
    with store.lock:
        return _run_dict(store, _get_run(store, merchant, run_id))


def list_discrepancies(store, merchant, run_id):
    with store.lock:
        _get_run(store, merchant, run_id)  # ownership / existence check
        return [_discrepancy_dict(r) for r in store.conn.execute(
            "SELECT * FROM recon_discrepancies WHERE run_id=? ORDER BY seq",
            (run_id,))]


def apply_resolutions(store, merchant, run_id):
    """Apply proposed UNKNOWN resolutions exactly once, through the
    existing resolve path (state machine + ledger + outbox together).
    A second/concurrent apply finds everything already resolved."""
    with store.lock:
        run = _get_run(store, merchant, run_id)
        pending = store.conn.execute(
            "SELECT * FROM recon_discrepancies WHERE run_id=? "
            "AND proposed_resolution IS NOT NULL ORDER BY seq",
            (run_id,)).fetchall()
        applied, already, conflicts = [], 0, []
        for disc in pending:
            if disc["resolved_at"]:
                already += 1
                continue
            payment = store.get_payment_row(disc["payment_id"]) \
                if disc["payment_id"] else None
            if payment is None or payment["merchantId"] != merchant["id"]:
                conflicts.append({"paymentId": disc["payment_id"],
                                  "reason": "payment no longer exists"})
                continue
            if payment["status"] == disc["proposed_resolution"]:
                with store.transaction():
                    store.conn.execute(
                        "UPDATE recon_discrepancies SET resolved_at=? "
                        "WHERE id=?", (now_iso(), disc["id"]))
                already += 1
                continue
            contradictory = store.conn.execute(
                "SELECT COUNT(*) FROM recon_discrepancies WHERE run_id=? "
                "AND payment_id=? AND discrepancy_type IN "
                "('amount_mismatch','currency_mismatch',"
                "'provider_mismatch')", (run_id, payment["id"])).fetchone()[0]
            if contradictory:
                conflicts.append({
                    "paymentId": payment["id"],
                    "reason": "provider row also disagrees on amount/"
                              "currency/provider; not safe to resolve "
                              "on contradictory evidence"})
                continue
            if payment["status"] != "UNKNOWN":
                conflicts.append({
                    "paymentId": payment["id"],
                    "reason": f"already {payment['status']}, provider "
                              f"said {disc['proposed_resolution']}"})
                continue
            # Resolution + discrepancy bookkeeping commit together:
            # resolve_payment's own transaction nests inside this one.
            with store.transaction():
                resolved = resolve_payment(
                    store, merchant, payment["id"],
                    {"outcome": disc["proposed_resolution"],
                     "reason": f"Reconciliation run {run_id}: provider "
                               "report is the source of truth"})
                store.conn.execute(
                    "UPDATE recon_discrepancies SET resolved_at=? WHERE id=?",
                    (now_iso(), disc["id"]))
                store.record_evidence(merchant["id"],
                                      "reconciliation_resolution",
                                      payment["id"])
            applied.append({"paymentId": payment["id"],
                            "outcome": resolved["status"]})
        with store.transaction():
            store.conn.execute(
                "UPDATE recon_runs SET applied_at=? WHERE id=?",
                (now_iso(), run_id))
        return {"runId": run_id, "applied": applied,
                "appliedCount": len(applied), "alreadyApplied": already,
                "conflicts": conflicts,
                "run": _run_dict(store, _get_run(store, merchant, run_id))}


# -- settlement ------------------------------------------------------------------
def _settlement_dict(row, replayed=False, balance_after=None):
    result = {"id": row["id"], "merchantId": row["merchant_id"],
              "currency": row["currency"],
              "amountMinor": row["amount_minor"],
              "ledgerTransactionId": row["ledger_transaction_id"],
              "createdAt": row["created_at"], "replayed": replayed}
    if balance_after is not None:
        result["payableBalanceAfterMinor"] = balance_after
    return result


def create_settlement(store, merchant, body, idempotency_key=None):
    """Pay out (part of) the payable balance. Returns (settlement,
    replayed). Exactly once per idempotency key; the derived balance
    is checked and posted in one transaction under the store lock, so
    concurrent settlements can never overdraw the payable."""
    if not isinstance(body, dict):
        raise ApiError(400, "VALIDATION_ERROR", "JSON object body is required")
    key = idempotency_key or body.get("idempotencyKey")
    if not isinstance(key, str) or not key.strip() or len(key) > 200:
        raise ApiError(400, "VALIDATION_ERROR",
                       "Idempotency-Key header (or idempotencyKey) is "
                       "required (max 200 characters)")
    amount = body.get("amountMinor", body.get("amount"))
    if not isinstance(amount, int) or isinstance(amount, bool) \
            or amount <= 0 or amount > 10 ** 15:
        raise ApiError(400, "VALIDATION_ERROR",
                       "amountMinor must be a positive integer (minor "
                       "units, max 10^15)")
    currency = body.get("currency")
    if not isinstance(currency, str) \
            or not re.fullmatch(r"[A-Z]{3}", currency):
        raise ApiError(400, "VALIDATION_ERROR",
                       "currency must be a 3-letter uppercase code")
    print_fingerprint = fingerprint({"amountMinor": amount,
                                     "currency": currency})
    with store.lock, store.transaction():
        existing = store.conn.execute(
            "SELECT * FROM settlements WHERE merchant_id=? "
            "AND idempotency_key=?", (merchant["id"], key)).fetchone()
        if existing:
            if existing["payload_fingerprint"] != print_fingerprint:
                raise ApiError(409, "IDEMPOTENCY_CONFLICT",
                               "Idempotency-Key was already used with a "
                               "different settlement payload")
            return _settlement_dict(
                existing, replayed=True,
                balance_after=ledger.payable_balance_minor(
                    store, merchant["id"], currency)), True
        balance = ledger.payable_balance_minor(store, merchant["id"],
                                               currency)
        if amount > balance:
            raise ApiError(409, "INSUFFICIENT_BALANCE",
                           f"Payable balance is {balance} {currency} "
                           f"(minor units); cannot settle {amount}",
                           {"payableMinor": balance, "currency": currency})
        settlement_id = new_id()
        try:
            store.conn.execute(
                "INSERT INTO settlements(id, merchant_id, currency, "
                "amount_minor, idempotency_key, payload_fingerprint, "
                "created_at) VALUES (?,?,?,?,?,?,?)",
                (settlement_id, merchant["id"], currency, amount, key,
                 print_fingerprint, now_iso()))
        except sqlite3.IntegrityError:
            existing = store.conn.execute(
                "SELECT * FROM settlements WHERE merchant_id=? "
                "AND idempotency_key=?", (merchant["id"], key)).fetchone()
            if existing["payload_fingerprint"] != print_fingerprint:
                raise ApiError(409, "IDEMPOTENCY_CONFLICT",
                               "Idempotency-Key was already used with a "
                               "different settlement payload")
            return _settlement_dict(existing, replayed=True), True
        txn, _created = ledger.post_settlement(
            store, merchant, settlement_id, amount, currency)
        store.conn.execute(
            "UPDATE settlements SET ledger_transaction_id=? WHERE id=?",
            (txn["id"], settlement_id))
        store.record_evidence(merchant["id"], "settlement_created",
                              settlement_id)
        row = store.conn.execute(
            "SELECT * FROM settlements WHERE id=?",
            (settlement_id,)).fetchone()
        return _settlement_dict(
            row, balance_after=ledger.payable_balance_minor(
                store, merchant["id"], currency)), False


def list_settlements(store, merchant):
    with store.lock:
        rows = store.conn.execute(
            "SELECT * FROM settlements WHERE merchant_id=? "
            "ORDER BY created_at, rowid", (merchant["id"],)).fetchall()
        return [_settlement_dict(r) for r in rows]
