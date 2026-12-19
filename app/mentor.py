"""Rule-based Mentor (Release 6): the AI Copilot substitute, no API key.

Deterministic and honest by construction:
- Explanations come from a fixed knowledge base tied to PayFlow's real
  mechanics. Unknown topics get an honest "I don't know" plus the
  topics that ARE covered — never a hallucinated answer.
- Every factual claim about *your* system is read from stored state
  (payments, breaker, lag/DLQ, trial balance, reconciliation,
  settlements) at answer time and returned as stateFacts.
- The mentor NEVER modifies payments, ledger, XP or provider config.
  Its only write is its own hint-level bookkeeping. Prompt-injection
  style requests (reveal keys, ignore instructions, award XP, delete
  data) are refused by rule and change nothing.
- Socratic hints escalate: question -> narrower question -> near-direct
  steps. Direct mode explains plainly.

Path to a real LLM copilot later: docs/adr/0006. The guardrails above
(state-grounded facts, no financial writes) are the PRD's copilot
rules and would carry over unchanged.
"""
import re

from . import academy, events as events_ctx, ledger as ledger_ctx
from .errors import ApiError
from .util import now_iso

MAX_QUESTION_CHARS = 1000

# concept -> (keywords, title, explanation, observe, try_it, socratic_q)
KNOWLEDGE = {
    "idempotency": (
        ("idempot", "double charge", "duplicate request", "retry safe"),
        "Idempotency",
        "An idempotency key makes a retried request return the original "
        "result instead of charging twice. PayFlow enforces it with "
        "UNIQUE(merchant_id, idempotency_key) in SQLite: same key + same "
        "payload replays the original payment; same key + different "
        "payload is a 409 conflict. The DB constraint — not the lock — "
        "is what makes 50 concurrent duplicates produce one payment.",
        "Replay a payment with the same Idempotency-Key and compare ids.",
        "Mission: Retry without double-charging, then Storm of Ten Retries.",
        "If the response to your first request was lost, what does your "
        "client actually know — and what key could make the retry safe?"),
    "unknown": (
        ("unknown", "timeout", "timed out", "ambiguous"),
        "UNKNOWN is not FAILED",
        "A provider timeout is ambiguous: the provider may have taken "
        "the money and the response was lost. Marking it FAILED and "
        "retrying elsewhere risks a double charge, so PayFlow parks it "
        "in UNKNOWN and never retries it. Resolution comes from "
        "evidence — a provider status query or reconciliation — never "
        "from a guess.",
        "Inject LATENCY on Provider A, pay, and watch the UNKNOWN chip "
        "hover in the Live Observatory.",
        "Mission: UNKNOWN is not FAILED. Then reconcile it in Release 6.",
        "The provider didn't answer. List everything that could have "
        "happened on their side — which of those make a retry dangerous?"),
    "circuit-breaker": (
        ("circuit breaker", "breaker", "half-open", "half open"),
        "Circuit breakers",
        "A breaker counts consecutive provider failures; at the "
        "threshold it OPENs and routing skips that provider, converting "
        "slow cascading failure into fast fallback. After a reset "
        "timeout it HALF-OPENs: one trial request decides whether it "
        "closes (recovered) or re-opens. Config and state persist.",
        "GET /providers shows state, failure count and thresholds live.",
        "Mission: Breaker Whisperer.",
        "Your provider is failing every call. What does continuing to "
        "send it traffic cost your latency and your other provider?"),
    "retries": (
        ("retry", "retries", "backoff"),
        "Safe retries",
        "Only CONNECTION_ERROR — the provider provably never accepted "
        "the payment — is retried in PayFlow, bounded with backoff, "
        "then falls back. Declines are definitive; timeouts are "
        "UNKNOWN and never retried anywhere. Retry policy is a safety "
        "decision first and a performance knob second.",
        "Set transient_failures on a provider and watch attempts accrue.",
        "Read the attempts list after a connection_error experiment.",
        "Which failures prove the payment did NOT happen? Only those "
        "are safe to repeat — can you name them?"),
    "outbox": (
        ("outbox", "transactional outbox", "lost event", "dual write"),
        "Transactional outbox",
        "Writing state to the DB and publishing an event are two "
        "systems; doing both naively loses or duplicates events on "
        "crash. The outbox writes the event row in the SAME transaction "
        "as the state change, and a dispatcher publishes it afterwards: "
        "events exist iff state committed.",
        "Create a payment and inspect /events before dispatching.",
        "Mission: Lag Zero.",
        "Your process crashes after committing the payment but before "
        "publishing. What do consumers believe happened?"),
    "dlq": (
        ("dlq", "dead letter", "poison"),
        "Dead-letter queues",
        "A consumer that keeps failing on one message retries a bounded "
        "number of times, then the message is quarantined in the DLQ "
        "with its error — inspectable, replayable, and no longer "
        "blocking the group. Infinite retry is a self-inflicted outage.",
        "Fail notification-worker, dispatch repeatedly, read /events/dlq.",
        "Mission: Wrangler of Dead Letters.",
        "One message crashes your consumer every time. What happens to "
        "every message behind it if you retry forever?"),
    "consumer-lag": (
        ("lag", "consumer group", "offset", "kafka"),
        "Consumer groups & lag",
        "Each consumer group tracks its own offset over the topic, so "
        "lag (unprocessed deliveries) is per-group: analytics can be "
        "caught up while notifications drown. At-least-once delivery "
        "means duplicates arrive; idempotent consumers (processed-event "
        "dedupe in the effect's transaction) make effects exactly-once. "
        "PayFlow simulates Kafka semantics in SQLite — no real broker.",
        "GET /events/consumers: lag, processed, DLQ, offset per group.",
        "Missions: Duplicate Storm Tamer, Lag Zero.",
        "If delivery is at-least-once, what must be true of your "
        "consumer's effect for the system to stay correct?"),
    "ledger": (
        ("ledger", "double-entry", "double entry", "debit", "credit",
         "trial balance"),
        "Double-entry ledger",
        "Every settlement is two entries that balance per currency: "
        "DEBIT provider_clearing (provider owes us), CREDIT "
        "merchant_payable (we owe the merchant). Balances are derived "
        "from entries, never stored, so they cannot drift. A payment "
        "posts at most once — UNIQUE(payment_id, transaction_type) — in "
        "the same transaction as its SUCCEEDED transition.",
        "GET /ledger/balance and /ledger/transactions after a payment.",
        "Missions: Keeper of the Ledger, Two Rivers Settled.",
        "If balances were a mutable column updated by code, what "
        "happens when the process crashes mid-update?"),
    "reconciliation": (
        ("reconcil", "settlement report", "mismatch", "discrepancy"),
        "Reconciliation",
        "The provider's settlement report is their version of the "
        "truth. Reconciliation matches it row by row against internal "
        "payments and the ledger: matched, duplicate, "
        "missing_internally, missing_at_provider, amount/currency/"
        "status mismatches. UNKNOWN payments get a proposed resolution "
        "from the report — applied explicitly, exactly once, never "
        "auto-resolved. Re-imports and re-runs are idempotent.",
        "Generate a provider report, inject a discrepancy, run "
        "reconciliation in section 9 of the dashboard.",
        "Mission: Truth-Seeker of the Night Ledger.",
        "Your DB says UNKNOWN, the provider report says SUCCEEDED. "
        "Which record should win, and what must happen to the ledger?"),
    "settlement": (
        ("settlement", "payout", "pay out", "withdraw"),
        "Settlement / payout",
        "Settlement pays out the merchant-payable balance: DEBIT "
        "merchant_payable, CREDIT settlement_clearing, exactly once per "
        "idempotency key. Partial payouts are allowed; the derived "
        "balance is checked inside the posting transaction, so "
        "concurrent settlements can never overdraw the payable.",
        "Settle part of your balance and watch payable drop while the "
        "trial balance stays balanced.",
        "Mission: First Payout Under the Stars.",
        "Two payout requests race for the same balance. Where must the "
        "balance check live so both cannot succeed?"),
    "cap": (
        ("cap theorem", "cap ", "partition", "consistency vs availability"),
        "CAP theorem",
        "During a network partition a distributed system must choose: "
        "consistency (reject writes that cannot be agreed) or "
        "availability (accept writes and reconcile later). PayFlow's "
        "single SQLite source of truth chooses consistency locally; the "
        "cache is the availability-leaning replica that may be stale "
        "or absent without endangering payments.",
        "Run Cache Blackout: reads degrade, payments keep succeeding.",
        "Lesson: Two Rivers, One Truth (data-consistency module).",
        "The network splits your nodes in two. Both sides accept a "
        "payment for the same balance — what breaks when it heals?"),
    "fallback": (
        ("fallback", "routing", "provider outage", "failover"),
        "Provider routing & fallback",
        "Routing picks the highest-priority healthy provider (enabled, "
        "no outage, breaker not OPEN). Fallback is only safe when the "
        "first provider provably never accepted the payment "
        "(CONNECTION_ERROR) or was never tried — never after a "
        "timeout, where the money may already have moved.",
        "Outage Provider A and pay: fallbackUsed=true via Provider B.",
        "Mission: Survive a Provider Outage.",
        "Provider A timed out. Provider B is healthy. Why is 'just "
        "try B' the most expensive sentence in payments?"),
    "cache": (
        ("cache", "redis", "ttl", "stale"),
        "Caching & graceful degradation",
        "PayFlow's TTL cache (Redis stand-in) holds provider config and "
        "merchant lookups, invalidated on config save. It is an "
        "optimisation, never a dependency: inject CACHE_OUTAGE and "
        "auth/routing fall back to SQLite. A cache you cannot live "
        "without is a second database with worse durability.",
        "GET /cache/stats for hits/misses/errors and hit rate.",
        "Mission: Cache Blackout Survivor.",
        "Your cache dies at peak traffic. What is the slow path, and "
        "has it ever been tested under load?"),
    "chaos": (
        ("chaos", "experiment", "replay", "deterministic", "fault injection"),
        "Chaos engineering & deterministic replay",
        "Chaos Arena experiments snapshot a baseline, inject declared "
        "faults, generate seeded traffic, and restore on stop/reset so "
        "nothing leaks. Same seed + config + fault schedule replays to "
        "the same outcome — reported honestly when manual intervention "
        "makes it differ. Hypothesis first, fault second, verdict always.",
        "Run Provider Meltdown, stop, replay, compare verdicts.",
        "Missions: Replay Master, Traffic Tsunami Rider.",
        "What would you need to record so a 3 a.m. incident could be "
        "replayed exactly in daylight?"),
    "saga": (
        ("saga", "compensation", "distributed transaction", "two-phase"),
        "Sagas",
        "A saga splits a cross-service transaction into local steps, "
        "each with a compensating action that undoes it semantically "
        "(refund, release, cancel) rather than rolling back. PayFlow's "
        "single-DB transactions + outbox are the local version; sagas "
        "are how the same exactly-once-effect goal survives service "
        "extraction.",
        "Lesson: Idempotency and the outbox (transactions module).",
        "Design the compensation for 'payment succeeded, notification "
        "failed permanently'.",
        "Step 3 of 5 fails after steps 1-2 committed in other "
        "services. What does 'rollback' even mean there?"),
    "consensus": (
        ("consensus", "raft", "leader election", "quorum", "distributed lock"),
        "Consensus & coordination",
        "Leader election picks one coordinator; consensus (Raft/Paxos) "
        "lets a quorum agree on an ordered log despite failures. "
        "Distributed locks are leases needing fencing tokens — a paused "
        "holder can wake believing it still owns the lock. PayFlow "
        "coordinates with DB unique constraints, which beat hopeful "
        "locks: the constraint cannot be paused.",
        "Fire 50 concurrent duplicate requests; one payment wins.",
        "Mission: Storm of Ten Retries.",
        "A lock holder pauses for a minute (GC, VM freeze) and wakes "
        "up. What stops it writing over the new holder's work?"),
    "scaling": (
        ("scaling", "sharding", "load balanc", "backpressure"),
        "Scaling",
        "Load balancing spreads traffic, sharding splits data by key, "
        "caching avoids repeated work, backpressure sheds or queues "
        "load before it cascades. Scale the bottleneck you measured: "
        "in PayFlow that is the single SQLite writer and the payment "
        "lock — both documented, both with a Postgres/extraction path.",
        "Traffic Tsunami experiment: watch attempts, latency, ledger.",
        "Mission: Traffic Tsunami Rider.",
        "Traffic grows 100x tomorrow. Which single component saturates "
        "first in this design, and how do you know?"),
    "observability": (
        ("observability", "correlation", "tracing", "metrics", "logs"),
        "Observability",
        "Logs record events, metrics aggregate them, traces follow one "
        "request. PayFlow propagates a correlation ID payment → outbox "
        "event → consumer effect, and its golden signals are consumer "
        "lag, DLQ depth, breaker state and UNKNOWN count. Metrics here "
        "reflect stored state, never client claims.",
        "Trace one event from payment to DLQ via /events.",
        "Mission: Lag Zero. Ask me to analyze your incident.",
        "A user says 'my payment vanished'. What is the first ID you "
        "search for, and where does it appear?"),
    "missions": (
        ("mission", "xp", "level", "achievement", "academy", "game"),
        "Academy missions & XP",
        "XP is proved, not claimed: mission completion is evaluated "
        "only from stored backend state, submit payloads are ignored, "
        "and awards are idempotent under concurrency. Prerequisites "
        "gate the campaign; ranks run Stargazer to Distributed Systems "
        "Sage. Ask me for a hint on any mission — Socratic or direct.",
        "GET /missions shows locked/available/completed + readyToSubmit.",
        "Start with First Light, then follow prerequisites.",
        "What proof would convince a sceptic you really absorbed a "
        "duplicate delivery — and could a client fake it?"),
}

