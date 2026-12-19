"""Academy content catalog (Release 5): curriculum, missions, achievements.

Pure structured data — no behaviour. The campaign is a Starry Night voyage
across the PRD's ten modules: each chapter has a narrative title, but the
technical content is exact and every mission objective maps to a verifier
in app/academy.py that checks stored backend state (never client claims).

Catalog integrity (unique ids, prerequisites exist, no cycles, every
mission belongs to a real module) is enforced by validate_catalog() and
covered by tests, so a bad content edit fails loudly instead of soft-
locking a player's campaign.
"""

# -- player ranks: (minimum total XP, level, Starry Night title) -------------
RANKS = [
    (0, 1, "Stargazer"),
    (100, 2, "Night Watcher"),
    (250, 3, "Comet Rider"),
    (500, 4, "Nebula Navigator"),
    (800, 5, "Eclipse Engineer"),
    (1150, 6, "Aurora Architect"),
    (1500, 7, "Distributed Systems Sage"),
]


def _lesson(module_id, n, title, concept, observe, experiment, challenge, takeaways):
    return {"id": f"{module_id}-lesson-{n}", "moduleId": module_id,
            "title": title, "concept": concept, "observeInPayFlow": observe,
            "experiment": experiment, "challenge": challenge,
            "keyTakeaways": takeaways}


# -- curriculum: the PRD's ten modules, four stages per lesson ---------------
MODULES = [
    {"id": "foundations", "number": 1, "title": "Foundations",
     "chapter": "🌠 First Light Over the Village",
     "summary": "Client-server, HTTP, RPC and networking: every distributed "
                "system starts as one request crossing a wire that can fail.",
     "concepts": ["Client-server", "HTTP", "RPC", "Networking"]},
    {"id": "service-architecture", "number": 2, "title": "Service Architecture",
     "chapter": "🏘️ The Village of Services",
     "summary": "Monoliths, microservices and gateways: boundaries first, "
                "distribution only when a boundary earns it.",
     "concepts": ["Monoliths", "Microservices", "Gateways", "Bounded contexts"]},
    {"id": "reliability", "number": 3, "title": "Reliability",
     "chapter": "🌪️ Storms Over the Rhône",
     "summary": "Timeouts, retries and circuit breakers: designing for the "
                "day every dependency says no — or says nothing at all.",
     "concepts": ["Timeouts", "Retries", "Circuit breakers", "UNKNOWN outcomes"]},
    {"id": "data-consistency", "number": 4, "title": "Data Consistency",
     "chapter": "🌊 Two Rivers, One Truth",
     "summary": "Replication, CAP and isolation: when copies disagree, "
                "decide in advance which truth wins.",
     "concepts": ["Replication", "CAP theorem", "Isolation", "Consistency models"]},
    {"id": "messaging", "number": 5, "title": "Messaging",
     "chapter": "📬 Letters Across the Night",
     "summary": "Kafka-style topics, partitions and delivery guarantees: "
                "at-least-once is a promise that duplicates will visit you.",
     "concepts": ["Topics", "Partitions", "Consumer groups", "DLQ", "Outbox"]},
    {"id": "transactions", "number": 6, "title": "Transactions",
     "chapter": "⚖️ The Ledger of Stars",
     "summary": "Sagas, the outbox pattern and idempotency: exactly-once "
                "effects built from at-least-once parts.",
     "concepts": ["Sagas", "Outbox pattern", "Idempotency", "Double-entry ledger"]},
    {"id": "scaling", "number": 7, "title": "Scaling",
     "chapter": "🌌 A Wider Sky",
     "summary": "Load balancing, sharding and caching: grow without "
                "turning one bottleneck into ten.",
     "concepts": ["Load balancing", "Sharding", "Caching", "Graceful degradation"]},
    {"id": "coordination", "number": 8, "title": "Coordination",
     "chapter": "🧭 Who Steers the Constellation?",
     "summary": "Distributed locks, leader election and consensus: agreeing "
                "on one truth when the network partitions.",
     "concepts": ["Distributed locks", "Leader election", "Consensus", "Quorums"]},
    {"id": "observability", "number": 9, "title": "Observability",
     "chapter": "🔭 Telescopes on Production",
     "summary": "Logs, metrics and traces: you cannot fix a system you "
                "cannot see, and correlation IDs are the star charts.",
     "concepts": ["Logs", "Metrics", "Traces", "Correlation IDs"]},
    {"id": "production-engineering", "number": 10,
     "title": "Production Engineering",
     "chapter": "🛡️ Keepers of the Night Watch",
     "summary": "Chaos engineering, SLOs and recovery: prove resilience "
                "before your users discover its absence.",
     "concepts": ["Chaos engineering", "SLOs", "Recovery", "Deterministic replay"]},
]

