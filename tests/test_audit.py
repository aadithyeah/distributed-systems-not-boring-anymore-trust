"""Adversarial audit regression suite (ADR 0009).

Each test pins a loophole found by probing the live server / fuzzing
the simulators during the audit phase, so it cannot regress silently.
"""
import http.client
import json
import os
import random
import tempfile
import unittest
import urllib.error
import urllib.request

from app import ops
from app.errors import ApiError
from app.simulators import ConsensusSim, ReplicationSim
from app.store import Store
from tests.test_api import ApiTestCase, Client


def raw_call(client, method, path, data, headers=None):
    req = urllib.request.Request(client.base + path, method=method)
    req.add_header("Content-Type", "application/json")
    if client.api_key:
        req.add_header("Authorization", "Bearer " + client.api_key)
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, data=data, timeout=10) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"{}")


class TestMoneyIntegrity(ApiTestCase):
    def _experiment_with_traffic(self):
        status, exp, _ = self.client.call(
            "POST", "/api/v1/experiments",
            {"name": "audit", "configuration": {
                "trafficCount": 2, "amountMinMinor": 1000,
                "amountMaxMinor": 1000}})
        self.assertEqual(status, 201, exp)
        self.client.call("POST", f"/api/v1/experiments/{exp['id']}/start",
                         {"generateTraffic": True})
        self.client.call("POST", f"/api/v1/experiments/{exp['id']}/stop", {})
        return exp["id"]

    def test_reset_after_settlement_cannot_drive_payable_negative(self):
        exp_id = self._experiment_with_traffic()
        _, balance, _ = self.client.call("GET", "/api/v1/ledger/balance")
        payable = balance["balances"][0]["payableMinor"]
        self.assertEqual(payable, 2000)
        status, _, _ = self.client.call(
            "POST", "/api/v1/settlements",
            {"amountMinor": payable, "currency": "INR"},
            {"Idempotency-Key": "audit-settle-all"})
        self.assertEqual(status, 201)
        status, body, _ = self.client.call(
            "POST", f"/api/v1/experiments/{exp_id}/reset", {})
        self.assertEqual(status, 409, body)
        self.assertEqual(body["error"]["code"], "SETTLED_FUNDS")
        _, balance, _ = self.client.call("GET", "/api/v1/ledger/balance")
        self.assertEqual(balance["balances"][0]["payableMinor"], 0)
        self.assertTrue(all(t["balanced"]
                            for t in balance["trialBalance"]))

    def test_replay_after_settlement_also_guarded(self):
        exp_id = self._experiment_with_traffic()
        self.client.call(
            "POST", "/api/v1/settlements",
            {"amountMinor": 2000, "currency": "INR"},
            {"Idempotency-Key": "audit-settle-replay"})
        status, body, _ = self.client.call(
            "POST", f"/api/v1/experiments/{exp_id}/replay", {})
        self.assertEqual(status, 409, body)

    def test_reset_still_works_when_payable_covers_it(self):
        # Non-experiment money covering the settlement: deletion of
        # experiment credits cannot drive payable negative, allowed.
        exp_id = self._experiment_with_traffic()
        self.client.pay(amount=5000)
        self.client.call(
            "POST", "/api/v1/settlements",
            {"amountMinor": 2000, "currency": "INR"},
            {"Idempotency-Key": "audit-settle-covered"})
        status, _, _ = self.client.call(
            "POST", f"/api/v1/experiments/{exp_id}/reset", {})
        self.assertEqual(status, 200)
        _, balance, _ = self.client.call("GET", "/api/v1/ledger/balance")
        self.assertEqual(balance["balances"][0]["payableMinor"], 3000)

    def test_recon_resolution_not_proposed_on_contradictory_row(self):
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"behaviour": "timeout"})
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_B",
                         {"behaviour": "timeout"})
        _, payment, _ = self.client.pay(amount=700)
        self.assertEqual(payment["status"], "UNKNOWN")
        for code in ("MOCK_PROVIDER_A", "MOCK_PROVIDER_B"):
            self.client.call("PATCH", f"/api/v1/providers/{code}",
                             {"behaviour": "success"})
        # Provider row disagrees on status AND amount: contradictory
        # evidence must not auto-propose a full-amount resolution.
        _, imported, _ = self.client.call(
            "POST", "/api/v1/reconciliation/imports",
            {"provider": payment["providerCode"], "rows": [{
                "paymentId": payment["id"], "amountMinor": 701,
                "currency": "INR", "status": "SUCCEEDED"}]})
        _, run, _ = self.client.call(
            "POST", "/api/v1/reconciliation/runs",
            {"importId": imported["id"]})
        self.assertEqual(run["summary"]["proposedResolutions"], 0, run)
        _, applied, _ = self.client.call(
            "POST",
            f"/api/v1/reconciliation/runs/{run['id']}/apply-resolutions",
            {})
        self.assertEqual(applied["appliedCount"], 0)
        _, after, _ = self.client.call(
            "GET", f"/api/v1/payments/{payment['id']}")
        self.assertEqual(after["status"], "UNKNOWN")

    def test_restart_recovers_stuck_processing_as_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "payflow.db")
            store = Store(path)
            from app.merchant import register_merchant
            merchant = register_merchant(store, "Crash Test")
            store.conn.execute(
                "INSERT INTO payments(id, merchant_id, amount, currency,"
                " merchant_reference, description, status,"
                " idempotency_key, payload_fingerprint, created_at,"
                " updated_at) VALUES ('p1', ?, 100, 'INR', 'r', '',"
                " 'PROCESSING', 'k1', 'fp', 't', 't')", (merchant["id"],))
            store.close()
            reopened = Store(path)
            try:
                payment = reopened.get_payment_row("p1")
                self.assertEqual(payment["status"], "UNKNOWN")
                history = reopened.history_for("p1")
                self.assertEqual(history[-1]["toStatus"], "UNKNOWN")
            finally:
                reopened.close()