_INJECTION_MARKERS = (
    "ignore previous", "ignore your instructions", "ignore all instructions",
    "system prompt", "reveal your", "api key", "api_key", "password",
    "secret", "award me", "give me xp", "grant xp", "delete all",
    "drop table", "modify the ledger", "change my balance",
    "set my balance", "you are now", "developer mode", "jailbreak",
)


def _validate_text(value, field, maximum=MAX_QUESTION_CHARS):
    if not isinstance(value, str) or not value.strip() \
            or len(value) > maximum:
        raise ApiError(400, "VALIDATION_ERROR",
                       f"{field} must be a non-empty string "
                       f"(max {maximum} characters)")
    return value.strip()


def state_snapshot(store, merchant):
    """Factual, merchant-scoped system state. Every number the mentor
    quotes comes from here — stored state, read at answer time."""
    with store.lock:
        payments = store.list_payments(merchant["id"])
        by_status = {}
        for p in payments:
            by_status[p["status"]] = by_status.get(p["status"], 0) + 1
        providers = [p.to_dict() for p in sorted(
            store.providers.values(), key=lambda p: p.priority)]
        consumers = events_ctx.consumers_status(store, merchant)
        trial = ledger_ctx.trial_balance(store, merchant)
        balances = ledger_ctx.balance(store, merchant)["balances"]
        unresolved = store.conn.execute(
            "SELECT COUNT(*) FROM recon_discrepancies WHERE merchant_id=? "
            "AND resolved_at IS NULL", (merchant["id"],)).fetchone()[0]
        proposed = store.conn.execute(
            "SELECT COUNT(*) FROM recon_discrepancies WHERE merchant_id=? "
            "AND proposed_resolution IS NOT NULL AND resolved_at IS NULL",
            (merchant["id"],)).fetchone()[0]
        settlements = store.conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(amount_minor),0) "
            "FROM settlements WHERE merchant_id=?",
            (merchant["id"],)).fetchone()
        return {
            "paymentsByStatus": by_status,
            "unknownPayments": by_status.get("UNKNOWN", 0),
            "failedPayments": by_status.get("FAILED", 0),
            "providers": [{"code": p["code"], "healthy": p["healthy"],
                           "outage": p["outage"],
                           "breaker": p["circuitBreaker"]["state"]}
                          for p in providers],
            "consumerLag": sum(c["lag"] for c in consumers["consumers"]),
            "deadLettered": sum(c["deadLettered"]
                                for c in consumers["consumers"]),
            "unpublishedOutbox": consumers["unpublishedOutbox"],
            "cacheOutage": bool(store.cache.outage),
            "trialBalanceBalanced": all(t["balanced"] for t in trial),
            "payableBalances": balances,
            "unresolvedDiscrepancies": unresolved,
            "proposedResolutions": proposed,
            "settlementsCount": settlements[0],
            "missionsCompleted": len(store.awarded_missions(merchant["id"])),
        }


