"""Free-Roam World data: map, zones, encounters, lamps, story quests.

The world is a continuous canvas map (see app/world_ui.py): inner
mandapam -> temple courtyard -> gopuram gate -> exterior plaza with
the Periya Koil vimana vista -> path -> beach. Every Academy mission,
every chaos scenario and every live service (providers, ledger,
reconciliation, settlement, consumers/DLQ, mentor) is an encounter in
the world, and every mission is a story quest: dialogue, real in-game
tasks that drive the real APIs, and an understanding check. Coverage
is enforced by validate_world() + tests + docs/CURRICULUM_MAP.md, so
"learn everything through the game" is a checked invariant, not a
slogan. Quest XP still comes only from backend proof on submit.
"""
from . import academy, events as events_ctx
from .content import MISSIONS
from .glossary import BY_ID as GLOSSARY_BY_ID

MAP = {"width": 2800, "height": 1400,
       "spawn": {"x": 420, "y": 820}}

ZONES = [
    {"id": "mandapam", "name": "Periya Koil — Inner Mandapam",
     "x": 80, "y": 250, "w": 680, "h": 800,
     "blurb": "Pillared hall, hanging lamps, the sanctum glow. Money "
              "truth lives here: ledger, reconciliation, payout."},
    {"id": "courtyard", "name": "Temple Courtyard & Tank",
     "x": 760, "y": 150, "w": 740, "h": 1100,
     "blurb": "Nandi, the temple tank (kulam), provider shrines and "
              "the chaos shrines under a swirling sky."},
    {"id": "plaza", "name": "Outside the Gopuram — Temple Vista",
     "x": 1500, "y": 150, "w": 550, "h": 1100,
     "blurb": "You came OUT: the great vimana of Periya Koil against "
              "Van Gogh's sky. The mentor waits here."},
    {"id": "beach", "name": "The Beach Beyond the Temple",
     "x": 2050, "y": 150, "w": 750, "h": 1100,
     "blurb": "Waves, boats and a lighthouse guiding payment ships "
              "home. Traffic tsunamis are born here."},
]
ZONE_BY_ID = {z["id"]: z for z in ZONES}

SCENARIOS = ["meltdown", "slowdeath", "dupstorm", "consumer", "cache",
             "tsunami"]

# mission id -> (x, y, zone, giver, icon)
MISSION_SPOTS = {
    "first-light-payment": (420, 430, "mandapam", "Sanctum Lamp-Keeper", "🪔"),
    "ledger-balanced-settlement": (300, 640, "mandapam", "Ledger Keeper", "⚖️"),
    "multi-currency-settlement": (560, 640, "mandapam", "Two Rivers Scribe", "🌊"),
    "reconciliation-detective": (300, 900, "mandapam", "Reconciliation Detective", "🔎"),
    "first-payout": (560, 900, "mandapam", "Treasury Counter Clerk", "💸"),
    "idempotent-replay": (900, 420, "courtyard", "Token Shrine Keeper", "🎟️"),
    "concurrent-duplicate-storm": (1040, 700, "courtyard", "Storm Caller", "🌀"),
    "provider-fallback": (900, 950, "courtyard", "Provider A Shrine", "🏦"),
    "breaker-trip-recover": (1180, 950, "courtyard", "Breaker Shrine", "🌪️"),
    "unknown-resolution": (1320, 420, "courtyard", "Mist Shrine Oracle", "🌫️"),
    "duplicate-delivery-absorbed": (1180, 560, "courtyard", "Tank Letter-Keeper", "👯"),
    "consumer-lag-zero": (1420, 700, "courtyard", "Gate Queue Marshal", "🔭"),
    "dlq-poison-handled": (1420, 900, "courtyard", "Dead-Letter Shrine", "📬"),
    "cache-outage-degradation": (1320, 1080, "courtyard", "Cache Shrine", "🧊"),
    "chaos-replay-equal": (1750, 700, "plaza", "Replay Sage", "⏪"),
    "traffic-spike-survival": (2320, 700, "beach", "Lighthouse Keeper", "🌊"),
    "stale-read-survivor": (2180, 420, "beach", "Replica Boatman", "🚣"),
    "leader-election-keeper": (2560, 480, "beach", "Lighthouse Council", "🗼"),
    "cap-partition-choice": (2560, 980, "beach", "Broken Bridge Warden", "🌊"),
}

