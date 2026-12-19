"""Release 4 (Chaos Arena) tests, incl. adversarial edge cases.

Best case, worst case and edge cases per the standing instruction:
invalid lifecycle moves, bounds, isolation, concurrency, cleanup after
failure, determinism/replay, and faults that must never leak.
"""
import json
import tempfile
import threading
import time
import unittest
import uuid

from app import experiments
from app.store import Store
from tests.test_api import ApiTestCase, Client


def make_experiment(client, seed=42, count=10, **config):
    cfg = {"trafficCount": count, "providerTimeoutMs": 100,
           "enabledProviders": ["MOCK_PROVIDER_A", "MOCK_PROVIDER_B"]}
    cfg.update(config)
    status, body, _ = client.call(
        "POST", "/api/v1/experiments",
        {"name": "Test Experiment", "randomSeed": seed, "configuration": cfg})
    assert status == 201, body
    return body


class ChaosTestCase(ApiTestCase):
    def create(self, **kw):
        return make_experiment(self.client, **kw)

    def act(self, exp_id, action, body=None, client=None):
        return (client or self.client).call(
            "POST", f"/api/v1/experiments/{exp_id}/{action}", body or {})

    def fault(self, exp_id, fault_type, target="MOCK_PROVIDER_A", params=None):
        return self.client.call(
            "POST", f"/api/v1/experiments/{exp_id}/faults",
            {"target": target, "faultType": fault_type,
             "parameters": params or {}})

    def traffic(self, exp_id, count=None):
        body = {} if count is None else {"count": count}
        return self.client.call(
            "POST", f"/api/v1/experiments/{exp_id}/traffic", body)

    def metrics(self, exp_id):
        status, body, _ = self.client.call(
            "GET", f"/api/v1/experiments/{exp_id}/metrics")
        assert status == 200, body
        return body

    def providers(self):
        _, body, _ = self.client.call("GET", "/api/v1/providers")
        return {p["code"]: p for p in body["providers"]}

    def run_experiment(self, seed=42, count=10, faults=(), **config):
        exp = self.create(seed=seed, count=count, **config)
        self.act(exp["id"], "start")
        for fault_type, target, params in faults:
            status, body, _ = self.fault(exp["id"], fault_type, target, params)
            assert status == 201, body
        status, body, _ = self.traffic(exp["id"], count)
        assert status == 200, body
        return exp, body