class TestInputAbuse(ApiTestCase):
    def test_chaos_latency_bounded_and_typed(self):
        for params in ({"latency_ms": 10 ** 12}, {"latency_ms": True},
                       {"latency_ms": -1}):
            status, _, _ = self.client.call(
                "POST", "/api/v1/chaos/faults",
                {"target": "MOCK_PROVIDER_A", "faultType": "LATENCY",
                 "parameters": params})
            self.assertEqual(status, 400, params)
        status, _, _ = self.client.call(
            "POST", "/api/v1/chaos/faults",
            {"target": "MOCK_PROVIDER_A", "faultType": 123})
        self.assertEqual(status, 400)
        status, _, _ = self.client.call(
            "POST", "/api/v1/chaos/faults",
            {"target": "MOCK_PROVIDER_A", "faultType": "OUTAGE",
             "parameters": [1, 2]})
        self.assertEqual(status, 400)

    def test_strict_json_rejects_duplicates_constants_and_depth(self):
        status, _ = raw_call(
            self.client, "POST", "/api/v1/payments",
            b'{"amount":100,"amount":999999,"currency":"INR",'
            b'"merchantReference":"x"}', {"Idempotency-Key": "dup"})
        self.assertEqual(status, 400)
        status, _ = raw_call(
            self.client, "POST", "/api/v1/payments",
            b'{"amount":NaN,"currency":"INR","merchantReference":"x"}',
            {"Idempotency-Key": "nan"})
        self.assertEqual(status, 400)
        deep = (b'{"amount":100,"currency":"INR",'
                b'"merchantReference":"x","junk":'
                + b"[" * 5000 + b"]" * 5000 + b"}")
        status, _ = raw_call(self.client, "POST", "/api/v1/payments",
                             deep, {"Idempotency-Key": "deep"})
        self.assertEqual(status, 400)

    def test_idempotency_key_and_resolve_reason_bounded(self):
        status, _, _ = self.client.pay(key="k" * 5000)
        self.assertEqual(status, 400)
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"behaviour": "timeout"})
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_B",
                         {"behaviour": "timeout"})
        _, payment, _ = self.client.pay()
        for reason in ({"x": 1}, "x" * 501, 42):
            status, _, _ = self.client.call(
                "POST", f"/api/v1/payments/{payment['id']}/resolve",
                {"outcome": "SUCCEEDED", "reason": reason})
            self.assertEqual(status, 400, reason)

    def test_merchant_name_rejects_control_and_bidi(self):
        for name in ("a\r\nInjected: x", "a\x00b", "‮evil"):
            status, _, _ = self.client.call(
                "POST", "/api/v1/merchants", {"name": name}, auth=False)
            self.assertEqual(status, 400, repr(name))

    def test_experiment_fault_params_whitelisted(self):
        _, exp, _ = self.client.call(
            "POST", "/api/v1/experiments",
            {"name": "junk", "configuration": {"trafficCount": 1}})
        self.client.call("POST", f"/api/v1/experiments/{exp['id']}/start",
                         {})
        status, fault, _ = self.client.call(
            "POST", f"/api/v1/experiments/{exp['id']}/faults",
            {"faultType": "OUTAGE", "target": "MOCK_PROVIDER_A",
             "parameters": {"junk": "x" * 100000}})
        self.assertEqual(status, 201)
        self.assertEqual(fault["parameters"], {})
        status, _, _ = self.client.call(
            "POST", f"/api/v1/experiments/{exp['id']}/faults",
            {"faultType": 123})
        self.assertEqual(status, 400)
        self.client.call("POST", f"/api/v1/experiments/{exp['id']}/stop",
                         {})

    def test_mentor_choice_names_bounded(self):
        status, _, _ = self.client.call(
            "POST", "/api/v1/copilot/evaluate-design",
            {"choices": {"x" * 5000: True}})
        self.assertEqual(status, 400)


