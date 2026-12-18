"""Phase 2 tests: SQLite persistence + double-entry ledger."""
import os
import sqlite3
import tempfile
import threading
import unittest
import uuid

from app import ledger
from app.http_server import serve
from app.store import Store
from tests.test_api import Client


class Phase2TestCase(unittest.TestCase):
    """Server on a temp-file DB so restart tests can reopen the same file."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "payflow.db")
        self.start_server()
        self.merchant = self.client.register()

    def start_server(self):
        self.store = Store(self.db_path)
        self.server = serve("127.0.0.1", 0, self.store)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.client = Client(f"http://127.0.0.1:{self.server.server_address[1]}")

    def stop_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.store.close()

    def tearDown(self):
        self.stop_server()
        self.tmp.cleanup()

    def restart(self):
        api_key = self.client.api_key
        self.stop_server()
        self.start_server()
        self.client.api_key = api_key


class TestPersistence(Phase2TestCase):
    def test_restart_durability_and_idempotent_replay(self):
        key = str(uuid.uuid4())
        _, payment, _ = self.client.pay(key=key)
        self.assertEqual(payment["status"], "SUCCEEDED")
        # Provider config change + mission XP must survive too.
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_B",
                         {"timeout_ms": 999})
        self.client.pay(key=key)  # replay -> idempotency mission proof
        _, progress, _ = self.client.call("GET", "/api/v1/missions/progress")
        self.assertEqual(progress["totalXp"], 100)

        self.restart()

        # Same API key still authenticates; payment/history/attempts intact.
        status, fetched, _ = self.client.call(
            "GET", f"/api/v1/payments/{payment['id']}")
        self.assertEqual((status, fetched["status"]), (200, "SUCCEEDED"))
        _, attempts, _ = self.client.call(
            "GET", f"/api/v1/payments/{payment['id']}/attempts")
        self.assertEqual(attempts["count"], 1)
        _, history, _ = self.client.call(
            "GET", f"/api/v1/payments/{payment['id']}/history")
        self.assertEqual([h["toStatus"] for h in history["history"]],
                         ["CREATED", "PROCESSING", "SUCCEEDED"])
        # Idempotent replay after restart returns the original, no new attempt.
        status, replay, headers = self.client.pay(key=key)
        self.assertEqual((status, replay["id"]), (200, payment["id"]))
        self.assertEqual(headers.get("Idempotent-Replay"), "true")
        _, attempts, _ = self.client.call(
            "GET", f"/api/v1/payments/{payment['id']}/attempts")
        self.assertEqual(attempts["count"], 1)
        # Provider config was not reset by reseeding; XP award persisted.
        _, providers, _ = self.client.call("GET", "/api/v1/providers")
        provider_b = [p for p in providers["providers"]
                      if p["code"] == "MOCK_PROVIDER_B"][0]
        self.assertEqual(provider_b["timeoutMs"], 999)
        _, progress, _ = self.client.call("GET", "/api/v1/missions/progress")
        self.assertEqual(progress["totalXp"], 100)
        # Ledger balance survived as well.
        _, balance, _ = self.client.call("GET", "/api/v1/ledger/balance")
        self.assertEqual(balance["balances"],
                         [{"currency": "INR", "payableMinor": 4999}])

    def test_db_unique_constraint_enforces_idempotency(self):
        _, payment, _ = self.client.pay(key="dup-key")
        row = self.store.conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='payments'"
        ).fetchone()[0]
        self.assertIn("UNIQUE (merchant_id, idempotency_key)", row)
        # Direct duplicate insert (bypassing the app lock) is rejected by DB.
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.insert_payment(
                {**payment, "id": str(uuid.uuid4())}, "dup-key", "whatever")

    def test_migrations_recorded_and_wal(self):
        versions = [r[0] for r in self.store.conn.execute(
            "SELECT version FROM schema_migrations ORDER BY version")]
        self.assertEqual(versions, [1, 2, 3, 4, 5, 6])  # +Release 6 migration
        mode = self.store.conn.execute("PRAGMA journal_mode").fetchone()[0]
        self.assertEqual(mode.lower(), "wal")
        fk = self.store.conn.execute("PRAGMA foreign_keys").fetchone()[0]
        self.assertEqual(fk, 1)


class TestLedger(Phase2TestCase):
    def ledger_txns(self):
        _, body, _ = self.client.call("GET", "/api/v1/ledger/transactions")
        return body

    def test_success_posts_balanced_settlement(self):
        _, payment, _ = self.client.pay(amount=4999)
        body = self.ledger_txns()
        self.assertEqual(body["count"], 1)
        txn = body["transactions"][0]
        self.assertEqual(txn["paymentId"], payment["id"])
        self.assertEqual(txn["type"], "PAYMENT_SETTLEMENT")
        entries = {(e["accountId"], e["direction"]): e["amountMinor"]
                   for e in txn["entries"]}
        self.assertEqual(entries[("provider_clearing:MOCK_PROVIDER_A", "DEBIT")], 4999)
        payable = f"merchant_payable:{self.merchant['id']}"
        self.assertEqual(entries[(payable, "CREDIT")], 4999)
        self.assertEqual(body["trialBalance"],
                         [{"currency": "INR", "debitMinor": 4999,
                           "creditMinor": 4999, "balanced": True,
                           "differenceMinor": 0}])
        _, accounts, _ = self.client.call("GET", "/api/v1/ledger/accounts")
        self.assertEqual({a["id"] for a in accounts["accounts"]},
                         {"provider_clearing:MOCK_PROVIDER_A", payable})

    def test_no_posting_on_failure_or_unknown(self):
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"behaviour": "failure"})
        _, failed, _ = self.client.pay(reference="will-fail")
        self.assertEqual(failed["status"], "FAILED")
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"behaviour": "timeout"})
        _, unknown, _ = self.client.pay(reference="will-timeout")
        self.assertEqual(unknown["status"], "UNKNOWN")
        self.assertEqual(self.ledger_txns()["count"], 0)
        # Resolve UNKNOWN -> FAILED still posts nothing.
        self.client.call("POST", f"/api/v1/payments/{unknown['id']}/resolve",
                         {"outcome": "FAILED"})
        self.assertEqual(self.ledger_txns()["count"], 0)

    def test_resolve_to_succeeded_posts_exactly_once(self):
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"behaviour": "timeout"})
        _, payment, _ = self.client.pay(amount=1200)
        self.assertEqual(self.ledger_txns()["count"], 0)
        self.client.call("POST", f"/api/v1/payments/{payment['id']}/resolve",
                         {"outcome": "SUCCEEDED"})
        body = self.ledger_txns()
        self.assertEqual(body["count"], 1)
        self.assertEqual(body["transactions"][0]["amountMinor"], 1200)
        # Double-post attempt is idempotent: returns original, writes nothing.
        stored = self.store.get_payment_row(payment["id"])
        txn, created = ledger.post_payment_success(self.store, stored)
        self.assertFalse(created)
        self.assertEqual(txn["id"], body["transactions"][0]["id"])
        self.assertEqual(self.ledger_txns()["count"], 1)

    def test_unbalanced_posting_rejected(self):
        _, payment, _ = self.client.pay()
        stored = self.store.get_payment_row(payment["id"])
        with self.assertRaises(ledger.UnbalancedTransaction):
            ledger.post_transaction(self.store, stored, "BOGUS", [
                ("provider_clearing:MOCK_PROVIDER_A", "DEBIT", 100, "INR"),
                (f"merchant_payable:{self.merchant['id']}", "CREDIT", 99, "INR"),
            ])
        with self.assertRaises(ledger.UnbalancedTransaction):
            ledger.validate_balanced([("a", "DEBIT", 0, "INR"),
                                      ("b", "CREDIT", 0, "INR")])
        self.assertEqual(self.ledger_txns()["count"], 1)  # only the settlement

    def test_balance_math_multiple_payments_and_currencies(self):
        self.client.pay(amount=4999, reference="a")
        self.client.pay(amount=1, reference="b")
        status, _, _ = self.client.call(
            "POST", "/api/v1/payments",
            {"amount": 2500, "currency": "USD", "merchantReference": "c",
             "description": "usd"},
            {"Idempotency-Key": str(uuid.uuid4())})
        self.assertEqual(status, 201)
        _, balance, _ = self.client.call("GET", "/api/v1/ledger/balance")
        self.assertEqual(balance["balances"], [
            {"currency": "INR", "payableMinor": 5000},
            {"currency": "USD", "payableMinor": 2500}])
        self.assertTrue(all(t["balanced"] and t["differenceMinor"] == 0
                            for t in balance["trialBalance"]))

    def test_merchant_isolation(self):
        self.client.pay(amount=4999)
        other = Client(self.client.base)
        other.register()
        _, balance, _ = other.call("GET", "/api/v1/ledger/balance")
        self.assertEqual(balance["balances"], [])
        _, txns, _ = other.call("GET", "/api/v1/ledger/transactions")
        self.assertEqual(txns["count"], 0)
        _, accounts, _ = other.call("GET", "/api/v1/ledger/accounts")
        self.assertEqual(accounts["count"], 0)
        # And ledger endpoints require auth like everything else.
        status, _, _ = other.call("GET", "/api/v1/ledger/balance", auth=False)
        self.assertEqual(status, 401)

    def test_no_secrets_in_ledger_or_payment_responses(self):
        _, payment, _ = self.client.pay()
        for path in ("/api/v1/ledger/balance", "/api/v1/ledger/transactions",
                     "/api/v1/ledger/accounts", "/api/v1/payments"):
            _, body, _ = self.client.call("GET", path)
            text = str(body)
            self.assertNotIn(self.client.api_key, text)
            self.assertNotIn("api_key_hash", text)
            self.assertNotIn("apiKey", text)


if __name__ == "__main__":
    unittest.main()