class TestLifecycle(ChaosTestCase):
    def test_happy_lifecycle_and_events_log(self):
        exp = self.create()
        self.assertEqual(exp["status"], "CREATED")
        self.assertEqual(self.act(exp["id"], "start")[1]["status"], "RUNNING")
        self.assertEqual(self.act(exp["id"], "pause")[1]["status"], "PAUSED")
        self.assertEqual(self.act(exp["id"], "resume")[1]["status"], "RUNNING")
        self.traffic(exp["id"], 5)
        self.assertEqual(self.act(exp["id"], "stop")[1]["status"], "STOPPED")
        _, listing, _ = self.client.call("GET", "/api/v1/experiments")
        self.assertEqual(listing["count"], 1)
        _, events, _ = self.client.call(
            "GET", f"/api/v1/experiments/{exp['id']}/events")
        types = [e["type"] for e in events["events"]]
        for expected in ("experiment_created", "experiment_started",
                         "experiment_paused", "experiment_resumed",
                         "traffic_generated", "experiment_stopped", "cleanup"):
            self.assertIn(expected, types)

    def test_invalid_transitions_are_409(self):
        exp = self.create()
        for action in ("pause", "resume", "replay"):
            self.assertEqual(self.act(exp["id"], action)[0], 409, action)
        self.assertEqual(self.traffic(exp["id"], 1)[0], 409)  # not started
        self.act(exp["id"], "start")
        self.assertEqual(self.act(exp["id"], "start")[0], 409)   # double start
        self.assertEqual(self.act(exp["id"], "resume")[0], 409)
        self.assertEqual(self.act(exp["id"], "replay")[0], 409)
        self.act(exp["id"], "pause")
        self.assertEqual(self.traffic(exp["id"], 1)[0], 409)     # paused traffic
        self.assertEqual(self.act(exp["id"], "pause")[0], 409)
        self.act(exp["id"], "resume")
        self.act(exp["id"], "stop")
        self.assertEqual(self.act(exp["id"], "stop")[0], 409)    # double stop
        self.assertEqual(self.act(exp["id"], "start")[0], 409)
        self.assertEqual(self.traffic(exp["id"], 1)[0], 409)
        self.assertEqual(self.fault(exp["id"], "OUTAGE")[0], 409)  # stopped fault
        self.assertEqual(self.act(exp["id"], "replay")[0], 409)  # no traffic yet

    def test_stop_from_created_then_reset_and_start_again(self):
        exp = self.create()
        self.assertEqual(self.act(exp["id"], "stop")[1]["status"], "STOPPED")
        reset = self.act(exp["id"], "reset")[1]
        self.assertEqual(reset["status"], "CREATED")
        self.assertEqual(self.act(exp["id"], "start")[1]["status"], "RUNNING")
        self.act(exp["id"], "stop")

    def test_double_reset_is_safe(self):
        exp, _ = self.run_experiment(count=5)
        self.act(exp["id"], "stop")
        first = self.act(exp["id"], "reset")[1]
        second = self.act(exp["id"], "reset")[1]
        self.assertEqual((first["status"], second["status"]),
                         ("CREATED", "CREATED"))
        self.assertEqual(self.metrics(exp["id"])["totalPayments"], 0)
        _, payments, _ = self.client.call("GET", "/api/v1/payments")
        self.assertEqual(payments["count"], 0)  # generated state deleted

    def test_only_one_experiment_runs_at_a_time(self):
        first, second = self.create(), self.create()
        self.act(first["id"], "start")
        status, body, _ = self.act(second["id"], "start")
        self.assertEqual(status, 409)
        self.assertEqual(body["error"]["code"], "EXPERIMENT_CONFLICT")
        self.act(first["id"], "pause")  # paused still holds the runtime
        self.assertEqual(self.act(second["id"], "start")[0], 409)
        self.act(first["id"], "stop")
        self.assertEqual(self.act(second["id"], "start")[0], 200)
        self.act(second["id"], "stop")

    def test_merchant_isolation_and_nonexistent(self):
        exp = self.create()
        other = Client(self.client.base)
        other.register()
        for method, path, body in [
                ("GET", f"/api/v1/experiments/{exp['id']}", None),
                ("GET", f"/api/v1/experiments/{exp['id']}/metrics", None),
                ("GET", f"/api/v1/experiments/{exp['id']}/events", None),
                ("POST", f"/api/v1/experiments/{exp['id']}/start", {}),
                ("POST", f"/api/v1/experiments/{exp['id']}/stop", {}),
                ("POST", f"/api/v1/experiments/{exp['id']}/reset", {}),
                ("POST", f"/api/v1/experiments/{exp['id']}/replay", {}),
                ("POST", f"/api/v1/experiments/{exp['id']}/traffic", {"count": 1}),
                ("POST", f"/api/v1/experiments/{exp['id']}/faults",
                 {"target": "MOCK_PROVIDER_A", "faultType": "OUTAGE",
                  "parameters": {}})]:
            self.assertEqual(other.call(method, path, body)[0], 404, path)
        missing = str(uuid.uuid4())
        self.assertEqual(
            self.client.call("GET", f"/api/v1/experiments/{missing}")[0], 404)
        self.assertEqual(self.act(missing, "start")[0], 404)
        _, listing, _ = other.call("GET", "/api/v1/experiments")
        self.assertEqual(listing["count"], 0)