# scenario key -> (x, y, zone, title, icon, story)
SCENARIO_SPOTS = {
    "meltdown": (820, 1080, "courtyard", "🔥 Provider Meltdown Shrine", "🔥",
                 "Provider A dies mid-checkout; routing must fall back."),
    "slowdeath": (1320, 250, "courtyard", "🐌 Slow Death Shrine", "🐌",
                  "Provider A answers slower than your timeout: UNKNOWN, not FAILED."),
    "dupstorm": (1040, 420, "courtyard", "👯 Duplicate Storm Shrine", "👯",
                 "Every event delivered twice; effects must stay exactly-once."),
    "consumer": (1420, 500, "courtyard", "📬 Consumer Collapse Shrine", "📬",
                 "The notification worker crashes; lag grows, DLQ fills."),
    "cache": (1180, 1150, "courtyard", "🧊 Cache Blackout Shrine", "🧊",
              "Redis is gone; payments must degrade gracefully to the DB."),
    "tsunami": (2180, 950, "beach", "🌊 Traffic Tsunami Shrine", "🌊",
                "A flash-sale burst hits the shore all at once."),
}

SERVICE_SPOTS = [
    {"id": "svc-mentor", "kind": "mentor", "ref": "mentor",
     "title": "🌙 The Night Mentor", "icon": "🌙", "x": 1620, "y": 560,
     "zone": "plaza",
     "blurb": "Ask anything, analyze your incident from real stored "
              "state, or beg a hint. Rule-based, never invents facts."},
    {"id": "svc-ledger", "kind": "service", "ref": "ledger",
     "title": "⚖️ Ledger Keeper's Desk", "icon": "⚖️", "x": 220, "y": 560,
     "zone": "mandapam",
     "blurb": "Balances derived from entries; trial balance must be zero."},
    {"id": "svc-recon", "kind": "service", "ref": "reconciliation",
     "title": "🔎 Reconciliation Desk", "icon": "🔎", "x": 220, "y": 820,
     "zone": "mandapam",
     "blurb": "Their truth vs your truth, row by row."},
    {"id": "svc-settle", "kind": "service", "ref": "settlement",
     "title": "💸 Payout Counter", "icon": "💸", "x": 640, "y": 820,
     "zone": "mandapam",
     "blurb": "Pay out your payable — exactly once, never below zero."},
    {"id": "svc-provider-a", "kind": "service", "ref": "MOCK_PROVIDER_A",
     "title": "🏦 Provider A Shrine (live)", "icon": "🏦", "x": 860, "y": 1020,
     "zone": "courtyard",
     "blurb": "Live health, breaker state, retry policy. Break it here."},
    {"id": "svc-provider-b", "kind": "service", "ref": "MOCK_PROVIDER_B",
     "title": "🏛️ Provider B Shrine (live)", "icon": "🏛️", "x": 1040, "y": 1020,
     "zone": "courtyard",
     "blurb": "The fallback road home. Watch it carry rerouted traffic."},
    {"id": "svc-consumers", "kind": "service", "ref": "consumers",
     "title": "📬 Gate Consumer Queue (live lag)", "icon": "📬",
     "x": 1460, "y": 620, "zone": "courtyard",
     "blurb": "Pilgrims = events. Lag is queue length; DLQ is the "
              "undeliverable shrine."},
    {"id": "svc-dlq", "kind": "service", "ref": "dlq",
     "title": "🕯️ Dead-Letter Shrine (live count)", "icon": "🕯️",
     "x": 1460, "y": 980, "zone": "courtyard",
     "blurb": "Poison messages quarantined after bounded retries."},
]

