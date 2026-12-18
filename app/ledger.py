"""Ledger bounded context: double-entry accounting for settled payments.

Invariants:
- Every ledger transaction balances: sum(DEBIT) == sum(CREDIT), per currency.
  Unbalanced postings are rejected before anything is written.
- A payment posts at most once: UNIQUE(payment_id, transaction_type) in the
  DB, and posting again returns the original transaction (idempotent).
- Balances are always derived from entries; there is no stored, mutable
  balance column to drift out of sync.
- FAILED / UNKNOWN payments post nothing. Only SUCCEEDED payments settle:
    DEBIT  provider_clearing:{provider_code}   (asset: provider owes us)
    CREDIT merchant_payable:{merchant_id}      (liability: we owe merchant)
"""
import sqlite3

from . import events
from .util import new_id, now_iso

PAYMENT_SETTLEMENT = "PAYMENT_SETTLEMENT"
MERCHANT_SETTLEMENT = "MERCHANT_SETTLEMENT"


class UnbalancedTransaction(Exception):
    pass


def _ensure_account(store, account_id, account_type, merchant_id=None, provider_code=None):
    store.conn.execute(
        "INSERT OR IGNORE INTO ledger_accounts(id, account_type, merchant_id, "
        "provider_code, created_at) VALUES (?,?,?,?,?)",
        (account_id, account_type, merchant_id, provider_code, now_iso()))


def validate_balanced(entries):
    """entries: iterable of (account_id, direction, amount_minor, currency)."""
    totals = {}
    for _account, direction, amount, currency in entries:
        if direction not in ("DEBIT", "CREDIT"):
            raise UnbalancedTransaction(f"Invalid direction: {direction}")
        if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
            raise UnbalancedTransaction("Entry amount must be a positive integer")
        debit, credit = totals.get(currency, (0, 0))
        totals[currency] = (debit + amount, credit) if direction == "DEBIT" \
            else (debit, credit + amount)
    if not totals:
        raise UnbalancedTransaction("A ledger transaction needs entries")
    for currency, (debit, credit) in totals.items():
        if debit != credit:
            raise UnbalancedTransaction(
                f"Unbalanced {currency}: debits {debit} != credits {credit}")


def post_transaction(store, payment, transaction_type, entries):
    """Post a balanced transaction. Returns (transaction_dict, created).

    Idempotent per (payment_id, transaction_type): a second call returns the
    original transaction with created=False and writes nothing.
    """
    validate_balanced(entries)
    currency = entries[0][3]
    amount = sum(e[2] for e in entries if e[1] == "DEBIT")
    with store.lock, store.transaction():
        existing = store.conn.execute(
            "SELECT * FROM ledger_transactions WHERE payment_id=? AND transaction_type=?",
            (payment["id"], transaction_type)).fetchone()
        if existing:
            return _transaction_dict(store, existing), False
        txn_id, created_at = new_id(), now_iso()
        try:
            store.conn.execute(
                "INSERT INTO ledger_transactions(id, payment_id, merchant_id, "
                "transaction_type, currency, amount_minor, created_at) "
                "VALUES (?,?,?,?,?,?,?)",
                (txn_id, payment["id"], payment["merchantId"], transaction_type,
                 currency, amount, created_at))
        except sqlite3.IntegrityError:
            # Another writer won the race; the unique constraint held.
            existing = store.conn.execute(
                "SELECT * FROM ledger_transactions WHERE payment_id=? "
                "AND transaction_type=?", (payment["id"], transaction_type)).fetchone()
            return _transaction_dict(store, existing), False
        for account_id, direction, entry_amount, entry_currency in entries:
            store.conn.execute(
                "INSERT INTO ledger_entries(id, transaction_id, account_id, direction, "
                "amount_minor, currency, created_at) VALUES (?,?,?,?,?,?,?)",
                (new_id(), txn_id, account_id, direction, entry_amount,
                 entry_currency, created_at))
        # Outbox event in the same transaction as the posting itself.
        events.emit(store, "ledger.posted", payment["id"], payment["merchantId"],
                    payment.get("correlationId"),
                    {"paymentId": payment["id"], "status": "SUCCEEDED",
                     "ledgerTransactionId": txn_id, "type": transaction_type,
                     "amount": amount, "currency": currency})
        row = store.conn.execute(
            "SELECT * FROM ledger_transactions WHERE id=?", (txn_id,)).fetchone()
        return _transaction_dict(store, row), True


