import json
import threading
import unittest
import urllib.error
import urllib.request
import uuid

from app.errors import InvalidTransition
from app.http_server import serve
from app.payment import transition
from app.store import Store


class Client:
    def __init__(self, base):
        self.base, self.api_key = base, None

    def call(self, method, path, body=None, headers=None, auth=True):
        req = urllib.request.Request(self.base + path, method=method)
        req.add_header("Content-Type", "application/json")
        if auth and self.api_key:
            req.add_header("Authorization", "Bearer " + self.api_key)
        for key, value in (headers or {}).items():
            req.add_header(key, value)
        data = json.dumps(body).encode() if body is not None else None
        try:
            with urllib.request.urlopen(req, data=data, timeout=10) as resp:
                return resp.status, json.loads(resp.read() or b"{}"), resp.headers
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read() or b"{}"), exc.headers

    def register(self):
        status, body, _ = self.call("POST", "/api/v1/merchants",
                                    {"name": "Test Merchant"}, auth=False)
        assert status == 201, body
        self.api_key = body["apiKey"]
        return body

    def pay(self, key=None, amount=4999, reference="order-1"):
        return self.call("POST", "/api/v1/payments",
                         {"amount": amount, "currency": "INR",
                          "merchantReference": reference, "description": "test"},
                         {"Idempotency-Key": key or str(uuid.uuid4())})


class ApiTestCase(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")
        self.server = serve("127.0.0.1", 0, self.store)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.client = Client(f"http://127.0.0.1:{self.server.server_address[1]}")
        self.merchant = self.client.register()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.store.close()


class TestMerchantAndAuth(ApiTestCase):
    def test_registration_returns_key_once_and_stores_only_hash(self):
        self.assertTrue(self.merchant["apiKey"].startswith("pf_live_"))
        stored = self.store.merchants[self.merchant["id"]]
        self.assertNotIn(self.merchant["apiKey"], json.dumps(stored))
        self.assertEqual(len(stored["api_key_hash"]), 64)

    def test_unauthorized_rejected(self):
        status, body, headers = self.client.call("GET", "/api/v1/payments", auth=False)
        self.assertEqual(status, 401)
        self.assertEqual(body["error"]["code"], "UNAUTHORIZED")
        self.assertTrue(headers.get("X-Correlation-Id"))
        self.client.api_key = "pf_live_wrong"
        self.assertEqual(self.client.call("GET", "/api/v1/payments")[0], 401)

    def test_validation_errors(self):
        status, body, _ = self.client.pay(amount=-5)
        self.assertEqual((status, body["error"]["code"]), (400, "VALIDATION_ERROR"))
        status, _, _ = self.client.call("POST", "/api/v1/payments",
                                        {"amount": 100, "currency": "INR",
                                         "merchantReference": "x"})
        self.assertEqual(status, 400)  # missing Idempotency-Key


class TestPayments(ApiTestCase):
    def test_success_lifecycle_attempts_and_history(self):
        status, payment, _ = self.client.pay()
        self.assertEqual(status, 201)
        self.assertEqual(payment["status"], "SUCCEEDED")
        self.assertEqual(payment["providerCode"], "MOCK_PROVIDER_A")
        _, attempts, _ = self.client.call("GET", f"/api/v1/payments/{payment['id']}/attempts")
        self.assertEqual(attempts["count"], 1)
        _, history, _ = self.client.call("GET", f"/api/v1/payments/{payment['id']}/history")
        self.assertEqual([h["toStatus"] for h in history["history"]],
                         ["CREATED", "PROCESSING", "SUCCEEDED"])
        _, listing, _ = self.client.call("GET", "/api/v1/payments?status=SUCCEEDED")
        self.assertEqual(listing["count"], 1)

    def test_provider_failure(self):
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"behaviour": "failure"})
        _, payment, _ = self.client.pay()
        self.assertEqual(payment["status"], "FAILED")

    def test_invalid_transition_rejected_in_domain(self):
        payment = {"id": "x", "status": "SUCCEEDED", "updatedAt": None}
        with self.assertRaises(InvalidTransition):
            transition(self.store, payment, "PROCESSING", "nope")
        payment["status"] = "CREATED"
        with self.assertRaises(InvalidTransition):
            transition(self.store, payment, "SUCCEEDED", "skip processing")