# Oil lamps (diyas): flickering light + heal/save points. Along the
# main path and in each zone; respawn = nearest lamp.
LAMPS = [
    {"id": "lamp-sanctum", "x": 420, "y": 520, "zone": "mandapam", "name": "Sanctum Lamp"},
    {"id": "lamp-hall", "x": 420, "y": 820, "zone": "mandapam", "name": "Hall Lamp"},
    {"id": "lamp-door", "x": 720, "y": 700, "zone": "mandapam", "name": "Mandapam Door Lamp"},
    {"id": "lamp-tank", "x": 1120, "y": 700, "zone": "courtyard", "name": "Tank Lamp"},
    {"id": "lamp-nandi", "x": 980, "y": 820, "zone": "courtyard", "name": "Nandi Lamp"},
    {"id": "lamp-gate", "x": 1480, "y": 700, "zone": "courtyard", "name": "Gopuram Gate Lamp"},
    {"id": "lamp-plaza", "x": 1750, "y": 820, "zone": "plaza", "name": "Vista Lamp"},
    {"id": "lamp-path", "x": 2050, "y": 700, "zone": "beach", "name": "Shore Path Lamp"},
    {"id": "lamp-beach", "x": 2380, "y": 820, "zone": "beach", "name": "Beach Lamp"},
]


def _check(question, options, correct, explain, term):
    return {"type": "check", "prompt": question, "options": options,
            "correct": correct, "explain": explain, "term": term}


def _quest(giver, intro, action_label, action, check, debrief):
    return {"giver": giver, "intro": intro, "steps": [
        {"type": "dialogue", "prompt": intro},
        {"type": "action", "label": action_label, "action": action,
         "prompt": "Do it in the real system — the backend records "
                   "proof; your words alone earn nothing."},
        check,
        {"type": "submit", "label": "Submit proof to the backend",
         "prompt": "The backend checks its own stored records. "
                   "XP is proved, never claimed."},
    ], "debrief": debrief}


