"""Release 2 (reliability) + Release 3 (event-driven) tests."""
import threading
import time
import unittest
import uuid

from app import events
from app.store import Store
from tests.test_api import ApiTestCase, Client


def providers_by_code(client):
    _, body, _ = client.call("GET", "/api/v1/providers")
    return {p["code"]: p for p in body["providers"]}


class TestCircuitBreaker(ApiTestCase):
    def test_breaker_opens_after_threshold_and_falls_back(self):
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"behaviour": "failure", "breaker_failure_threshold": 2,
                          "breaker_reset_timeout_ms": 60000})
        for _ in range(2):
            _, payment, _ = self.client.pay()
            self.assertEqual(payment["status"], "FAILED")
            self.assertEqual(payment["providerCode"], "MOCK_PROVIDER_A")
        breaker = providers_by_code(self.client)["MOCK_PROVIDER_A"]["circuitBreaker"]
        self.assertEqual(breaker["state"], "OPEN")
        self.assertEqual(breaker["failureCount"], 2)
        # OPEN provider is skipped: new payment falls back to B and succeeds.
        _, payment, _ = self.client.pay()
        self.assertEqual(payment["status"], "SUCCEEDED")
        self.assertEqual(payment["providerCode"], "MOCK_PROVIDER_B")
        self.assertTrue(payment["fallbackUsed"])

    def test_half_open_trial_recovers_and_reopens_on_failure(self):
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"behaviour": "failure", "breaker_failure_threshold": 1,
                          "breaker_reset_timeout_ms": 50})
        self.client.pay()  # failure -> breaker OPEN
        self.assertEqual(
            providers_by_code(self.client)["MOCK_PROVIDER_A"]["circuitBreaker"]["state"],
            "OPEN")
        time.sleep(0.08)  # reset timeout elapses -> HALF_OPEN trial allowed
        self.assertEqual(
            providers_by_code(self.client)["MOCK_PROVIDER_A"]["circuitBreaker"]["state"],
            "HALF_OPEN")
        # Trial fails -> re-opens immediately.
        _, payment, _ = self.client.pay()
        self.assertEqual(payment["providerCode"], "MOCK_PROVIDER_A")
        self.assertEqual(
            providers_by_code(self.client)["MOCK_PROVIDER_A"]["circuitBreaker"]["state"],
            "OPEN")
        # Provider recovers; next half-open trial succeeds and closes it.
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"behaviour": "success"})
        time.sleep(0.08)
        _, payment, _ = self.client.pay()
        self.assertEqual((payment["status"], payment["providerCode"]),
                         ("SUCCEEDED", "MOCK_PROVIDER_A"))
        breaker = providers_by_code(self.client)["MOCK_PROVIDER_A"]["circuitBreaker"]
        self.assertEqual((breaker["state"], breaker["failureCount"]), ("CLOSED", 0))


