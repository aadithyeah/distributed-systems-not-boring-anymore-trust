# Curriculum Map — learn everything through the Free-Roam World

Generated from the same data the game serves (`app/content.py`,
`app/glossary.py`, `app/world.py`) and checked by `tests/test_world.py`:
every Academy module concept is in the glossary, every mission has a
world encounter + story quest, every chaos scenario has a shrine.

## Zones

- **Periya Koil — Inner Mandapam** (`mandapam`) — Pillared hall, hanging lamps, the sanctum glow. Money truth lives here: ledger, reconciliation, payout.
- **Temple Courtyard & Tank** (`courtyard`) — Nandi, the temple tank (kulam), provider shrines and the chaos shrines under a swirling sky.
- **Outside the Gopuram — Temple Vista** (`plaza`) — You came OUT: the great vimana of Periya Koil against Van Gogh's sky. The mentor waits here.
- **The Beach Beyond the Temple** (`beach`) — Waves, boats and a lighthouse guiding payment ships home. Traffic tsunamis are born here.

Healing diya lamps: 9 save/heal points across all zones.

## Modules → concepts → glossary

### 1. Foundations — 🌠 First Light Over the Village
Concepts: Client-server, HTTP, RPC, Networking
Glossary: `timeout`, `api-key-auth`, `webhook`, `concurrency`, `correlation-id`, `client-server`, `http`, `rpc`, `networking`, `merchant`, `payment-lifecycle`

### 2. Service Architecture — 🏘️ The Village of Services
Concepts: Monoliths, Microservices, Gateways, Bounded contexts
Glossary: `provider-routing`, `api-key-auth`, `monolith`, `microservices`, `gateway`, `bounded-context`

### 3. Reliability — 🌪️ Storms Over the Rhône
Concepts: Timeouts, Retries, Circuit breakers, UNKNOWN outcomes
Glossary: `unknown-vs-failed`, `timeout`, `retry`, `backoff`, `circuit-breaker`, `fallback`, `provider-routing`, `latency`, `graceful-degradation`, `payment-lifecycle`, `attempt`

### 4. Data Consistency — 🌊 Two Rivers, One Truth
Concepts: Replication, CAP theorem, Isolation, Consistency models
Glossary: `trial-balance`, `cache-invalidation`, `consistency`, `availability`, `cap-theorem`, `partition`, `replication`, `transaction`, `isolation`, `deadlock`

### 5. Messaging — 📬 Letters Across the Night
Concepts: Topics, Partitions, Consumer groups, DLQ, Outbox
Glossary: `webhook`, `outbox`, `event`, `consumer`, `consumer-group`, `offset`, `lag`, `at-least-once`, `exactly-once`, `deduplication`, `dlq`, `topic`, `partitioning-data`

### 6. Transactions — ⚖️ The Ledger of Stars
Concepts: Sagas, Outbox pattern, Idempotency, Double-entry ledger
Glossary: `idempotency`, `ledger`, `double-entry`, `debit-credit`, `trial-balance`, `settlement`, `reconciliation`, `discrepancy`, `outbox`, `exactly-once`, `deduplication`, `race-condition`, `transaction`, `saga`, `merchant`

### 7. Scaling — 🌌 A Wider Sky
Concepts: Load balancing, Sharding, Caching, Graceful degradation
Glossary: `cache`, `ttl`, `cache-invalidation`, `availability`, `sharding`, `load-balancing`, `rate-limiting`, `throughput`, `partitioning-data`, `graceful-degradation`

### 8. Coordination — 🧭 Who Steers the Constellation?
Concepts: Distributed locks, Leader election, Consensus, Quorums
Glossary: `partition`, `leader-election`, `consensus`, `quorum`, `distributed-lock`, `concurrency`, `race-condition`, `deadlock`

### 9. Observability — 🔭 Telescopes on Production
Concepts: Logs, Metrics, Traces, Correlation IDs
Glossary: `reconciliation`, `lag`, `latency`, `throughput`, `p95`, `observability`, `correlation-id`, `slo`

### 10. Production Engineering — 🛡️ Keepers of the Night Watch
Concepts: Chaos engineering, SLOs, Recovery, Deterministic replay
Glossary: `chaos-engineering`, `blast-radius`, `deterministic-replay`, `seed`, `slo`, `recovery`

## Missions → world encounter → quest

