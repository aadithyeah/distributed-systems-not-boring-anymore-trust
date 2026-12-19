"""3D world + interactive glossary + Tamil dialogue tests."""
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest
import urllib.error
import urllib.request

from app.glossary import BY_ID, TERMS, WIDGETS
from app.world import TAMIL_GREETINGS, TAMIL_LINES, encounters
from app.world3d_ui import WORLD3D_HTML, WORLD3D_JS
from tests.test_api import ApiTestCase

TAMIL_RE = re.compile(r"[\u0b80-\u0bff]")


class TestInteractiveGlossary(unittest.TestCase):
    def test_every_term_elaborate_and_quizzed(self):
        for term in TERMS:
            for field in ("story", "misconception", "widget"):
                self.assertTrue(str(term[field]).strip(),
                                (term["id"], field))
            quiz = term["quiz"]
            self.assertTrue(quiz["question"].strip())
            self.assertGreaterEqual(len(quiz["options"]), 2)
            self.assertTrue(0 <= quiz["correct"] < len(quiz["options"]))

    def test_core_concepts_have_hands_on_widgets(self):
        core = {"idempotency", "unknown-vs-failed", "circuit-breaker",
                "retry", "lag", "dlq", "double-entry", "cap-theorem",
                "cache", "fallback", "reconciliation"}
        for slug in core:
            self.assertIn(slug, WIDGETS)
            self.assertNotEqual(BY_ID[slug]["widget"], "flip-quiz")
        widgets = {t["widget"] for t in TERMS}
        self.assertGreaterEqual(len(widgets - {"flip-quiz"}), 8)


class TestTamilDialogue(unittest.TestCase):
    def test_greetings_tamil_script_with_subtitles(self):
        self.assertGreaterEqual(len(TAMIL_GREETINGS), 19)
        for giver, (ta, en) in TAMIL_GREETINGS.items():
            self.assertRegex(ta, TAMIL_RE, giver)
            self.assertTrue(en.strip(), giver)
        for key, (ta, en) in TAMIL_LINES.items():
            self.assertRegex(ta, TAMIL_RE, key)
            self.assertTrue(en.strip(), key)

    def test_every_mission_giver_has_tamil_line(self):
        for enc in encounters():
            if enc["kind"] == "mission":
                self.assertIn(enc["giver"], TAMIL_GREETINGS, enc["ref"])