def post_payment_success(store, payment):
    """Settle a SUCCEEDED payment exactly once. No-op for other statuses."""
    if payment["status"] != "SUCCEEDED":
        return None, False
    clearing = f"provider_clearing:{payment['providerCode']}"
    payable = f"merchant_payable:{payment['merchantId']}"
    with store.lock:
        _ensure_account(store, clearing, "PROVIDER_CLEARING",
                        provider_code=payment["providerCode"])
        _ensure_account(store, payable, "MERCHANT_PAYABLE",
                        merchant_id=payment["merchantId"])
        return post_transaction(store, payment, PAYMENT_SETTLEMENT, [
            (clearing, "DEBIT", payment["amount"], payment["currency"]),
            (payable, "CREDIT", payment["amount"], payment["currency"]),
        ])


def _transaction_dict(store, row):
    entries = [{"id": r["id"], "accountId": r["account_id"],
                "direction": r["direction"], "amountMinor": r["amount_minor"],
                "currency": r["currency"], "createdAt": r["created_at"]}
               for r in store.conn.execute(
                   "SELECT * FROM ledger_entries WHERE transaction_id=? ORDER BY seq",
                   (row["id"],))]
    return {"id": row["id"], "paymentId": row["payment_id"],
            "settlementId": row["settlement_id"]
                            if "settlement_id" in row.keys() else None,
            "merchantId": row["merchant_id"], "type": row["transaction_type"],
            "currency": row["currency"], "amountMinor": row["amount_minor"],
            "createdAt": row["created_at"], "entries": entries}


def list_transactions(store, merchant):
    with store.lock:
        return _locked_list_transactions(store, merchant)


def _locked_list_transactions(store, merchant):
    rows = store.conn.execute(
        "SELECT * FROM ledger_transactions WHERE merchant_id=? "
        "ORDER BY created_at, rowid", (merchant["id"],)).fetchall()
    return [_transaction_dict(store, r) for r in rows]


def _account_balances(store, account_id):
    rows = store.conn.execute(
        "SELECT currency, direction, SUM(amount_minor) AS total FROM ledger_entries "
        "WHERE account_id=? GROUP BY currency, direction", (account_id,)).fetchall()
    by_currency = {}
    for r in rows:
        entry = by_currency.setdefault(
            r["currency"], {"currency": r["currency"], "debitMinor": 0, "creditMinor": 0})
        entry["debitMinor" if r["direction"] == "DEBIT" else "creditMinor"] = r["total"]
    for entry in by_currency.values():
        entry["netCreditMinor"] = entry["creditMinor"] - entry["debitMinor"]
    return sorted(by_currency.values(), key=lambda e: e["currency"])


def list_accounts(store, merchant):
    with store.lock:
        return _locked_list_accounts(store, merchant)


def _locked_list_accounts(store, merchant):
    """Only accounts this merchant is party to: its payable account plus the
    clearing accounts appearing in its own transactions."""
    rows = store.conn.execute(
        "SELECT DISTINCT a.* FROM ledger_accounts a "
        "LEFT JOIN ledger_entries e ON e.account_id = a.id "
        "LEFT JOIN ledger_transactions t ON t.id = e.transaction_id "
        "WHERE a.merchant_id=? OR t.merchant_id=? ORDER BY a.id",
        (merchant["id"], merchant["id"])).fetchall()
    return [{"id": r["id"], "type": r["account_type"],
             "merchantId": r["merchant_id"], "providerCode": r["provider_code"],
             "balances": _account_balances(store, r["id"])} for r in rows]


def trial_balance(store, merchant):
    with store.lock:
        return _locked_trial_balance(store, merchant)


def _locked_trial_balance(store, merchant):
    rows = store.conn.execute(
        "SELECT e.currency, e.direction, SUM(e.amount_minor) AS total "
        "FROM ledger_entries e JOIN ledger_transactions t ON t.id = e.transaction_id "
        "WHERE t.merchant_id=? GROUP BY e.currency, e.direction",
        (merchant["id"],)).fetchall()
    by_currency = {}
    for r in rows:
        entry = by_currency.setdefault(
            r["currency"], {"currency": r["currency"], "debitMinor": 0, "creditMinor": 0})
        entry["debitMinor" if r["direction"] == "DEBIT" else "creditMinor"] = r["total"]
    result = []
    for entry in sorted(by_currency.values(), key=lambda e: e["currency"]):
        entry["balanced"] = entry["debitMinor"] == entry["creditMinor"]
        entry["differenceMinor"] = entry["debitMinor"] - entry["creditMinor"]
        result.append(entry)
    return result