LESSONS = [
    _lesson("foundations", 1, "One request, one wire, many failures",
            "A client-server call crosses a network that can delay, drop, "
            "duplicate or reorder messages. HTTP is request/response over "
            "that wire; RPC hides the wire behind a function call, which is "
            "exactly why RPC failures surprise people — a local call cannot "
            "time out ambiguously, a remote one can.",
            "Create a payment and read its history: CREATED → PROCESSING → "
            "a terminal state, each step persisted with a correlation ID.",
            "Make Provider A slow (Chaos Lab latency) and watch the payment "
            "land in UNKNOWN instead of FAILED.",
            "Explain to a teammate why a timed-out payment must not be "
            "retried blindly. Then complete First Light.",
            ["The network is not reliable, and it is not free",
             "A timeout means 'unknown', not 'failed'",
             "Correlation IDs stitch one request across every log"]),
    _lesson("service-architecture", 1, "Boundaries before distribution",
            "A modular monolith keeps bounded contexts (merchant, payment, "
            "provider, ledger) as separate modules in one process. "
            "Microservices buy independent scaling/deployment at the cost "
            "of network failure modes between every boundary — pay that "
            "cost only where a boundary earns it.",
            "Read docs/ARCHITECTURE.md: each PayFlow module owns one "
            "capability and states what it does not own.",
            "Inject a provider outage: only routing behaviour changes; "
            "payment invariants are untouched because the simulation "
            "context cannot reach into payment state.",
            "Name one PayFlow module you would extract first and the "
            "interface it would expose.",
            ["Bounded contexts are the seams of future services",
             "Distribution adds failure modes; earn them deliberately",
             "A gateway/API layer is where auth and correlation IDs live"]),
    _lesson("reliability", 1, "Timeouts, retries and the breaker",
            "Every remote call needs a timeout. Retries are only safe when "
            "the operation is idempotent or provably never happened "
            "(CONNECTION_ERROR). A circuit breaker stops traffic to a "
            "failing dependency, then half-opens with a single trial so "
            "recovery is detected without a thundering herd.",
            "GET /providers shows breaker state, failure count and retry "
            "policy per provider, live.",
            "Fail Provider A repeatedly until its breaker opens, watch "
            "traffic fall back to B, then let it half-open and recover.",
            "Complete Survive a Provider Outage and Breaker Whisperer.",
            ["Retry only what is safe to repeat",
             "UNKNOWN is never retried — resolve it explicitly",
             "Breakers convert cascading failure into fast fallback"]),
    _lesson("data-consistency", 1, "When copies disagree",
            "Replication copies data for durability and read scale, but "
            "replicas lag. CAP says a partitioned system must choose "
            "consistency or availability. Isolation levels decide what "
            "concurrent transactions may observe of each other.",
            "PayFlow's SQLite file is one source of truth; the cache is a "
            "replica that may be stale or absent — payments never depend "
            "on it.",
            "Run a Cache Blackout experiment: reads degrade to the DB and "
            "payments keep succeeding.",
            "Settle payments in two currencies and verify the ledger "
            "trial balance per currency.",
            ["Stale reads are a design choice, not a bug, when declared",
             "The source of truth must be named, singular and durable",
             "Balances derived from entries cannot drift from history"]),
    _lesson("messaging", 1, "At-least-once means duplicates",
            "Topics decouple producers from consumers; consumer groups "
            "track independent offsets, so lag is per-group. Brokers "
            "redeliver after crashes, giving at-least-once delivery — "
            "consumers must be idempotent, and poison messages need a "
            "dead-letter queue after bounded retries.",
            "Dispatch events and read /events/consumers: lag, offset and "
            "DLQ counts per group, scoped to your merchant.",
            "Fail the notification-worker: its deliveries retry then "
            "dead-letter while analytics keeps flowing.",
            "Absorb a duplicate delivery, then handle a poison message "
            "in the DLQ.",
            ["Exactly-once delivery is a myth; exactly-once effects are not",
             "Lag is a first-class health signal",
             "DLQ + bounded retry beats infinite retry every time"]),
    _lesson("transactions", 1, "Idempotency and the outbox",
            "An idempotency key makes a retried request return the "
            "original result instead of charging twice — enforced here by "
            "UNIQUE(merchant_id, idempotency_key). The transactional "
            "outbox writes the event in the same DB transaction as the "
            "state change, so events exist iff state committed. Sagas "
            "extend this across services with compensating actions.",
            "Replay a payment with the same Idempotency-Key: same payment, "
            "one attempt, Idempotent-Replay: true.",
            "Hammer one key ten times (the Duplicate Storm) and count "
            "payments and ledger postings: exactly one of each.",
            "Complete Retry Without Double-Charging and Ledger Keeper.",
            ["Idempotency keys turn retries from danger into safety",
             "Outbox = no lost events, no phantom events",
             "Double-entry: every debit has its credit, always"]),
    _lesson("scaling", 1, "Cache is an optimisation, never a dependency",
            "Load balancing spreads traffic, sharding splits data, and "
            "caching avoids repeated work — but a cache that the system "
            "cannot live without is just a second database with worse "
            "durability. Graceful degradation means the slow path works.",
            "GET /cache/stats shows hits, misses, errors and hit rate for "
            "the in-process TTL cache (Redis stand-in).",
            "Inject CACHE_OUTAGE and create payments: auth and routing "
            "fall back to SQLite and keep working.",
            "Survive a traffic spike experiment with the ledger balanced.",
            ["Design the degraded path before you need it",
             "TTL + invalidation beats hoping entries stay fresh",
             "Scale the bottleneck you measured, not the one you imagined"]),
    _lesson("coordination", 1, "Agreeing under partition",
            "Leader election picks one coordinator; consensus (Raft/Paxos) "
            "lets a quorum agree on an ordered log despite failures. "
            "Distributed locks are leases with fencing tokens, not magic "
            "mutexes — a paused holder can wake up believing it still "
            "owns the lock.",
            "PayFlow serialises payment creation with a lock + DB unique "
            "constraints: the constraint is the real coordination, the "
            "lock only serialises the mock call.",
            "Fire 50 concurrent duplicate requests (see the test suite): "
            "one payment wins, 49 replay it.",
            "Complete the Concurrent Duplicate Storm mission.",
            ["Unique constraints coordinate better than hopeful locks",
             "Quorums trade latency for agreement",
             "Fencing tokens make stale lock-holders harmless"]),
    _lesson("observability", 1, "Star charts for incidents",
            "Logs record events, metrics aggregate them, traces follow "
            "one request across services. A correlation ID propagated "
            "payment → outbox event → consumer effect turns 'something "
            "failed' into a single searchable story.",
            "Every PayFlow response carries X-Correlation-Id; events and "
            "deliveries store it end to end.",
            "Break a consumer, then trace one event from payment to DLQ "
            "using only the events API.",
            "Drive consumer lag back to zero and complete Lag Zero.",
            ["If it has no correlation ID, it did not happen observably",
             "Lag, DLQ depth and breaker state are golden signals here",
             "Metrics must reflect stored state, never client claims"]),
    _lesson("production-engineering", 1, "Break it on purpose, replay it exactly",
            "Chaos engineering injects controlled failure to verify "
            "resilience hypotheses. SLOs define how much failure is "
            "acceptable. Deterministic replay — same seed, config and "
            "fault schedule — turns a 3 a.m. incident into a reproducible "
            "experiment you can regression-test.",
            "Chaos Arena experiments snapshot a baseline, inject faults, "
            "and restore on stop/reset so nothing leaks.",
            "Run Provider Meltdown, stop it, then replay: the outcome "
            "comparison is reported honestly, equal or not.",
            "Complete Replay Master with an identical replay verdict.",
            ["Hypothesis first, fault second, verdict always",
             "Cleanup is part of the experiment, not an afterthought",
             "Reproducibility is what makes chaos science, not vandalism"]),
]