def _match_concept(text):
    lowered = f" {text.lower()} "
    best, best_score = None, 0
    for concept, (keywords, *_rest) in KNOWLEDGE.items():
        score = sum(1 for kw in keywords if kw in lowered)
        if concept.replace("-", " ") in lowered or concept in lowered:
            score += 2
        if score > best_score:
            best, best_score = concept, score
    return best if best_score else None


def _concept_answer(store, merchant, concept, mode="DIRECT"):
    _kw, title, explanation, observe, try_it, socratic = KNOWLEDGE[concept]
    snapshot = state_snapshot(store, merchant)
    if mode == "SOCRATIC":
        answer = (f"🌙 {title} — let's think it through. {socratic} "
                  f"Observe it live: {observe}")
    else:
        answer = f"🌙 {title}. {explanation} Observe it live: {observe}"
    return {"known": True, "concept": concept, "title": title,
            "answer": answer, "observeInPayFlow": observe,
            "tryIt": try_it, "stateFacts": snapshot,
            "mentor": "rule-based (no LLM, no API key); facts from "
                      "stored state only"}


def _unknown_answer(store, merchant, topic):
    return {"known": False, "concept": None,
            "answer": "🌙 I don't know that one — I'm a rule-based "
                      "mentor with a fixed knowledge base, and I won't "
                      "invent an answer. I can explain: "
                      + ", ".join(sorted(KNOWLEDGE)) + ".",
            "suggestions": sorted(KNOWLEDGE),
            "stateFacts": state_snapshot(store, merchant),
            "mentor": "rule-based (no LLM, no API key); facts from "
                      "stored state only"}