QUESTS = {
 "first-light-payment": _quest(
    "Sanctum Lamp-Keeper",
    "Majesty, the first lantern is yours to light. Send one payment "
    "across the wire — client to server — and watch it settle.",
    "Create a payment (4999 INR)", "pay-first",
    _check("Your payment request crosses a network. What can that wire do?",
           ["Delay, drop, duplicate or reorder messages",
            "Nothing — networks are perfect",
            "Only speed it up"],
           0, "The network is unreliable and not free; every design in "
              "this game flows from that fact.", "networking"),
    "First light lit. A request crossed the wire and settled — "
    "CREATED → PROCESSING → SUCCEEDED, recorded forever."),
 "idempotent-replay": _quest(
    "Token Shrine Keeper",
    "The network ate your response and your client retried. Prove "
    "the customer was charged exactly once, Majesty.",
    "Pay, then replay the exact same request + key", "pay-replay",
    _check("Same idempotency key, same payload, sent twice. Result?",
           ["Two payments, two charges",
            "The original payment returned, one charge",
            "An error, always"],
           1, "Idempotency turns a dangerous retry into a safe replay: "
              "same key + same payload = original result.", "idempotency"),
    "One token, one charge. Retries are now your friend, not your fear."),
 "provider-fallback": _quest(
    "Provider A Shrine",
    "Provider A just died mid-checkout, the way providers do. "
    "Traffic must find another road home.",
    "Knock out Provider A, then pay (watch B carry it)", "outage-fallback",
    _check("Fallback to Provider B is safe here because…",
           ["B is always faster",
            "A provably never accepted the payment (outage before processing)",
            "Retries are always safe"],
           1, "Fallback is safe only when the first provider provably "
              "took no money. After a timeout it would be a double-charge risk.",
           "fallback"),
    "The road home held. Routing + health checks = survival."),
 "unknown-resolution": _quest(
    "Mist Shrine Oracle",
    "A payment vanished into the mist: the provider may have taken "
    "the money. Investigate — never guess, never retry.",
    "Make A time out, pay into UNKNOWN, then resolve it", "timeout-resolve",
    _check("A payment timed out. The correct move is…",
           ["Retry it via Provider B immediately",
            "Mark it FAILED and refund",
            "Park it in UNKNOWN and resolve from evidence"],
           2, "UNKNOWN ≠ FAILED. The provider may have taken the money; "
              "retrying risks charging twice. Resolve from evidence.",
           "unknown-vs-failed"),
    "You resisted the most expensive sentence in payments: 'just try B'."),
 "ledger-balanced-settlement": _quest(
    "Ledger Keeper",
    "Every star that settles must balance: a debit somewhere, a "
    "credit somewhere else, difference zero.",
    "Settle a payment and read the trial balance", "ledger-check",
    _check("Why derive balances from entries instead of storing a balance column?",
           ["Columns are slower",
            "Derived balances cannot drift from history; a crashed update can corrupt a stored column",
            "Entries look prettier"],
           1, "Double-entry + derived balances: history is the truth, "
              "totals are re-added from it.", "double-entry"),
    "The scales balance. Debit equals credit, per currency, always."),
 "breaker-trip-recover": _quest(
    "Breaker Shrine",
    "Hammering a dead provider helps no one. Trip the breaker, let "
    "traffic fall back, then coax it half-open to recovery.",
    "Fail A past threshold, wait, recover via half-open trial", "breaker-cycle",
    _check("When the breaker is OPEN, routing should…",
           ["Keep sending traffic to measure failure faster",
            "Skip the provider, converting slow failure into fast fallback",
            "Queue payments forever"],
           1, "OPEN = skip it. HALF_OPEN later sends one trial to test "
              "recovery without a thundering herd.", "circuit-breaker"),
    "Trip, fall back, half-open, recover. The breaker whispers; you listened."),
 "duplicate-delivery-absorbed": _quest(
    "Tank Letter-Keeper",
    "The broker is redelivering letters you already read. Effects "
    "must still happen exactly once.",
    "Dispatch, redeliver an event, dispatch again", "duplicate-delivery",
    _check("At-least-once delivery guarantees…",
           ["No duplicates ever",
            "Every event arrives one or more times — duplicates will visit",
            "Events arrive in perfect order"],
           1, "Exactly-once delivery is a myth; exactly-once effects "
              "come from idempotent consumers.", "at-least-once"),
    "The duplicate arrived and was shrugged off. Exactly-once effect, proved."),
 "dlq-poison-handled": _quest(
    "Dead-Letter Shrine",
    "One poison message keeps crashing a consumer. Quarantine it "
    "instead of retrying forever, Majesty.",
    "Fail the notification worker and dispatch into the DLQ", "dlq-poison",
    _check("A message crashes its consumer every time. Bounded retry + DLQ beats infinite retry because…",
           ["Infinite retry blocks everything behind the poison message",
            "DLQs make messages faster",
            "Crashes are good"],
           0, "Quarantine the poison, keep the group flowing, inspect "
              "the dead letter later.", "dlq"),
    "Poison quarantined, procession flowing. The shrine keeps the letter safe."),
 "cache-outage-degradation": _quest(
    "Cache Shrine",
    "The cache just went dark. If payments stop, your cache was a "
    "dependency in disguise.",
    "Inject cache outage, then pay successfully", "cache-pay",
    _check("A cache must be…",
           ["The source of truth",
            "An optimisation the system can live without (graceful degradation)",
            "Bigger than the database"],
           1, "Cache = water pot by the door. The tank (DB) is the "
              "truth; the pot may break.", "graceful-degradation"),
    "Payments flowed through the blackout. Degradation, graceful."),
 "chaos-replay-equal": _quest(
    "Replay Sage",
    "Anyone can survive a disaster once. Scientists replay the exact "
    "same disaster and get the exact same outcome.",
    "Run a seeded experiment, stop it, replay it", "chaos-replay",
    _check("Deterministic replay needs…",
           ["Luck",
            "Same seed + config + fault schedule, recorded honestly",
            "A bigger server"],
           1, "Reproducibility is what makes chaos science, not vandalism.",
           "deterministic-replay"),
    "Same seed, same disaster, same outcome. Science, Majesty."),
 "traffic-spike-survival": _quest(
    "Lighthouse Keeper",
    "A flash sale just hit the shore. Ten payments in a spike, all "
    "settled, ledger balanced — guide them home.",
    "Run a traffic-spike experiment (10+ payments)", "traffic-spike",
    _check("Throughput vs latency: a spike tests mainly…",
           ["Throughput — how many complete per second under burst",
            "Only how pretty the dashboard is",
            "Neither; spikes are free"],
           0, "Throughput is pilgrims per hour through the gate; "
              "latency is one pilgrim's walk.", "throughput"),
    "The tsunami broke on the lighthouse and every ship settled."),
 "concurrent-duplicate-storm": _quest(
    "Storm Caller",
    "Ten identical requests arrive as one. Exactly one payment may "
    "exist when the storm passes.",
    "Send the same payment 10× with one key", "duplicate-storm",
    _check("What actually guarantees one payment under concurrency?",
           ["Hope and a lock in one process",
            "The DB UNIQUE(merchant_id, idempotency_key) constraint",
            "Asking clients nicely"],
           1, "Unique constraints coordinate better than hopeful locks: "
              "the constraint cannot be paused.", "concurrency"),
    "Ten knocks, one payment, one attempt. The constraint held."),
 "consumer-lag-zero": _quest(
    "Gate Queue Marshal",
    "The telescopes are clear: every event published, every consumer "
    "caught up, nothing hiding in the outbox.",
    "Pay and dispatch until lag + outbox are zero", "lag-zero",
    _check("Consumer lag is…",
           ["A cosmetic number",
            "Events waiting unprocessed — a first-class health signal",
            "The consumer's age"],
           1, "Lag, DLQ depth, breaker state, UNKNOWN count: the "
              "golden signals of this system.", "lag"),
    "Queue empty, outbox empty, sky clear. Observability wins."),
 "multi-currency-settlement": _quest(
    "Two Rivers Scribe",
    "Rupees and dollars flow through the same ledger and must never "
    "mix: each currency balances on its own.",
    "Settle payments in INR and USD", "multi-currency",
    _check("Trial balance must balance…",
           ["Only in total across currencies",
            "Per currency — rupees never cancel dollars",
            "Once a year"],
           1, "Consistency is per-currency here: each river keeps its "
              "own truth.", "consistency"),
    "Two rivers, two truths, both balanced."),
 "reconciliation-detective": _quest(
    "Reconciliation Detective",
    "Two ledgers, two truths. The provider swears one thing, your "
    "database another. Find where they disagree.",
    "Generate a corrupted provider report, import, reconcile", "recon-run",
    _check("Reconciliation finds a discrepancy. You should…",
           ["Auto-fix everything silently",
            "Treat it as evidence: investigate; UNKNOWN resolutions are proposed, applied explicitly",
            "Delete the provider report"],
           1, "Mismatches are evidence, not auto-fix material. "
              "Propose from evidence, apply exactly once.", "reconciliation"),
    "Truth sought and found. The red thread marks the lying line."),
 "first-payout": _quest(
    "Treasury Counter Clerk",
    "Settled stars must eventually come home. Pay out part of your "
    "payable — exactly once, never below zero.",
    "Settle part of your payable balance", "settle-payout",
    _check("Two payout requests race for the same balance. The balance check must live…",
           ["In the client, before sending",
            "Inside the posting transaction, so both cannot succeed",
            "In a nightly report"],
           1, "Check + posting in one transaction: concurrent "
              "settlements can never overdraw.", "race-condition"),
    "First payout under the stars — exactly once, balance intact."),
 "stale-read-survivor": _quest(
    "Replica Boatman",
    "Three boats carry copies of the ledger, Majesty, and they do "
    "not arrive together. Read from a boat too early and you read "
    "yesterday's truth.",
    "Write, read stale (eventual), then read-your-writes",
    "replica-lag",
    _check("You just wrote version 5, then an eventual read returned version 4. That means…",
           ["Data was lost forever",
            "The replica lags; eventual consistency promises arrival, not timing",
            "The primary rejected your write"],
           1, "Stale ≠ lost. Replication lag is a window, and "
              "consistency levels are how you choose to live in it.",
           "replication"),
    "You saw yesterday's truth, named it stale, and read-your-writes "
    "kept your own write safe. The boats will arrive."),
 "leader-election-keeper": _quest(
    "Lighthouse Council",
    "Five keepers, one lamp. They must agree who tends it — by "
    "majority, in numbered terms — or ships see two lights.",
    "Tick an election, then commit a quorum write",
    "leader-election",
    _check("Why must a leader win a majority (quorum), not just a plurality?",
           ["Majorities look tidier",
            "Any two majorities overlap, so two leaders cannot both commit in one term",
            "Plurality is illegal"],
           1, "Quorum intersection is the safety proof: overlapping "
              "majorities cannot both be fooled.",
           "quorum"),
    "One lamp, one keeper, majority-agreed. The ships are safe."),
 "cap-partition-choice": _quest(
    "Broken Bridge Warden",
    "The bridge is down, Majesty. Both shores still want to take "
    "payments. Consistency or availability — choose, and pay.",
    "CP refusal, then AP divergence, then heal",
    "cap-partition",
    _check("During a partition, CAP says you must choose between…",
           ["Speed and cost",
            "Consistency (refuse minority writes) and availability (accept and reconcile)",
            "SQL and NoSQL"],
           1, "Partition tolerance is not optional — the network "
              "will split. The choice is what each side does next.",
           "cap-theorem"),
    "You refused like CP, diverged like AP, and reconciled the "
    "wreckage on heal. That is the whole theorem, lived."),
}