# -- missions -----------------------------------------------------------------
# prerequisites: mission ids that must be AWARDED before start/submit.
# The three original missions stay prerequisite-free roots so the legacy
# progress endpoint keeps its exact behaviour.
MISSIONS = [
    {"id": "first-light-payment", "moduleId": "foundations",
     "title": "🌠 First Light",
     "concept": "Client-server payments",
     "story": "The village is dark and the first lantern is yours to light: "
              "send one payment across the wire and watch it settle.",
     "objective": "Create a payment that reaches SUCCEEDED.",
     "description": "Create a payment that reaches SUCCEEDED.",
     "prerequisites": [], "xp": 50,
     "hint": "No succeeded payment is stored yet. Create one payment with a "
             "healthy provider and check its status."},
    {"id": "idempotent-replay", "moduleId": "transactions",
     "title": "Retry without double-charging",
     "concept": "Idempotency",
     "story": "The network ate your response and your client retried. "
              "Prove the customer was charged exactly once.",
     "objective": "Create a payment, then repeat the exact request with "
                  "the same Idempotency-Key.",
     "description": "Create a payment, then repeat the exact request with "
                    "the same Idempotency-Key. One payment, one provider attempt.",
     "prerequisites": [], "xp": 100,
     "hint": "No replayed payment is stored yet. Repeat one exact request "
             "with the same Idempotency-Key and payload."},
    {"id": "provider-fallback", "moduleId": "reliability",
     "title": "Survive a provider outage",
     "concept": "Routing & fault tolerance",
     "story": "Provider A just died mid-checkout, the way providers do. "
              "Traffic must find another road home.",
     "objective": "Inject an outage on Mock Provider A and create a new "
                  "payment that succeeds via fallback.",
     "description": "Inject an outage on Mock Provider A and create a new "
                    "payment; routing should fall back to Mock Provider B.",
     "prerequisites": [], "xp": 100,
     "hint": "No succeeded fallback payment is stored yet. Knock out "
             "Provider A, then create a fresh payment."},
    {"id": "unknown-resolution", "moduleId": "reliability",
     "title": "UNKNOWN is not FAILED",
     "concept": "Timeouts & ambiguous outcomes",
     "story": "A payment vanished into the night: the provider may have "
              "taken the money. Investigate — never guess, never retry.",
     "objective": "Make a provider time out so a payment lands in "
                  "UNKNOWN, then resolve it explicitly.",
     "description": "Make a provider time out so a payment lands in UNKNOWN, "
                    "then resolve it explicitly instead of retrying it.",
     "prerequisites": [], "xp": 150,
     "hint": "No payment resolved from UNKNOWN is stored yet. Cause a "
             "timeout, then POST its resolution."},
    {"id": "ledger-balanced-settlement", "moduleId": "transactions",
     "title": "⚖️ Keeper of the Ledger",
     "concept": "Double-entry accounting",
     "story": "Every star that settles must balance: a debit somewhere, "
              "a credit somewhere else, difference zero.",
     "objective": "Settle at least one payment and keep the trial "
                  "balance balanced in every currency.",
     "description": "Settle a succeeded payment into the double-entry "
                    "ledger with a balanced trial balance.",
     "prerequisites": ["first-light-payment"], "xp": 100,
     "hint": "The ledger shows no balanced settlement for you yet. A "
             "succeeded payment posts one automatically."},
    {"id": "breaker-trip-recover", "moduleId": "reliability",
     "title": "🌪️ Breaker Whisperer",
     "concept": "Circuit breakers",
     "story": "Hammering a dead provider helps no one. Trip the breaker, "
              "let traffic fall back, then coax it half-open to recovery.",
     "objective": "Open a provider's circuit breaker through failures, "
                  "then recover it with a successful half-open trial.",
     "description": "Trip a circuit breaker open, then recover it via a "
                    "successful half-open trial request.",
     "prerequisites": ["provider-fallback"], "xp": 150,
     "hint": "No breaker recovery is recorded yet. Fail one provider "
             "past its threshold, wait out the reset timeout, then send "
             "a payment it can succeed at."},
    {"id": "duplicate-delivery-absorbed", "moduleId": "messaging",
     "title": "👯 Duplicate Storm Tamer",
     "concept": "At-least-once delivery & idempotent consumers",
     "story": "The broker is redelivering letters you already read. "
              "Effects must still happen exactly once.",
     "objective": "Cause a duplicate event delivery and prove the "
                  "consumer absorbed it without duplicating its effect.",
     "description": "Redeliver an event (or run a duplication experiment) "
                    "and let the idempotent consumer absorb the copy.",
     "prerequisites": ["idempotent-replay"], "xp": 150,
     "hint": "No absorbed duplicate is recorded yet. Dispatch events, "
             "redeliver one, dispatch again — or run Duplicate Storm."},
    {"id": "dlq-poison-handled", "moduleId": "messaging",
     "title": "📬 Wrangler of Dead Letters",
     "concept": "Bounded retry & DLQ",
     "story": "One poison message keeps crashing a consumer. Quarantine "
              "it in the dead-letter queue instead of retrying forever.",
     "objective": "Drive a consumer delivery through bounded retries "
                  "into the DLQ.",
     "description": "Fail a consumer until a delivery exhausts retries "
                    "and lands in the dead-letter queue.",
     "prerequisites": ["duplicate-delivery-absorbed"], "xp": 150,
     "hint": "No dead-lettered delivery is recorded for you yet. Fail a "
             "consumer and dispatch until retries are exhausted."},
    {"id": "cache-outage-degradation", "moduleId": "scaling",
     "title": "🧊 Cache Blackout Survivor",
     "concept": "Graceful degradation",
     "story": "Redis just went dark. If payments stop, your cache was "
              "a dependency in disguise.",
     "objective": "Succeed a payment while the cache outage fault is "
                  "active.",
     "description": "Create a succeeded payment during a cache outage; "
                    "the DB fallback must carry the system.",
     "prerequisites": ["provider-fallback"], "xp": 150,
     "hint": "No payment succeeded during a cache outage yet. Inject "
             "CACHE_OUTAGE, then pay before resetting faults."},
    {"id": "chaos-replay-equal", "moduleId": "production-engineering",
     "title": "⏪ Replay Master",
     "concept": "Deterministic simulation",
     "story": "Anyone can survive a disaster once. Scientists replay "
              "the exact same disaster and get the exact same outcome.",
     "objective": "Run a chaos experiment, then replay it with an "
                  "identical (equal) outcome verdict.",
     "description": "Replay a chaos experiment deterministically with "
                    "replay.equal = true.",
     "prerequisites": ["provider-fallback"], "xp": 200,
     "hint": "No equal replay is recorded yet. Run an experiment with "
             "traffic, stop it, then replay it."},
    {"id": "traffic-spike-survival", "moduleId": "scaling",
     "title": "🌊 Traffic Tsunami Rider",
     "concept": "Load & backpressure",
     "story": "A flash sale just hit your little village. Ten payments "
              "in a spike, all settled, ledger balanced.",
     "objective": "In one experiment, survive a TRAFFIC_SPIKE with at "
                  "least 10 succeeded payments.",
     "description": "Inject a traffic spike in an experiment and settle "
                    "at least 10 payments.",
     "prerequisites": ["chaos-replay-equal"], "xp": 150,
     "hint": "No spike experiment with 10+ succeeded payments is stored "
             "yet. Start an experiment and inject TRAFFIC_SPIKE."},
    {"id": "concurrent-duplicate-storm", "moduleId": "coordination",
     "title": "🌀 Storm of Ten Retries",
     "concept": "Concurrency & unique constraints",
     "story": "Ten identical requests arrive as one. Exactly one "
              "payment may exist when the storm passes.",
     "objective": "Replay one idempotency key at least 9 times so a "
                  "single payment absorbs 10 identical requests.",
     "description": "Send the same payment request 10 times with one "
                    "Idempotency-Key; one payment, one attempt.",
     "prerequisites": ["idempotent-replay"], "xp": 200,
     "hint": "No payment has absorbed 9+ replays yet. Repeat one exact "
             "request with the same key until replayCount reaches 9."},
    {"id": "consumer-lag-zero", "moduleId": "observability",
     "title": "🔭 Lag Zero",
     "concept": "Consumer lag & golden signals",
     "story": "The telescopes are clear: every event published, every "
              "consumer caught up, nothing hiding in the outbox.",
     "objective": "Process at least 3 of your events with consumer "
                  "lag and unpublished outbox both at zero.",
     "description": "Dispatch events until lag and unpublished outbox "
                    "are zero with at least 3 processed deliveries.",
     "prerequisites": ["duplicate-delivery-absorbed"], "xp": 100,
     "hint": "Lag is not zero (or too few events processed) yet. "
             "Dispatch events and check /events/consumers."},
    {"id": "multi-currency-settlement", "moduleId": "data-consistency",
     "title": "🌊 Two Rivers Settled",
     "concept": "Per-currency consistency",
     "story": "Rupees and dollars flow through the same ledger and must "
              "never mix: each currency balances on its own.",
     "objective": "Hold a merchant payable balance in at least two "
                  "currencies with a balanced trial balance.",
     "description": "Settle succeeded payments in two currencies; each "
                    "currency's trial balance stays balanced.",
     "prerequisites": ["ledger-balanced-settlement"], "xp": 150,
     "hint": "Fewer than two settled currencies are stored yet. Succeed "
             "payments in e.g. INR and USD."},
    {"id": "reconciliation-detective", "moduleId": "transactions",
     "title": "🔎 Truth-Seeker of the Night Ledger",
     "concept": "Reconciliation",
     "story": "Two ledgers, two truths. The provider swears one thing, "
              "your database another. Find where they disagree — "
              "especially the payment lost in UNKNOWN.",
     "objective": "Run reconciliation against a provider report and "
                  "surface at least one discrepancy.",
     "description": "Import a provider settlement report (inject a "
                    "discrepancy if your system is too clean) and run "
                    "reconciliation to surface a mismatch.",
     "prerequisites": ["ledger-balanced-settlement"], "xp": 150,
     "hint": "No reconciliation discrepancy is recorded yet. Generate "
             "a provider report with a discrepancy injected, import it, "
             "and run reconciliation."},
    {"id": "first-payout", "moduleId": "transactions",
     "title": "🌙 First Payout Under the Stars",
     "concept": "Settlement",
     "story": "Settled stars must eventually come home. Pay out part "
              "of your merchant payable — exactly once, never below "
              "zero, trial balance intact.",
     "objective": "Create a settlement paying out part of your "
                  "payable balance.",
     "description": "Settle part of the merchant payable balance via "
                    "POST /settlements with an idempotency key.",
     "prerequisites": ["reconciliation-detective"], "xp": 150,
     "hint": "No settlement is recorded yet. Check /ledger/balance, "
             "then settle an amount within your payable."},
    {"id": "stale-read-survivor", "moduleId": "data-consistency",
     "title": "🚣 The Replica Boats",
     "concept": "Replication lag + consistency levels",
     "story": "Three boats carry copies of the temple ledger across "
              "the water. They do not arrive together — read from a "
              "boat too early and you read yesterday's truth.",
     "objective": "Observe a stale eventual read in the replication "
                  "simulator, then prove read-your-writes saves you "
                  "from losing your own write.",
     "description": "Write to the primary, read eventual from a "
                    "lagging replica (stale), then read with "
                    "read-your-writes at your session version. "
                    "Simulator: POST /simulators/replication/*.",
     "prerequisites": ["multi-currency-settlement"], "xp": 150,
     "hint": "No stale read + read-your-writes save recorded yet. "
             "Configure lag > 0, write, read eventual immediately, "
             "then read read-your-writes with your session version."},
    {"id": "leader-election-keeper", "moduleId": "coordination",
     "title": "🗼 Keeper of the Lighthouse Election",
     "concept": "Leader election + quorum commit",
     "story": "Five lighthouse keepers, one lamp. They must agree "
              "who tends it — by majority vote, in numbered terms — "
              "or the ships see two lights and wreck.",
     "objective": "Run the consensus simulator until a leader is "
                  "elected by quorum, then commit a write that a "
                  "majority holds.",
     "description": "Tick the consensus simulator through an "
                    "election and commit a quorum write. Simulator: "
                    "POST /simulators/consensus/*.",
     "prerequisites": ["concurrent-duplicate-storm"], "xp": 150,
     "hint": "No elected leader + quorum commit recorded yet. Tick "
             "the consensus simulator, then write through the leader."},
    {"id": "cap-partition-choice", "moduleId": "coordination",
     "title": "🌊 The CAP Choice at the Broken Bridge",
     "concept": "CAP theorem: CP vs AP under partition",
     "story": "The bridge between the temple and the beach is down. "
              "Both sides still want to take payments. You cannot "
              "have consistency and availability — choose, and pay "
              "the price of your choice.",
     "objective": "In CP mode, get a minority-partition write "
                  "refused for lack of quorum; in AP mode, accept a "
                  "divergent write and reconcile the conflict on heal.",
     "description": "Partition the consensus simulator, attempt a "
                    "minority write in CP mode (refused), repeat in "
                    "AP mode (divergent), heal and watch the "
                    "conflicting entry lose.",
     "prerequisites": ["leader-election-keeper"], "xp": 200,
     "hint": "Need all three proofs: CP refusal, AP divergence, "
             "heal conflict. Partition 2-vs-3 with the leader in the "
             "minority; CP refuses, AP accepts, heal reconciles."},
]