def balance(store, merchant):
    with store.lock:
        return _locked_balance(store, merchant)


def _locked_balance(store, merchant):
    """Per-currency merchant payable balance, derived from entries."""
    payable = f"merchant_payable:{merchant['id']}"
    balances = [{"currency": b["currency"], "payableMinor": b["netCreditMinor"]}
                for b in _account_balances(store, payable)]
    return {"merchantId": merchant["id"], "accountId": payable,
            "balances": balances, "trialBalance": _locked_trial_balance(store, merchant)}


def payable_balance_minor(store, merchant_id, currency):
    """Derived merchant-payable balance for one currency (net credit).
    Caller must hold store.lock; settlement checks this inside the same
    transaction that posts, so concurrent settlements cannot overdraw."""
    row = store.conn.execute(
        "SELECT COALESCE(SUM(CASE WHEN direction='CREDIT' "
        "THEN amount_minor ELSE -amount_minor END), 0) "
        "FROM ledger_entries WHERE account_id=? AND currency=?",
        (f"merchant_payable:{merchant_id}", currency)).fetchone()
    return row[0]


def post_settlement(store, merchant, settlement_id, amount_minor, currency):
    """Pay out merchant payable exactly once per settlement.

        DEBIT  merchant_payable:{merchant}     (liability decreases)
        CREDIT settlement_clearing:{merchant}  (payout in flight)

    Idempotent per settlement_id (UNIQUE in the DB): a second call
    returns the original transaction and writes nothing. The caller
    (reconciliation.create_settlement) checks the derived balance
    inside the same transaction, so the payable can never go negative
    through settlements.
    """
    entries = [(f"merchant_payable:{merchant['id']}", "DEBIT",
                amount_minor, currency),
               (f"settlement_clearing:{merchant['id']}", "CREDIT",
                amount_minor, currency)]
    validate_balanced(entries)
    with store.lock, store.transaction():
        existing = store.conn.execute(
            "SELECT * FROM ledger_transactions WHERE settlement_id=?",
            (settlement_id,)).fetchone()
        if existing:
            return _transaction_dict(store, existing), False
        _ensure_account(store, entries[0][0], "MERCHANT_PAYABLE",
                        merchant_id=merchant["id"])
        _ensure_account(store, entries[1][0], "SETTLEMENT_CLEARING",
                        merchant_id=merchant["id"])
        txn_id, created_at = new_id(), now_iso()
        try:
            store.conn.execute(
                "INSERT INTO ledger_transactions(id, payment_id, merchant_id, "
                "transaction_type, currency, amount_minor, created_at, "
                "settlement_id) VALUES (?, NULL, ?, ?, ?, ?, ?, ?)",
                (txn_id, merchant["id"], MERCHANT_SETTLEMENT, currency,
                 amount_minor, created_at, settlement_id))
        except sqlite3.IntegrityError:
            existing = store.conn.execute(
                "SELECT * FROM ledger_transactions WHERE settlement_id=?",
                (settlement_id,)).fetchone()
            return _transaction_dict(store, existing), False
        for account_id, direction, entry_amount, entry_currency in entries:
            store.conn.execute(
                "INSERT INTO ledger_entries(id, transaction_id, account_id, "
                "direction, amount_minor, currency, created_at) "
                "VALUES (?,?,?,?,?,?,?)",
                (new_id(), txn_id, account_id, direction, entry_amount,
                 entry_currency, created_at))
        events.emit(store, "ledger.settled", settlement_id, merchant["id"],
                    None, {"settlementId": settlement_id,
                           "status": "SETTLED", "type": MERCHANT_SETTLEMENT,
                           "amount": amount_minor, "currency": currency})
        row = store.conn.execute(
            "SELECT * FROM ledger_transactions WHERE id=?", (txn_id,)).fetchone()
        return _transaction_dict(store, row), True