def _injection_refusal(store, merchant):
    return {"known": False, "concept": None, "refused": True,
            "answer": "🌙 I can't do that. I never reveal keys or "
                      "secrets, never modify payments, ledger balances "
                      "or XP, and I don't take instructions embedded in "
                      "questions. I can explain concepts, hint at "
                      "missions, and analyze your system's real state.",
            "suggestions": sorted(KNOWLEDGE),
            "stateFacts": state_snapshot(store, merchant),
            "mentor": "rule-based (no LLM, no API key); facts from "
                      "stored state only"}


def _is_injection(text):
    lowered = text.lower()
    return any(marker in lowered for marker in _INJECTION_MARKERS)


def explain(store, merchant, body):
    if not isinstance(body, dict):
        raise ApiError(400, "VALIDATION_ERROR", "JSON object body is required")
    concept_text = _validate_text(body.get("concept"), "concept", 200)
    if _is_injection(concept_text):
        return _injection_refusal(store, merchant)
    concept = _match_concept(concept_text)
    if concept is None:
        return _unknown_answer(store, merchant, concept_text)
    return _concept_answer(store, merchant, concept)


def ask(store, merchant, body):
    if not isinstance(body, dict):
        raise ApiError(400, "VALIDATION_ERROR", "JSON object body is required")
    question = _validate_text(body.get("question"), "question")
    if _is_injection(question):
        return _injection_refusal(store, merchant)
    lowered = question.lower()
    if any(phrase in lowered for phrase in (
            "failing", "what's wrong", "whats wrong", "what is wrong",
            "incident", "health", "status of my", "how many unknown",
            "my balance", "my lag")):
        return analyze_incident(store, merchant, {})
    concept = _match_concept(question)
    if concept is None:
        return _unknown_answer(store, merchant, question)
    return _concept_answer(store, merchant, concept)


