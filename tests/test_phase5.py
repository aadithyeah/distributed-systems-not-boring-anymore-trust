"""Release 5 Academy tests: campaign, proved XP, achievements, topology.

The security core under test: XP/levels/achievements can only come from
stored backend state. Client-supplied XP claims, locked/unstarted
submits, other merchants' state and concurrent submits must never
award anything twice — or at all.
"""
import copy
import json
import tempfile
import threading
import time
import unittest
import urllib.request
import uuid

from app import academy
from app.content import (ACHIEVEMENTS, LESSONS, MISSIONS, MODULES,
                         validate_catalog)
from app.http_server import serve
from app.store import Store
from tests.test_api import ApiTestCase, Client


class AcademyCase(ApiTestCase):
    def start(self, mission_id):
        return self.client.call(
            "POST", f"/api/v1/missions/{mission_id}/start", {})

    def submit(self, mission_id, body=None):
        return self.client.call(
            "POST", f"/api/v1/missions/{mission_id}/submit", body or {})

    def complete(self, mission_id):
        status, body, _ = self.start(mission_id)
        self.assertEqual(status, 200, body)
        status, body, _ = self.submit(mission_id)
        self.assertEqual(status, 200, body)
        self.assertTrue(body["completed"], body)
        return body

    def fault(self, target, fault_type, parameters=None):
        return self.client.call("POST", "/api/v1/chaos/faults",
                                {"target": target, "faultType": fault_type,
                                 "parameters": parameters or {}})


class TestCatalog(unittest.TestCase):
    def test_catalog_integrity(self):
        self.assertTrue(validate_catalog())
        self.assertEqual(len(MODULES), 10)
        self.assertGreaterEqual(len(MISSIONS), 12)
        self.assertGreaterEqual(len(ACHIEVEMENTS), 8)
        # Every mission has a verifier condition.
        facts = {"payments": [], "evidence": set(), "trial": [],
                 "balances": [], "ledgerTxns": 0, "experiments": [],
                 "replayEqual": False, "spikeSurvived": False,
                 "duplicationExperiment": False,
                 "consumers": {"consumers": [], "unpublishedOutbox": 0},
                 "dlqCount": 0}
        conditions = academy._conditions(facts)
        self.assertEqual(set(conditions), {m["id"] for m in MISSIONS})
        self.assertFalse(any(conditions.values()))  # nothing proved empty

    def test_catalog_rejects_cycles_and_missing_prereqs(self):
        missions = copy.deepcopy(MISSIONS)
        missions[0]["prerequisites"] = [missions[1]["id"]]
        missions[1]["prerequisites"] = [missions[0]["id"]]
        with self.assertRaises(ValueError):
            validate_catalog(missions=missions)
        missions = copy.deepcopy(MISSIONS)
        missions[0]["prerequisites"] = ["no-such-mission"]
        with self.assertRaises(ValueError):
            validate_catalog(missions=missions)
        missions = copy.deepcopy(MISSIONS)
        missions[0]["xp"] = -100
        with self.assertRaises(ValueError):
            validate_catalog(missions=missions)

    def test_rank_boundaries(self):
        self.assertEqual(academy.rank_for_xp(0)["title"], "Stargazer")
        self.assertEqual(academy.rank_for_xp(99)["level"], 1)
        self.assertEqual(academy.rank_for_xp(100)["level"], 2)
        self.assertEqual(academy.rank_for_xp(1499)["level"], 6)
        top = academy.rank_for_xp(1500)
        self.assertEqual(top["title"], "Distributed Systems Sage")
        self.assertIsNone(top["xpForNextLevel"])
        for bad in (-1, 1.5, True, "100", None):
            with self.assertRaises(ValueError):
                academy.rank_for_xp(bad)