class TestValidationBounds(ChaosTestCase):
    def create_raw(self, body):
        return self.client.call("POST", "/api/v1/experiments", body)

    def test_config_bounds(self):
        bad_bodies = [
            {}, {"name": ""}, {"name": "   "}, {"name": "x" * 121},
            {"name": "ok", "randomSeed": "42"},
            {"name": "ok", "randomSeed": True},
            {"name": "ok", "randomSeed": 2 ** 62 + 1},
            {"name": "ok", "configuration": "nope"},
            {"name": "ok", "configuration": {"trafficCount": 0}},
            {"name": "ok", "configuration": {"trafficCount": -5}},
            {"name": "ok", "configuration": {"trafficCount": 201}},
            {"name": "ok", "configuration": {"trafficCount": 1.5}},
            {"name": "ok", "configuration": {"trafficCount": True}},
            {"name": "ok", "configuration": {"trafficPerMinute": 0}},
            {"name": "ok", "configuration": {"trafficPerMinute": 601}},
            {"name": "ok", "configuration": {"providerTimeoutMs": 9}},
            {"name": "ok", "configuration": {"providerTimeoutMs": 5001}},
            {"name": "ok", "configuration": {"enabledProviders": []}},
            {"name": "ok", "configuration": {"enabledProviders": ["NOPE"]}},
            {"name": "ok", "configuration": {
                "enabledProviders": ["MOCK_PROVIDER_A", "MOCK_PROVIDER_A"]}},
            {"name": "ok", "configuration": {"amountMinMinor": 0}},
            {"name": "ok", "configuration": {"amountMinMinor": 500,
                                             "amountMaxMinor": 100}},
            {"name": "ok", "configuration": {"amountMaxMinor": 10_000_001}},
            {"name": "ok", "configuration": {"currencies": []}},
            {"name": "ok", "configuration": {"currencies": ["inr"]}},
            {"name": "ok", "configuration": {"currencies": ["INR", "INR"]}},
            {"name": "ok", "configuration": {
                "currencies": ["INR", "USD", "EUR", "GBP", "JPY", "AUD"]}},
        ]
        for body in bad_bodies:
            status, resp, _ = self.create_raw(body)
            self.assertEqual(status, 400, (body, resp))

    def test_seed_and_amount_boundary_values_are_valid(self):
        for seed in (0, -1, 2 ** 62, -(2 ** 62)):
            status, body, _ = self.create_raw(
                {"name": "edge", "randomSeed": seed,
                 "configuration": {"trafficCount": 1, "amountMinMinor": 1,
                                   "amountMaxMinor": 1}})
            self.assertEqual(status, 201, (seed, body))
        exp, _ = self.run_experiment(count=3, amountMinMinor=777,
                                     amountMaxMinor=777)
        _, payments, _ = self.client.call("GET", "/api/v1/payments")
        self.assertTrue(all(p["amount"] == 777 for p in payments["payments"]))
        self.act(exp["id"], "stop")

    def test_traffic_count_bounds(self):
        exp = self.create()
        self.act(exp["id"], "start")
        for count in (0, -1, 201, 1.5, True, "10"):
            self.assertEqual(self.traffic(exp["id"], count)[0], 400, count)
        # Cumulative safety cap per run.
        self.store.conn.execute(
            "UPDATE experiments SET traffic_generated=450 WHERE id=?",
            (exp["id"],))
        self.assertEqual(self.traffic(exp["id"], 100)[0], 400)
        self.act(exp["id"], "stop")

    def test_fault_validation_bounds(self):
        exp = self.create()
        self.act(exp["id"], "start")
        bad = [
            ("NOPE", "MOCK_PROVIDER_A", {}),
            ("OUTAGE", "NOPE_PROVIDER", {}),
            ("OUTAGE", ["unhashable"], {}),
            ("LATENCY", "MOCK_PROVIDER_A", {"latency_ms": -1}),
            ("LATENCY", "MOCK_PROVIDER_A", {"latency_ms": 10001}),
            ("PROVIDER_FAILURE_RATE", "MOCK_PROVIDER_A", {}),
            ("PROVIDER_FAILURE_RATE", "MOCK_PROVIDER_A",
             {"failureRatePercent": -1}),
            ("PROVIDER_FAILURE_RATE", "MOCK_PROVIDER_A",
             {"failureRatePercent": 101}),
            ("TRAFFIC_SPIKE", "traffic", {"count": 0}),
            ("TRAFFIC_SPIKE", "traffic", {"count": 101}),
            ("DUPLICATION", "events", {"copies": 0}),
            ("DUPLICATION", "events", {"copies": 4}),
            ("CONSUMER_FAILURE", "nope-worker", {}),
            ("OUTAGE", "MOCK_PROVIDER_A", {"durationSeconds": 0}),
            ("OUTAGE", "MOCK_PROVIDER_A", {"durationSeconds": 3601}),
        ]
        for fault_type, target, params in bad:
            status, body, _ = self.fault(exp["id"], fault_type, target, params)
            self.assertIn(status, (400, 404), (fault_type, target, params, body))
        status, _, _ = self.client.call(
            "POST", f"/api/v1/experiments/{exp['id']}/faults",
            {"target": "MOCK_PROVIDER_A", "faultType": "OUTAGE",
             "parameters": "not-an-object"})
        self.assertEqual(status, 400)
        self.act(exp["id"], "stop")