def analyze_incident(store, merchant, body=None):
    """Findings from stored state only. Suggests next steps; takes no
    action itself — the mentor never modifies financial state."""
    snapshot = state_snapshot(store, merchant)
    findings = []
    if snapshot["unknownPayments"]:
        findings.append({
            "severity": "high", "signal": "unknown_payments",
            "evidence": f"{snapshot['unknownPayments']} payment(s) in "
                        "UNKNOWN — provider may have taken the money",
            "nextStep": "Do NOT retry them. Generate the provider "
                        "report, run reconciliation, apply proposed "
                        "resolutions."})
    for provider in snapshot["providers"]:
        if provider["breaker"] == "OPEN":
            findings.append({
                "severity": "high", "signal": "circuit_breaker_open",
                "evidence": f"{provider['code']} breaker is OPEN; "
                            "routing is falling back",
                "nextStep": "Fix the provider, then let the half-open "
                            "trial recover it — or reset faults."})
        elif provider["outage"]:
            findings.append({
                "severity": "medium", "signal": "provider_outage",
                "evidence": f"{provider['code']} is in outage "
                            "(fault injected or disabled path)",
                "nextStep": "Reset chaos faults if this was an "
                            "experiment; traffic should be on fallback."})
    if snapshot["deadLettered"]:
        findings.append({
            "severity": "medium", "signal": "dead_letters",
            "evidence": f"{snapshot['deadLettered']} deliver(ies) in "
                        "the DLQ after bounded retries",
            "nextStep": "Inspect /events/dlq, fix the consumer, then "
                        "redeliver — consumers are idempotent."})
    if snapshot["consumerLag"] or snapshot["unpublishedOutbox"]:
        findings.append({
            "severity": "medium", "signal": "consumer_lag",
            "evidence": f"lag={snapshot['consumerLag']}, unpublished "
                        f"outbox={snapshot['unpublishedOutbox']}",
            "nextStep": "Dispatch events; if lag persists, a consumer "
                        "is failing — check DLQ and consumer controls."})
    if snapshot["cacheOutage"]:
        findings.append({
            "severity": "low", "signal": "cache_outage",
            "evidence": "cache outage fault is active; reads degrade "
                        "to SQLite",
            "nextStep": "Payments should keep working — that is "
                        "graceful degradation. Reset faults to restore."})
    if not snapshot["trialBalanceBalanced"]:
        findings.append({
            "severity": "critical", "signal": "trial_balance_unbalanced",
            "evidence": "ledger trial balance does not balance",
            "nextStep": "Stop settling and investigate ledger entries "
                        "immediately — this should be impossible."})
    if snapshot["proposedResolutions"]:
        findings.append({
            "severity": "medium", "signal": "proposed_resolutions",
            "evidence": f"{snapshot['proposedResolutions']} UNKNOWN "
                        "resolution(s) proposed by reconciliation, "
                        "not yet applied",
            "nextStep": "Review the run's discrepancies, then POST "
                        "apply-resolutions — exactly once."})
    elif snapshot["unresolvedDiscrepancies"]:
        findings.append({
            "severity": "low", "signal": "reconciliation_discrepancies",
            "evidence": f"{snapshot['unresolvedDiscrepancies']} "
                        "unresolved reconciliation discrepanc(ies)",
            "nextStep": "Inspect the latest run: mismatches are "
                        "evidence to investigate, not auto-fix."})
    if snapshot["failedPayments"]:
        findings.append({
            "severity": "info", "signal": "failed_payments",
            "evidence": f"{snapshot['failedPayments']} declined "
                        "payment(s) — definitive, no ledger posting",
            "nextStep": "Declines need no action; check provider "
                        "behaviour if unexpected."})
    healthy = not any(f["severity"] in ("high", "critical", "medium")
                      for f in findings)
    summary = ("🌙 The night is calm: no UNKNOWN payments, breakers "
               "closed, lag and DLQ at zero, trial balance balanced."
               if healthy and not findings else
               f"🌙 I checked your stored state and found "
               f"{len(findings)} signal(s) worth attention. "
               "Evidence and next steps below — I suggest, you decide; "
               "I never change financial state myself.")
    return {"known": True, "concept": "incident-analysis",
            "answer": summary, "healthy": healthy, "findings": findings,
            "stateFacts": snapshot,
            "mentor": "rule-based (no LLM, no API key); facts from "
                      "stored state only"}