| Mission | Zone | Giver | Quest steps | Check term |
|---|---|---|---|---|
| `first-light-payment` 🌠 First Light (50 XP) | Periya Koil — Inner Mandapam | Sanctum Lamp-Keeper | dialogue → real task → check → backend submit | `networking` |
| `idempotent-replay` Retry without double-charging (100 XP) | Temple Courtyard & Tank | Token Shrine Keeper | dialogue → real task → check → backend submit | `idempotency` |
| `provider-fallback` Survive a provider outage (100 XP) | Temple Courtyard & Tank | Provider A Shrine | dialogue → real task → check → backend submit | `fallback` |
| `unknown-resolution` UNKNOWN is not FAILED (150 XP) | Temple Courtyard & Tank | Mist Shrine Oracle | dialogue → real task → check → backend submit | `unknown-vs-failed` |
| `ledger-balanced-settlement` ⚖️ Keeper of the Ledger (100 XP) | Periya Koil — Inner Mandapam | Ledger Keeper | dialogue → real task → check → backend submit | `double-entry` |
| `breaker-trip-recover` 🌪️ Breaker Whisperer (150 XP) | Temple Courtyard & Tank | Breaker Shrine | dialogue → real task → check → backend submit | `circuit-breaker` |
| `duplicate-delivery-absorbed` 👯 Duplicate Storm Tamer (150 XP) | Temple Courtyard & Tank | Tank Letter-Keeper | dialogue → real task → check → backend submit | `at-least-once` |
| `dlq-poison-handled` 📬 Wrangler of Dead Letters (150 XP) | Temple Courtyard & Tank | Dead-Letter Shrine | dialogue → real task → check → backend submit | `dlq` |
| `cache-outage-degradation` 🧊 Cache Blackout Survivor (150 XP) | Temple Courtyard & Tank | Cache Shrine | dialogue → real task → check → backend submit | `graceful-degradation` |
| `chaos-replay-equal` ⏪ Replay Master (200 XP) | Outside the Gopuram — Temple Vista | Replay Sage | dialogue → real task → check → backend submit | `deterministic-replay` |
| `traffic-spike-survival` 🌊 Traffic Tsunami Rider (150 XP) | The Beach Beyond the Temple | Lighthouse Keeper | dialogue → real task → check → backend submit | `throughput` |
| `concurrent-duplicate-storm` 🌀 Storm of Ten Retries (200 XP) | Temple Courtyard & Tank | Storm Caller | dialogue → real task → check → backend submit | `concurrency` |
| `consumer-lag-zero` 🔭 Lag Zero (100 XP) | Temple Courtyard & Tank | Gate Queue Marshal | dialogue → real task → check → backend submit | `lag` |
| `multi-currency-settlement` 🌊 Two Rivers Settled (150 XP) | Periya Koil — Inner Mandapam | Two Rivers Scribe | dialogue → real task → check → backend submit | `consistency` |
| `reconciliation-detective` 🔎 Truth-Seeker of the Night Ledger (150 XP) | Periya Koil — Inner Mandapam | Reconciliation Detective | dialogue → real task → check → backend submit | `reconciliation` |
| `first-payout` 🌙 First Payout Under the Stars (150 XP) | Periya Koil — Inner Mandapam | Treasury Counter Clerk | dialogue → real task → check → backend submit | `race-condition` |
| `stale-read-survivor` 🚣 The Replica Boats (150 XP) | The Beach Beyond the Temple | Replica Boatman | dialogue → real task → check → backend submit | `replication` |
| `leader-election-keeper` 🗼 Keeper of the Lighthouse Election (150 XP) | The Beach Beyond the Temple | Lighthouse Council | dialogue → real task → check → backend submit | `quorum` |
| `cap-partition-choice` 🌊 The CAP Choice at the Broken Bridge (200 XP) | The Beach Beyond the Temple | Broken Bridge Warden | dialogue → real task → check → backend submit | `cap-theorem` |

## Chaos scenarios → shrines

- `meltdown` 🔥 Provider Meltdown Shrine — Temple Courtyard & Tank: Provider A dies mid-checkout; routing must fall back.
- `slowdeath` 🐌 Slow Death Shrine — Temple Courtyard & Tank: Provider A answers slower than your timeout: UNKNOWN, not FAILED.
- `dupstorm` 👯 Duplicate Storm Shrine — Temple Courtyard & Tank: Every event delivered twice; effects must stay exactly-once.
- `consumer` 📬 Consumer Collapse Shrine — Temple Courtyard & Tank: The notification worker crashes; lag grows, DLQ fills.
- `cache` 🧊 Cache Blackout Shrine — Temple Courtyard & Tank: Redis is gone; payments must degrade gracefully to the DB.
- `tsunami` 🌊 Traffic Tsunami Shrine — The Beach Beyond the Temple: A flash-sale burst hits the shore all at once.

## Live services in the world

