# ADR 0013: Cinematic grade + Ara realistic character models

## Context
User verdict on model round 2: "add contrast realism, this looks like
some Minecraft game", referencing awesome-ai-built-games (Three.js
games that look stunning via art direction: shaders, post, generated
assets, atmosphere, focused scenes). Also: use open-source 3D models;
current characters pixelated/2D/bad. Target: Mac M3 Pro HQ.

## Decision
- **Grade:** ambient/hemisphere fill cut hard (0.92/0.34 -> 0.36/0.10),
  cool moon key up (1.55), exposure 1.08, post shader: black-point
  crush, strong S-curve (0.58), vibrance, indigo/gold split tone,
  highlight rolloff, stronger vignette, bloom 0.72.
- **Materials:** roughnessMaps + bump up, PMREM environment from the
  painted sky (indigo/gold reflections on granite/floor/water/gold),
  canvas textures 512->1024 (stone/granite/vimana), explicit mipmap
  filtering + 16x anisotropy (pixelation fix).
- **Atmosphere:** contact-shadow decals, dust motes in lamp light,
  instanced grass/flowers/stones/pots, FFT-look ocean shader
  (layered noise waves, moon glitter, foam crests).
- **Characters:** hero/woman/mentor now Ara 3D Gen exports
  (MIT code, CC0 MakeHuman data; params in
  app/static/models/ara-params.json): realistic proportions, photo
  skins, hair, Idle/Walk/Run clips, ~49k tris hero. Dressed with
  mukut/sash/dhoti/necklaces/Surul Vaal attachments. Textures
  downscaled to 512 and facial morph targets stripped for load perf;
  GLBs ship as chunked models-*.b64.json (UTF-8 push tooling),
  chunk-order bug fixed (numeric sort). CSP now allows blob: for
  GLB embedded textures. Handler timeout 30->120s for large GLBs.
- 100 Avatars (low-poly) and Grab3D high-detail (19-28MB, 300-800k
  tris, modern clothing) rejected vs Ara for this use.

## Honest fidelity
~55-60% of design-sheet/cutscene mood in mandapam framing (realistic
human silhouette + costume + contrast grade). Faces stylised at
close range, temple/animals still procedural/stylised. Photoreal
Son-of-Thanjai ceiling stands (see ADR 0012). Animal/prop CC0
models are being staged separately in ~/workspace/model-staging/
for the next integration round.