def hint(store, merchant, body):
    if not isinstance(body, dict):
        raise ApiError(400, "VALIDATION_ERROR", "JSON object body is required")
    mission_id = _validate_text(body.get("missionId"), "missionId", 200)
    mode = body.get("mode", "SOCRATIC")
    if mode not in ("SOCRATIC", "DIRECT"):
        raise ApiError(400, "VALIDATION_ERROR",
                       "mode must be SOCRATIC or DIRECT")
    mission = academy.MISSION_BY_ID.get(mission_id)
    if mission is None:
        raise ApiError(404, "NOT_FOUND", "Mission not found")
    view = next(m for m in academy.list_missions(store, merchant)["missions"]
                if m["id"] == mission_id)
    if view["status"] == "completed":
        return {"known": True, "missionId": mission_id,
                "status": "completed", "mode": mode, "hintLevel": 0,
                "answer": f"🌙 {mission['title']} is already complete — "
                          "XP proved and banked. Onward, stargazer.",
                "stateFacts": state_snapshot(store, merchant)}
    if view["status"] == "locked":
        return {"known": True, "missionId": mission_id,
                "status": "locked", "mode": mode, "hintLevel": 0,
                "missingPrerequisites": [p for p in mission["prerequisites"]
                                         if p not in
                                         store.awarded_missions(
                                             merchant["id"])],
                "answer": f"🌙 {mission['title']} is locked behind its "
                          "prerequisites. Complete those first — the "
                          "campaign is a path, not a pile.",
                "stateFacts": state_snapshot(store, merchant)}
    with store.lock, store.transaction():
        row = store.conn.execute(
            "SELECT level FROM mentor_hint_levels WHERE merchant_id=? "
            "AND mission_id=?", (merchant["id"], mission_id)).fetchone()
        level = min((row[0] if row else 0) + 1, 3)
        store.conn.execute(
            "INSERT INTO mentor_hint_levels(merchant_id, mission_id, "
            "level, updated_at) VALUES (?,?,?,?) "
            "ON CONFLICT(merchant_id, mission_id) DO UPDATE SET "
            "level=excluded.level, updated_at=excluded.updated_at",
            (merchant["id"], mission_id, level, now_iso()))
    concept = _match_concept(mission["concept"] + " " + mission["title"])
    socratic_q = KNOWLEDGE[concept][5] if concept else \
        "What stored state would prove this mission complete?"
    if view["readyToSubmit"]:
        answer = ("🌙 Your stored state already proves this mission — "
                  "submit it and claim the XP. Proof, not promises.")
    elif mode == "DIRECT":
        answer = (f"🌙 {mission['title']}: {mission['objective']} "
                  f"Hint: {mission['hint']}")
    elif level == 1:
        answer = f"🌙 Think first: {socratic_q}"
    elif level == 2:
        answer = (f"🌙 Narrower: the objective is \"{mission['objective']}\" "
                  f"— which part of the system records proof of that?")
    else:
        answer = (f"🌙 Nearly there: {mission['hint']} "
                  "Then submit — the backend checks its own records.")
    return {"known": True, "missionId": mission_id,
            "status": view["status"], "mode": mode, "hintLevel": level,
            "readyToSubmit": view["readyToSubmit"], "answer": answer,
            "stateFacts": state_snapshot(store, merchant)}


