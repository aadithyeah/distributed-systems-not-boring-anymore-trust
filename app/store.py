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

from .cache import TTLCache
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
    (3, """
    ALTER TABLE providers ADD COLUMN retry_max_attempts INTEGER NOT NULL DEFAULT 3;
    ALTER TABLE providers ADD COLUMN retry_backoff_ms INTEGER NOT NULL DEFAULT 10;
    ALTER TABLE providers ADD COLUMN transient_failures INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE providers ADD COLUMN breaker_failure_threshold INTEGER NOT NULL DEFAULT 3;
    ALTER TABLE providers ADD COLUMN breaker_reset_timeout_ms INTEGER NOT NULL DEFAULT 30000;
    ALTER TABLE providers ADD COLUMN breaker_state TEXT NOT NULL DEFAULT 'CLOSED';
    ALTER TABLE providers ADD COLUMN breaker_failure_count INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE providers ADD COLUMN breaker_opened_at_ms INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE payments ADD COLUMN correlation_id TEXT;
    CREATE TABLE outbox_events (
        seq INTEGER PRIMARY KEY AUTOINCREMENT,
        id TEXT NOT NULL UNIQUE,
        topic TEXT NOT NULL,
        event_type TEXT NOT NULL,
        aggregate_type TEXT NOT NULL,
        aggregate_id TEXT NOT NULL,
        merchant_id TEXT NOT NULL REFERENCES merchants(id),
        payload_json TEXT NOT NULL,
        correlation_id TEXT,
        status TEXT NOT NULL DEFAULT 'PENDING',
        created_at TEXT NOT NULL,
        published_at TEXT
    );
    CREATE TABLE consumer_deliveries (
        id TEXT PRIMARY KEY,
        consumer_name TEXT NOT NULL,
        event_id TEXT NOT NULL REFERENCES outbox_events(id),
        topic TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'PENDING',
        attempts INTEGER NOT NULL DEFAULT 0,
        last_error TEXT,
        correlation_id TEXT,
        created_at TEXT NOT NULL,
        processed_at TEXT,
        UNIQUE (consumer_name, event_id)
    );
    CREATE TABLE processed_events (
        consumer_name TEXT NOT NULL,
        event_id TEXT NOT NULL,
        correlation_id TEXT,
        processed_at TEXT NOT NULL,
        PRIMARY KEY (consumer_name, event_id)
    );
    CREATE TABLE consumer_controls (
        consumer_name TEXT PRIMARY KEY,
        fail_mode TEXT NOT NULL DEFAULT 'none'
    );
    CREATE TABLE system_controls (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    );
    CREATE TABLE notifications (
        id TEXT PRIMARY KEY,
        event_id TEXT NOT NULL UNIQUE,
        merchant_id TEXT NOT NULL,
        message TEXT NOT NULL,
        correlation_id TEXT,
        created_at TEXT NOT NULL
    );
    CREATE TABLE analytics_counters (
        metric TEXT PRIMARY KEY,
        count INTEGER NOT NULL DEFAULT 0
    );
    CREATE INDEX idx_outbox_status ON outbox_events(status, seq);
    CREATE INDEX idx_outbox_merchant ON outbox_events(merchant_id, seq);
    CREATE INDEX idx_deliveries_status ON consumer_deliveries(status, consumer_name);
    """),
    (4, """
    ALTER TABLE payment_attempts ADD COLUMN latency_ms INTEGER;
    CREATE TABLE experiments (
        id TEXT PRIMARY KEY,
        merchant_id TEXT NOT NULL REFERENCES merchants(id),
        name TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'CREATED',
        random_seed INTEGER NOT NULL,
        config_json TEXT NOT NULL,
        baseline_json TEXT,
        last_replay_json TEXT,
        run_number INTEGER NOT NULL DEFAULT 1,
        traffic_generated INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        started_at TEXT,
        stopped_at TEXT
    );
    CREATE TABLE experiment_events (
        seq INTEGER PRIMARY KEY AUTOINCREMENT,
        id TEXT NOT NULL UNIQUE,
        experiment_id TEXT NOT NULL REFERENCES experiments(id),
        event_type TEXT NOT NULL,
        details_json TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL
    );
    CREATE TABLE experiment_faults (
        seq INTEGER PRIMARY KEY AUTOINCREMENT,
        id TEXT NOT NULL UNIQUE,
        experiment_id TEXT NOT NULL REFERENCES experiments(id),
        run_number INTEGER NOT NULL,
        target TEXT NOT NULL,
        fault_type TEXT NOT NULL,
        parameters_json TEXT NOT NULL DEFAULT '{}',
        injected_at_traffic_index INTEGER NOT NULL DEFAULT 0,
        active INTEGER NOT NULL DEFAULT 1,
        expires_at REAL,
        created_at TEXT NOT NULL,
        cleared_at TEXT
    );
    CREATE TABLE experiment_payments (
        experiment_id TEXT NOT NULL REFERENCES experiments(id),
        payment_id TEXT NOT NULL UNIQUE REFERENCES payments(id),
        run_number INTEGER NOT NULL,
        seq_index INTEGER NOT NULL,
        PRIMARY KEY (experiment_id, run_number, seq_index)
    );
    CREATE INDEX idx_experiments_merchant ON experiments(merchant_id, created_at);
    CREATE INDEX idx_experiment_events_exp ON experiment_events(experiment_id, seq);
    CREATE INDEX idx_experiment_faults_exp ON experiment_faults(experiment_id, run_number, seq);
    CREATE INDEX idx_experiment_payments_exp ON experiment_payments(experiment_id, run_number, seq_index);
    """),
    (5, """
    CREATE TABLE mission_starts (
        merchant_id TEXT NOT NULL REFERENCES merchants(id),
        mission_id TEXT NOT NULL,
        started_at TEXT NOT NULL,
        PRIMARY KEY (merchant_id, mission_id)
    );
    CREATE TABLE mission_submissions (
        seq INTEGER PRIMARY KEY AUTOINCREMENT,
        id TEXT NOT NULL UNIQUE,
        merchant_id TEXT NOT NULL REFERENCES merchants(id),
        mission_id TEXT NOT NULL,
        proved INTEGER NOT NULL,
        xp_awarded INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL
    );
    CREATE TABLE achievement_awards (
        merchant_id TEXT NOT NULL REFERENCES merchants(id),
        achievement_id TEXT NOT NULL,
        awarded_at TEXT NOT NULL,
        PRIMARY KEY (merchant_id, achievement_id)
    );
    CREATE TABLE player_activity (
        merchant_id TEXT NOT NULL REFERENCES merchants(id),
        day TEXT NOT NULL,
        PRIMARY KEY (merchant_id, day)
    );
    CREATE TABLE academy_evidence (
        merchant_id TEXT NOT NULL REFERENCES merchants(id),
        evidence_type TEXT NOT NULL,
        ref_id TEXT NOT NULL,
        created_at TEXT NOT NULL,
        PRIMARY KEY (merchant_id, evidence_type, ref_id)
    );
    CREATE INDEX idx_submissions_merchant ON mission_submissions(merchant_id, seq);
    CREATE INDEX idx_evidence_merchant ON academy_evidence(merchant_id, evidence_type);
    """),
    (6, """
    CREATE TABLE recon_imports (
        id TEXT PRIMARY KEY,
        merchant_id TEXT NOT NULL REFERENCES merchants(id),
        provider_code TEXT NOT NULL,
        report_hash TEXT NOT NULL,
        row_count INTEGER NOT NULL,
        source TEXT NOT NULL DEFAULT 'upload',
        created_at TEXT NOT NULL,
        UNIQUE (merchant_id, report_hash)
    );
    CREATE TABLE recon_import_rows (
        seq INTEGER PRIMARY KEY AUTOINCREMENT,
        id TEXT NOT NULL UNIQUE,
        import_id TEXT NOT NULL REFERENCES recon_imports(id),
        provider_reference TEXT,
        payment_id TEXT,
        amount_minor INTEGER NOT NULL CHECK (amount_minor > 0),
        currency TEXT NOT NULL,
        status TEXT NOT NULL
    );
    CREATE TABLE recon_runs (
        id TEXT PRIMARY KEY,
        merchant_id TEXT NOT NULL REFERENCES merchants(id),
        import_id TEXT NOT NULL REFERENCES recon_imports(id),
        provider_code TEXT NOT NULL,
        run_fingerprint TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'COMPLETED',
        summary_json TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL,
        applied_at TEXT,
        UNIQUE (merchant_id, run_fingerprint)
    );
    CREATE TABLE recon_discrepancies (
        seq INTEGER PRIMARY KEY AUTOINCREMENT,
        id TEXT NOT NULL UNIQUE,
        run_id TEXT NOT NULL REFERENCES recon_runs(id),
        merchant_id TEXT NOT NULL REFERENCES merchants(id),
        payment_id TEXT REFERENCES payments(id) ON DELETE SET NULL,
        provider_reference TEXT,
        discrepancy_type TEXT NOT NULL,
        provider_amount_minor INTEGER,
        internal_amount_minor INTEGER,
        provider_currency TEXT,
        internal_currency TEXT,
        provider_status TEXT,
        internal_status TEXT,
        proposed_resolution TEXT,
        resolved_at TEXT,
        created_at TEXT NOT NULL
    );
    CREATE TABLE settlements (
        id TEXT PRIMARY KEY,
        merchant_id TEXT NOT NULL REFERENCES merchants(id),
        currency TEXT NOT NULL,
        amount_minor INTEGER NOT NULL CHECK (amount_minor > 0),
        idempotency_key TEXT NOT NULL,
        payload_fingerprint TEXT NOT NULL,
        ledger_transaction_id TEXT,
        created_at TEXT NOT NULL,
        UNIQUE (merchant_id, idempotency_key)
    );
    CREATE TABLE mentor_hint_levels (
        merchant_id TEXT NOT NULL REFERENCES merchants(id),
        mission_id TEXT NOT NULL,
        level INTEGER NOT NULL DEFAULT 0,
        updated_at TEXT NOT NULL,
        PRIMARY KEY (merchant_id, mission_id)
    );
    CREATE TABLE ledger_transactions_v6 (
        id TEXT PRIMARY KEY,
        payment_id TEXT REFERENCES payments(id),
        merchant_id TEXT NOT NULL REFERENCES merchants(id),
        transaction_type TEXT NOT NULL,
        currency TEXT NOT NULL,
        amount_minor INTEGER NOT NULL CHECK (amount_minor > 0),
        created_at TEXT NOT NULL,
        settlement_id TEXT UNIQUE,
        UNIQUE (payment_id, transaction_type)
    );
    INSERT INTO ledger_transactions_v6(id, payment_id, merchant_id,
        transaction_type, currency, amount_minor, created_at, settlement_id)
        SELECT id, payment_id, merchant_id, transaction_type, currency,
        amount_minor, created_at, NULL FROM ledger_transactions;
    DROP TABLE ledger_transactions;
    ALTER TABLE ledger_transactions_v6 RENAME TO ledger_transactions;
    CREATE INDEX idx_ledger_txn_merchant ON ledger_transactions(merchant_id, created_at);
    CREATE INDEX idx_recon_imports_merchant ON recon_imports(merchant_id, created_at);
    CREATE INDEX idx_recon_rows_import ON recon_import_rows(import_id, seq);
    CREATE INDEX idx_recon_runs_merchant ON recon_runs(merchant_id, created_at);
    CREATE INDEX idx_recon_disc_run ON recon_discrepancies(run_id, seq);
    CREATE INDEX idx_settlements_merchant ON settlements(merchant_id, created_at);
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
        "correlationId": row["correlation_id"] if "correlation_id" in row.keys() else None,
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
        self.cache = TTLCache()
        self._dispatcher = None
        self._migrate()
        self._seed_providers()
        row = self.conn.execute(
            "SELECT value FROM system_controls WHERE key='cache_outage'").fetchone()
        self.cache.outage = bool(row) and row[0] == "1"
        self._recover_stuck_payments()

    def _recover_stuck_payments(self):
        """Crash recovery: a payment left CREATED/PROCESSING by a
        dead process is ambiguous — the provider may have taken the
        money. Park it in UNKNOWN (never FAILED, never retried) with
        history + outbox event, so it can be resolved explicitly.
        Single-process lab: run one server per DB file."""
        stuck = self.conn.execute(
            "SELECT id, merchant_id, status, amount, currency, "
            "correlation_id FROM payments "
            "WHERE status IN ('CREATED','PROCESSING')").fetchall()
        if not stuck:
            return
        from . import events as events_ctx
        with self.transaction():
            for row in stuck:
                self.conn.execute(
                    "UPDATE payments SET status='UNKNOWN', updated_at=? "
                    "WHERE id=?", (now_iso(), row["id"]))
                self.conn.execute(
                    "INSERT INTO payment_history(id, payment_id, "
                    "from_status, to_status, reason, created_at) "
                    "VALUES (?,?,?,?,?,?)",
                    (new_id(), row["id"], row["status"], "UNKNOWN",
                     "Recovered after restart: outcome ambiguous, "
                     "resolve explicitly", now_iso()))
                events_ctx.emit(
                    self, "payment.unknown", row["id"],
                    row["merchant_id"], row["correlation_id"],
                    {"paymentId": row["id"], "status": "UNKNOWN",
                     "amount": row["amount"],
                     "currency": row["currency"],
                     "reason": "restart_recovery"})

    def close(self):
        if self._dispatcher:
            self._dispatcher.stop()
        with self.lock:
            self.conn.close()

    def start_background_dispatcher(self, interval_seconds=1.0):
        from .events import BackgroundDispatcher
        self._dispatcher = BackgroundDispatcher(self, interval_seconds).start()
        return self._dispatcher

    def set_cache_outage(self, outage):
        with self.lock, self.transaction():
            self.conn.execute(
                "INSERT INTO system_controls(key, value) VALUES ('cache_outage', ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                ("1" if outage else "0",))
        self.cache.outage = outage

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
            # Migration 6 rebuilds ledger_transactions (nullable
            # payment_id for settlements); FK enforcement must be off
            # while the parent table is swapped, then verified after.
            self.conn.execute("PRAGMA foreign_keys = OFF")
            try:
                self._apply_migration(version, sql)
            finally:
                self.conn.execute("PRAGMA foreign_keys = ON")
            violations = self.conn.execute(
                "PRAGMA foreign_key_check").fetchall()
            if violations:
                raise RuntimeError(
                    f"migration {version} left FK violations: {violations}")

    def _apply_migration(self, version, sql):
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
        # Cached by key *hash* (never the raw key); cache outage falls
        # through to the DB — graceful degradation, auth keeps working.
        cached = self.cache.get(f"merchant:{key_hash}")
        if cached is not None:
            return dict(cached)
        with self.lock:
            row = self.conn.execute(
                "SELECT * FROM merchants WHERE api_key_hash = ?", (key_hash,)).fetchone()
            merchant = dict(row) if row else None
        if merchant:
            self.cache.set(f"merchant:{key_hash}", merchant)
        return merchant

    @property
    def merchants(self):
        with self.lock:
            return {r["id"]: dict(r) for r in self.conn.execute("SELECT * FROM merchants")}

    # -- providers ---------------------------------------------------------
    @property
    def providers(self):
        # Provider config is cached (TTL, invalidated on every save).
        # Callers get fresh Provider objects built from the cached snapshot,
        # so mutating one never corrupts the cache. Cache outage -> DB read.
        rows = self.cache.get("providers")
        if rows is None:
            with self.lock:
                rows = [dict(r) for r in self.conn.execute(
                    "SELECT * FROM providers ORDER BY priority")]
            self.cache.set("providers", rows)
        return {r["code"]: Provider(
            code=r["code"], name=r["name"], priority=r["priority"], id=r["id"],
            enabled=bool(r["enabled"]), outage=bool(r["outage"]),
            behaviour=r["behaviour"], latency_ms=r["latency_ms"],
            timeout_ms=r["timeout_ms"],
            retry_max_attempts=r["retry_max_attempts"],
            retry_backoff_ms=r["retry_backoff_ms"],
            transient_failures=r["transient_failures"],
            breaker_failure_threshold=r["breaker_failure_threshold"],
            breaker_reset_timeout_ms=r["breaker_reset_timeout_ms"],
            breaker_state=r["breaker_state"],
            breaker_failure_count=r["breaker_failure_count"],
            breaker_opened_at_ms=r["breaker_opened_at_ms"]) for r in rows}

    def save_provider(self, provider):
        with self.lock:
            self.conn.execute(
                "UPDATE providers SET enabled=?, outage=?, behaviour=?, "
                "latency_ms=?, timeout_ms=?, retry_max_attempts=?, "
                "retry_backoff_ms=?, transient_failures=?, "
                "breaker_failure_threshold=?, breaker_reset_timeout_ms=?, "
                "breaker_state=?, breaker_failure_count=?, "
                "breaker_opened_at_ms=? WHERE code=?",
                (int(provider.enabled), int(provider.outage), provider.behaviour,
                 provider.latency_ms, provider.timeout_ms,
                 provider.retry_max_attempts, provider.retry_backoff_ms,
                 provider.transient_failures,
                 provider.breaker_failure_threshold,
                 provider.breaker_reset_timeout_ms, provider.breaker_state,
                 provider.breaker_failure_count,
                 provider.breaker_opened_at_ms, provider.code))
        self.cache.invalidate("providers")

    # -- payments ----------------------------------------------------------
    def insert_payment(self, payment, idempotency_key, fingerprint):
        """Raises sqlite3.IntegrityError if (merchant, key) already exists."""
        with self.lock:
            self.conn.execute(
                "INSERT INTO payments(id, merchant_id, amount, currency, "
                "merchant_reference, description, status, provider_code, "
                "provider_reference, fallback_used, replay_count, "
                "resolved_from_unknown, idempotency_key, payload_fingerprint, "
                "created_at, updated_at, correlation_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (payment["id"], payment["merchantId"], payment["amount"],
                 payment["currency"], payment["merchantReference"],
                 payment["description"], payment["status"], payment["providerCode"],
                 payment["providerReference"], int(payment["fallbackUsed"]),
                 payment["replayCount"], int(payment["resolvedFromUnknown"]),
                 idempotency_key, fingerprint, payment["createdAt"],
                 payment["updatedAt"], payment.get("correlationId")))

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
                "provider_reference, error, started_at, finished_at, latency_ms) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (attempt["id"], attempt["paymentId"], attempt["providerCode"],
                 attempt["status"], attempt["providerReference"], attempt["error"],
                 attempt["startedAt"], attempt["finishedAt"],
                 attempt.get("latencyMs")))

    def update_attempt(self, attempt):
        with self.lock:
            self.conn.execute(
                "UPDATE payment_attempts SET status=?, provider_reference=?, "
                "error=?, finished_at=?, latency_ms=? WHERE id=?",
                (attempt["status"], attempt["providerReference"], attempt["error"],
                 attempt["finishedAt"], attempt.get("latencyMs"), attempt["id"]))

    @_locked
    def attempts_for(self, payment_id):
        return [{"id": r["id"], "paymentId": r["payment_id"],
                 "providerCode": r["provider_code"], "status": r["status"],
                 "providerReference": r["provider_reference"], "error": r["error"],
                 "startedAt": r["started_at"], "finishedAt": r["finished_at"],
                 "latencyMs": r["latency_ms"]}
                for r in self.conn.execute(
                    "SELECT * FROM payment_attempts WHERE payment_id=? ORDER BY seq",
                    (payment_id,))]

    @property
    @_locked
    def attempts(self):
        return [{"id": r["id"], "paymentId": r["payment_id"],
                 "providerCode": r["provider_code"], "status": r["status"],
                 "providerReference": r["provider_reference"], "error": r["error"],
                 "startedAt": r["started_at"], "finishedAt": r["finished_at"],
                 "latencyMs": r["latency_ms"]}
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

    # -- academy (Release 5) -------------------------------------------------
    def record_evidence(self, merchant_id, evidence_type, ref_id):
        """Persist proof of a backend-observed event (duplicate absorbed,
        breaker recovered, payment during cache outage, DLQ landing).
        Evidence survives experiment reset: XP is proved, not claimed, and
        proof must not evaporate when generated state is cleaned up."""
        if not merchant_id:
            return
        with self.lock:
            self.conn.execute(
                "INSERT OR IGNORE INTO academy_evidence(merchant_id, "
                "evidence_type, ref_id, created_at) VALUES (?,?,?,?)",
                (merchant_id, evidence_type, str(ref_id), now_iso()))

    @_locked
    def evidence_types(self, merchant_id):
        return {r[0] for r in self.conn.execute(
            "SELECT DISTINCT evidence_type FROM academy_evidence "
            "WHERE merchant_id=?", (merchant_id,))}

    def record_activity(self, merchant_id, day):
        with self.lock:
            self.conn.execute(
                "INSERT OR IGNORE INTO player_activity(merchant_id, day) "
                "VALUES (?,?)", (merchant_id, day))

    @_locked
    def activity_days(self, merchant_id):
        return [r[0] for r in self.conn.execute(
            "SELECT day FROM player_activity WHERE merchant_id=? ORDER BY day",
            (merchant_id,))]