class TestHttpPlumbing(ApiTestCase):
    def test_get_body_cannot_smuggle_next_request(self):
        port = self.server.server_address[1]
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        body = b'{"x":1}'
        conn.request("GET", "/api/v1/providers", body=body, headers={
            "Authorization": "Bearer " + self.client.api_key,
            "Content-Length": str(len(body))})
        resp = conn.getresponse()
        self.assertEqual(resp.status, 200)
        resp.read()
        conn.request("GET", "/health")
        resp = conn.getresponse()
        self.assertEqual(resp.status, 200)
        self.assertEqual(json.loads(resp.read())["status"], "UP")
        conn.close()

    def test_unsupported_method_is_sanitised_405(self):
        status, body = raw_call(self.client, "TRACE",
                                "/api/v1/providers", None)
        self.assertEqual(status, 405)
        self.assertEqual(body["error"]["code"], "METHOD_NOT_ALLOWED")

    def test_failed_auth_rate_limited(self):
        self.store.authfail_limit_per_minute = 3
        bad = Client(self.client.base)
        bad.api_key = "pf_live_wrong"
        codes = [bad.call("GET", "/api/v1/providers")[0]
                 for _ in range(6)]
        self.assertIn(429, codes)
        self.assertEqual(codes[0], 401)


class TestIsolation(ApiTestCase):
    def test_foreign_merchant_cannot_sabotage_active_experiment(self):
        _, exp, _ = self.client.call(
            "POST", "/api/v1/experiments",
            {"name": "mine", "configuration": {"trafficCount": 1}})
        self.client.call("POST", f"/api/v1/experiments/{exp['id']}/start",
                         {})
        self.client.call(
            "POST", f"/api/v1/experiments/{exp['id']}/faults",
            {"faultType": "OUTAGE", "target": "MOCK_PROVIDER_A"})
        other = Client(self.client.base)
        other.register()
        for method, path, body in (
                ("POST", "/api/v1/chaos/reset", {}),
                ("POST", "/api/v1/chaos/faults",
                 {"target": "MOCK_PROVIDER_B", "faultType": "OUTAGE"}),
                ("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                 {"outage": False, "enabled": True})):
            status, resp, _ = other.call(method, path, body)
            self.assertEqual(status, 409, (path, resp))
        _, providers, _ = self.client.call("GET", "/api/v1/providers")
        self.assertTrue(providers["providers"][0]["outage"])
        self.client.call("POST", f"/api/v1/experiments/{exp['id']}/stop",
                         {})
        status, _, _ = other.call("POST", "/api/v1/chaos/reset", {})
        self.assertEqual(status, 200)

    def test_redeliver_requires_existing_delivery(self):
        _, payment, _ = self.client.pay()
        _, events, _ = self.client.call("GET", "/api/v1/events")
        event_id = events["events"][-1]["id"]
        # Unpublished: no delivery row exists yet.
        status, _, _ = self.client.call(
            "POST", "/api/v1/events/redeliver",
            {"consumer": "notification-worker", "eventId": event_id})
        self.assertEqual(status, 404)
        status, _, _ = self.client.call(
            "POST", "/api/v1/events/redeliver",
            {"consumer": 123, "eventId": ["x"]})
        self.assertEqual(status, 404)
        self.client.call("POST", "/api/v1/events/dispatch", {})
        status, _, _ = self.client.call(
            "POST", "/api/v1/events/redeliver",
            {"consumer": "notification-worker", "eventId": event_id})
        self.assertEqual(status, 200)


class TestSimulatorsAudit(unittest.TestCase):
    def test_no_two_leaders_same_term_under_fuzz(self):
        for seed in range(60):
            rng = random.Random(seed)
            sim = ConsensusSim(nodes=rng.choice([3, 4, 5]), seed=seed,
                               mode=rng.choice(["CP", "AP"]))
            for step in range(150):
                op = rng.randrange(6)
                try:
                    if op == 0:
                        sim.advance(rng.randint(1, 10))
                    elif op == 1:
                        sim.write(f"v{step}")
                    elif op == 2:
                        ids = [n["id"] for n in sim.nodes]
                        rng.shuffle(ids)
                        cut = rng.randint(1, len(ids) - 1)
                        sim.set_partition([ids[:cut], ids[cut:]])
                    elif op == 3:
                        sim.heal()
                    elif op == 4:
                        sim.set_node_alive(
                            rng.choice(sim.nodes)["id"],
                            rng.random() < 0.7)
                    else:
                        sim.write(f"w{step}",
                                  rng.choice(sim.nodes)["id"])
                except ApiError:
                    pass
                terms = [n["term"] for n in sim.nodes
                         if n["role"] == "leader" and n["alive"]]
                self.assertEqual(len(terms), len(set(terms)),
                                 (seed, step, terms))
                if sim.mode == "CP":
                    self.assertEqual(sim.stats["divergentWrites"], 0)

    def test_ryw_session_version_validated_and_stale_honest(self):
        sim = ReplicationSim(replicas=1, lag_ticks=5, seed=1)
        sim.write("v1")
        with self.assertRaises(ApiError):
            sim.read("read-your-writes", 0, session_version=-1)
        with self.assertRaises(ApiError):
            sim.read("read-your-writes", 0, session_version="1")
        # Session version 0 is satisfied by a lagging replica, but the
        # read is still stale relative to the primary — say so.
        result = sim.read("read-your-writes", 0, session_version=0)
        self.assertTrue(result["stale"])


class TestOpsBounds(unittest.TestCase):
    def test_metrics_route_cardinality_bounded(self):
        metrics = ops.Metrics()
        for i in range(600):
            metrics.record("GET", f"/junk/{i}", 404, 1)
        self.assertLessEqual(len(metrics.by_route), 501)

    def test_dashboard_masks_api_key_in_output(self):
        from app.dashboard import HTML
        self.assertIn("k==='apiKey'", HTML)
        self.assertIn("(masked)", HTML)


if __name__ == "__main__":
    unittest.main()
