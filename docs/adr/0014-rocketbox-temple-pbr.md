# ADR 0014: Rocketbox humans, Brihadeeswara landmark, PBR granite

Date: 2026-12-19. Status: implemented locally, not pushed.

## Context
No-login direct-download sweep. User wants closest-to-real visuals
on Mac M3 Pro, learning core intact, no false hopes: browser +
open-source assets cannot match the photoreal cutscene / UE5.

## Decisions
- Hero: Microsoft Rocketbox "Arjun" (MIT, Copyright (c) 2020
  Microsoft; upstream README states MIT since 12/2020), woman NPCs:
  Rocketbox "Priya". Realistic faces/hands, natural idle (fixes
  stiff Ara arms). Modern clothes: tee variant kept, other outfit
  variants + morph targets stripped, tee/trousers tinted to period
  dress (bare-torso tint + red sash + dhoti + mukut for hero;
  blouse/saree sash+skirt for Priya), skin warmed. Ara hero remains
  via `?hero=ara`. Honest limit: faces light-skinned/European,
  tee collar/hem can read modern in close-up.
- Temple grandeur: Mint CC0 Brihadeeswara Temple single-mesh model
  as ~37 m grand vimana landmark north of courtyard (vista model,
  not walkable), warm granite tint + lamp/rim lights. Serpent
  statues + stone braziers (3DAssets.dev Jungle Temple kit, CC0)
  in courtyard.
- Materials: Poly Haven CC0 PBR sets (granite_wall, granite_tile,
  monastery_stone_floor, large_sandstone_blocks) downscaled to 1K,
  diffuse+normal applied to pillars/floors/plaza/walls/vimana.
  Served from app/static/textures/ or textures-*.b64.json parts.
- Critique fixes: sash brighter red, crown less bell-like,
  beach rocks darker, dust/firefly sparkle reduced.
- Binaries ship as models-*.b64.json / textures-*.b64.json chunks
  (UTF-8 push tooling), verified byte-exact reassembly.

## Consequences
- Rocketbox GLBs ~8-9 MB each after 1K texture downscale; load is
  async with procedural fallback. Walk clip only (no Run): run
  reuses Walk at 1.7x.
- Screenshots captured LQ on SwiftShader; HQ on M3 Pro will be
  sharper. Still stylised overall; not cutscene photorealism.