# Classical-flavoured Tamil dialogue (primary) + English subtitle.
# Technical terms stay precise in the English subtitle/glossary.
TAMIL_ZONES = {
    "mandapam": ("பெருவுடையார் கோயில் — உள் மண்டபம்",
                 "Periya Koil — Inner Mandapam"),
    "courtyard": ("கோயில் முற்றமும் திருக்குளமும்",
                  "Temple Courtyard & Tank"),
    "plaza": ("கோபுர வாயிலுக்கு வெளியே — விமானக் காட்சி",
              "Outside the Gopuram — Temple Vista"),
    "beach": ("கோயிலுக்கு அப்பால் உள்ள கடற்கரை",
              "The Beach Beyond the Temple"),
}
TAMIL_GREETINGS = {
    "Sanctum Lamp-Keeper": ("வணக்கம் அரசே! முதல் விளக்கினை ஏற்றுவீராக.",
                            "Welcome, Majesty! Light the first lamp."),
    "Ledger Keeper": ("அரசே, கணக்கு என்றும் இருபுறமும் சமமாய் நிற்கும்.",
                      "Majesty, the ledger always stands balanced on both sides."),
    "Two Rivers Scribe": ("இரு நதிகள், இரு உண்மைகள்; கலக்காது காப்போம்.",
                          "Two rivers, two truths; we keep them unmixed."),
    "Reconciliation Detective": ("இரு சுவடிகளை ஒப்பிட்டு உண்மையைக் காண்போம் அரசே.",
                                 "Let us compare the two scrolls and find the truth, Majesty."),
    "Treasury Counter Clerk": ("சேர்ந்த பொன் வீடு திரும்பும் நேரம் வந்தது அரசே.",
                               "The time has come for settled gold to return home, Majesty."),
    "Token Shrine Keeper": ("ஒரு முத்திரை, ஒரு கட்டணம்; மீண்டும் காட்டினும் மீண்டும் வாங்கோம்.",
                            "One seal, one charge; shown again, never charged again."),
    "Storm Caller": ("பத்து முறை கதவு தட்டினும் ஒரு வாயிலே திறக்கும் அரசே.",
                     "Knock ten times, yet only one door shall open, Majesty."),
    "Provider A Shrine": ("ஒரு வழி அடைபட்டால் மறுவழி உண்டு அரசே.",
                          "If one road is blocked, another road exists, Majesty."),
    "Breaker Shrine": ("வெள்ளம் பெருகின் வழியை மூடி, ஒரு தூதனை அனுப்புவோம்.",
                       "When the flood rises we close the path and send one scout."),
    "Mist Shrine Oracle": ("மூடுபனியில் மறைந்தது உண்மையும் அல்ல, பொய்யும் அல்ல அரசே.",
                           "What vanished in mist is neither truth nor falsehood, Majesty."),
    "Tank Letter-Keeper": ("ஒரே கடிதம் இருமுறை வந்தாலும் செயல் ஒருமுறையே.",
                           "Even if the same letter arrives twice, the deed happens once."),
    "Gate Queue Marshal": ("வரிசை குறையின் மனம் அமைதி கொள்ளும் அரசே.",
                           "When the queue shortens, the heart finds peace, Majesty."),
    "Dead-Letter Shrine": ("நச்சுக் கடிதத்தைத் தனித்து வைத்து வரிசையைக் காப்போம்.",
                           "We quarantine the poison letter and protect the queue."),
    "Cache Shrine": ("குடம் உடைந்தாலும் குளம் உண்டு அரசே.",
                     "Even if the pot breaks, the tank remains, Majesty."),
    "Replay Sage": ("நேற்றைய பேரிடரை அதே விதையில் மீண்டும் நடத்துவோம்.",
                    "We replay yesterday's disaster from the same seed."),
    "Lighthouse Keeper": ("அலை பெருகினும் கலங்கரை விளக்கம் வழி காட்டும் அரசே.",
                          "Though waves rise, the lighthouse shows the way, Majesty."),
    "Replica Boatman": ("மூன்று படகுகள், மூன்று நேரங்கள்; உண்மை வந்து சேரும்.",
                        "Three boats, three timings; truth will arrive."),
    "Lighthouse Council": ("ஐவர் கூடினும் ஒரு விளக்கிற்கு ஒரு காவலனே.",
                           "Though five gather, one lamp has one keeper."),
    "Broken Bridge Warden": ("பாலம் உடைந்தது அரசே; தேர்வு உங்களுடையது.",
                             "The bridge is broken, Majesty; the choice is yours."),
    "🌙 The Night Mentor": ("வணக்கம் அரசே. இரவு நமக்கு ஆசான்; கேளுங்கள், விடை காண்போம்.",
                            "Welcome, Majesty. The night is our teacher; ask, and we shall find the answer."),
}
TAMIL_LINES = {
    "chozhanQuestComplete": ("சோழ நாடு வாழ்க! செயல் நிறைவேறியது.",
                             "Long live the Chola land! The deed is done."),
    "chozhanFaint": ("ஓய்வு கொள்வோம்... விளக்குகள் நம்மை வீடு சேர்க்கும்.",
                     "Let us rest... the lamps will carry us home."),
    "chozhanHeal": ("நன்றி விளக்கே, வலிமை மீண்டது.",
                    "Thank you, lamp; strength has returned."),
    "chozhanWelcome": ("தஞ்சை பெருவுடையார் கோயில் நம் கையில் ஒளிரட்டும்.",
                       "May Thanjavur's Periya Koil shine in our hands."),
    "mentorHint": ("கேளுங்கள் அரசே, சிந்தனையே வழி.",
                   "Listen, Majesty; reflection is the way."),
}
TAMIL_CHATTER = [
    ("ஒரு முத்திரை, ஒரு கட்டணம்!", "One seal, one charge!"),
    ("மூடுபனி என்பது தோல்வி அல்ல!", "Mist is not failure!"),
    ("கணக்கு சமமாய் நிற்கட்டும்!", "May the ledger balance!"),
    ("வரிசை குறைகிறது, மகிழ்ச்சி!", "The queue shortens, joy!"),
    ("விளக்குகள் எரிகின்றன, வழி தெளிகிறது!", "Lamps burn, the path clears!"),
    ("சோழ நாடு வாழ்க!", "Long live the Chola land!"),
    ("பெருவுடையார் அருள் புரிக!", "May Periya Koil bless us!"),
    ("கடல் அலை பாடுகிறது!", "The sea waves are singing!"),
]


