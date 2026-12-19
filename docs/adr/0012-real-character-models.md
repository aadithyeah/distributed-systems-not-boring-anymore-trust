# ADR 0012 — Real character models (CC0) + procedural fallback

## Decision
The hero is a real rigged/animated glTF model, not primitives:
Quaternius "Ultimate Animated Character Pack" (CC0 1.0 Universal —
personal/commercial use, modification and redistribution allowed, no
attribution required; credited anyway in
`app/static/models/license.txt`). The model is recoloured (skin tone,
crimson vest/sash, ivory dhoti trousers, gold hat) and dressed with
procedural attachments on its bones: lathe gold mukut crown + halo
arch (Head bone), folded-cloth dhoti with gold border (Hips bone),
crimson sash ribbon (Torso bone). Idle/Walk/Run clips crossfade via
THREE.AnimationMixer, matched to player movement state.

GLTFLoader r149 (MIT, three.js authors) is vendored as a global build
at `app/vendor/GLTFLoader.js` (examples/js was removed after r147;
the examples/jsm module was converted, BufferGeometryUtils'
toTrianglesDrawMode inlined). Models ship as binary .glb
(`app/static/models/{hero,mentor,townsman}.glb`, ~1 MB each) served
same-origin; embedded data-URI buffers were converted to GLB because
the CSP blocks data: fetches. Works offline after clone.

The sculpted procedural Chozhan/NPC system (lathe muscle profiles,
hands/fingers, feet/toes, faces, hair, role clothing) remains as the
instant fallback if the model fails to load, and still dresses all
NPCs (priest/merchant/woman/mentor/boy/townsfolk) and animals.

## Licence investigation (what was rejected and why)
- three.js example models Xbot/Soldier/Michelle: Mixamo-sourced;
  Adobe Mixamo terms restrict standalone redistribution — NOT shipped.
- Ready Player Me: terms do not permit unrestricted redistribution.
- MakeHuman: assets CC0, but no rigged animated game-ready export was
  obtainable in this environment without Blender/MakeHuman setup.
- Khronos CesiumMan etc.: licence-clean but very low quality.
- Quaternius CC0: licence-clean, rigged, animated (Idle/Walk/Run) —
  chosen. Trade-off: stylised proportions, not photoreal; dressing,
  recolour, crown/sash/dhoti and the graphics-max lighting carry the
  Chola-king read at gameplay distance.

## Consequences
- Hero animation is real mocap-style clips (crossfaded), replacing
  procedural limb swing when the model loads.
- ~3.3 MB of model files in repo; binary push needs b64 parts like
  voice clips/intro if pushed through UTF-8-only tooling.
- NPCs/animals remain procedural sculpted; mentor/townsman .glb files
  are shipped for future NPC model swaps.

## Addendum — model push round 2 + sprite bonus mode + HQ ceiling

- NPCs now use real models too: townsman/mentor GLBs cloned per
  encounter/townsfolk/child (skinned-mesh clone with bone rebinding),
  dressed per role (priest cream + sacred thread + tilak, merchant
  turban, woman saree colours + hair bun/jasmine, mentor white beard,
  boy scaled), Idle/Run clips, mixer LOD (frozen beyond 48 m).
- Hero detail: beard/moustache, tilak, hair, earrings, layered gold
  necklaces, armlets, Surul Vaal coil at waist, slimmer/taller
  proportions.
- HD-2D sprite mode kept as a bonus toggle (🎨): painted transparent
  PNG billboards (chozhan back/front, priest, woman so far) with
  cylindrical billboarding, alphaTest, contact shadow, zone tint,
  walk bob/breathing; missing art falls back to models. Models remain
  the default/primary mode per owner choice.
- HQ ceiling raised for M3 Pro-class hardware: DPR cap 2, 4096px
  shadows, bloom 0.55, 16x anisotropy, 420 fireflies, 14 lamp point
  lights + 10 pooled. LQ/auto-degrade unchanged for weaker devices.
- Binary assets (GLB/PNG) ship as chunked `*.b64.json` parts
  (UTF-8-only push tooling); server reassembles; binaries gitignored.
- Honest ceiling unchanged: licence-clean models are stylised
  (~50-55% of cutscene/design-sheet realism), not photoreal.