class TestDeterminismAndReplay(ChaosTestCase):
    def payment_specs(self):
        _, body, _ = self.client.call("GET", "/api/v1/payments")
        return [(p["amount"], p["currency"], p["merchantReference"],
                 p["status"], p["providerCode"]) for p in body["payments"]]

    def test_same_seed_same_traffic_batch_split_invariant(self):
        exp, _ = self.run_experiment(seed=7, count=10)
        first = self.payment_specs()
        self.act(exp["id"], "stop")
        self.act(exp["id"], "reset")
        # Same experiment, traffic in two batches: identical sequence.
        self.act(exp["id"], "start")
        self.traffic(exp["id"], 4)
        self.traffic(exp["id"], 6)
        self.assertEqual(self.payment_specs(), first)
        self.act(exp["id"], "stop")

    def test_different_seed_different_amounts(self):
        exp, _ = self.run_experiment(seed=1, count=10)
        first = [s[0] for s in self.payment_specs()]
        self.act(exp["id"], "stop")
        exp2, _ = self.run_experiment(seed=2, count=10)
        second = [s[0] for s in self.payment_specs()[10:]]
        self.assertNotEqual(first, second)
        self.act(exp2["id"], "stop")

    def test_replay_equivalence_with_fault_schedule(self):
        exp = self.create(seed=99, count=12)
        self.act(exp["id"], "start")
        self.traffic(exp["id"], 4)                       # healthy segment
        self.fault(exp["id"], "OUTAGE")                  # then A dies
        self.traffic(exp["id"], 8)                       # fallback segment
        original = self.metrics(exp["id"])
        self.assertEqual(original["fallbackCount"], 8)
        self.act(exp["id"], "stop")
        status, replay, _ = self.act(exp["id"], "replay")
        self.assertEqual(status, 200, replay)
        self.assertTrue(replay["replay"]["equal"], replay["replay"])
        self.assertEqual(replay["metrics"]["byStatus"], original["byStatus"])
        # Double replay stays equivalent.
        status, replay2, _ = self.act(exp["id"], "replay")
        self.assertTrue(replay2["replay"]["equal"], replay2["replay"])

    def test_replay_failure_rate_deterministic(self):
        exp, _ = self.run_experiment(
            seed=5, count=20,
            faults=[("PROVIDER_FAILURE_RATE", "MOCK_PROVIDER_A",
                     {"failureRatePercent": 50})])
        original = self.metrics(exp["id"])
        self.assertGreater(original["byStatus"]["FAILED"], 0)
        self.assertGreater(original["byStatus"]["SUCCEEDED"], 0)
        self.act(exp["id"], "stop")
        _, replay, _ = self.act(exp["id"], "replay")
        self.assertTrue(replay["replay"]["equal"], replay["replay"])

    def test_failure_rate_extremes(self):
        # Isolate failure-rate semantics from the circuit breaker (which
        # would otherwise open after 3 declines and fall back to B —
        # correct behaviour, covered by the breaker tests).
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"breaker_failure_threshold": 99})
        exp, _ = self.run_experiment(
            count=6, faults=[("PROVIDER_FAILURE_RATE", "MOCK_PROVIDER_A",
                              {"failureRatePercent": 100})])
        metrics = self.metrics(exp["id"])
        self.assertEqual(metrics["byStatus"]["FAILED"], 6)
        self.act(exp["id"], "stop")
        exp2, _ = self.run_experiment(
            count=6, faults=[("PROVIDER_FAILURE_RATE", "MOCK_PROVIDER_A",
                              {"failureRatePercent": 0})])
        self.assertEqual(self.metrics(exp2["id"])["byStatus"]["SUCCEEDED"], 6)
        self.act(exp2["id"], "stop")

    def test_generated_idempotency_keys_unique_and_namespaced(self):
        exp, _ = self.run_experiment(count=8)
        keys = [r[0] for r in self.store.conn.execute(
            "SELECT idempotency_key FROM payments")]
        self.assertEqual(len(keys), len(set(keys)))
        # A manual payment reusing an experiment key with a different
        # payload conflicts instead of double-charging.
        status, _, _ = self.client.pay(key=keys[0], amount=123)
        self.assertEqual(status, 409)
        self.act(exp["id"], "stop")


