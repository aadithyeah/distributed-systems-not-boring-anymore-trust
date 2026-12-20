"""The Chola Vision: the cinematic opening level of the 3D world.

A purpose-composed night courtyard (its own THREE.Scene, sharing the
renderer, camera, hero and audio of the main 3D world): wet reflective
granite, carved colonnades, rows of diyas, brass lamp stands, the vimana
with its glowing sanctum, a hand-painted Van Gogh sky, HDR bloom and a
filmic grade. Standard library only; the JS lives in ``app/vision/*.js``
(plain files so they can be linted) and is concatenated here in filename
order, then inlined into the dashboard like the other world scripts.
"""
from pathlib import Path

_DIR = Path(__file__).with_name("vision")

WORLD3D_VISION_JS = (
    "(function(){\n"
    + "\n".join(p.read_text(encoding="utf-8") for p in sorted(_DIR.glob("*.js")))
    + "\n})();\n"
)
