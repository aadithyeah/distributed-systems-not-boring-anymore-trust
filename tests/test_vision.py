"""Chola Vision (cinematic opening level): wiring, packaging, offline rules."""
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

from app.dashboard import HTML
from app.world3d_vision import WORLD3D_VISION_JS

VISION_DIR = pathlib.Path(__file__).resolve().parent.parent / "app" / "vision"


class TestVisionBundle(unittest.TestCase):
    def test_sources_present_and_concatenated_in_order(self):
        files = sorted(VISION_DIR.glob("*.js"))
        self.assertGreaterEqual(len(files), 6)
        last = -1
        for f in files:
            marker = f.read_text(encoding="utf-8").strip().splitlines()[0]
            idx = WORLD3D_VISION_JS.find(marker)
            self.assertGreater(idx, last, f.name)
            last = idx

    def test_dashboard_inlines_vision_and_no_placeholder_leaks(self):
        self.assertIn("function enterVision", HTML)
        self.assertIn("function buildVision", HTML)
        self.assertNotIn("%%WORLD3D_VISION_JS%%", HTML)
        self.assertNotIn("%%WORLD3D", HTML)

    def test_offline_only_no_external_hosts_or_remote_code(self):
        urls = re.findall(r"https?://[^\s'\"`)]+", WORLD3D_VISION_JS)
        self.assertEqual(urls, [], "vision must be same-origin/offline")
        self.assertNotRegex(WORLD3D_VISION_JS, r"\beval\s*\(|new Function\(")
        self.assertNotIn("document.write", WORLD3D_VISION_JS)

    def test_only_same_origin_assets(self):
        for ref in re.findall(r"/static/[A-Za-z0-9_./-]+", WORLD3D_VISION_JS):
            self.assertRegex(ref, r"^/static/(models|textures)/?$|"
                                  r"^/static/(models|textures)/")

    def test_no_secrets_or_storage_of_keys(self):
        self.assertNotRegex(WORLD3D_VISION_JS, r"localStorage|sessionStorage|apiKey|pf_live_")

    def test_engine_hooks_are_guarded(self):
        # the opening falls back to the old mandapam spawn when absent
        from app import world3d_ui
        self.assertIn("if(window.enterVision)enterVision();", world3d_ui.WORLD3D_JS)
        self.assertIn("indexOf('vision')===0", world3d_ui.WORLD3D_JS)

    def test_round_soft_particles_not_square_points(self):
        # square default point sprites were the "pixelated snow" look
        self.assertIn("softDot", WORLD3D_VISION_JS)
        self.assertNotRegex(WORLD3D_VISION_JS, r"PointsMaterial\(\{(?![^}]*map:)")

    @unittest.skipUnless(shutil.which("node"), "node not available")
    def test_vision_js_syntax(self):
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d) / "vision.js"
            path.write_text(WORLD3D_VISION_JS, encoding="utf-8")
            r = subprocess.run(["node", "--check", str(path)],
                               capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)

class TestVisionModels(unittest.TestCase):
    def test_every_referenced_glb_ships_and_is_valid(self):
        from app import http_server
        names = set(re.findall(r"vGLB\('([a-z0-9-]+)'\)", WORLD3D_VISION_JS))
        names |= set(re.findall(r"\bn:'([a-z0-9-]+)'", WORLD3D_VISION_JS))
        names |= set(re.findall(r"\['([a-z0-9-]+)',-?[\d.]+,-?[\d.]+,[\d.]+,",
                                WORLD3D_VISION_JS))
        names |= {"palm-tree-1", "palm-tree-2"}
        self.assertGreaterEqual(len(names), 9, names)
        for n in sorted(names):
            data = http_server._model_glb_b64(n + ".glb")
            self.assertTrue(data, n + " missing from static/models")
            self.assertEqual(data[:4], b"glTF", n)

    def test_priests_use_engine_hooks_guardedly(self):
        self.assertIn("W3.cloneSkinned", WORLD3D_VISION_JS)
        self.assertIn("if(!W3.cloneSkinned)", WORLD3D_VISION_JS)



if __name__ == "__main__":
    unittest.main()
