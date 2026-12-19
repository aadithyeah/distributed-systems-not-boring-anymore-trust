# ADR 0007 — Free-Roam World, story quests and the F-key glossary

## Context

The dashboard taught distributed systems as sections and buttons. The
product vision is a *game*: a character free-roaming a Van Gogh Starry
Night world inside/around Tanjore Periya Koil (Brihadeeswarar Temple),
able to exit through the gopuram, see the temple, and reach a nearby
beach — running into distributed-systems scenarios as encounters, with
a GTA-style minimap, third-person follow camera, a Raja Raja Chozhan
character, and a floating "?" / F-key popup explaining any jargon
(ELI5 + example + analogy, Esc closes). The hard requirement: through
the game a user learns *properly and fully* all concepts and payment
mechanics — nothing left as unexplained jargon.

## Decision

- **Canvas 2D third-person follow camera** (character seen from
  behind/above-ish, directional sprite, smooth lerp camera, world
  larger than viewport), inline only, no external assets. A true 3D
  TPS is out of scope for a zero-dependency repo; this is the honest
  2D interpretation, documented as such.
- **One continuous map, four zones:** inner mandapam → courtyard &
  tank → gopuram gate → exterior plaza with the vimana vista → beach
  (waves, boats, lighthouse). Collision (AABB + pillars, substepped
  movement), zone toasts, animated sky/fireflies/lamps/waves,
  reduced-motion static mode, tab-hidden pause, DPR cap, viewport
  culling.
- **Everything is an encounter:** all 16 missions, all 6 chaos
  scenarios, and live services (provider shrines with real
  health/breaker, ledger keeper, reconciliation desk, payout
  counter, gate consumer queue with real lag, DLQ shrine with real
  count, Night Mentor). Panels run the real APIs.
- **Story quests with stakes:** each mission is dialogue → a real
  in-game task that drives the real APIs (so backend proof exists) →
  an understanding check → backend submit. Wrong answers cost hearts
  (5-heart HUD); explanations + glossary link follow every wrong
  answer and retry is always allowed (never soft-lock). Losing all
  hearts faints Chozhan: respawn at the nearest diya lamp, healed,
  quest step reset, star rating dented — **no XP loss**, because XP
  integrity is server-side proof and must not be gameable either way.
  Diya lamps along paths heal; quest completion heals.
- **Ambient life + generated sound:** snakes slithering in grass
  (hiss + flee when approached, harmless), peacocks, monkeys on
  walls, cats, owl/bats, fireflies — wander AI, zone-appropriate.
  WebAudio-generated ambience (crickets, owl, wind, waves near the
  beach, temple bell, footsteps, blips, success chime, failure thud,
  snake hiss), mute toggle + M key, starts only after first user
  interaction, pauses when hidden. Only the mute preference is kept
  in localStorage; the API key never is (memory only, masked).
- **Glossary as a backend context** (`app/glossary.py`,
  `GET /api/v1/glossary[/{term}]`, auth required): 73 terms, each
  ELI5 + real PayFlow example + temple analogy + "see it in the
  world". F / "?" / clicking highlighted jargon opens it; Esc closes
  (priority: glossary > panel > onboarding; typing in inputs never
  moves the character or triggers F).
- **Coverage is a checked invariant, not a slogan:**
  `validate_glossary()` fails if any Academy module concept is
  missing; `validate_world()` fails if any mission lacks an
  encounter/quest, any scenario lacks a shrine, or any quest lacks
  story/task/check. `docs/CURRICULUM_MAP.md` maps modules, missions
  and terms to zones/encounters; tests assert all of it.
- **Minimap:** GTA-style, player arrow with facing, colour-coded
  markers (gold available / green completed / grey locked / purple
  mentor). Clicking a marker shows its objective — **no teleport**;
  walking the world is the game.

## Consequences

- The dashboard sections remain fully usable below the world; the
  world is a new top section, not a replacement.
- Quest check answers are client-visible (learning game); XP still
  requires backend proof, so there is nothing to cheat *for*.
- Health/stars are client-side stakes only and never touch financial
  or XP state.
- Respectful depiction: the temple is scenery and story setting; no
  religious mechanics are gamified.