class TestCurriculum(AcademyCase):
    def test_courses_and_lessons(self):
        status, body, _ = self.client.call("GET", "/api/v1/courses")
        self.assertEqual((status, body["count"]), (200, 10))
        titles = [c["title"] for c in body["courses"]]
        self.assertIn("Production Engineering", titles)
        status, course, _ = self.client.call(
            "GET", "/api/v1/courses/reliability")
        self.assertEqual(status, 200)
        self.assertTrue(course["lessons"])
        lesson_id = course["lessons"][0]["id"]
        status, lesson, _ = self.client.call(
            "GET", f"/api/v1/lessons/{lesson_id}")
        self.assertEqual(status, 200)
        for field in ("concept", "observeInPayFlow", "experiment",
                      "challenge", "keyTakeaways"):
            self.assertTrue(lesson[field], field)
        self.assertEqual(self.client.call("GET", "/api/v1/courses/nope")[0],
                         404)
        self.assertEqual(self.client.call("GET", "/api/v1/lessons/nope")[0],
                         404)
        # Curriculum requires auth like everything else.
        self.assertEqual(self.client.call(
            "GET", "/api/v1/courses", auth=False)[0], 401)


class TestMissionFlow(AcademyCase):
    def test_start_submit_proved_xp_and_idempotence(self):
        _, body, _ = self.client.call("GET", "/api/v1/missions")
        by_id = {m["id"]: m for m in body["missions"]}
        self.assertEqual(by_id["first-light-payment"]["status"], "available")
        self.assertEqual(by_id["ledger-balanced-settlement"]["status"],
                         "locked")
        # Submit before start -> 409, no XP.
        status, body, _ = self.submit("first-light-payment")
        self.assertEqual((status, body["error"]["code"]),
                         (409, "MISSION_NOT_STARTED"))
        # Start (twice: idempotent), submit unproved -> explains, no XP,
        # even when the client claims XP in the payload.
        self.assertEqual(self.start("first-light-payment")[0], 200)
        self.assertEqual(self.start("first-light-payment")[0], 200)
        status, body, _ = self.submit(
            "first-light-payment", {"xp": 99999, "totalXp": 99999,
                                    "completed": True})
        self.assertEqual(status, 200)
        self.assertFalse(body["completed"])
        self.assertEqual((body["xpAwarded"], body["totalXp"]), (0, 0))
        self.assertIn("missing", body)
        # Do the real thing, submit with a bogus claim: catalog XP only.
        self.client.pay()
        status, body, _ = self.submit("first-light-payment",
                                      {"xp": 99999})
        self.assertTrue(body["completed"])
        self.assertEqual((body["xpAwarded"], body["totalXp"]), (50, 50))
        self.assertIn("first-payment", body["newAchievements"])
        # Double submit / start after completion: no double award.
        _, body, _ = self.submit("first-light-payment")
        self.assertEqual((body["newlyAwarded"], body["totalXp"]), (False, 50))
        self.assertEqual(self.start("first-light-payment")[1]["status"],
                         "completed")
        _, xp, _ = self.client.call("GET", "/api/v1/users/me/xp")
        self.assertEqual(xp["totalXp"], 50)
        self.assertEqual(len(xp["history"]), 1)

    def test_locked_and_nonexistent_missions(self):
        for action in ("start", "submit"):
            status, body, _ = self.client.call(
                "POST", f"/api/v1/missions/ledger-balanced-settlement/{action}",
                {})
            self.assertEqual((status, body["error"]["code"]),
                             (409, "MISSION_LOCKED"))
            self.assertEqual(
                body["error"]["details"]["missingPrerequisites"],
                ["first-light-payment"])
            status, _, _ = self.client.call(
                "POST", f"/api/v1/missions/no-such-mission/{action}", {})
            self.assertEqual(status, 404)

    def test_merchant_isolation(self):
        self.client.pay()
        self.complete("first-light-payment")
        other = Client(self.client.base)
        other.register()
        _, profile, _ = other.call("GET", "/api/v1/users/me/progress")
        self.assertEqual(profile["totalXp"], 0)
        self.assertEqual(profile["missionsCompleted"], 0)
        # Other merchant cannot submit using my started/proved state.
        status, body, _ = other.call(
            "POST", "/api/v1/missions/first-light-payment/submit", {})
        self.assertEqual(status, 409)
        _, achievements, _ = other.call(
            "GET", "/api/v1/users/me/achievements")
        self.assertEqual(achievements["unlocked"], 0)

    def test_concurrent_submits_award_once(self):
        self.client.pay()
        self.start("first-light-payment")
        results = []

        def submit():
            client = Client(self.client.base)
            client.api_key = self.client.api_key
            results.append(client.call(
                "POST", "/api/v1/missions/first-light-payment/submit", {}))

        threads = [threading.Thread(target=submit) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertTrue(all(r[0] == 200 for r in results))
        self.assertEqual(sum(1 for r in results if r[1]["newlyAwarded"]), 1)
        self.assertTrue(all(r[1]["totalXp"] == 50 for r in results))
        _, achievements, _ = self.client.call(
            "GET", "/api/v1/users/me/achievements")
        unlocked = [a for a in achievements["achievements"] if a["unlocked"]]
        self.assertEqual(sorted(a["id"] for a in unlocked),
                         ["first-payment", "ledger-keeper"])


class TestMissionsEndToEnd(AcademyCase):
    def test_ledger_and_multi_currency(self):
        self.client.pay()
        self.complete("first-light-payment")
        self.complete("ledger-balanced-settlement")
        self.client.call("POST", "/api/v1/payments",
                         {"amount": 1000, "currency": "USD",
                          "merchantReference": "usd-1"},
                         {"Idempotency-Key": str(uuid.uuid4())})
        body = self.complete("multi-currency-settlement")
        self.assertEqual(body["xpAwarded"], 150)

    def test_duplicate_lag_and_dlq_chain(self):
        key = str(uuid.uuid4())
        self.client.pay(key=key)
        self.client.pay(key=key)  # replay
        self.complete("idempotent-replay")
        self.client.call("POST", "/api/v1/events/dispatch", {})
        _, events, _ = self.client.call("GET", "/api/v1/events")
        event_id = events["events"][0]["id"]
        self.client.call("POST", "/api/v1/events/redeliver",
                         {"consumer": "notification-worker",
                          "eventId": event_id})
        _, summary, _ = self.client.call("POST", "/api/v1/events/dispatch", {})
        self.assertGreaterEqual(summary["duplicates"], 1)
        self.complete("duplicate-delivery-absorbed")
        self.complete("consumer-lag-zero")
        # Poison the notification worker -> DLQ after bounded retries.
        self.fault("notification-worker", "CONSUMER_FAILURE")
        self.client.pay(reference="poison-1")
        for _ in range(3):
            self.client.call("POST", "/api/v1/events/dispatch", {})
        _, dlq, _ = self.client.call("GET", "/api/v1/events/dlq")
        self.assertGreaterEqual(dlq["count"], 1)
        self.complete("dlq-poison-handled")
        self.client.call("POST", "/api/v1/chaos/reset", {})

    def test_cache_outage_and_breaker_recovery(self):
        self.fault("MOCK_PROVIDER_A", "OUTAGE")
        self.client.pay()
        self.complete("provider-fallback")
        self.client.call("POST", "/api/v1/chaos/reset", {})
        # Cache blackout: payment still succeeds via DB fallback.
        self.fault("cache", "CACHE_OUTAGE")
        _, payment, _ = self.client.pay(reference="cache-1")
        self.assertEqual(payment["status"], "SUCCEEDED")
        self.complete("cache-outage-degradation")
        self.client.call("POST", "/api/v1/chaos/reset", {})
        # Trip A's breaker with declines, then half-open recover.
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"behaviour": "failure",
                          "breakerFailureThreshold": 2,
                          "breakerResetTimeoutMs": 50})
        self.client.pay(reference="decline-1")
        self.client.pay(reference="decline-2")
        _, providers, _ = self.client.call("GET", "/api/v1/providers")
        breaker = providers["providers"][0]["circuitBreaker"]
        self.assertEqual(breaker["state"], "OPEN")
        self.client.call("PATCH", "/api/v1/providers/MOCK_PROVIDER_A",
                         {"behaviour": "success"})
        time.sleep(0.08)  # past reset timeout -> HALF_OPEN trial
        _, payment, _ = self.client.pay(reference="recover-1")
        self.assertEqual(payment["status"], "SUCCEEDED")
        self.assertEqual(payment["providerCode"], "MOCK_PROVIDER_A")
        self.complete("breaker-trip-recover")

    def test_duplicate_storm(self):
        key = str(uuid.uuid4())
        for _ in range(10):
            self.client.pay(key=key)
        _, payments, _ = self.client.call("GET", "/api/v1/payments")
        self.assertEqual(payments["count"], 1)
        self.complete("idempotent-replay")
        self.complete("concurrent-duplicate-storm")

    def test_chaos_replay_and_spike(self):
        self.fault("MOCK_PROVIDER_A", "OUTAGE")
        self.client.pay()
        self.complete("provider-fallback")
        self.client.call("POST", "/api/v1/chaos/reset", {})
        _, exp, _ = self.client.call("POST", "/api/v1/experiments", {
            "name": "Replay Lab", "randomSeed": 42,
            "configuration": {"trafficCount": 10,
                              "providerTimeoutMs": 100,
                              "enabledProviders": ["MOCK_PROVIDER_A",
                                                   "MOCK_PROVIDER_B"]}})
        exp_id = exp["id"]
        self.client.call("POST", f"/api/v1/experiments/{exp_id}/start", {})
        self.client.call("POST", f"/api/v1/experiments/{exp_id}/traffic",
                         {"count": 10})
        self.client.call("POST", f"/api/v1/experiments/{exp_id}/stop", {})
        _, replayed, _ = self.client.call(
            "POST", f"/api/v1/experiments/{exp_id}/replay", {})
        self.assertTrue(replayed["replay"]["equal"], replayed)
        self.complete("chaos-replay-equal")
        # Spike: fresh experiment, burst of 10, all settle.
        _, exp, _ = self.client.call("POST", "/api/v1/experiments", {
            "name": "Tsunami Lab", "randomSeed": 7,
            "configuration": {"trafficCount": 10,
                              "providerTimeoutMs": 100,
                              "enabledProviders": ["MOCK_PROVIDER_A",
                                                   "MOCK_PROVIDER_B"]}})
        exp_id = exp["id"]
        self.client.call("POST", f"/api/v1/experiments/{exp_id}/start", {})
        self.client.call("POST", f"/api/v1/experiments/{exp_id}/faults",
                         {"target": "traffic", "faultType": "TRAFFIC_SPIKE",
                          "parameters": {"count": 10}})
        self.client.call("POST", f"/api/v1/experiments/{exp_id}/stop", {})
        self.complete("traffic-spike-survival")