- 🌙 The Night Mentor (`mentor`) — Outside the Gopuram — Temple Vista: Ask anything, analyze your incident from real stored state, or beg a hint. Rule-based, never invents facts.
- ⚖️ Ledger Keeper's Desk (`ledger`) — Periya Koil — Inner Mandapam: Balances derived from entries; trial balance must be zero.
- 🔎 Reconciliation Desk (`reconciliation`) — Periya Koil — Inner Mandapam: Their truth vs your truth, row by row.
- 💸 Payout Counter (`settlement`) — Periya Koil — Inner Mandapam: Pay out your payable — exactly once, never below zero.
- 🏦 Provider A Shrine (live) (`MOCK_PROVIDER_A`) — Temple Courtyard & Tank: Live health, breaker state, retry policy. Break it here.
- 🏛️ Provider B Shrine (live) (`MOCK_PROVIDER_B`) — Temple Courtyard & Tank: The fallback road home. Watch it carry rerouted traffic.
- 📬 Gate Consumer Queue (live lag) (`consumers`) — Temple Courtyard & Tank: Pilgrims = events. Lag is queue length; DLQ is the undeliverable shrine.
- 🕯️ Dead-Letter Shrine (live count) (`dlq`) — Temple Courtyard & Tank: Poison messages quarantined after bounded retries.

## Glossary terms (all explained: ELI5 + example + analogy + where)