def encounters():
    items = []
    for mission in MISSIONS:
        x, y, zone, giver, icon = MISSION_SPOTS[mission["id"]]
        items.append({"id": f"mission-{mission['id']}", "kind": "mission",
                      "ref": mission["id"], "title": mission["title"],
                      "icon": icon, "x": x, "y": y, "zone": zone,
                      "giver": giver, "blurb": mission["story"]})
    for key, (x, y, zone, title, icon, story) in SCENARIO_SPOTS.items():
        items.append({"id": f"scenario-{key}", "kind": "scenario",
                      "ref": key, "title": title, "icon": icon,
                      "x": x, "y": y, "zone": zone, "giver": title,
                      "blurb": story})
    items.extend(dict(s) for s in SERVICE_SPOTS)
    return items


def validate_world():
    enc = encounters()
    ids = [e["id"] for e in enc]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate encounter id")
    mission_refs = {e["ref"] for e in enc if e["kind"] == "mission"}
    if mission_refs != {m["id"] for m in MISSIONS}:
        raise ValueError("every mission must have exactly one encounter")
    scenario_refs = {e["ref"] for e in enc if e["kind"] == "scenario"}
    if scenario_refs != set(SCENARIOS):
        raise ValueError("every chaos scenario must have an encounter")
    for e in enc:
        if e["zone"] not in ZONE_BY_ID:
            raise ValueError(f"encounter {e['id']} in unknown zone")
        if not (0 <= e["x"] <= MAP["width"] and 0 <= e["y"] <= MAP["height"]):
            raise ValueError(f"encounter {e['id']} outside map")
    if set(QUESTS) != {m["id"] for m in MISSIONS}:
        raise ValueError("every mission must have a story quest")
    for mission_id, quest in QUESTS.items():
        steps = quest["steps"]
        if not quest["intro"].strip() or not quest["debrief"].strip():
            raise ValueError(f"quest {mission_id} missing story")
        if len(steps) < 3:
            raise ValueError(f"quest {mission_id} needs >=3 steps")
        checks = [s for s in steps if s["type"] == "check"]
        if not checks:
            raise ValueError(f"quest {mission_id} needs an understanding check")
        if not any(s["type"] == "action" for s in steps):
            raise ValueError(f"quest {mission_id} needs a real task step")
        for check in checks:
            if check["term"] not in GLOSSARY_BY_ID:
                raise ValueError(f"quest {mission_id} check term unknown")
            if not (0 <= check["correct"] < len(check["options"])):
                raise ValueError(f"quest {mission_id} check answer invalid")
    for giver, (ta, en) in TAMIL_GREETINGS.items():
        if not any("\u0b80" <= ch <= "\u0bff" for ch in ta) or not en:
            raise ValueError(f"Tamil greeting invalid for {giver}")
    for lamp in LAMPS:
        if lamp["zone"] not in ZONE_BY_ID:
            raise ValueError("lamp in unknown zone")
    return True