class TestWorld3D(ApiTestCase):
    def test_three_js_vendored_and_served(self):
        vendor = (pathlib.Path(__file__).parent.parent / "app" /
                  "vendor" / "three.min.js")
        self.assertTrue(vendor.exists())
        self.assertGreater(vendor.stat().st_size, 400_000)
        licence = vendor.with_name("THREE-LICENSE.txt").read_text()
        self.assertIn("MIT", licence)
        with urllib.request.urlopen(
                self.client.base + "/static/three.min.js") as resp:
            self.assertEqual(resp.status, 200)
            self.assertIn("javascript", resp.headers["Content-Type"])
            self.assertIn("immutable", resp.headers["Cache-Control"])
            body = resp.read()
        self.assertGreater(len(body), 400_000)
        self.assertIn(b"THREE", body[:2000])

    def test_dashboard_3d_markers_and_tamil_voice(self):
        html = urllib.request.urlopen(
            self.client.base + "/").read().decode()
        for marker in ("world3dCanvas", "mode3dBtn", "mode2dBtn",
                       "setWorldMode", "frameWorld3D", "buildWorld3D",
                       "buildLively3D", "qualityBtn", "webglcontextlost",
                       "speakTamil", "cycleLang", "/static/voice/manifest.json",
                       "petalCelebrate", "PLAY_SPOTS", "drumGame",
                       "glossTapPay", "glossBreaker", "glossCap",
                       "manuscript", "Concepts mastered",
                       "/static/three.min.js"):
            self.assertIn(marker, html, marker)

    def test_no_tts_and_voice_manifest_served(self):
        html = urllib.request.urlopen(
            self.client.base + "/").read().decode()
        self.assertNotIn("speechSynthesis", html)
        with urllib.request.urlopen(
                self.client.base + "/static/voice/manifest.json") as r:
            self.assertEqual(r.status, 200)
            self.assertIn("lines", r.read().decode())
        # traversal / unknown clips 404, never list or leak
        for bad in ("/static/voice/..%2fthree.min.js",
                    "/static/voice/nope.mp3"):
            try:
                urllib.request.urlopen(self.client.base + bad)
                self.fail(bad)
            except urllib.error.HTTPError as exc:
                self.assertEqual(exc.code, 404, bad)

    def test_world_payload_has_tamil(self):
        status, data, _ = self.client.call("GET", "/api/v1/world")
        self.assertEqual(status, 200)
        self.assertIn("tamilLines", data)
        self.assertTrue(all("tamil" in z for z in data["zones"]))
        missions = [e for e in data["encounters"]
                    if e["kind"] == "mission"]
        self.assertTrue(all(e.get("tamil") for e in missions))

    @unittest.skipUnless(shutil.which("node"), "node not available")
    def test_world3d_js_syntax(self):
        with tempfile.NamedTemporaryFile(
                "w", suffix=".js", delete=False) as fh:
            fh.write(WORLD3D_JS)
            path = fh.name
        try:
            result = subprocess.run(["node", "--check", path],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
        finally:
            pathlib.Path(path).unlink()


if __name__ == "__main__":
    unittest.main()


class TestGraphicsMaxAndIntro(ApiTestCase):
    def test_graphics_max_markers(self):
        for marker in ("buildGraphicsMax", "frameGraphicsMax",
                       "renderFrame3D", "buildPost", "uBloom",
                       "skyUniforms", "domain-warped", "godRays",
                       "lightPools", "heroRim", "poolLights",
                       "sashCloth", "autoDegraded", "fpsEMA",
                       "playIntro", "endIntro",
                       "/static/intro.mp4", "saveData"):
            self.assertIn(marker, WORLD3D_JS, marker)
        # dynamic sky: shader time advances, reduced-motion freezes it
        self.assertIn("uTime.value+=dt", WORLD3D_JS)
        self.assertIn("uReduced", WORLD3D_JS)
        self.assertNotIn("speechSynthesis", WORLD3D_JS)
        for marker in ("introOverlay", "introVideo", "introSkip",
                       "introPlay", "replayIntroBtn", "introTitle"):
            self.assertIn(marker, WORLD3D_HTML, marker)

    def test_intro_route_404_until_installed(self):
        # No intro.mp4 shipped yet: clean 404, game never blocks.
        static = (pathlib.Path(__file__).parent.parent / "app" /
                  "static")
        installed = (static / "intro.mp4").exists() or bool(
            list(static.glob("intro-*.b64.json")))
        if installed:
            with urllib.request.urlopen(
                    self.client.base + "/static/intro.mp4") as r:
                self.assertEqual(r.status, 200)
                self.assertIn("video/mp4", r.headers["Content-Type"])
                data = r.read()
            # Reassembled-from-b64 path (fresh clone, no intro.mp4)
            # must yield a real MP4, not an empty/corrupt body.
            self.assertGreater(len(data), 100_000)
            self.assertEqual(data[4:8], b"ftyp")
        else:
            try:
                urllib.request.urlopen(
                    self.client.base + "/static/intro.mp4")
                self.fail("intro should 404 until installed")
            except urllib.error.HTTPError as exc:
                self.assertEqual(exc.code, 404)


class TestRealCharacterModels(ApiTestCase):
    def test_hero_model_and_loader_served(self):
        for marker in ("GLTFLoader", "rocket-arjun.glb", "dressRocket",
                       "heroModel", "AnimationMixer"):
            self.assertIn(marker, WORLD3D_JS, marker)
        for path in ("/static/GLTFLoader.js", "/static/models/hero.glb",
                     "/static/models/license.txt"):
            with urllib.request.urlopen(self.client.base + path) as r:
                self.assertEqual(r.status, 200, path)
                data = r.read()
            self.assertGreater(len(data), 100, path)
            if path.endswith(".glb"):
                self.assertEqual(data[:4], b"glTF")
            if path.endswith("LICENSE.txt"):
                self.assertIn(b"CC0", data)

    def test_rocketbox_temple_and_pbr_textures_served(self):
        for marker in ("rocket-priya", "mint-brihadeeswara.glb",
                       "templeLoaded", "/static/textures/",
                       "granite-wall-diff.jpg", "serpent-statue"):
            self.assertIn(marker, WORLD3D_JS, marker)
        for path in ("/static/models/rocket-arjun.glb",
                     "/static/models/rocket-priya.glb",
                     "/static/models/mint-brihadeeswara.glb",
                     "/static/textures/granite-wall-diff.jpg"):
            with urllib.request.urlopen(self.client.base + path) as r:
                self.assertEqual(r.status, 200, path)
                data = r.read()
            self.assertGreater(len(data), 1000, path)
            if path.endswith(".glb"):
                self.assertEqual(data[:4], b"glTF")
            if path.endswith(".jpg"):
                self.assertEqual(data[:2], b"\xff\xd8")
        with urllib.request.urlopen(
                self.client.base + "/static/models/license.txt") as r:
            licence = r.read().decode()
        self.assertIn("Rocketbox", licence)
        self.assertIn("MIT", licence)
        for bad in ("/static/textures/../http_server.py",
                    "/static/textures/granite.py"):
            try:
                urllib.request.urlopen(self.client.base + bad)
                self.fail(bad)
            except urllib.error.HTTPError as exc:
                self.assertIn(exc.code, (400, 401, 404), bad)

    def test_model_route_rejects_traversal(self):
        for bad in ("/static/models/../http_server.py",
                    "/static/models/hero.py"):
            try:
                urllib.request.urlopen(self.client.base + bad)
                self.fail(bad)
            except urllib.error.HTTPError as exc:
                self.assertIn(exc.code, (400, 401, 404), bad)


class TestSpriteModeAndNpcModels(ApiTestCase):
    def test_sprite_toggle_and_npc_models_markers(self):
        for marker in ("charModeBtn", "toggleCharMode", "attachSprite",
                       "attachModelNPC", "cloneSkinned", "npcMixers",
                       "/static/sprites/", "alphaTest"):
            self.assertIn(marker, WORLD3D_JS, marker)
        self.assertIn("charModeBtn", WORLD3D_HTML)

    def test_sprite_route_serves_png_and_rejects_traversal(self):
        with urllib.request.urlopen(
                self.client.base + "/static/sprites/chozhan-back.png") as r:
            self.assertEqual(r.status, 200)
            self.assertEqual(r.read(8), b"\x89PNG\r\n\x1a\n")
        for bad in ("/static/sprites/../http_server.py",
                    "/static/sprites/chozhan.py",
                    "/static/sprites/nonexistent.png"):
            try:
                urllib.request.urlopen(self.client.base + bad)
                self.fail(bad)
            except urllib.error.HTTPError as exc:
                self.assertIn(exc.code, (400, 401, 404), bad)
