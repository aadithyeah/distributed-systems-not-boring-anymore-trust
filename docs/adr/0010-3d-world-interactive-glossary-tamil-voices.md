# ADR 0010 — Real 3D world, interactive glossary, Tamil voices, playful-by-default

## Context
Owner direction, in sequence: "3D game and make it realistic" (with
approved concept renders as the visual target), "as lively as possible,
lots to explore", "explanations elaborate + interactive, not straight
text", "everything as interactive and playful as possible rather than
boring learning/reading", and "in-game voices in pure/proper ancient
Tamil". The 2D canvas world (ADR 0007) stays as fallback.

## Decision
- **Three.js vendored**: pinned r149 `three.min.js` (594 KB, MIT,
  `app/vendor/THREE-LICENSE.txt`) served same-origin at
  `/static/three.min.js` with immutable cache headers. The game still
  works offline with zero install; CSP unchanged (`script-src 'self'`).
  No other external assets — all geometry and textures are procedural
  (canvas-generated granite/stone/sand/grass/vimana-niche/sky).
- **Shared state, new renderer**: `app/world3d_ui.py` renders the same
  map coordinates (25 px = 1 m), encounters, quests, glossary,
  minimap, hearts and XP. `W.player` stays in 2D map px, so collision,
  zones, healing, prompts and panels are shared code. 2D/3D toggle;
  default 3D when WebGL exists, honest 2D fallback otherwise and on
  context loss. Quality toggle (DPR/shadows), reduced-motion,
  tab-hidden pause, camera collision pull-in.
- **Concept fidelity**: palette/lighting aim at the approved renders —
  warm diya pools vs deep indigo, golden sanctum glow, swirling Van
  Gogh sky + crescent moon, Chozhan from behind centre-frame (gold
  mukut, red sash, white dhoti), circular GTA minimap, hearts/XP HUD.
  Low-poly procedural geometry cannot match a photoreal render; the
  grading, composition and mood are the fidelity target (documented
  gap, not hidden).
- **Lively exploration**: agraharam houses, market stalls, banyan,
  well, gardens, milestones, pier, rocks, string lights, secret
  garden, old shrine, 5 lore stones (Chola history + DS analogy),
  12 hidden golden lamps (client-side collectible counter, no backend
  XP), vista discoveries, townsfolk with chatter, children, temple
  elephant, cows/dogs, bird flock, jumping fish, kitchen smoke,
  petals, meteor events, photo mode (C).
- **Interactive glossary**: every term gains `story`, `misconception`,
  `quiz`, `widget`, `related` (additive API fields). Popup is a
  palm-leaf manuscript with Story | ELI5 | Example | Try it | Quiz
  tabs, Mentor speech bubble, 10 hands-on widgets for core concepts
  (tap-pay idempotency, UNKNOWN timeline, breaker, backoff, queue/DLQ,
  ledger scale, CAP toggle, cache TTL, reroute, reconciliation match),
  flip-card + micro-quiz elsewhere, "concept mastered" stamps and a
  progress counter, related-term journey chips, recent terms.
- **Playful-by-default principle**: every explanation has something to
  tap/drag/try/answer; micro-interactions (ring bell, feed elephant,
  splash tank, light diya, boatman, banyan rest, drum rhythm game);
  petal-confetti celebration on quest/quiz/discovery; no wall of text.
- **Tamil voices**: classical-flavoured Tamil dialogue (Tamil script)
  primary with English subtitle; toggle Tamil+English / Tamil / English
  (default both). Pre-generated voice clips only (deep, brave Chozhan direction),
  shipped in `app/static/voice/*.mp3` via a manifest mapping
  line-id -> file; NO text-to-speech anywhere. Missing clip =
  Tamil text + English subtitle only;
  voice never blocks gameplay. M mute covers voice; speech cancels on
  panel close/new line. DS terms stay precise in English subtitles and
  glossary links.

## Consequences
- Repo grows ~0.6 MB (vendored engine). Dashboard HTML grows; the
  engine loads lazily on first 3D entry.
- Collectibles/mastered stamps are client-side fun only; XP remains
  backend-proved (ADR 0005/0007 integrity unchanged).
- Voice clips are pre-generated files added via the manifest;
  until a clip lands, its line is text + subtitle only.