class TestIdempotency(ApiTestCase):
    def test_replay_returns_original_and_conflict_is_409(self):
        key = str(uuid.uuid4())
        _, first, _ = self.client.pay(key=key)
        status, replay, headers = self.client.pay(key=key)
        self.assertEqual(status, 200)
        self.assertEqual(replay["id"], first["id"])
        self.assertEqual(headers.get("Idempotent-Replay"), "true")
        status, body, _ = self.client.pay(key=key, amount=1)
        self.assertEqual((status, body["error"]["code"]), (409, "IDEMPOTENCY_CONFLICT"))
        _, attempts, _ = self.client.call("GET", f"/api/v1/payments/{first['id']}/attempts")
        self.assertEqual(attempts["count"], 1)

    def test_50_concurrent_same_key_one_payment_one_attempt(self):
        key, results = str(uuid.uuid4()), []
        threads = [threading.Thread(
            target=lambda: results.append(self.client.pay(key=key))) for _ in range(50)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(len(results), 50)  # no dropped/reset connections
        self.assertEqual(len({body["id"] for _, body, _ in results}), 1)
        self.assertEqual(sum(1 for status, _, _ in results if status == 201), 1)
        self.assertEqual(len(self.store.payments), 1)
        self.assertEqual(len(self.store.attempts), 1)


class TestUnknownAndChaos(ApiTestCase):
    def test_timeout_unknown_no_blind_retry_then_resolve(self):
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"behaviour": "timeout"})
        _, payment, _ = self.client.pay()
        self.assertEqual(payment["status"], "UNKNOWN")
        _, attempts, _ = self.client.call("GET", f"/api/v1/payments/{payment['id']}/attempts")
        # Exactly one attempt: never blindly retried via Provider B.
        self.assertEqual(attempts["count"], 1)
        self.assertEqual(attempts["attempts"][0]["providerCode"], "MOCK_PROVIDER_A")
        status, resolved, _ = self.client.call(
            "POST", f"/api/v1/payments/{payment['id']}/resolve", {"outcome": "SUCCEEDED"})
        self.assertEqual((status, resolved["status"]), (200, "SUCCEEDED"))
        # Resolving a terminal payment is rejected.
        status, _, _ = self.client.call(
            "POST", f"/api/v1/payments/{payment['id']}/resolve", {"outcome": "FAILED"})
        self.assertEqual(status, 409)

    def test_outage_falls_back_for_new_payments_and_reset_restores(self):
        status, fault, _ = self.client.call(
            "POST", "/api/v1/chaos/faults",
            {"target": "MOCK_PROVIDER_A", "faultType": "OUTAGE", "parameters": {}})
        self.assertEqual(status, 201)
        _, payment, _ = self.client.pay()
        self.assertEqual((payment["providerCode"], payment["status"]),
                         ("MOCK_PROVIDER_B", "SUCCEEDED"))
        self.assertTrue(payment["fallbackUsed"])
        self.client.call("POST", "/api/v1/chaos/reset", {})
        _, payment, _ = self.client.pay(reference="order-2")
        self.assertEqual(payment["providerCode"], "MOCK_PROVIDER_A")

    def test_latency_beyond_timeout_produces_unknown(self):
        self.client.call("POST", "/api/v1/chaos/faults",
                         {"target": "MOCK_PROVIDER_A", "faultType": "LATENCY",
                          "parameters": {"latency_ms": 5000}})
        _, payment, _ = self.client.pay()
        self.assertEqual(payment["status"], "UNKNOWN")


class TestAcademy(ApiTestCase):
    def test_missions_and_xp_only_when_proved(self):
        _, body, _ = self.client.call("GET", "/api/v1/missions")
        self.assertGreaterEqual(len(body["missions"]), 3)
        _, progress, _ = self.client.call("GET", "/api/v1/missions/progress")
        self.assertEqual(progress["totalXp"], 0)  # nothing proved yet

        key = str(uuid.uuid4())
        self.client.pay(key=key)
        self.client.pay(key=key)  # replay -> proves idempotency mission
        _, progress, _ = self.client.call("POST", "/api/v1/missions/progress", {})
        self.assertEqual(progress["totalXp"], 100)
        # Checking again does not double-award.
        _, progress, _ = self.client.call("GET", "/api/v1/missions/progress")
        self.assertEqual(progress["totalXp"], 100)

    def test_unknown_and_fallback_missions(self):
        self.client.call("POST", "/api/v1/chaos/faults",
                         {"target": "MOCK_PROVIDER_A", "faultType": "OUTAGE",
                          "parameters": {}})
        self.client.pay()  # falls back to B -> fallback mission
        self.client.call("POST", "/api/v1/chaos/reset", {})
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"behaviour": "timeout"})
        _, payment, _ = self.client.pay(reference="order-2")
        self.client.call("POST", f"/api/v1/payments/{payment['id']}/resolve",
                         {"outcome": "FAILED"})
        _, progress, _ = self.client.call("GET", "/api/v1/missions/progress")
        completed = {m["id"] for m in progress["missions"] if m["completed"]}
        self.assertEqual(completed, {"provider-fallback", "unknown-resolution"})
        self.assertEqual(progress["totalXp"], 250)


class TestDashboard(ApiTestCase):
    def test_dashboard_and_health(self):
        with urllib.request.urlopen(self.client.base + "/", timeout=5) as resp:
            html = resp.read().decode()
        self.assertIn("PayFlow", html)
        self.assertIn("/api/v1/payments", html)
        status, body, _ = self.client.call("GET", "/health", auth=False)
        self.assertEqual((status, body["status"]), (200, "UP"))


if __name__ == "__main__":
    unittest.main()