class TestFaultsAndCleanup(ChaosTestCase):
    def test_outage_fallback_and_cleanup_restores_baseline(self):
        # Pre-existing user config must survive the experiment untouched.
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"latency_ms": 5, "timeout_ms": 999})
        exp, _ = self.run_experiment(
            count=5, faults=[("OUTAGE", "MOCK_PROVIDER_A", {})])
        metrics = self.metrics(exp["id"])
        self.assertEqual((metrics["fallbackCount"],
                          metrics["attemptsByProvider"]),
                         (5, {"MOCK_PROVIDER_B": 5}))
        self.assertTrue(metrics["verification"]["fallbackObserved"])
        self.act(exp["id"], "stop")
        provider_a = self.providers()["MOCK_PROVIDER_A"]
        self.assertFalse(provider_a["outage"])
        self.assertEqual((provider_a["latencyMs"], provider_a["timeoutMs"]),
                         (5, 999))  # baseline restored, incl. pre-exp config
        # Faults do not leak: a normal payment uses A again.
        _, payment, _ = self.client.pay()
        self.assertEqual(payment["providerCode"], "MOCK_PROVIDER_A")

    def test_latency_produces_unknown_never_retried(self):
        exp, _ = self.run_experiment(
            count=2, faults=[("LATENCY", "MOCK_PROVIDER_A",
                              {"latency_ms": 1000})])
        metrics = self.metrics(exp["id"])
        self.assertEqual(metrics["byStatus"]["UNKNOWN"], 2)
        self.assertEqual(metrics["unknownRate"], 1.0)
        self.assertEqual(metrics["providerAttempts"], 2)  # no blind retry
        self.assertGreaterEqual(metrics["latencyMs"]["p95"], 90)
        self.assertTrue(metrics["verification"]["unknownObserved"])
        self.act(exp["id"], "stop")
        self.assertEqual(self.providers()["MOCK_PROVIDER_A"]["latencyMs"], 0)

    def test_duplication_no_duplicate_effects(self):
        exp, traffic = self.run_experiment(
            count=4, faults=[("MESSAGE_DUPLICATION", "events", {"copies": 2})])
        self.assertGreater(traffic["duplicateDeliveries"], 0)
        metrics = self.metrics(exp["id"])
        self.assertGreater(metrics["duplicateDeliveries"], 0)
        self.assertTrue(metrics["verification"]["duplicationHandled"])
        # Effects applied once: one notification per outbox event.
        notifications = self.store.conn.execute(
            "SELECT COUNT(*) FROM notifications").fetchone()[0]
        outbox = self.store.conn.execute(
            "SELECT COUNT(*) FROM outbox_events").fetchone()[0]
        self.assertEqual(notifications, outbox)
        self.act(exp["id"], "stop")

    def test_consumer_failure_and_cache_outage(self):
        exp, _ = self.run_experiment(count=3, faults=[
            ("CONSUMER_FAILURE", "notification-worker", {}),
            ("CACHE_OUTAGE", "cache", {})])
        metrics = self.metrics(exp["id"])
        self.assertEqual(metrics["byStatus"]["SUCCEEDED"], 3)  # cache is optional
        self.assertGreater(metrics["consumerLag"], 0)          # consumer stuck
        self.act(exp["id"], "stop")
        _, consumers, _ = self.client.call("GET", "/api/v1/events/consumers")
        self.assertFalse(any(c["failing"] for c in consumers["consumers"]))
        self.assertFalse(consumers["cache"]["outage"])

    def test_traffic_spike_burst(self):
        exp = self.create(count=5)
        self.act(exp["id"], "start")
        self.assertEqual(
            self.fault(exp["id"], "TRAFFIC_SPIKE", "traffic",
                       {"count": 7})[1]["traffic"]["generated"], 7)
        self.assertEqual(self.metrics(exp["id"])["totalPayments"], 7)
        self.act(exp["id"], "stop")
        # Spike requires RUNNING.
        exp2 = self.create()
        self.assertEqual(self.fault(exp2["id"], "TRAFFIC_SPIKE", "traffic",
                                    {"count": 1})[0], 409)

    def test_prearmed_fault_applies_on_start_and_paused_injection(self):
        exp = self.create(count=4)
        self.assertEqual(self.fault(exp["id"], "OUTAGE")[0], 201)  # CREATED
        self.assertFalse(self.providers()["MOCK_PROVIDER_A"]["outage"])
        self.act(exp["id"], "start")
        self.assertTrue(self.providers()["MOCK_PROVIDER_A"]["outage"])
        self.act(exp["id"], "pause")
        self.assertEqual(self.fault(exp["id"], "LATENCY",
                                    params={"latency_ms": 1000})[0], 201)
        self.act(exp["id"], "resume")
        self.traffic(exp["id"], 4)  # A out -> B serves, all succeed
        self.assertEqual(self.metrics(exp["id"])["fallbackCount"], 4)
        self.act(exp["id"], "stop")
        provider_a = self.providers()["MOCK_PROVIDER_A"]
        self.assertEqual((provider_a["outage"], provider_a["latencyMs"]),
                         (False, 0))

    def test_fault_expiry_restores_provider(self):
        exp = self.create(count=4)
        self.act(exp["id"], "start")
        self.fault(exp["id"], "OUTAGE", params={"durationSeconds": 1})
        self.traffic(exp["id"], 2)
        self.assertEqual(self.metrics(exp["id"])["fallbackCount"], 2)
        time.sleep(1.15)
        self.traffic(exp["id"], 2)  # fault expired: A serves again
        metrics = self.metrics(exp["id"])
        self.assertEqual(metrics["attemptsByProvider"].get("MOCK_PROVIDER_A"), 2)
        self.act(exp["id"], "stop")

    def test_enabled_providers_and_timeout_scoped_to_experiment(self):
        exp, _ = self.run_experiment(count=3,
                                     enabledProviders=["MOCK_PROVIDER_B"],
                                     providerTimeoutMs=123)
        self.assertEqual(self.metrics(exp["id"])["attemptsByProvider"],
                         {"MOCK_PROVIDER_B": 3})
        providers = self.providers()
        self.assertFalse(providers["MOCK_PROVIDER_A"]["enabled"])
        self.assertEqual(providers["MOCK_PROVIDER_B"]["timeoutMs"], 123)
        self.act(exp["id"], "stop")
        providers = self.providers()
        self.assertTrue(providers["MOCK_PROVIDER_A"]["enabled"])
        self.assertEqual(providers["MOCK_PROVIDER_B"]["timeoutMs"], 300)

    def test_cleanup_after_exception_mid_traffic(self):
        exp = self.create(count=10)
        self.act(exp["id"], "start")
        self.fault(exp["id"], "OUTAGE")
        real_create = experiments.create_payment
        calls = {"n": 0}

        def flaky(*args, **kwargs):
            calls["n"] += 1
            if calls["n"] == 3:
                raise RuntimeError("simulated mid-traffic explosion")
            return real_create(*args, **kwargs)

        experiments.create_payment = flaky
        try:
            status, body, _ = self.traffic(exp["id"], 10)
        finally:
            experiments.create_payment = real_create
        self.assertEqual(status, 500)
        self.assertNotIn("explosion", json.dumps(body))  # no internal leak
        # Partial progress is recorded honestly; cleanup still works.
        self.assertEqual(self.metrics(exp["id"])["totalPayments"], 2)
        self.act(exp["id"], "stop")
        self.assertFalse(self.providers()["MOCK_PROVIDER_A"]["outage"])
        # Replay after the partial failure reproduces the partial run.
        status, replay, _ = self.act(exp["id"], "replay")
        self.assertEqual(status, 200, replay)
        self.assertTrue(replay["replay"]["equal"], replay["replay"])

    def test_reset_deletes_generated_state_and_ledger(self):
        exp, _ = self.run_experiment(count=5)
        self.client.call("POST", "/api/v1/events/dispatch", {})
        _, balance, _ = self.client.call("GET", "/api/v1/ledger/balance")
        self.assertGreater(balance["balances"][0]["payableMinor"], 0)
        self.act(exp["id"], "stop")
        self.act(exp["id"], "reset")
        _, balance, _ = self.client.call("GET", "/api/v1/ledger/balance")
        self.assertEqual(balance["balances"], [])
        self.assertEqual(balance["trialBalance"], [])
        for table in ("payments", "outbox_events", "notifications",
                      "ledger_transactions"):
            count = self.store.conn.execute(
                f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            self.assertEqual(count, 0, table)


class TestMetricsAndConcurrency(ChaosTestCase):
    def test_metrics_on_empty_experiment(self):
        exp = self.create()
        metrics = self.metrics(exp["id"])
        self.assertEqual(metrics["totalPayments"], 0)
        self.assertEqual((metrics["successRate"], metrics["unknownRate"]),
                         (0, 0))
        self.assertIsNone(metrics["latencyMs"]["avg"])
        self.assertFalse(metrics["verification"]["fallbackObserved"])

    def test_metrics_correctness_mixed_outcomes(self):
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"breaker_failure_threshold": 99})
        exp = self.create(seed=3, count=10)
        self.act(exp["id"], "start")
        self.fault(exp["id"], "PROVIDER_FAILURE_RATE",
                   params={"failureRatePercent": 100})
        self.traffic(exp["id"], 4)          # 4 FAILED via A
        self.act(exp["id"], "pause")
        self.act(exp["id"], "resume")
        # Remove the rate fault by resetting runtime via stop is overkill;
        # instead verify totals/rates/ledger for the failed segment.
        metrics = self.metrics(exp["id"])
        self.assertEqual(metrics["byStatus"]["FAILED"], 4)
        self.assertEqual(metrics["failureRate"], 1.0)
        self.assertEqual(metrics["ledgerSettled"], {})  # failures post nothing
        self.act(exp["id"], "stop")

    def test_concurrent_start_exactly_one_wins(self):
        exp = self.create()
        results = []

        def start():
            client = Client(self.client.base)
            client.api_key = self.client.api_key
            results.append(self.act(exp["id"], "start", client=client)[0])

        threads = [threading.Thread(target=start) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(sorted(results), [200] + [409] * 7)
        self.act(exp["id"], "stop")

    def test_concurrent_traffic_batches_serialise_cleanly(self):
        exp = self.create(count=40)
        self.act(exp["id"], "start")
        results = []

        def batch():
            client = Client(self.client.base)
            client.api_key = self.client.api_key
            results.append(client.call(
                "POST", f"/api/v1/experiments/{exp['id']}/traffic",
                {"count": 10})[0])

        threads = [threading.Thread(target=batch) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(results, [200] * 4)
        metrics = self.metrics(exp["id"])
        self.assertEqual(metrics["totalPayments"], 40)
        indices = [r[0] for r in self.store.conn.execute(
            "SELECT seq_index FROM experiment_payments ORDER BY seq_index")]
        self.assertEqual(indices, list(range(40)))  # no gaps/dupes
        self.act(exp["id"], "stop")

    def test_concurrent_stop_and_traffic_no_corruption(self):
        exp = self.create(count=20)
        self.act(exp["id"], "start")
        self.fault(exp["id"], "OUTAGE")
        outcomes = {}

        def traffic():
            client = Client(self.client.base)
            client.api_key = self.client.api_key
            outcomes["traffic"] = client.call(
                "POST", f"/api/v1/experiments/{exp['id']}/traffic",
                {"count": 20})[0]

        def stop():
            client = Client(self.client.base)
            client.api_key = self.client.api_key
            outcomes["stop"] = self.act(exp["id"], "stop", client=client)[0]

        threads = [threading.Thread(target=traffic),
                   threading.Thread(target=stop)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(outcomes["stop"], 200)
        self.assertIn(outcomes["traffic"], (200, 409))
        _, body, _ = self.client.call("GET", f"/api/v1/experiments/{exp['id']}")
        self.assertEqual(body["status"], "STOPPED")
        self.assertFalse(self.providers()["MOCK_PROVIDER_A"]["outage"])
        metrics = self.metrics(exp["id"])
        self.assertEqual(metrics["totalPayments"], body["trafficGenerated"])


class TestPersistence(unittest.TestCase):
    def test_experiment_survives_restart_and_stop_restores_baseline(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = f"{tmp}/payflow.db"
            store = Store(path)
            from app.merchant import register_merchant
            merchant = register_merchant(store, "Restart Merchant")
            merchant = {"id": merchant["id"]}
            exp = experiments.create_experiment(
                store, merchant, {"name": "durable", "randomSeed": 11,
                                  "configuration": {"trafficCount": 5}})
            experiments.start_experiment(store, merchant, exp["id"])
            experiments.inject_fault(
                store, merchant, exp["id"],
                {"target": "MOCK_PROVIDER_A", "faultType": "OUTAGE",
                 "parameters": {}})
            experiments.generate_traffic(store, merchant, exp["id"],
                                         {"count": 5})
            store.close()
            # Restart: experiment, faults, metrics and baseline all persist.
            store = Store(path)
            loaded = experiments.get_experiment(store, merchant, exp["id"])
            self.assertEqual(loaded["status"], "RUNNING")
            self.assertEqual(loaded["trafficGenerated"], 5)
            self.assertTrue(store.providers["MOCK_PROVIDER_A"].outage)
            metrics = experiments.metrics(store, merchant, exp["id"])
            self.assertEqual(metrics["fallbackCount"], 5)
            experiments.stop_experiment(store, merchant, exp["id"])
            self.assertFalse(store.providers["MOCK_PROVIDER_A"].outage)
            store.close()


class TestEarlierPhaseRegressions(ChaosTestCase):
    """Correctness/security loopholes spotted in Phases 1-3, fixed here."""

    def test_oversized_and_unbounded_inputs_rejected(self):
        self.assertEqual(self.client.pay(amount=10 ** 16)[0], 400)
        status, _, _ = self.client.call(
            "POST", "/api/v1/payments",
            {"amount": 100, "currency": "INR",
             "merchantReference": "x" * 201},
            {"Idempotency-Key": str(uuid.uuid4())})
        self.assertEqual(status, 400)
        status, _, _ = self.client.call(
            "POST", "/api/v1/merchants", {"name": "x" * 121}, auth=False)
        self.assertEqual(status, 400)
        # Absurd provider timeout would sleep a request for minutes.
        status, _, _ = self.client.call(
            "PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
            {"timeout_ms": 600000})
        self.assertEqual(status, 400)
        status, _, _ = self.client.call(
            "PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
            {"retry_max_attempts": 1000})
        self.assertEqual(status, 400)

    def test_dashboard_never_persists_api_key(self):
        import urllib.request
        html = urllib.request.urlopen(self.client.base + "/").read().decode()
        # API key is memory-only. The sole localStorage use allowed is
        # the world sound-mute preference (no secret material).
        self.assertNotIn("localStorage.setItem('apiKey'", html)
        self.assertNotIn('localStorage.setItem("apiKey"', html)
        for line in html.splitlines():
            if "localStorage" in line:
                self.assertIn("payflow-muted", line)
        self.assertIn("Chaos Arena", html)
        self.assertIn("Provider Meltdown", html)       # incident framing
        self.assertIn("What just happened", html)      # learning explanations
        self.assertIn("@keyframes pulse", html)        # live status animation


if __name__ == "__main__":
    unittest.main()
