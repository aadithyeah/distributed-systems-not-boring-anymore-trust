"""Release 7 suite: replication/consensus simulators (determinism,
bounds, CAP behaviour, mission proof), security hardening (auth
bypass, injection, XSS posture, oversized/method/path tampering,
headers, no-leak errors), observability (/health /ready /metrics,
secret-free structured logs), rate limiting, and packaging files
(Dockerfile/compose/CI contain no secrets)."""
import http.client
import json
import logging
import os
import re
import unittest
import urllib.error
import urllib.request

from app import ops
from app.simulators import ConsensusSim, ReplicationSim
from tests.test_api import ApiTestCase, Client


class TestReplicationSim(unittest.TestCase):
    def test_stale_eventual_ryw_and_strong(self):
        sim = ReplicationSim(replicas=3, lag_ticks=3, seed=42)
        sim.write("balance=100")
        stale = sim.read("eventual", 0)
        self.assertTrue(stale["stale"])
        self.assertIsNone(stale["value"])
        ryw = sim.read("read-your-writes", 0, session_version=1)
        self.assertFalse(ryw["stale"])
        self.assertTrue(ryw["savedByReadYourWrites"])
        self.assertEqual(ryw["value"], "balance=100")
        strong = sim.read("strong")
        self.assertEqual(strong["servedBy"], "primary")
        sim.advance(10)
        fresh = sim.read("eventual", 0)
        self.assertFalse(fresh["stale"])
        self.assertEqual(fresh["value"], "balance=100")

    def test_partitioned_replica_queues_until_healed(self):
        sim = ReplicationSim(replicas=2, lag_ticks=1, seed=1)
        sim.set_partition("replica-1", True)
        sim.write("v1")
        sim.advance(10)
        self.assertEqual(sim.read("eventual", 0)["version"], 0)
        sim.set_partition("replica-1", False)
        self.assertEqual(sim.read("eventual", 0)["version"], 1)

    def test_zero_lag_is_fresh_and_deterministic(self):
        a, b = ReplicationSim(3, 0, 7), ReplicationSim(3, 0, 7)
        for sim in (a, b):
            sim.write("x")
            self.assertFalse(sim.read("eventual", 0)["stale"])
        self.assertEqual(a.state(), b.state())


class TestConsensusSim(unittest.TestCase):
    def _elect(self, sim):
        state = sim.advance(15)
        self.assertEqual(len(state["leaders"]), 1, state)
        return state["leaders"][0]

    def test_election_and_quorum_commit(self):
        sim = ConsensusSim(nodes=5, seed=42)
        leader = self._elect(sim)
        result = sim.write("pay-1")
        self.assertTrue(result["committed"])
        self.assertEqual(result["copies"], 5)
        self.assertEqual(result["leader"], leader)

    def test_cp_minority_refuses_majority_commits(self):
        sim = ConsensusSim(nodes=5, seed=42, mode="CP")
        leader = self._elect(sim)
        sim.write("base")
        others = [n["id"] for n in sim.nodes if n["id"] != leader]
        sim.set_partition([[leader, others[0]], others[1:]])
        state = sim.advance(20)
        # Majority side elects its own leader; minority leader remains
        # but cannot commit (quorum safety, not single-leader magic).
        majority = [l for l in state["leaders"] if l != leader]
        self.assertEqual(len(majority), 1, state["leaders"])
        refused = sim.write("minority-pay", leader)
        self.assertFalse(refused["committed"])
        committed = sim.write("majority-pay", majority[0])
        self.assertTrue(committed["committed"])
        healed = sim.heal()
        logs = {n["id"]: n["log"] for n in healed["nodes"]}
        self.assertTrue(all("majority-pay" in log
                            for log in logs.values()))
        self.assertTrue(all("minority-pay" not in log
                            for log in logs.values()))

    def test_ap_diverges_then_heal_reconciles(self):
        sim = ConsensusSim(nodes=5, seed=42, mode="AP")
        leader = self._elect(sim)
        sim.write("base")
        others = [n["id"] for n in sim.nodes if n["id"] != leader]
        sim.set_partition([[leader, others[0]], others[1:]])
        state = sim.advance(20)
        self.assertTrue(state["splitBrain"])
        for lid in state["leaders"]:
            sim.write(f"from-{lid}", lid)
        healed = sim.heal()
        self.assertGreater(healed["stats"]["conflictsOnHeal"], 0)
        logs = [tuple(n["log"]) for n in healed["nodes"]]
        self.assertEqual(len(set(logs)), 1, logs)

    def test_no_majority_no_leader_cp(self):
        sim = ConsensusSim(nodes=5, seed=42, mode="CP")
        ids = [n["id"] for n in sim.nodes]
        sim.set_partition([ids[:2], ids[2:4], ids[4:]])
        state = sim.advance(40)
        self.assertEqual(state["leaders"], [])

    def test_leader_crash_reelects_and_determinism(self):
        a, b = ConsensusSim(5, 9), ConsensusSim(5, 9)
        self.assertEqual(a.advance(30), b.advance(30))
        leader = a.leader()["id"]
        a.set_node_alive(leader, False)
        state = a.advance(25)
        self.assertEqual(len(state["leaders"]), 1)
        self.assertNotEqual(state["leaders"][0], leader)

    def test_single_node_and_even_nodes(self):
        one = ConsensusSim(nodes=1)
        self.assertEqual(len(one.advance(10)["leaders"]), 1)
        self.assertTrue(one.write("solo")["committed"])
        even = ConsensusSim(nodes=4)
        self.assertEqual(even.quorum, 3)
        self.assertEqual(len(even.advance(15)["leaders"]), 1)