# -- achievements ---------------------------------------------------------------
ACHIEVEMENTS = [
    {"id": "first-payment", "title": "🌠 First Light",
     "description": "Your first payment succeeded."},
    {"id": "fallback-survivor", "title": "🛟 Fallback Survivor",
     "description": "A payment survived a provider outage via fallback."},
    {"id": "unknown-resolver", "title": "🕵️ Unknown Resolver",
     "description": "You resolved an UNKNOWN payment explicitly."},
    {"id": "ledger-keeper", "title": "⚖️ Ledger Keeper",
     "description": "A settlement posted and the trial balance balanced."},
    {"id": "duplicate-tamer", "title": "👯 Duplicate Tamer",
     "description": "A duplicate delivery was absorbed exactly once."},
    {"id": "dlq-wrangler", "title": "📬 DLQ Wrangler",
     "description": "A poison message was quarantined in the DLQ."},
    {"id": "breaker-whisperer", "title": "🌪️ Breaker Whisperer",
     "description": "A circuit breaker tripped and recovered."},
    {"id": "cache-survivor", "title": "🧊 Cache Survivor",
     "description": "Payments kept flowing through a cache blackout."},
    {"id": "chaos-scientist", "title": "🧪 Chaos Scientist",
     "description": "You ran a chaos experiment to a stopped, cleaned-up end."},
    {"id": "replay-master", "title": "⏪ Replay Master",
     "description": "An experiment replayed with an identical outcome."},
    {"id": "storm-rider", "title": "🌀 Storm Rider",
     "description": "One payment absorbed a storm of duplicate retries."},
    {"id": "nebula-navigator", "title": "🌌 Nebula Navigator",
     "description": "Reached 500 XP in the Academy campaign."},
    {"id": "constellation-complete", "title": "✨ Constellation Complete",
     "description": "Every Academy mission completed. The sky is yours."},
    {"id": "truth-seeker", "title": "🔎 Truth-Seeker",
     "description": "Reconciliation surfaced a provider/internal mismatch."},
    {"id": "first-payout", "title": "🌙 First Payout",
     "description": "Merchant payable paid out via settlement, exactly once."},
    {"id": "replica-keeper", "title": "🚣 Replica Keeper",
     "description": "Saw a stale read and was saved by read-your-writes."},
    {"id": "lighthouse-keeper", "title": "🗼 Lighthouse Keeper",
     "description": "A leader was elected by quorum and committed a write."},
    {"id": "cap-captain", "title": "🌊 CAP Captain",
     "description": "Chose CP refusal and AP divergence, and reconciled the heal."},
]