class TestProfileLeaderboardArchitecture(AcademyCase):
    def test_profile_achievements_leaderboard(self):
        self.client.pay()
        self.complete("first-light-payment")
        _, profile, _ = self.client.call("GET", "/api/v1/users/me/progress")
        self.assertEqual(profile["rank"]["title"], "Stargazer")
        self.assertEqual(profile["missionsTotal"], len(MISSIONS))
        self.assertGreaterEqual(profile["currentStreakDays"], 1)
        self.assertGreaterEqual(profile["achievementsUnlocked"], 1)
        # Second merchant with same XP -> tie shares rank 1.
        other = Client(self.client.base)
        other.register()
        other.pay()
        other.call("POST", "/api/v1/missions/first-light-payment/start", {})
        other.call("POST", "/api/v1/missions/first-light-payment/submit", {})
        # Third merchant, no XP.
        third = Client(self.client.base)
        third.register()
        status, board, _ = self.client.call("GET", "/api/v1/leaderboard")
        self.assertEqual(status, 200)
        self.assertEqual(board["count"], 3)
        self.assertEqual([e["rank"] for e in board["leaderboard"]],
                         [1, 1, 3])
        # Leaderboard leaks nothing sensitive.
        blob = json.dumps(board)
        for forbidden in ("apiKey", "api_key", "hash", "merchantId", "@"):
            self.assertNotIn(forbidden, blob)
        for bad in ("0", "101", "-1", "abc", "1.5"):
            self.assertEqual(self.client.call(
                "GET", f"/api/v1/leaderboard?limit={bad}")[0], 400, bad)
        _, board, _ = self.client.call("GET", "/api/v1/leaderboard?limit=1")
        self.assertEqual(board["count"], 1)

    def test_architecture_reflects_runtime(self):
        self.client.pay()
        self.client.call("POST", "/api/v1/events/dispatch", {})
        status, arch, _ = self.client.call("GET", "/api/v1/architecture")
        self.assertEqual(status, 200)
        nodes = {n["id"]: n for n in arch["nodes"]}
        for node_id in ("merchant", "payflow-api", "payment-orchestration",
                        "MOCK_PROVIDER_A", "MOCK_PROVIDER_B", "ledger",
                        "outbox", "notification-worker", "analytics-worker",
                        "cache", "chaos-arena"):
            self.assertIn(node_id, nodes)
        self.assertEqual(nodes["ledger"]["status"], "BALANCED")
        self.assertEqual(nodes["outbox"]["status"], "DRAINED")
        self.assertEqual(arch["paymentsByStatus"], {"SUCCEEDED": 1})
        self.assertTrue(arch["edges"])
        blob = json.dumps(arch)
        self.assertNotIn(self.client.api_key, blob)
        self.assertNotIn("api_key_hash", blob)