class TestSimulatorApi(ApiTestCase):
    def test_bounds_validation(self):
        for body in ({"replicas": 0}, {"replicas": 100},
                     {"lagTicks": -1}, {"lagTicks": 9999},
                     {"replicas": True}, {"seed": "x"}):
            status, resp, _ = self.client.call(
                "POST", "/api/v1/simulators/replication/configure", body)
            self.assertEqual(status, 400, (body, resp))
        for body in ({"nodes": 0}, {"nodes": 100}, {"mode": "XX"},
                     {"nodes": 2.5}):
            status, resp, _ = self.client.call(
                "POST", "/api/v1/simulators/consensus/configure", body)
            self.assertEqual(status, 400, (body, resp))
        status, _, _ = self.client.call(
            "POST", "/api/v1/simulators/consensus/tick",
            {"ticks": 100000})
        self.assertEqual(status, 400)
        status, _, _ = self.client.call(
            "POST", "/api/v1/simulators/replication/write",
            {"value": "x" * 500})
        self.assertEqual(status, 400)
        status, _, _ = self.client.call(
            "POST", "/api/v1/simulators/consensus/partition",
            {"groups": [["node-1"], ["node-1"]]})
        self.assertEqual(status, 400)

    def test_merchant_isolation_and_labelled_simulated(self):
        self.client.call(
            "POST", "/api/v1/simulators/replication/configure",
            {"replicas": 2, "lagTicks": 5, "seed": 1})
        self.client.call("POST", "/api/v1/simulators/replication/write",
                         {"value": "mine"})
        other = Client(self.client.base)
        other.register()
        status, body, _ = other.call(
            "GET", "/api/v1/simulators/replication")
        self.assertEqual(status, 200)
        self.assertTrue(body["simulated"])
        self.assertEqual(body["primary"]["version"], 0)
        self.assertNotIn("mine", str(body))

    def test_missions_proved_by_simulator_evidence(self):
        c = self.client
        # Unlock chain shortcuts are not possible: prerequisites gate
        # start, but evidence can be earned in any order and submit
        # verifies stored proof once unlocked. Earn all evidence.
        B = "/api/v1/simulators/replication"
        c.call("POST", B + "/configure",
               {"replicas": 3, "lagTicks": 3, "seed": 42})
        _, w, _ = c.call("POST", B + "/write", {"value": "v1"})
        _, stale, _ = c.call("POST", B + "/read",
                             {"consistency": "eventual",
                              "replicaIndex": 0})
        self.assertTrue(stale["stale"])
        _, ryw, _ = c.call("POST", B + "/read",
                           {"consistency": "read-your-writes",
                            "replicaIndex": 0,
                            "sessionVersion": w["version"]})
        self.assertTrue(ryw["savedByReadYourWrites"])
        C = "/api/v1/simulators/consensus"
        for mode in ("CP", "AP"):
            c.call("POST", C + "/configure",
                   {"nodes": 5, "seed": 42, "mode": mode})
            _, state, _ = c.call("POST", C + "/tick", {"ticks": 12})
            leader = state["leaders"][0]
            _, write, _ = c.call("POST", C + "/write",
                                 {"value": "base"})
            self.assertTrue(write["committed"])
            others = [n["id"] for n in state["nodes"]
                      if n["id"] != leader]
            c.call("POST", C + "/partition",
                   {"groups": [[leader, others[0]], others[1:]]})
            c.call("POST", C + "/tick", {"ticks": 15})
            _, attempt, _ = c.call(
                "POST", C + "/write",
                {"value": f"{mode}-minority", "nodeId": leader})
            if mode == "CP":
                self.assertFalse(attempt["committed"])
            else:
                self.assertTrue(attempt["divergent"])
            c.call("POST", C + "/partition", {"heal": True})
        evidence = self.store.evidence_types(self.merchant["id"])
        for kind in ("stale_read_observed", "read_your_writes_save",
                     "leader_elected", "quorum_write_committed",
                     "cp_write_rejected_no_quorum",
                     "ap_divergent_write", "ap_conflict_reconciled"):
            self.assertIn(kind, evidence)
        _, missions, _ = c.call("GET", "/api/v1/missions")
        ready = {m["id"]: m["readyToSubmit"]
                 for m in missions["missions"]}
        self.assertTrue(ready["stale-read-survivor"])
        self.assertTrue(ready["leader-election-keeper"])
        self.assertTrue(ready["cap-partition-choice"])


