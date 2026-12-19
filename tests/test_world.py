"""Free-Roam World tests: glossary completeness, curriculum coverage,
world/quest data integrity, endpoints, dashboard markers, JS syntax.

The user's core requirement — learn ALL concepts and payment stuff
through the game — is asserted mechanically: every module concept is
in the glossary, every mission has an encounter + story quest with a
real task and an understanding check, every scenario has a shrine.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
import urllib.request

from app.content import MISSIONS, MODULES
from app.glossary import BY_ID, TERMS, validate_glossary
from app.world import (LAMPS, QUESTS, SCENARIOS, ZONES, encounters,
                       validate_world)
from tests.test_api import ApiTestCase, Client

REQUIRED_TERMS = {
    "idempotency", "unknown-vs-failed", "timeout", "retry", "backoff",
    "circuit-breaker", "fallback", "provider-routing", "api-key-auth",
    "webhook", "ledger", "double-entry", "debit-credit",
    "trial-balance", "settlement", "reconciliation", "discrepancy",
    "outbox", "event", "consumer", "consumer-group", "offset", "lag",
    "at-least-once", "exactly-once", "deduplication", "dlq", "cache",
    "ttl", "cache-invalidation", "consistency", "availability",
    "cap-theorem", "partition", "replication", "leader-election",
    "consensus", "quorum", "sharding", "load-balancing",
    "rate-limiting", "latency", "throughput", "p95", "concurrency",
    "race-condition", "transaction", "isolation", "deadlock",
    "observability", "correlation-id", "chaos-engineering",
    "blast-radius", "deterministic-replay", "seed",
}


class TestGlossaryCoverage(unittest.TestCase):
    def test_glossary_complete_and_covers_curriculum(self):
        self.assertTrue(validate_glossary())
        self.assertGreaterEqual(len(TERMS), 40)
        self.assertTrue(REQUIRED_TERMS <= set(BY_ID),
                        REQUIRED_TERMS - set(BY_ID))
        for term in TERMS:
            for field in ("eli5", "example", "analogy", "seeInWorld"):
                self.assertTrue(term[field].strip(),
                                f"{term['id']} missing {field}")
                self.assertGreater(len(term[field]), 25,
                                   f"{term['id']}.{field} too thin")
        covered = {m for t in TERMS for m in t["modules"]}
        self.assertEqual(covered, {m["id"] for m in MODULES})


class TestWorldCoverage(unittest.TestCase):
    def test_every_mission_scenario_and_quest_mapped(self):
        self.assertTrue(validate_world())
        enc = encounters()
        self.assertEqual(
            {e["ref"] for e in enc if e["kind"] == "mission"},
            {m["id"] for m in MISSIONS})
        self.assertEqual(
            {e["ref"] for e in enc if e["kind"] == "scenario"},
            set(SCENARIOS))
        self.assertEqual({z["id"] for z in ZONES},
                         {"mandapam", "courtyard", "plaza", "beach"})
        self.assertGreaterEqual(len(LAMPS), 8)
        kinds = {e["kind"] for e in enc}
        self.assertTrue({"mission", "scenario", "service", "mentor"}
                        <= kinds)
        refs = {e["ref"] for e in enc if e["kind"] == "service"}
        self.assertTrue({"ledger", "reconciliation", "settlement",
                         "MOCK_PROVIDER_A", "MOCK_PROVIDER_B",
                         "consumers", "dlq"} <= refs)

    def test_curriculum_map_doc_covers_everything(self):
        with open("docs/CURRICULUM_MAP.md") as fh:
            doc = fh.read()
        for mission in MISSIONS:
            self.assertIn(mission["id"], doc)
        for term in TERMS:
            self.assertIn(term["id"], doc)
        for module in MODULES:
            self.assertIn(module["title"], doc)

    def test_every_quest_has_story_task_and_check(self):
        self.assertEqual(set(QUESTS), {m["id"] for m in MISSIONS})
        for mission_id, quest in QUESTS.items():
            steps = quest["steps"]
            self.assertGreaterEqual(len(steps), 3, mission_id)
            self.assertTrue(quest["intro"].strip(), mission_id)
            self.assertTrue(quest["debrief"].strip(), mission_id)
            types = [s["type"] for s in steps]
            self.assertIn("dialogue", types, mission_id)
            self.assertIn("action", types, mission_id)
            self.assertIn("check", types, mission_id)
            self.assertIn("submit", types, mission_id)
            for step in steps:
                if step["type"] == "check":
                    self.assertGreaterEqual(len(step["options"]), 3)
                    self.assertIn(step["term"], BY_ID)
                    self.assertTrue(step["explain"].strip())


class TestWorldEndpoints(ApiTestCase):
    def test_world_state_live_and_scoped(self):
        self.client.pay()
        status, body, _ = self.client.call("GET", "/api/v1/world")
        self.assertEqual(status, 200, body)
        self.assertEqual(body["map"]["width"], 2800)
        self.assertEqual(len(body["zones"]), 4)
        missions = [e for e in body["encounters"]
                    if e["kind"] == "mission"]
        self.assertEqual(len(missions), len(MISSIONS))
        first = next(e for e in missions
                     if e["ref"] == "first-light-payment")
        self.assertEqual(first["status"], "available")
        self.assertTrue(first["readyToSubmit"])
        locked = next(e for e in missions
                      if e["ref"] == "first-payout")
        self.assertEqual(locked["status"], "locked")
        self.assertIn("reconciliation-detective",
                      locked["prerequisites"])
        self.assertEqual(set(body["quests"]),
                         {m["id"] for m in MISSIONS})
        self.assertIsNotNone(body["objective"])
        self.assertIn("consumerLag", body["live"])
        # No secrets anywhere in the payload.
        self.assertNotIn(self.client.api_key, str(body))
        self.assertNotIn("api_key_hash", str(body))

    def test_world_and_glossary_require_auth(self):
        for path in ("/api/v1/world", "/api/v1/glossary",
                     "/api/v1/glossary/idempotency"):
            status, _, _ = self.client.call("GET", path, auth=False)
            self.assertEqual(status, 401, path)

    def test_glossary_endpoints_search_alias_404(self):
        status, body, _ = self.client.call("GET", "/api/v1/glossary")
        self.assertEqual(status, 200)
        self.assertEqual(body["count"], len(TERMS))
        status, body, _ = self.client.call(
            "GET", "/api/v1/glossary?q=ledger")
        self.assertGreaterEqual(body["count"], 2)
        for slug in ("idempotency", "DLQ", "cap%20theorem",
                     "unknown-vs-failed"):
            status, term, _ = self.client.call(
                "GET", f"/api/v1/glossary/{slug}")
            self.assertEqual(status, 200, slug)
            for field in ("eli5", "example", "analogy", "seeInWorld"):
                self.assertTrue(term[field].strip())
        status, body, _ = self.client.call(
            "GET", "/api/v1/glossary/not-a-real-term-xyz")
        self.assertEqual(status, 404)

    def test_mission_flow_still_works_via_world_apis(self):
        # The quest action deed + submit path the world UI drives.
        self.client.pay()
        self.client.call("POST",
                         "/api/v1/missions/first-light-payment/start", {})
        status, body, _ = self.client.call(
            "POST", "/api/v1/missions/first-light-payment/submit", {})
        self.assertEqual(status, 200)
        self.assertTrue(body["completed"])
        _, world, _ = self.client.call("GET", "/api/v1/world")
        first = next(e for e in world["encounters"]
                     if e["ref"] == "first-light-payment")
        self.assertEqual(first["status"], "completed")


class TestWorldDashboard(ApiTestCase):
    def html(self):
        return urllib.request.urlopen(
            self.client.base + "/").read().decode()

    def test_dashboard_world_markers(self):
        html = self.html()
        for marker in (
                "worldCanvas", "minimap", "glossaryBtn", "glossaryPopup",
                "Raja Raja Chozhan", "Periya Koil", "joystick",
                "heartsHud", "questTracker", "worldLoop", "drawPlayer",
                "drawMinimap", "openGlossary", "toggleGlossary",
                "questAnswer", "ACTIONS", "AudioContext", "snake",
                "peacock", "monkey", "drawLamps", "nearestLamp",
                "faint", "linkify", "Enter the World",
                "prefers-reduced-motion", "visibilitychange"):
            self.assertIn(marker, html, marker)
        # F key + Esc priority + typing guard present.
        self.assertIn("k==='f'", html)
        self.assertIn("typingTarget", html)
        self.assertIn("Escape", html)
        # Key never persisted; only mute pref may use localStorage.
        self.assertNotIn("localStorage.setItem('apiKey'", html)
        self.assertNotIn('localStorage.setItem("apiKey"', html)
        self.assertIn("payflow-muted", html)

    @unittest.skipUnless(shutil.which("node"), "node not available")
    def test_dashboard_js_syntax(self):
        html = self.html()
        match = re.search(r"<script>(.*)</script>", html, re.S)
        self.assertIsNotNone(match)
        with tempfile.NamedTemporaryFile(
                "w", suffix=".js", delete=False) as fh:
            fh.write(match.group(1))
            path = fh.name
        try:
            result = subprocess.run(["node", "--check", path],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