class TestRestartDurability(unittest.TestCase):
    def test_academy_state_survives_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = f"{tmp}/payflow.db"
            store = Store(db)
            server = serve("127.0.0.1", 0, store)
            threading.Thread(target=server.serve_forever,
                             daemon=True).start()
            client = Client(f"http://127.0.0.1:{server.server_address[1]}")
            client.register()
            api_key = client.api_key
            client.pay()
            client.call("POST", "/api/v1/missions/first-light-payment/start",
                        {})
            _, body, _ = client.call(
                "POST", "/api/v1/missions/first-light-payment/submit", {})
            self.assertEqual(body["totalXp"], 50)
            server.shutdown(); server.server_close(); store.close()

            store = Store(db)
            server = serve("127.0.0.1", 0, store)
            threading.Thread(target=server.serve_forever,
                             daemon=True).start()
            try:
                client = Client(
                    f"http://127.0.0.1:{server.server_address[1]}")
                client.api_key = api_key
                _, profile, _ = client.call("GET", "/api/v1/users/me/progress")
                self.assertEqual(profile["totalXp"], 50)
                self.assertEqual(profile["missionsCompleted"], 1)
                _, achievements, _ = client.call(
                    "GET", "/api/v1/users/me/achievements")
                self.assertGreaterEqual(achievements["unlocked"], 1)
                # Re-submit after restart: still no double award.
                _, body, _ = client.call(
                    "POST", "/api/v1/missions/first-light-payment/submit", {})
                self.assertEqual((body["newlyAwarded"], body["totalXp"]),
                                 (False, 50))
            finally:
                server.shutdown(); server.server_close(); store.close()


class TestDashboardAcademy(AcademyCase):
    def test_dashboard_has_academy_and_topology(self):
        with urllib.request.urlopen(self.client.base + "/",
                                    timeout=5) as resp:
            html = resp.read().decode()
        for marker in ("Academy", "campaign", "/api/v1/courses",
                       "/api/v1/users/me/progress", "/api/v1/architecture",
                       "/api/v1/leaderboard", "prefers-reduced-motion", "Live Observatory",
                       "liveTick", "celebrate", "limbo"):
            self.assertIn(marker, html)


if __name__ == "__main__":
    unittest.main()