def validate_catalog(modules=MODULES, lessons=LESSONS, missions=MISSIONS,
                     achievements=ACHIEVEMENTS, ranks=RANKS):
    """Raise ValueError on any catalog defect; return True when sound.

    Guards the campaign against soft-locks: duplicate ids, missions in
    unknown modules, prerequisites that do not exist, prerequisite
    cycles, non-positive XP, lessons pointing at unknown modules, and
    non-monotonic rank thresholds.
    """
    def unique(items, kind):
        ids = [i["id"] for i in items]
        if len(ids) != len(set(ids)):
            raise ValueError(f"duplicate {kind} id in catalog")
        return set(ids)

    module_ids = unique(modules, "module")
    unique(lessons, "lesson")
    mission_ids = unique(missions, "mission")
    unique(achievements, "achievement")
    for lesson in lessons:
        if lesson["moduleId"] not in module_ids:
            raise ValueError(f"lesson {lesson['id']} has unknown module")
    for mission in missions:
        if mission["moduleId"] not in module_ids:
            raise ValueError(f"mission {mission['id']} has unknown module")
        if not isinstance(mission["xp"], int) or mission["xp"] <= 0:
            raise ValueError(f"mission {mission['id']} has invalid xp")
        for prereq in mission["prerequisites"]:
            if prereq not in mission_ids:
                raise ValueError(
                    f"mission {mission['id']} prerequisite {prereq} missing")
            if prereq == mission["id"]:
                raise ValueError(f"mission {mission['id']} requires itself")
    # Cycle detection (iterative DFS over prerequisite edges).
    graph = {m["id"]: list(m["prerequisites"]) for m in missions}
    state = {}  # id -> 1 visiting, 2 done
    for root in graph:
        if state.get(root):
            continue
        stack = [(root, iter(graph[root]))]
        state[root] = 1
        while stack:
            node, edges = stack[-1]
            advanced = False
            for nxt in edges:
                if state.get(nxt) == 1:
                    raise ValueError(f"prerequisite cycle involving {nxt}")
                if not state.get(nxt):
                    state[nxt] = 1
                    stack.append((nxt, iter(graph[nxt])))
                    advanced = True
                    break
            if not advanced:
                state[node] = 2
                stack.pop()
    thresholds = [r[0] for r in ranks]
    if thresholds != sorted(thresholds) or thresholds[0] != 0:
        raise ValueError("rank thresholds must start at 0 and increase")
    return True
