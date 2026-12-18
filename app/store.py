"""SQLite persistence (Phase 2). Stdlib sqlite3 only, zero dependencies.

The database is the source of truth: merchants, providers, payments,
attempts, status history, chaos faults, mission awards and the ledger all
survive a restart. Idempotency is enforced by a real
UNIQUE(merchant_id, idempotency_key) constraint — the production-style
guard Phase 1 promised — not just by the in-process lock.

One connection + one RLock serialise writes inside this process. That is
still deliberately simple (payment creation holds the lock across the mock
provider call); the unique constraints are what make the invariants hold
even if another process writes to the same file. Path to PostgreSQL per
the PRD is documented in docs/adr/0002-sqlite-persistence-and-ledger.md.
"""
import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from functools import wraps

from .provider import Provider
from .util import new_id, now_iso

DEFAULT_DB_PATH = "./payflow.db"


def _locked(fn):
    """Serialise DB access: one sqlite3 connection is shared across threads."""
    @wraps(fn)
    def wrapper(self, *args, **kwargs):
        with self.lock:
            return fn(self, *args, **kwargs)
    return wrapper

# Ordered migrations. Append new ones; never edit an applied migration.
MIGRATIONS = [
    (1, """
    CREATE TABLE merchants (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        api_key_hash TEXT NOT NULL UNIQUE,
        status TEXT NOT NULL DEFAULT 'ACTIVE',
        created_at TEXT NOT NULL
    );
    CREATE TABLE providers (
        code TEXT PRIMARY KEY,
        id TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        priority INTEGER NOT NULL,
        enabled INTEGER NOT NULL DEFAULT 1,
        outage INTEGER NOT NULL DEFAULT 0,
        behaviour TEXT NOT NULL DEFAULT 'success',
        latency_ms INTEGER NOT NULL DEFAULT 0,
        timeout_ms INTEGER NOT NULL DEFAULT 300
    );
    CREATE TABLE payments (
        id TEXT PRIMARY KEY,
        merchant_id TEXT NOT NULL REFERENCES merchants(id),
        amount INTEGER NOT NULL CHECK (amount > 0),
        currency TEXT NOT NULL,
        merchant_reference TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL,
        provider_code TEXT,
        provider_reference TEXT,
        fallback_used INTEGER NOT NULL DEFAULT 0,
        replay_count INTEGER NOT NULL DEFAULT 0,
        resolved_from_unknown INTEGER NOT NULL DEFAULT 0,
        idempotency_key TEXT NOT NULL,
        payload_fingerprint TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        UNIQUE (merchant_id, idempotency_key)
    );
    CREATE TABLE payment_attempts (
        seq INTEGER PRIMARY KEY AUTOINCREMENT,
        id TEXT NOT NULL UNIQUE,
        payment_id TEXT NOT NULL REFERENCES payments(id),
        provider_code TEXT NOT NULL,
        status TEXT NOT NULL,
        provider_reference TEXT,
        error TEXT,
        started_at TEXT NOT NULL,
        finished_at TEXT
    );
    CREATE TABLE payment_history (
        seq INTEGER PRIMARY KEY AUTOINCREMENT,
        id TEXT NOT NULL UNIQUE,
        payment_id TEXT NOT NULL REFERENCES payments(id),
        from_status TEXT,
        to_status TEXT NOT NULL,
        reason TEXT,
        created_at TEXT NOT NULL
    );
    CREATE TABLE chaos_faults (
        id TEXT PRIMARY KEY,
        target TEXT NOT NULL,
        fault_type TEXT NOT NULL,
        parameters_json TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL
    );
    CREATE TABLE mission_awards (
        merchant_id TEXT NOT NULL REFERENCES merchants(id),
        mission_id TEXT NOT NULL,
        xp INTEGER NOT NULL,
        awarded_at TEXT NOT NULL,
        PRIMARY KEY (merchant_id, mission_id)
    );
    CREATE INDEX idx_payments_merchant ON payments(merchant_id, created_at);
    CREATE INDEX idx_attempts_payment ON payment_attempts(payment_id, seq);
    CREATE INDEX idx_history_payment ON payment_history(payment_id, seq);
    """),
    (2, """
    CREATE TABLE ledger_accounts (
        id TEXT PRIMARY KEY,
        account_type TEXT NOT NULL,
        merchant_id TEXT REFERENCES merchants(id),
        provider_code TEXT,
        created_at TEXT NOT NULL
    );
    CREATE TABLE ledger_transactions (
        id TEXT PRIMARY KEY,
        payment_id TEXT NOT NULL REFERENCES payments(id),
        merchant_id TEXT NOT NULL REFERENCES merchants(id),
        transaction_type TEXT NOT NULL,
        currency TEXT NOT NULL,
        amount_minor INTEGER NOT NULL CHECK (amount_minor > 0),
        created_at TEXT NOT NULL,
        UNIQUE (payment_id, transaction_type)
    );
    CREATE TABLE ledger_entries (
        seq INTEGER PRIMARY KEY AUTOINCREMENT,
        id TEXT NOT NULL UNIQUE,
        transaction_id TEXT NOT NULL REFERENCES ledger_transactions(id),
        account_id TEXT NOT NULL REFERENCES ledger_accounts(id),
        direction TEXT NOT NULL CHECK (direction IN ('DEBIT', 'CREDIT')),
        amount_minor INTEGER NOT NULL CHECK (amount_minor > 0),
        currency TEXT NOT NULL,
        created_at TEXT NOT NULL
    );
    CREATE INDEX idx_ledger_txn_merchant ON ledger_transactions(merchant_id, created_at);
    CREATE INDEX idx_ledger_entries_txn ON ledger_entries(transaction_id, seq);
    CREATE INDEX idx_ledger_entries_account ON ledger_entries(account_id, currency);
    """),
]

