# ADR 0011 — Graphics-max pass, dynamic Van Gogh sky, intro cinematic

Status: accepted (local, pending push approval)

## Context
The owner asked to push the 3D world "to maximum … as realistic as
[this concept image] how much ever possible", with a Van Gogh sky that
is dynamic like a live wallpaper, and the animated concept cutscene
integrated as the game's intro cinematic.

## Decision
- **Post chain (HQ only):** custom minimal composer — scene renders to
  a target, then a fullscreen shader applies two-scale bright-pass
  bloom (lamp/sanctum/moon glow), indigo-shadow/gold-highlight grade,
  S-curve, vignette/edge softness, subtle grain. No vendored examples
  needed; ~60 lines of GLSL. LQ renders direct.
- **Dynamic sky shader:** sky dome is now a fragment shader —
  domain-warped fbm swirls that flow and slowly rotate, spiral
  star-orbs breathing, two twinkling/drifting star layers, slow cloud
  bands. Moon sprite glow pulses; shooting stars/meteors already
  existed. `uTime` freezes under reduced-motion; the frame loop pauses
  when the tab is hidden. LQ uses the same shader (one fullscreen-ish
  dome, cheap) — motion is visible within seconds, calm by design.
- **Textures/materials:** 512px carved granite/stone/vimana canvas
  textures with relief friezes, per-block AO, worn sheen streaks;
  bump maps on architecture; polished floor (low roughness, metalness)
  + additive light-pool/reflection-streak decals under lamp rows.
- **Lighting/density:** tall brass standing lamps flanking the aisle,
  god-ray cones (sanctum + hanging lamps), flower garlands, carved
  parapets, wet-sand sheen + foam lines, hero warm rim + moon rim
  lights, pooled nearest-lamp point lights (budget 6), flowing sash
  cloth segments + crown glints. Instancing for pools/garlands/parapets.
- **Camera:** 52° FOV, hero lower-centre composition, subtle handheld
  sway (off under reduced-motion).
- **Performance guardrails:** internal FPS EMA; sustained <24fps in HQ
  auto-disables post (toast shown); HQ/LQ toggle unchanged (LQ =
  direct render, no shadows, DPR 1 — office-laptop safe). Draw calls /
  triangles / fps exposed as `__world3d.stats` for verification.
- **Intro cinematic:** overlay player for `/static/intro.mp4` with
  Tamil title, skip button, replay button (🎬). Plays on first world
  entry, then fades into mandapam spawn framing matching the cutscene
  end. Reduced-motion or data-saver: no autoplay, poster + play
  button. Missing file: clean 404 and the game never blocks. The mp4
  is supplied separately and may ship as `intro-*.b64.json` parts
  (UTF-8 push tooling, same pattern as Tamil voice clips); the server
  reassembles them in filename order.

## Honest fidelity ceiling
Composition, palette, lighting mood and camera now chase the concept
renders closely. Geometry remains procedural low-poly: no photoreal
skin/cloth/carving, NPCs are stylised figures, reflections are faked
with decals/glitter, water is vertex waves + sparkle. This is the
browser-procedural ceiling at office-laptop frame rates — the intro
cutscene carries the film-render look; gameplay evokes it.

## Consequences
- HQ costs one extra fullscreen pass + ~13 bloom taps; auto-degrade
  protects weak GPUs. SwiftShader (software) numbers understate real
  hardware.
- Intro asset is optional at runtime; installing it is dropping
  `app/static/intro.mp4` (or b64 parts) into the repo.