- `idempotency` **Idempotency** — modules: transactions; see: Token Shrine in the courtyard (Retry Without Double-Charging quest).
- `unknown-vs-failed` **UNKNOWN vs FAILED** — modules: reliability; see: Mist Shrine in the courtyard; Provider A shrine latency fault.
- `timeout` **Timeout** — modules: reliability, foundations; see: Provider shrines (live timeout/latency in their panels).
- `retry` **Retry** — modules: reliability; see: Provider shrines; Storm of Ten Retries quest.
- `backoff` **Backoff** — modules: reliability; see: Provider shrine panels show retry policy.
- `circuit-breaker` **Circuit Breaker** — modules: reliability; see: Breaker Shrine by Provider A; live breaker state on both provider shrines.
- `fallback` **Fallback** — modules: reliability; see: Provider A/B shrines in the courtyard.
- `provider-routing` **Provider Routing** — modules: reliability, service-architecture; see: Provider shrines; Live Observatory lanes.
- `api-key-auth` **API Key / Auth** — modules: foundations, service-architecture; see: Registration at world entry; key shown masked only.
- `webhook` **Webhook** — modules: messaging, foundations; see: Consumer queue at the gopuram gate.
- `ledger` **Ledger** — modules: transactions; see: Ledger Keeper in the inner mandapam.
- `double-entry` **Double-Entry** — modules: transactions; see: Ledger Keeper; Keeper of the Ledger quest.
- `debit-credit` **Debit / Credit** — modules: transactions; see: Ledger Keeper panel shows both sides.
- `trial-balance` **Trial Balance** — modules: transactions, data-consistency; see: Ledger Keeper; Live Observatory ledger lane.
- `settlement` **Settlement / Payout** — modules: transactions; see: Payout Counter in the mandapam; First Payout quest.
- `reconciliation` **Reconciliation** — modules: transactions, observability; see: Reconciliation Desk in the mandapam; Truth-Seeker quest.
- `discrepancy` **Discrepancy** — modules: transactions; see: Reconciliation Desk debrief.
- `outbox` **Transactional Outbox** — modules: messaging, transactions; see: Consumer queue at the gate; events section.
- `event` **Event** — modules: messaging; see: Gate queue; Live Observatory outbox lane.
- `consumer` **Consumer** — modules: messaging; see: Consumer queue at the gopuram gate.
- `consumer-group` **Consumer Group** — modules: messaging; see: Gate queue panel shows per-group lag/offset.
- `offset` **Offset** — modules: messaging; see: Gate consumer queue panel at the gopuram, per-group offsets live.
- `lag` **Consumer Lag** — modules: messaging, observability; see: Gate queue; Lag Zero quest.
- `at-least-once` **At-Least-Once Delivery** — modules: messaging; see: Duplicate Storm shrine by the temple tank.
- `exactly-once` **Exactly-Once (the myth)** — modules: messaging, transactions; see: Duplicate Storm Tamer quest.
- `deduplication` **Deduplication** — modules: messaging, transactions; see: Token Shrine; tank duplicate shrine.
- `dlq` **Dead-Letter Queue (DLQ)** — modules: messaging; see: Dead-Letter Shrine near the gate; Wrangler quest.
- `cache` **Cache** — modules: scaling; see: Cache Shrine in the courtyard; Cache Blackout scenario.
- `ttl` **TTL (Time To Live)** — modules: scaling; see: Cache Shrine panel / cache stats.
- `cache-invalidation` **Cache Invalidation** — modules: scaling, data-consistency; see: Cache Shrine; provider shrine config changes.
- `consistency` **Consistency** — modules: data-consistency; see: Ledger Keeper vs Cache Shrine — compare them.
- `availability` **Availability** — modules: data-consistency, scaling; see: Cache Blackout scenario shrine.
- `cap-theorem` **CAP Theorem** — modules: data-consistency; see: Mentor dialogue; Two Rivers lesson; beach path split.
- `partition` **Network Partition** — modules: data-consistency, coordination; see: Beach path; chaos scenario shrines.
- `replication` **Replication** — modules: data-consistency; see: Cache Shrine (replica) vs Ledger Keeper (original).
- `leader-election` **Leader Election** — modules: coordination; see: Mentor dialogue; coordination lesson.
- `consensus` **Consensus** — modules: coordination; see: Mentor; Storm of Ten Retries quest.
- `quorum` **Quorum** — modules: coordination; see: Night Mentor dialogue in the plaza; coordination lesson.
- `distributed-lock` **Distributed Lock** — modules: coordination; see: Token Shrine; coordination lesson.
- `sharding` **Sharding** — modules: scaling; see: Night Mentor in the plaza; scaling lesson in the Academy.
- `load-balancing` **Load Balancing** — modules: scaling; see: Provider shrines; gate queue.
- `rate-limiting` **Rate Limiting** — modules: scaling; see: Traffic Tsunami shrine on the beach.
- `latency` **Latency** — modules: reliability, observability; see: Slow Death scenario shrine.
- `throughput` **Throughput** — modules: scaling, observability; see: Traffic Tsunami shrine on the beach; spike metrics.
- `p95` **p95 Latency** — modules: observability; see: Chaos Arena metrics; scenario debriefs.
- `concurrency` **Concurrency** — modules: coordination, foundations; see: Storm of Ten Retries quest in the courtyard.
- `race-condition` **Race Condition** — modules: coordination, transactions; see: Payout Counter; mentor design review.
- `transaction` **Transaction** — modules: transactions, data-consistency; see: Ledger Keeper; outbox at the gate.
- `isolation` **Isolation** — modules: data-consistency; see: Mentor; data-consistency lesson.
- `deadlock` **Deadlock** — modules: coordination, data-consistency; see: Night Mentor dialogue in the plaza; coordination lesson.
- `observability` **Observability** — modules: observability; see: Live Observatory section; mentor incident analysis.
- `correlation-id` **Correlation ID** — modules: observability, foundations; see: Events view; payment history.
- `chaos-engineering` **Chaos Engineering** — modules: production-engineering; see: Chaos scenario shrines across the world.
- `blast-radius` **Blast Radius** — modules: production-engineering; see: Chaos scenario shrines; ADR 0004 in the repo docs.
- `deterministic-replay` **Deterministic Replay** — modules: production-engineering; see: Replay shrine in the courtyard; Replay Master quest.
- `seed` **Random Seed** — modules: production-engineering; see: Chaos Arena controls; replay shrine.
- `client-server` **Client-Server** — modules: foundations; see: World entry registration; First Light quest.
- `http` **HTTP** — modules: foundations; see: Every encounter panel shows the real call it made.
- `rpc` **RPC** — modules: foundations; see: Provider A/B shrines in the courtyard, live panels.
- `networking` **Networking** — modules: foundations; see: Paths between zones; Slow Death shrine.
- `monolith` **Monolith / Modular Monolith** — modules: service-architecture; see: Architecture Studio topology.
- `microservices` **Microservices** — modules: service-architecture; see: Architecture Studio; mentor.
- `gateway` **API Gateway** — modules: service-architecture; see: Gopuram gate between courtyard and plaza.
- `bounded-context` **Bounded Context** — modules: service-architecture; see: Architecture Studio; docs/ARCHITECTURE.md.
- `topic` **Topic** — modules: messaging; see: Gate queue; events section.
- `partitioning-data` **Partitions (messaging)** — modules: messaging, scaling; see: Gate queue; messaging lesson.
- `saga` **Saga** — modules: transactions; see: Mentor dialogue; transactions lesson.
- `graceful-degradation` **Graceful Degradation** — modules: scaling, reliability; see: Cache Shrine; Provider shrines.
- `slo` **SLO** — modules: production-engineering, observability; see: Chaos metrics; production-engineering lesson.
- `recovery` **Recovery** — modules: production-engineering; see: Chaos shrines (stop = cleanup); breaker shrine.
- `merchant` **Merchant** — modules: foundations, transactions; see: World entry registration; Academy leaderboard.
- `payment-lifecycle` **Payment Lifecycle** — modules: foundations, reliability; see: First Light quest; payment chips in Observatory.
- `attempt` **Payment Attempt** — modules: reliability; see: Provider shrines; payment detail.