SEED_PROVIDERS = [
    ("MOCK_PROVIDER_A", "Mock Provider A", 1),
    ("MOCK_PROVIDER_B", "Mock Provider B", 2),
]


def _payment_dict(row):
    return {
        "id": row["id"], "merchantId": row["merchant_id"],
        "amount": row["amount"], "currency": row["currency"],
        "merchantReference": row["merchant_reference"],
        "description": row["description"], "status": row["status"],
        "providerCode": row["provider_code"],
        "providerReference": row["provider_reference"],
        "fallbackUsed": bool(row["fallback_used"]),
        "replayCount": row["replay_count"],
        "resolvedFromUnknown": bool(row["resolved_from_unknown"]),
        "createdAt": row["created_at"], "updatedAt": row["updated_at"],
    }


class Store:
    """SQLite-backed store. db_path=None -> $PAYFLOW_DB_PATH or :memory:.

    The CLI (app/__main__.py) passes ./payflow.db by default so a normal
    run is durable; tests pass :memory: or a temp file explicitly.
    """

    def __init__(self, db_path=None):
        self.db_path = db_path or os.environ.get("PAYFLOW_DB_PATH") or ":memory:"
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False,
                                    isolation_level=None)  # autocommit
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        if self.db_path != ":memory:":
            self.conn.execute("PRAGMA journal_mode = WAL")
        self._migrate()
        self._seed_providers()

    def close(self):
        with self.lock:
            self.conn.close()

    @contextmanager
    def transaction(self):
        """BEGIN IMMEDIATE ... COMMIT/ROLLBACK. No-op if already inside one."""
        with self.lock:
            if self.conn.in_transaction:
                yield
                return
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                yield
            except BaseException:
                self.conn.execute("ROLLBACK")
                raise
            else:
                self.conn.execute("COMMIT")

    def _migrate(self):
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations "
            "(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
        applied = {r[0] for r in self.conn.execute("SELECT version FROM schema_migrations")}
        for version, sql in MIGRATIONS:
            if version in applied:
                continue
            with self.transaction():
                # executescript() would implicitly commit; run statements
                # individually so the migration stays atomic.
                for statement in sql.split(";"):
                    if statement.strip():
                        self.conn.execute(statement)
                self.conn.execute(
                    "INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                    (version, now_iso()))

    def _seed_providers(self):
        # INSERT OR IGNORE: seed once, never reset user-modified config.
        for code, name, priority in SEED_PROVIDERS:
            self.conn.execute(
                "INSERT OR IGNORE INTO providers(code, id, name, priority) VALUES (?, ?, ?, ?)",
                (code, new_id(), name, priority))

    # -- merchants ---------------------------------------------------------
    def insert_merchant(self, merchant):
        with self.lock:
            self.conn.execute(
                "INSERT INTO merchants(id, name, api_key_hash, status, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (merchant["id"], merchant["name"], merchant["api_key_hash"],
                 merchant["status"], merchant["created_at"]))

    def merchant_by_key_hash(self, key_hash):
        with self.lock:
            row = self.conn.execute(
                "SELECT * FROM merchants WHERE api_key_hash = ?", (key_hash,)).fetchone()
            return dict(row) if row else None

    @property
    def merchants(self):
        with self.lock:
            return {r["id"]: dict(r) for r in self.conn.execute("SELECT * FROM merchants")}

    # -- providers ---------------------------------------------------------
    @property
    @_locked
    def providers(self):
        result = {}
        for r in self.conn.execute("SELECT * FROM providers ORDER BY priority"):
            result[r["code"]] = Provider(
                code=r["code"], name=r["name"], priority=r["priority"], id=r["id"],
                enabled=bool(r["enabled"]), outage=bool(r["outage"]),
                behaviour=r["behaviour"], latency_ms=r["latency_ms"],
                timeout_ms=r["timeout_ms"])
        return result

    def save_provider(self, provider):
        with self.lock:
            self.conn.execute(
                "UPDATE providers SET enabled=?, outage=?, behaviour=?, "
                "latency_ms=?, timeout_ms=? WHERE code=?",
                (int(provider.enabled), int(provider.outage), provider.behaviour,
                 provider.latency_ms, provider.timeout_ms, provider.code))

    # -- payments ----------------------------------------------------------
    def insert_payment(self, payment, idempotency_key, fingerprint):
        """Raises sqlite3.IntegrityError if (merchant, key) already exists."""
        with self.lock:
            self.conn.execute(
                "INSERT INTO payments(id, merchant_id, amount, currency, "
                "merchant_reference, description, status, provider_code, "
                "provider_reference, fallback_used, replay_count, "
                "resolved_from_unknown, idempotency_key, payload_fingerprint, "
                "created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (payment["id"], payment["merchantId"], payment["amount"],
                 payment["currency"], payment["merchantReference"],
                 payment["description"], payment["status"], payment["providerCode"],
                 payment["providerReference"], int(payment["fallbackUsed"]),
                 payment["replayCount"], int(payment["resolvedFromUnknown"]),
                 idempotency_key, fingerprint, payment["createdAt"],
                 payment["updatedAt"]))

    @_locked
    def payment_by_idempotency(self, merchant_id, idempotency_key):
        row = self.conn.execute(
            "SELECT * FROM payments WHERE merchant_id=? AND idempotency_key=?",
            (merchant_id, idempotency_key)).fetchone()
        if not row:
            return None, None
        return _payment_dict(row), row["payload_fingerprint"]

    @_locked
    def get_payment_row(self, payment_id):
        row = self.conn.execute(
            "SELECT * FROM payments WHERE id=?", (payment_id,)).fetchone()
        return _payment_dict(row) if row else None

    def update_payment(self, payment):
        with self.lock:
            self.conn.execute(
                "UPDATE payments SET status=?, provider_code=?, provider_reference=?, "
                "fallback_used=?, replay_count=?, resolved_from_unknown=?, updated_at=? "
                "WHERE id=?",
                (payment["status"], payment["providerCode"],
                 payment["providerReference"], int(payment["fallbackUsed"]),
                 payment["replayCount"], int(payment["resolvedFromUnknown"]),
                 payment["updatedAt"], payment["id"]))

    @_locked
    def list_payments(self, merchant_id, status=None):
        sql = "SELECT * FROM payments WHERE merchant_id=?"
        params = [merchant_id]
        if status:
            sql += " AND status=?"
            params.append(status)
        sql += " ORDER BY created_at, rowid"
        return [_payment_dict(r) for r in self.conn.execute(sql, params)]

    @property
    @_locked
    def payments(self):
        return {r["id"]: _payment_dict(r)
                for r in self.conn.execute("SELECT * FROM payments")}

    # -- attempts & history --------------------------------------------------
    def insert_attempt(self, attempt):
        with self.lock:
            self.conn.execute(
                "INSERT INTO payment_attempts(id, payment_id, provider_code, status, "
                "provider_reference, error, started_at, finished_at) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (attempt["id"], attempt["paymentId"], attempt["providerCode"],
                 attempt["status"], attempt["providerReference"], attempt["error"],
                 attempt["startedAt"], attempt["finishedAt"]))

    def update_attempt(self, attempt):
        with self.lock:
            self.conn.execute(
                "UPDATE payment_attempts SET status=?, provider_reference=?, "
                "error=?, finished_at=? WHERE id=?",
                (attempt["status"], attempt["providerReference"], attempt["error"],
                 attempt["finishedAt"], attempt["id"]))

    @_locked
    def attempts_for(self, payment_id):
        return [{"id": r["id"], "paymentId": r["payment_id"],
                 "providerCode": r["provider_code"], "status": r["status"],
                 "providerReference": r["provider_reference"], "error": r["error"],
                 "startedAt": r["started_at"], "finishedAt": r["finished_at"]}
                for r in self.conn.execute(
                    "SELECT * FROM payment_attempts WHERE payment_id=? ORDER BY seq",
                    (payment_id,))]

    @property
    @_locked
    def attempts(self):
        return [{"id": r["id"], "paymentId": r["payment_id"],
                 "providerCode": r["provider_code"], "status": r["status"],
                 "providerReference": r["provider_reference"], "error": r["error"],
                 "startedAt": r["started_at"], "finishedAt": r["finished_at"]}
                for r in self.conn.execute(
                    "SELECT * FROM payment_attempts ORDER BY seq")]

    def insert_history(self, entry):
        with self.lock:
            self.conn.execute(
                "INSERT INTO payment_history(id, payment_id, from_status, to_status, "
                "reason, created_at) VALUES (?,?,?,?,?,?)",
                (entry["id"], entry["paymentId"], entry["fromStatus"],
                 entry["toStatus"], entry["reason"], entry["createdAt"]))

    @_locked
    def history_for(self, payment_id):
        return [{"id": r["id"], "paymentId": r["payment_id"],
                 "fromStatus": r["from_status"], "toStatus": r["to_status"],
                 "reason": r["reason"], "createdAt": r["created_at"]}
                for r in self.conn.execute(
                    "SELECT * FROM payment_history WHERE payment_id=? ORDER BY seq",
                    (payment_id,))]

    # -- chaos faults --------------------------------------------------------
    def insert_fault(self, fault):
        with self.lock:
            self.conn.execute(
                "INSERT INTO chaos_faults(id, target, fault_type, parameters_json, "
                "created_at) VALUES (?,?,?,?,?)",
                (fault["id"], fault["target"], fault["faultType"],
                 json.dumps(fault["parameters"]), fault["createdAt"]))

    @property
    @_locked
    def faults(self):
        return [{"id": r["id"], "target": r["target"], "faultType": r["fault_type"],
                 "parameters": json.loads(r["parameters_json"]),
                 "createdAt": r["created_at"]}
                for r in self.conn.execute(
                    "SELECT * FROM chaos_faults ORDER BY created_at, rowid")]

    def clear_faults(self):
        with self.lock:
            cursor = self.conn.execute("DELETE FROM chaos_faults")
            return cursor.rowcount

    # -- mission awards --------------------------------------------------------
    @_locked
    def awarded_missions(self, merchant_id):
        return {r[0] for r in self.conn.execute(
            "SELECT mission_id FROM mission_awards WHERE merchant_id=?", (merchant_id,))}

    def award_mission(self, merchant_id, mission_id, xp):
        with self.lock:
            self.conn.execute(
                "INSERT OR IGNORE INTO mission_awards(merchant_id, mission_id, xp, "
                "awarded_at) VALUES (?,?,?,?)",
                (merchant_id, mission_id, xp, now_iso()))