class TestRetryPolicy(ApiTestCase):
    def test_connection_error_retried_then_succeeds(self):
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"transient_failures": 2, "retry_max_attempts": 3,
                          "retry_backoff_ms": 1})
        _, payment, _ = self.client.pay()
        self.assertEqual(payment["status"], "SUCCEEDED")
        _, attempts, _ = self.client.call(
            "GET", f"/api/v1/payments/{payment['id']}/attempts")
        self.assertEqual([a["status"] for a in attempts["attempts"]],
                         ["CONNECTION_ERROR", "CONNECTION_ERROR", "SUCCEEDED"])

    def test_connection_error_exhaustion_falls_back_safely(self):
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"behaviour": "connection_error", "retry_max_attempts": 2,
                          "retry_backoff_ms": 1,
                          "breaker_failure_threshold": 99})
        _, payment, _ = self.client.pay()
        # Never accepted by A, so falling back to B cannot double-charge.
        self.assertEqual((payment["status"], payment["providerCode"]),
                         ("SUCCEEDED", "MOCK_PROVIDER_B"))
        _, attempts, _ = self.client.call(
            "GET", f"/api/v1/payments/{payment['id']}/attempts")
        self.assertEqual(
            [(a["providerCode"], a["status"]) for a in attempts["attempts"]],
            [("MOCK_PROVIDER_A", "CONNECTION_ERROR"),
             ("MOCK_PROVIDER_A", "CONNECTION_ERROR"),
             ("MOCK_PROVIDER_B", "SUCCEEDED")])

    def test_unknown_never_retried_even_with_retries_configured(self):
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"behaviour": "timeout", "retry_max_attempts": 5,
                          "timeout_ms": 20})
        _, payment, _ = self.client.pay()
        self.assertEqual(payment["status"], "UNKNOWN")
        _, attempts, _ = self.client.call(
            "GET", f"/api/v1/payments/{payment['id']}/attempts")
        self.assertEqual(attempts["count"], 1)  # no retry, no fallback

    def test_decline_is_definitive_not_retried(self):
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"behaviour": "failure", "retry_max_attempts": 5})
        _, payment, _ = self.client.pay()
        self.assertEqual(payment["status"], "FAILED")
        _, attempts, _ = self.client.call(
            "GET", f"/api/v1/payments/{payment['id']}/attempts")
        self.assertEqual(attempts["count"], 1)

    def test_concurrent_resolve_exactly_one_wins(self):
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"behaviour": "timeout", "timeout_ms": 20})
        _, payment, _ = self.client.pay()
        self.assertEqual(payment["status"], "UNKNOWN")
        results = []

        def resolve():
            client = Client(self.client.base)
            client.api_key = self.client.api_key
            results.append(client.call(
                "POST", f"/api/v1/payments/{payment['id']}/resolve",
                {"outcome": "SUCCEEDED"})[0])

        threads = [threading.Thread(target=resolve) for _ in range(10)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(sorted(results), [200] + [409] * 9)
        # And the ledger settled exactly once despite the race.
        _, ledger_body, _ = self.client.call("GET", "/api/v1/ledger/transactions")
        self.assertEqual(ledger_body["count"], 1)


class TestOutboxAndConsumers(ApiTestCase):
    def test_outbox_events_atomic_and_correlated(self):
        _, payment, headers = self.client.pay()
        _, body, _ = self.client.call("GET", "/api/v1/events")
        types = [e["type"] for e in body["events"]]
        self.assertEqual(types, ["payment.created", "payment.succeeded",
                                 "ledger.posted"])
        for event in body["events"]:
            self.assertEqual(event["aggregateId"], payment["id"])
            self.assertEqual(event["correlationId"], payment["correlationId"])
            self.assertEqual(event["status"], "PENDING")
        self.assertEqual(body["events"][0]["topic"], "payment-events")
        self.assertEqual(body["events"][2]["topic"], "ledger-events")

    def test_outbox_rolls_back_with_state_change(self):
        # Event exists iff the surrounding transaction commits.
        merchant_id = self.merchant["id"]
        with self.assertRaises(RuntimeError):
            with self.store.transaction():
                events.emit(self.store, "payment.created", "ghost", merchant_id,
                            "corr", {})
                raise RuntimeError("boom")
        count = self.store.conn.execute(
            "SELECT COUNT(*) FROM outbox_events WHERE aggregate_id='ghost'"
        ).fetchone()[0]
        self.assertEqual(count, 0)

    def test_dispatch_processes_and_lag_goes_to_zero(self):
        self.client.pay()
        _, status, _ = self.client.call("GET", "/api/v1/events/consumers")
        self.assertEqual(status["unpublishedOutbox"], 3)
        _, summary, _ = self.client.call("POST", "/api/v1/events/dispatch", {})
        self.assertEqual((summary["published"], summary["processed"]), (3, 6))
        _, status, _ = self.client.call("GET", "/api/v1/events/consumers")
        self.assertEqual(status["unpublishedOutbox"], 0)
        for consumer in status["consumers"]:
            self.assertEqual((consumer["lag"], consumer["processed"]), (0, 3))
        # Consumer effects really happened, once each.
        self.assertEqual(self.store.conn.execute(
            "SELECT COUNT(*) FROM notifications").fetchone()[0], 3)
        counters = dict(self.store.conn.execute(
            "SELECT metric, count FROM analytics_counters"))
        self.assertEqual(counters, {"payment.created": 1,
                                    "payment.succeeded": 1, "ledger.posted": 1})

    def test_lag_measurable_before_dispatch(self):
        self.client.pay()
        self.client.pay(reference="order-2")
        # Publish-only state is internal; lag = unpublished + pending.
        # Dispatch once with a failing consumer to create measurable lag.
        self.client.call("POST", "/api/v1/chaos/faults",
                         {"target": "analytics-worker",
                          "faultType": "CONSUMER_FAILURE", "parameters": {}})
        self.client.call("POST", "/api/v1/events/dispatch", {})
        _, status, _ = self.client.call("GET", "/api/v1/events/consumers")
        by_name = {c["consumer"]: c for c in status["consumers"]}
        self.assertEqual(by_name["notification-worker"]["lag"], 0)
        self.assertEqual(by_name["analytics-worker"]["lag"], 6)  # 2 payments x 3

    def test_duplicate_delivery_no_duplicate_effect(self):
        self.client.pay()
        self.client.call("POST", "/api/v1/events/dispatch", {})
        _, body, _ = self.client.call("GET", "/api/v1/events")
        event_id = body["events"][0]["id"]
        status, _, _ = self.client.call(
            "POST", "/api/v1/events/redeliver",
            {"consumer": "notification-worker", "eventId": event_id})
        self.assertEqual(status, 200)
        _, summary, _ = self.client.call("POST", "/api/v1/events/dispatch", {})
        self.assertEqual(summary["duplicates"], 1)
        self.assertEqual(summary["processed"], 0)
        self.assertEqual(self.store.conn.execute(
            "SELECT COUNT(*) FROM notifications").fetchone()[0], 3)

    def test_consumer_failure_retries_then_dlq(self):
        self.client.call("POST", "/api/v1/chaos/faults",
                         {"target": "notification-worker",
                          "faultType": "CONSUMER_FAILURE", "parameters": {}})
        self.client.pay()
        for _ in range(events.MAX_DELIVERY_ATTEMPTS):
            _, summary, _ = self.client.call("POST", "/api/v1/events/dispatch", {})
        self.assertEqual(summary["deadLettered"], 3)
        _, dlq, _ = self.client.call("GET", "/api/v1/events/dlq")
        self.assertEqual(dlq["count"], 3)
        for dead in dlq["deadLetters"]:
            self.assertEqual(dead["consumer"], "notification-worker")
            self.assertEqual(dead["attempts"], events.MAX_DELIVERY_ATTEMPTS)
            self.assertIn("injected fault", dead["error"])
        # The other consumer group was unaffected (independent offsets).
        _, status, _ = self.client.call("GET", "/api/v1/events/consumers")
        by_name = {c["consumer"]: c for c in status["consumers"]}
        self.assertEqual(by_name["analytics-worker"]["processed"], 3)
        # Reset clears the fault; new payments flow to the consumer again.
        self.client.call("POST", "/api/v1/chaos/reset", {})
        self.client.pay(reference="after-reset")
        self.client.call("POST", "/api/v1/events/dispatch", {})
        _, status, _ = self.client.call("GET", "/api/v1/events/consumers")
        by_name = {c["consumer"]: c for c in status["consumers"]}
        self.assertEqual(by_name["notification-worker"]["processed"], 3)

    def test_events_merchant_isolation(self):
        self.client.pay()
        other = Client(self.client.base)
        other.register()
        _, body, _ = other.call("GET", "/api/v1/events")
        self.assertEqual(body["count"], 0)
        _, status, _ = other.call("GET", "/api/v1/events/consumers")
        self.assertEqual(status["unpublishedOutbox"], 0)
        self.assertTrue(all(c["processed"] == 0 and c["lag"] == 0
                            for c in status["consumers"]))
        _, dlq, _ = other.call("GET", "/api/v1/events/dlq")
        self.assertEqual(dlq["count"], 0)
        # Cannot redeliver another merchant's event.
        _, mine, _ = self.client.call("GET", "/api/v1/events")
        status, _, _ = other.call(
            "POST", "/api/v1/events/redeliver",
            {"consumer": "notification-worker",
             "eventId": mine["events"][0]["id"]})
        self.assertEqual(status, 404)


class TestCache(ApiTestCase):
    def test_cache_hit_and_invalidation_on_config_change(self):
        providers_by_code(self.client)   # miss -> populate
        providers_by_code(self.client)   # hit
        _, stats, _ = self.client.call("GET", "/api/v1/cache/stats")
        self.assertGreaterEqual(stats["hits"], 1)
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_B",
                         {"timeout_ms": 777})
        # Invalidation: the very next read sees the new config, not stale.
        self.assertEqual(
            providers_by_code(self.client)["MOCK_PROVIDER_B"]["timeoutMs"], 777)

    def test_cache_outage_degrades_gracefully(self):
        self.client.call("POST", "/api/v1/chaos/faults",
                         {"target": "cache", "faultType": "CACHE_OUTAGE",
                          "parameters": {}})
        # Auth, routing and payments all still work straight from the DB.
        _, payment, _ = self.client.pay()
        self.assertEqual(payment["status"], "SUCCEEDED")
        _, stats, _ = self.client.call("GET", "/api/v1/cache/stats")
        self.assertTrue(stats["outage"])
        self.assertGreater(stats["errors"], 0)
        self.client.call("POST", "/api/v1/chaos/reset", {})
        _, stats, _ = self.client.call("GET", "/api/v1/cache/stats")
        self.assertFalse(stats["outage"])


class TestBreakerPersistence(unittest.TestCase):
    def test_breaker_config_and_state_survive_restart(self):
        import tempfile, os
        path = os.path.join(tempfile.mkdtemp(), "payflow.db")
        store = Store(path)
        provider = store.providers["MOCK_PROVIDER_A"]
        provider.breaker_failure_threshold = 1
        provider.record_failure()          # opens the breaker
        store.save_provider(provider)
        store.close()
        reopened = Store(path)
        try:
            restored = reopened.providers["MOCK_PROVIDER_A"]
            self.assertEqual(restored.breaker_failure_threshold, 1)
            self.assertEqual(restored.circuit_state, "OPEN")
            self.assertFalse(restored.healthy)
        finally:
            reopened.close()


if __name__ == "__main__":
    unittest.main()