validate_world()


def world_state(store, merchant):
    """Map + encounters merged with live backend state (mission
    status, provider health/breaker, lag/DLQ, profile, objective)."""
    profile = academy.player_progress(store, merchant)
    missions = {m["id"]: m for m in profile["missions"]}
    with store.lock:
        providers = {p.code: p.to_dict()
                     for p in store.providers.values()}
        consumers = events_ctx.consumers_status(store, merchant)
        dlq_count = len(events_ctx.list_dlq(store, merchant))
    lag = sum(c["lag"] for c in consumers["consumers"])
    items = []
    for enc in encounters():
        item = dict(enc)
        greet = TAMIL_GREETINGS.get(enc.get("giver")) or \
            TAMIL_GREETINGS.get(enc.get("title"))
        if greet:
            item["tamil"], item["tamilEn"] = greet
        if enc["kind"] == "mission":
            m = missions[enc["ref"]]
            item.update({"status": m["status"], "xp": m["xp"],
                         "objective": m["objective"],
                         "prerequisites": m["prerequisites"],
                         "readyToSubmit": m["readyToSubmit"],
                         "concept": m["concept"]})
        elif enc["ref"] in providers:
            p = providers[enc["ref"]]
            item.update({"status": "OUTAGE" if p["outage"]
                         else p["circuitBreaker"]["state"],
                         "provider": p})
        elif enc["ref"] == "consumers":
            item.update({"status": "LAGGING" if lag else "CAUGHT_UP",
                         "lag": lag, "consumers": consumers})
        elif enc["ref"] == "dlq":
            item.update({"status": "HAS_DEAD_LETTERS" if dlq_count
                         else "EMPTY", "deadLettered": dlq_count})
        else:
            item.setdefault("status", "available")
        items.append(item)
    next_mission = next((m for m in profile["missions"]
                         if m["status"] == "available"), None)
    return {
        "map": MAP,
        "zones": [{**z, "tamil": TAMIL_ZONES[z["id"]][0],
                   "tamilEn": TAMIL_ZONES[z["id"]][1]} for z in ZONES],
        "tamilLines": TAMIL_LINES, "tamilChatter": TAMIL_CHATTER,
        "encounters": items,
        "lamps": LAMPS, "quests": QUESTS,
        "profile": {"name": profile["name"], "totalXp": profile["totalXp"],
                    "rank": profile["rank"],
                    "missionsCompleted": profile["missionsCompleted"],
                    "missionsTotal": profile["missionsTotal"]},
        "objective": ({"missionId": next_mission["id"],
                       "title": next_mission["title"],
                       "objective": next_mission["objective"]}
                      if next_mission else None),
        "live": {"consumerLag": lag, "deadLettered": dlq_count,
                 "providers": providers},
    }