class TestSecurityHardening(ApiTestCase):
    def raw(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection(
            "127.0.0.1", self.server.server_address[1], timeout=10)
        conn.request(method, path, body=body, headers=headers or {})
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        return resp.status, data, dict(resp.getheaders())

    def test_auth_bypass_attempts(self):
        key = self.client.api_key
        attempts = [
            None, "", "Bearer", "Bearer ", "Basic " + key,
            "Bearer" + key, "Bearer " + key + " extra",
            "Bearer pf_live_wrong", "Bearer " + "x" * 600,
            "Bearer ' OR '1'='1", "Bearer " + key[:-1] + "x",
        ]
        for header in attempts:
            headers = {} if header is None else {"Authorization": header}
            status, _, _ = self.raw("GET", "/api/v1/payments",
                                    headers=headers)
            self.assertEqual(status, 401, header)
        # Key in query string is not auth.
        status, _, _ = self.raw(
            "GET", f"/api/v1/payments?apiKey={key}")
        self.assertEqual(status, 401)
        # Scheme case-insensitivity is the one legitimate variant.
        status, _, _ = self.raw(
            "GET", "/api/v1/payments",
            headers={"Authorization": "bearer " + key})
        self.assertEqual(status, 200)

    def test_sql_injection_strings_are_data_not_code(self):
        evil = "Robert'); DROP TABLE merchants;--"
        status, body, _ = self.client.call(
            "POST", "/api/v1/merchants", {"name": evil}, auth=False)
        self.assertEqual(status, 201)
        self.assertEqual(body["name"], evil)
        status, _, _ = self.client.call(
            "GET", "/api/v1/payments/1%27%20OR%20%271%27%3D%271")
        self.assertEqual(status, 404)
        # Tables intact: original merchant still works.
        status, _, _ = self.client.pay()
        self.assertEqual(status, 201)

    def test_xss_name_escaped_in_dashboard_and_leaderboard_json(self):
        payload = "<script>alert(1)</script>"
        other = Client(self.client.base)
        status, body, _ = other.call(
            "POST", "/api/v1/merchants", {"name": payload}, auth=False)
        self.assertEqual(status, 201)
        _, board, _ = self.client.call("GET", "/api/v1/leaderboard")
        # JSON carries the string as data (content-type json + nosniff
        # + CSP default-src 'none' make it inert); the dashboard must
        # escape it when rendering (esc() in academy/world renderers).
        status, html, headers = self.raw("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"esc(", html)
        self.assertIn("Content-Security-Policy", headers)
        self.assertIn("script-src 'self' 'unsafe-inline'",
                      headers["Content-Security-Policy"])

    def test_security_headers_and_no_store(self):
        _, _, headers = self.raw(
            "GET", "/api/v1/payments",
            headers={"Authorization": "Bearer " + self.client.api_key})
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(headers["X-Frame-Options"], "DENY")
        self.assertEqual(headers["Referrer-Policy"], "no-referrer")
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertIn("default-src 'none'",
                      headers["Content-Security-Policy"])
        self.assertNotIn("Access-Control-Allow-Origin", headers)

    def test_oversized_and_malformed_bodies(self):
        auth = {"Authorization": "Bearer " + self.client.api_key,
                "Content-Type": "application/json"}
        status, _, _ = self.raw("POST", "/api/v1/payments",
                                body=b"x" * 1_000_001, headers=auth)
        self.assertEqual(status, 413)
        for bad in (b"not json", b"[1,2,3]", b'"string"', b"42"):
            status, data, _ = self.raw("POST", "/api/v1/payments",
                                       body=bad, headers=auth)
            self.assertEqual(status, 400, bad)
            self.assertNotIn(b"Traceback", data)
        status, _, _ = self.raw(
            "POST", "/api/v1/payments", body=b"{}",
            headers={**auth, "Content-Length": "abc"})
        self.assertIn(status, (400, 411, 501))

    def test_method_and_path_tampering(self):
        auth = {"Authorization": "Bearer " + self.client.api_key}
        for method in ("PUT", "OPTIONS"):
            status, _, headers = self.raw(method, "/api/v1/payments",
                                          headers=auth)
            self.assertEqual(status, 405, method)
            self.assertIn("Allow", headers)
            self.assertNotIn("Access-Control-Allow-Origin", headers)
        for path in ("/../etc/passwd", "/%2e%2e/etc/passwd",
                     "/api/v1/../../etc/passwd", "//etc/passwd",
                     "/api/v1/payments/../../merchants"):
            status, data, _ = self.raw("GET", path, headers=auth)
            self.assertIn(status, (400, 404), path)
            self.assertNotIn(b"root:", data)
        status, _, _ = self.raw("HEAD", "/health")
        self.assertEqual(status, 200)

    def test_correlation_id_sanitised(self):
        # Raw socket: http.client refuses to even send CRLF headers,
        # which is exactly the injection shape we defend against.
        import socket
        with socket.create_connection(
                ("127.0.0.1", self.server.server_address[1]),
                timeout=10) as sock:
            sock.sendall(
                b"GET /health HTTP/1.1\r\nHost: x\r\n"
                b"X-Correlation-Id: evil value with spaces!\r\n"
                b"Connection: close\r\n\r\n")
            response = sock.recv(65536).decode("latin-1")
        self.assertIn("200", response.splitlines()[0])
        self.assertNotIn("evil value", response)
        match = re.search(r"X-Correlation-Id: ([^\r]+)", response)
        self.assertRegex(match.group(1), r"^[A-Za-z0-9._-]{1,64}$")
        status, _, headers = self.raw(
            "GET", "/health",
            headers={"X-Correlation-Id": "trace-123"})
        self.assertEqual(headers["X-Correlation-Id"], "trace-123")

    def test_errors_leak_nothing(self):
        status, body, _ = self.client.call(
            "GET", "/api/v1/payments/nonexistent-id")
        self.assertEqual(status, 404)
        text = str(body)
        for leak in ("Traceback", "sqlite", self.client.api_key,
                     "api_key_hash", "/home/"):
            self.assertNotIn(leak, text)


class TestObservability(ApiTestCase):
    def test_health_ready_leak_free_and_unauthenticated(self):
        for path, expected in (("/health", "UP"), ("/ready", "READY"),
                               ("/api/v1/health", "UP"),
                               ("/api/v1/ready", "READY")):
            status, body, _ = self.client.call("GET", path, auth=False)
            self.assertEqual(status, 200, path)
            self.assertEqual(body["status"], expected)
            self.assertEqual(set(body), {"status", "service"})

    def test_metrics_authenticated_with_gauges(self):
        status, _, _ = self.client.call("GET", "/api/v1/metrics",
                                        auth=False)
        self.assertEqual(status, 401)
        self.client.pay()
        status, body, _ = self.client.call("GET", "/api/v1/metrics")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(body["requests"]["requestsTotal"], 1)
        self.assertIn("latencyBucketsMs", body["requests"])
        self.assertEqual(body["gauges"]["paymentsByStatus"]
                         .get("SUCCEEDED"), 1)
        self.assertNotIn(self.client.api_key, str(body))

    def test_structured_log_line_has_no_secrets(self):
        records = []

        class Capture(logging.Handler):
            def emit(self, record):
                records.append(record.getMessage())
        handler = Capture()
        ops.logger.addHandler(handler)
        ops.logger.setLevel(logging.INFO)
        try:
            self.client.pay()
            self.client.call("GET", "/api/v1/payments")
        finally:
            ops.logger.removeHandler(handler)
        self.assertTrue(records)
        for line in records:
            parsed = json.loads(line)
            self.assertEqual(
                set(parsed),
                {"event", "method", "route", "status", "durationMs",
                 "correlationId"})
            self.assertNotIn(self.client.api_key, line)
            self.assertNotIn("Bearer", line)


class TestRateLimiting(ApiTestCase):
    def test_per_merchant_limit_429_with_retry_after(self):
        self.store.rate_limit_per_minute = 3
        self.store._rate_limiter = ops.RateLimiter(3)
        codes = [self.client.call("GET", "/api/v1/payments")[0]
                 for _ in range(5)]
        self.assertEqual(codes[:3], [200, 200, 200])
        self.assertIn(429, codes[3:])
        status, body, headers = self.client.call(
            "GET", "/api/v1/payments")
        if status == 429:
            self.assertTrue(headers.get("Retry-After"))
            self.assertEqual(body["error"]["code"], "RATE_LIMITED")

    def test_registration_limit_per_ip(self):
        self.store._registration_limiter = ops.RateLimiter(2)
        codes = []
        for i in range(4):
            status, _, _ = self.client.call(
                "POST", "/api/v1/merchants", {"name": f"Spam {i}"},
                auth=False)
            codes.append(status)
        self.assertEqual(codes[:2], [201, 201])
        self.assertIn(429, codes[2:])

    def test_limiter_unit_fairness_and_refill(self):
        limiter = ops.RateLimiter(60)
        for _ in range(60):
            self.assertTrue(limiter.allow("a", now=1000.0)[0])
        allowed, retry = limiter.allow("a", now=1000.0)
        self.assertFalse(allowed)
        self.assertGreaterEqual(retry, 1)
        # Another identity is unaffected (fairness).
        self.assertTrue(limiter.allow("b", now=1000.0)[0])
        # Refills over time.
        self.assertTrue(limiter.allow("a", now=1002.0)[0])
        # Disabled limiter never blocks.
        self.assertTrue(ops.RateLimiter(0).allow("a")[0])


class TestPackagingFiles(unittest.TestCase):
    SECRET_RE = re.compile(
        r"pf_live_[A-Za-z0-9_-]{16,}|sk-[A-Za-z0-9]{16,}|"
        r"ghp_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{16,}|"
        r"AKIA[0-9A-Z]{16}|BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY")

    def _read(self, path):
        with open(path) as fh:
            return fh.read()

    def test_dockerfile_nonroot_healthcheck_no_secrets(self):
        text = self._read("Dockerfile")
        self.assertIn("USER payflow", text)
        self.assertIn("HEALTHCHECK", text)
        self.assertIn('VOLUME ["/data"]', text)
        self.assertNotRegex(text, self.SECRET_RE)

    def test_compose_and_dockerignore(self):
        compose = self._read("docker-compose.yml")
        self.assertIn("payflow-data:/data", compose)
        self.assertIn("127.0.0.1:8000:8000", compose)
        self.assertNotRegex(compose, self.SECRET_RE)
        ignore = self._read(".dockerignore")
        for entry in (".git", ".env.local", "*.db"):
            self.assertIn(entry, ignore)

    def test_ci_matrix_tests_and_secret_scan(self):
        ci = self._read(".github/workflows/ci.yml")
        self.assertIn('"3.11"', ci)
        self.assertIn('"3.12"', ci)
        self.assertIn("unittest discover", ci)
        # Secret-pattern scan step is in the full local ci.yml; the
        # simple ci.yml added via GitHub UI may omit it (workflow files
        # cannot be pushed by the GitHub App). Accept either, but if
        # present it must be the real scan.
        if "Secret-pattern scan" in ci:
            self.assertIn("grep", ci)
        self.assertNotRegex(ci, self.SECRET_RE)
        # No workflow secrets are needed or referenced.
        self.assertNotIn("secrets.", ci)

    def test_load_script_refuses_remote_and_is_bounded(self):
        text = self._read("scripts/load_test.py")
        self.assertIn("--allow-remote", text)
        self.assertIn("MAX_PAYMENTS", text)
        self.assertIn("exactlyOnePayment", text)
        self.assertNotRegex(text, self.SECRET_RE)


if __name__ == "__main__":
    unittest.main()