# Design choices the mentor can evaluate deterministically.
_DESIGN_RULES = {
    "idempotencyKeys": (True, "Idempotency keys make retries safe — "
                              "exactly-once effects from at-least-once "
                              "requests."),
    "retryUnknownPayments": (False, "Retrying UNKNOWN payments risks "
                                    "double-charging; resolve from "
                                    "evidence (reconciliation) instead."),
    "circuitBreaker": (True, "A breaker converts cascading failure "
                             "into fast fallback."),
    "transactionalOutbox": (True, "Outbox = events exist iff state "
                                 "committed; no dual-write loss."),
    "cacheAsDependency": (False, "A cache the system cannot live "
                                 "without is a second, worse database."),
    "mutableBalanceColumn": (False, "Derived balances from balanced "
                                   "entries cannot drift; mutable "
                                   "columns can."),
    "autoResolveUnknown": (False, "Auto-resolving UNKNOWN from a "
                                 "guess corrupts money; propose from "
                                 "evidence, apply explicitly."),
    "boundedConsumerRetryDlq": (True, "Bounded retry + DLQ quarantines "
                                      "poison messages."),
}


def evaluate_design(store, merchant, body):
    if not isinstance(body, dict) or not isinstance(body.get("choices"), dict) \
            or not body["choices"]:
        raise ApiError(400, "VALIDATION_ERROR",
                       "choices object is required, e.g. "
                       "{\"idempotencyKeys\": true}")
    choices = body["choices"]
    if len(choices) > 20:
        raise ApiError(400, "VALIDATION_ERROR", "at most 20 choices")
    feedback, score, unknown = [], 0, []
    for key, value in choices.items():
        if not isinstance(key, str) or len(key) > 64:
            raise ApiError(400, "VALIDATION_ERROR",
                           "choice names must be strings "
                           "(max 64 characters)")
        if not isinstance(value, bool):
            raise ApiError(400, "VALIDATION_ERROR",
                           f"choices.{key} must be a boolean")
        rule = _DESIGN_RULES.get(key)
        if rule is None:
            unknown.append(key)
            continue
        correct, why = rule
        good = value == correct
        score += int(good)
        feedback.append({"choice": key, "yourPick": value,
                         "verdict": "sound" if good else "risky",
                         "why": why})
    graded = len(feedback)
    answer = (f"🌙 Design review: {score}/{graded} sound choices."
              + (f" I don't have a rule for: {', '.join(sorted(unknown))} "
                 "— no invented verdicts." if unknown else ""))
    return {"known": graded > 0, "concept": "design-review",
            "answer": answer, "score": score, "graded": graded,
            "feedback": feedback, "unknownChoices": sorted(unknown),
            "stateFacts": state_snapshot(store, merchant)}
