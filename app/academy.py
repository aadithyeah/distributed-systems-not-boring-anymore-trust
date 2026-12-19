"""Academy bounded context (Release 5): immersive campaign, proved XP.

XP integrity rules (the whole game stands on these):
- Completion is evaluated ONLY from stored backend state (payments,
  ledger, events/DLQ, experiments, persisted academy_evidence). Client
  payloads are ignored entirely — there is no field a client can send
  that awards XP, levels or achievements.
- Awards are idempotent and race-safe: mission_awards /
  achievement_awards primary keys + INSERT OR IGNORE under the store
  lock mean concurrent submits unlock exactly once.
- Prerequisites gate start/submit (locked -> 409). The three original
  missions are prerequisite-free roots, and the legacy progress endpoint
  keeps auto-awarding exactly those three, preserving Phase 1 behaviour.
  Campaign missions award only on explicit submit.
- XP survives experiment reset deliberately: it was proved by real
  state at submit time; resetting generated payments must not rewrite
  history. Evidence rows likewise persist (see store.record_evidence).
- Merchant isolation everywhere: another merchant's progress, starts
  and submissions are invisible; the leaderboard exposes display name,
  XP and level only — never ids, keys, hashes or emails.
"""
import json
from datetime import date, datetime, timedelta, timezone

from . import events as events_ctx
from . import ledger as ledger_ctx
from .content import (ACHIEVEMENTS, LESSONS, MISSIONS, MODULES, RANKS,
                      validate_catalog)
from .errors import ApiError
from .util import new_id, now_iso

validate_catalog()  # fail fast at import if content is ever broken
__all__ = ["MISSIONS", "MODULES", "LESSONS", "ACHIEVEMENTS"]

MISSION_BY_ID = {m["id"]: m for m in MISSIONS}
MODULE_BY_ID = {m["id"]: m for m in MODULES}
LESSON_BY_ID = {lesson["id"]: lesson for lesson in LESSONS}
LEGACY_MISSION_IDS = ("idempotent-replay", "unknown-resolution",
                      "provider-fallback")


def rank_for_xp(total_xp):
    if not isinstance(total_xp, int) or isinstance(total_xp, bool) \
            or total_xp < 0:
        raise ValueError("total_xp must be a non-negative integer")
    current, nxt = RANKS[0], None
    for i, rank in enumerate(RANKS):
        if total_xp >= rank[0]:
            current = rank
            nxt = RANKS[i + 1] if i + 1 < len(RANKS) else None
    return {"level": current[1], "title": current[2],
            "xpIntoLevel": total_xp - current[0],
            "xpForNextLevel": (nxt[0] - total_xp) if nxt else None,
            "nextTitle": nxt[2] if nxt else None}


def _facts(store, merchant_id):
    merchant = {"id": merchant_id}
    experiments = [dict(r) for r in store.conn.execute(
        "SELECT * FROM experiments WHERE merchant_id=?", (merchant_id,))]
    return {
        "payments": store.list_payments(merchant_id),
        "evidence": store.evidence_types(merchant_id),
        "trial": ledger_ctx.trial_balance(store, merchant),
        "balances": ledger_ctx.balance(store, merchant)["balances"],
        "ledgerTxns": store.conn.execute(
            "SELECT COUNT(*) FROM ledger_transactions WHERE merchant_id=?",
            (merchant_id,)).fetchone()[0],
        "experiments": experiments,
        "replayEqual": any(
            r["last_replay_json"]
            and json.loads(r["last_replay_json"]).get("equal")
            for r in experiments),
        "spikeSurvived": store.conn.execute(
            "SELECT COUNT(*) FROM experiment_faults f "
            "JOIN experiments e ON e.id = f.experiment_id "
            "JOIN experiment_payments ep ON ep.experiment_id = e.id "
            "JOIN payments p ON p.id = ep.payment_id "
            "WHERE e.merchant_id=? AND f.fault_type='TRAFFIC_SPIKE' "
            "AND ep.seq_index >= f.injected_at_traffic_index "
            "AND p.status='SUCCEEDED' "
            "GROUP BY e.id HAVING COUNT(DISTINCT p.id) >= 10",
            (merchant_id,)).fetchone() is not None,
        "duplicationExperiment": store.conn.execute(
            "SELECT COUNT(*) FROM experiment_events ev "
            "JOIN experiments e ON e.id = ev.experiment_id "
            "WHERE e.merchant_id=? AND ev.event_type='duplication_applied'",
            (merchant_id,)).fetchone()[0] > 0,
        "consumers": events_ctx.consumers_status(store, merchant),
        "dlqCount": len(events_ctx.list_dlq(store, merchant)),
        "reconDiscrepancies": store.conn.execute(
            "SELECT COUNT(*) FROM recon_discrepancies WHERE merchant_id=?",
            (merchant_id,)).fetchone()[0],
        "settlements": store.conn.execute(
            "SELECT COUNT(*) FROM settlements WHERE merchant_id=?",
            (merchant_id,)).fetchone()[0],
    }


def _conditions(facts):
    payments, evidence = facts["payments"], facts["evidence"]
    trial_balanced = bool(facts["trial"]) and all(
        t["balanced"] for t in facts["trial"])
    processed = sum(c["processed"] for c in facts["consumers"]["consumers"])
    lag = sum(c["lag"] for c in facts["consumers"]["consumers"])
    return {
        "first-light-payment": any(p["status"] == "SUCCEEDED"
                                   for p in payments),
        "idempotent-replay": any(p["replayCount"] >= 1 for p in payments),
        "unknown-resolution": any(p["resolvedFromUnknown"] for p in payments),
        "provider-fallback": any(p["fallbackUsed"]
                                 and p["status"] == "SUCCEEDED"
                                 for p in payments),
        "ledger-balanced-settlement": facts["ledgerTxns"] >= 1
                                      and trial_balanced,
        "breaker-trip-recover": "breaker_recovered" in evidence,
        "duplicate-delivery-absorbed": "duplicate_delivery" in evidence
                                       or facts["duplicationExperiment"],
        "dlq-poison-handled": "dead_letter" in evidence
                              or facts["dlqCount"] > 0,
        "cache-outage-degradation": "cache_outage_payment" in evidence,
        "chaos-replay-equal": facts["replayEqual"],
        "traffic-spike-survival": facts["spikeSurvived"],
        "concurrent-duplicate-storm": any(p["replayCount"] >= 9
                                          for p in payments),
        "consumer-lag-zero": processed >= 3 and lag == 0
                             and facts["consumers"]["unpublishedOutbox"] == 0,
        "multi-currency-settlement": len(
            [b for b in facts["balances"] if b["payableMinor"] > 0]) >= 2
            and trial_balanced,
        "reconciliation-detective":
            facts.get("reconDiscrepancies", 0) > 0
            or "reconciliation_discrepancy" in evidence,
        "first-payout": facts.get("settlements", 0) > 0
                        or "settlement_created" in evidence,
        # Release 7 simulator missions: proved by persisted evidence
        # recorded when the simulator actually exhibited the behaviour
        # (stale read seen, RYW save, quorum election/commit, CP
        # refusal, AP divergence + heal conflict) — never by payload.
        "stale-read-survivor": "stale_read_observed" in evidence
                               and "read_your_writes_save" in evidence,
        "leader-election-keeper": "leader_elected" in evidence
                                  and "quorum_write_committed" in evidence,
        "cap-partition-choice":
            "cp_write_rejected_no_quorum" in evidence
            and "ap_divergent_write" in evidence
            and "ap_conflict_reconciled" in evidence,
    }


def _achievement_conditions(facts, conditions, total_xp, awarded_missions):
    return {
        "first-payment": conditions["first-light-payment"],
        "fallback-survivor": conditions["provider-fallback"],
        "unknown-resolver": conditions["unknown-resolution"],
        "ledger-keeper": conditions["ledger-balanced-settlement"],
        "duplicate-tamer": conditions["duplicate-delivery-absorbed"],
        "dlq-wrangler": conditions["dlq-poison-handled"],
        "breaker-whisperer": conditions["breaker-trip-recover"],
        "cache-survivor": conditions["cache-outage-degradation"],
        "chaos-scientist": any(e["status"] == "STOPPED"
                               and e["traffic_generated"] > 0
                               for e in facts["experiments"]),
        "replay-master": conditions["chaos-replay-equal"],
        "storm-rider": conditions["concurrent-duplicate-storm"],
        "nebula-navigator": total_xp >= 500,
        "constellation-complete": len(awarded_missions) >= len(MISSIONS),
        "truth-seeker": conditions["reconciliation-detective"],
        "first-payout": conditions["first-payout"],
        "replica-keeper": conditions["stale-read-survivor"],
        "lighthouse-keeper": conditions["leader-election-keeper"],
        "cap-captain": conditions["cap-partition-choice"],
    }


def _total_xp(store, merchant_id):
    return store.conn.execute(
        "SELECT COALESCE(SUM(xp),0) FROM mission_awards WHERE merchant_id=?",
        (merchant_id,)).fetchone()[0]


def _touch_activity(store, merchant_id):
    store.record_activity(
        merchant_id, datetime.now(timezone.utc).date().isoformat())


def _streaks(store, merchant_id):
    days = [date.fromisoformat(d) for d in store.activity_days(merchant_id)]
    if not days:
        return {"currentStreakDays": 0, "longestStreakDays": 0,
                "activeDays": 0}
    longest = run = 1
    for prev, cur in zip(days, days[1:]):
        run = run + 1 if cur - prev == timedelta(days=1) else 1
        longest = max(longest, run)
    today = datetime.now(timezone.utc).date()
    current = 0
    if days[-1] in (today, today - timedelta(days=1)):
        current = 1
        for prev, cur in zip(reversed(days[:-1]), reversed(days[1:])):
            if cur - prev == timedelta(days=1):
                current += 1
            else:
                break
    return {"currentStreakDays": current, "longestStreakDays": longest,
            "activeDays": len(days)}


def _evaluate_achievements(store, merchant_id, facts, conditions):
    """Unlock proved achievements exactly once. Caller holds store.lock."""
    proved = _achievement_conditions(
        facts, conditions, _total_xp(store, merchant_id),
        store.awarded_missions(merchant_id))
    newly = []
    for achievement in ACHIEVEMENTS:
        if not proved.get(achievement["id"]):
            continue
        cursor = store.conn.execute(
            "INSERT OR IGNORE INTO achievement_awards(merchant_id, "
            "achievement_id, awarded_at) VALUES (?,?,?)",
            (merchant_id, achievement["id"], now_iso()))
        if cursor.rowcount:
            newly.append(achievement["id"])
    return newly


def _mission_view(mission, awarded, started, conditions):
    completed = mission["id"] in awarded
    locked = any(p not in awarded for p in mission["prerequisites"])
    return {**mission,
            "status": "completed" if completed
                      else "locked" if locked else "available",
            "completed": completed,
            "started": mission["id"] in started,
            "readyToSubmit": bool(conditions.get(mission["id"]))
                             and not completed,
            "xpAwarded": mission["xp"] if completed else 0}


def _started_missions(store, merchant_id):
    return {r[0] for r in store.conn.execute(
        "SELECT mission_id FROM mission_starts WHERE merchant_id=?",
        (merchant_id,))}


# -- curriculum -----------------------------------------------------------------
def list_courses(store, merchant):
    with store.lock:
        awarded = store.awarded_missions(merchant["id"])
    courses = []
    for module in MODULES:
        missions = [m for m in MISSIONS if m["moduleId"] == module["id"]]
        courses.append({
            **module,
            "lessons": [l["id"] for l in LESSONS
                        if l["moduleId"] == module["id"]],
            "missions": [m["id"] for m in missions],
            "missionsCompleted": sum(1 for m in missions
                                     if m["id"] in awarded),
            "missionsTotal": len(missions)})
    return {"courses": courses, "count": len(courses)}


def get_course(store, merchant, course_id):
    module = MODULE_BY_ID.get(course_id)
    if not module:
        raise ApiError(404, "NOT_FOUND", "Course not found")
    with store.lock:
        awarded = store.awarded_missions(merchant["id"])
        started = _started_missions(store, merchant["id"])
        conditions = _conditions(_facts(store, merchant["id"]))
    return {**module,
            "lessons": [l for l in LESSONS if l["moduleId"] == course_id],
            "missions": [_mission_view(m, awarded, started, conditions)
                         for m in MISSIONS if m["moduleId"] == course_id]}


def get_lesson(lesson_id):
    lesson = LESSON_BY_ID.get(lesson_id)
    if not lesson:
        raise ApiError(404, "NOT_FOUND", "Lesson not found")
    return lesson


# -- missions -------------------------------------------------------------------
def list_missions(store, merchant):
    with store.lock:
        _touch_activity(store, merchant["id"])
        awarded = store.awarded_missions(merchant["id"])
        started = _started_missions(store, merchant["id"])
        conditions = _conditions(_facts(store, merchant["id"]))
        return {"missions": [_mission_view(m, awarded, started, conditions)
                             for m in MISSIONS],
                "count": len(MISSIONS)}


def _get_mission(mission_id):
    mission = MISSION_BY_ID.get(mission_id)
    if not mission:
        raise ApiError(404, "NOT_FOUND", "Mission not found")
    return mission


def start_mission(store, merchant, mission_id):
    mission = _get_mission(mission_id)
    with store.lock, store.transaction():
        _touch_activity(store, merchant["id"])
        awarded = store.awarded_missions(merchant["id"])
        if mission_id in awarded:
            return {"missionId": mission_id, "status": "completed",
                    "started": True, "xpAwarded": mission["xp"]}
        missing = [p for p in mission["prerequisites"] if p not in awarded]
        if missing:
            raise ApiError(409, "MISSION_LOCKED",
                           "Complete prerequisite missions first",
                           {"missingPrerequisites": missing})
        store.conn.execute(
            "INSERT OR IGNORE INTO mission_starts(merchant_id, mission_id, "
            "started_at) VALUES (?,?,?)",
            (merchant["id"], mission_id, now_iso()))
        return {"missionId": mission_id, "status": "available",
                "started": True, "objective": mission["objective"],
                "xp": mission["xp"]}


def submit_mission(store, merchant, mission_id):
    """Evaluate proof from stored state only. Client payloads never reach
    this function — there is nothing a client can send that awards XP."""
    mission = _get_mission(mission_id)
    with store.lock, store.transaction():
        _touch_activity(store, merchant["id"])
        awarded = store.awarded_missions(merchant["id"])
        if mission_id in awarded:
            return {"missionId": mission_id, "status": "completed",
                    "completed": True, "newlyAwarded": False,
                    "xpAwarded": mission["xp"],
                    "totalXp": _total_xp(store, merchant["id"])}
        missing = [p for p in mission["prerequisites"] if p not in awarded]
        if missing:
            raise ApiError(409, "MISSION_LOCKED",
                           "Complete prerequisite missions first",
                           {"missingPrerequisites": missing})
        if mission_id not in _started_missions(store, merchant["id"]):
            raise ApiError(409, "MISSION_NOT_STARTED",
                           "Start the mission before submitting it")
        facts = _facts(store, merchant["id"])
        conditions = _conditions(facts)
        proved = bool(conditions.get(mission_id))
        xp_awarded, newly = 0, False
        if proved:
            cursor = store.conn.execute(
                "INSERT OR IGNORE INTO mission_awards(merchant_id, "
                "mission_id, xp, awarded_at) VALUES (?,?,?,?)",
                (merchant["id"], mission_id, mission["xp"], now_iso()))
            newly = cursor.rowcount > 0
            xp_awarded = mission["xp"] if newly else 0
        store.conn.execute(
            "INSERT INTO mission_submissions(id, merchant_id, mission_id, "
            "proved, xp_awarded, created_at) VALUES (?,?,?,?,?,?)",
            (new_id(), merchant["id"], mission_id, int(proved),
             xp_awarded, now_iso()))
        newly_achievements = _evaluate_achievements(
            store, merchant["id"], facts, conditions)
        total_xp = _total_xp(store, merchant["id"])
        result = {"missionId": mission_id,
                  "status": "completed" if proved else "available",
                  "completed": proved, "newlyAwarded": newly,
                  "xpAwarded": xp_awarded, "totalXp": total_xp,
                  "rank": rank_for_xp(total_xp),
                  "newAchievements": newly_achievements}
        if not proved:
            result["missing"] = mission["hint"]
        return result


def progress(store, merchant):
    """Legacy Phase 1 endpoint, behaviour preserved: auto-awards the
    three original missions when proved. Campaign missions award on
    explicit submit. totalXp counts every award."""
    with store.lock, store.transaction():
        _touch_activity(store, merchant["id"])
        facts = _facts(store, merchant["id"])
        conditions = _conditions(facts)
        awarded = store.awarded_missions(merchant["id"])
        missions = []
        for mission_id in LEGACY_MISSION_IDS:
            mission = MISSION_BY_ID[mission_id]
            completed = bool(conditions[mission_id])
            newly = False
            if completed and mission_id not in awarded:
                cursor = store.conn.execute(
                    "INSERT OR IGNORE INTO mission_awards(merchant_id, "
                    "mission_id, xp, awarded_at) VALUES (?,?,?,?)",
                    (merchant["id"], mission_id, mission["xp"], now_iso()))
                newly = cursor.rowcount > 0
                if newly:
                    awarded.add(mission_id)
            missions.append({**mission, "completed": completed,
                             "status": "completed" if mission_id in awarded
                                       else "available",
                             "xpAwarded": mission["xp"]
                                          if mission_id in awarded else 0,
                             "newlyAwarded": newly})
        _evaluate_achievements(store, merchant["id"], facts, conditions)
        total_xp = _total_xp(store, merchant["id"])
        return {"merchantId": merchant["id"], "totalXp": total_xp,
                "rank": rank_for_xp(total_xp), "missions": missions}


# -- player profile / achievements / leaderboard --------------------------------
def _achievement_views(store, merchant_id):
    rows = {r["achievement_id"]: r["awarded_at"] for r in store.conn.execute(
        "SELECT * FROM achievement_awards WHERE merchant_id=?",
        (merchant_id,))}
    return [{**a, "unlocked": a["id"] in rows,
             "unlockedAt": rows.get(a["id"])} for a in ACHIEVEMENTS]


def player_progress(store, merchant):
    with store.lock, store.transaction():
        _touch_activity(store, merchant["id"])
        facts = _facts(store, merchant["id"])
        conditions = _conditions(facts)
        _evaluate_achievements(store, merchant["id"], facts, conditions)
        awarded = store.awarded_missions(merchant["id"])
        started = _started_missions(store, merchant["id"])
        total_xp = _total_xp(store, merchant["id"])
        achievements = _achievement_views(store, merchant["id"])
        return {
            "merchantId": merchant["id"], "name": merchant["name"],
            "totalXp": total_xp, "rank": rank_for_xp(total_xp),
            "missionsCompleted": len(awarded),
            "missionsTotal": len(MISSIONS),
            "missions": [_mission_view(m, awarded, started, conditions)
                         for m in MISSIONS],
            "achievementsUnlocked": sum(1 for a in achievements
                                        if a["unlocked"]),
            "achievementsTotal": len(ACHIEVEMENTS),
            **_streaks(store, merchant["id"]),
        }


def list_achievements(store, merchant):
    with store.lock, store.transaction():
        _touch_activity(store, merchant["id"])
        facts = _facts(store, merchant["id"])
        newly = _evaluate_achievements(store, merchant["id"], facts,
                                       _conditions(facts))
        achievements = _achievement_views(store, merchant["id"])
        return {"achievements": achievements, "count": len(achievements),
                "unlocked": sum(1 for a in achievements if a["unlocked"]),
                "newlyUnlocked": newly}


def xp_history(store, merchant):
    with store.lock:
        rows = store.conn.execute(
            "SELECT mission_id, xp, awarded_at FROM mission_awards "
            "WHERE merchant_id=? ORDER BY awarded_at, mission_id",
            (merchant["id"],)).fetchall()
        total_xp = _total_xp(store, merchant["id"])
    return {"merchantId": merchant["id"], "totalXp": total_xp,
            "rank": rank_for_xp(total_xp),
            "history": [{"missionId": r["mission_id"], "xp": r["xp"],
                         "awardedAt": r["awarded_at"]} for r in rows]}


def leaderboard(store, limit=20):
    """Display name + XP + level only. No ids, keys, hashes or emails —
    a leaderboard must never become a credential leak."""
    if not isinstance(limit, int) or isinstance(limit, bool) \
            or limit < 1 or limit > 100:
        raise ApiError(400, "VALIDATION_ERROR",
                       "limit must be an integer between 1 and 100")
    with store.lock:
        rows = store.conn.execute(
            "SELECT m.name AS name, COALESCE(SUM(a.xp),0) AS total_xp, "
            "COUNT(a.mission_id) AS missions_completed, "
            "MIN(a.awarded_at) AS first_award "
            "FROM merchants m LEFT JOIN mission_awards a "
            "ON a.merchant_id = m.id "
            "GROUP BY m.id, m.name "
            "ORDER BY total_xp DESC, missions_completed DESC, "
            "first_award IS NULL, first_award ASC, m.name ASC "
            "LIMIT ?", (limit,)).fetchall()
    entries, previous_xp, rank = [], None, 0
    for index, row in enumerate(rows, start=1):
        if row["total_xp"] != previous_xp:
            rank, previous_xp = index, row["total_xp"]
        level = rank_for_xp(row["total_xp"])
        entries.append({"rank": rank, "name": row["name"],
                        "totalXp": row["total_xp"], "level": level["level"],
                        "title": level["title"],
                        "missionsCompleted": row["missions_completed"]})
    return {"leaderboard": entries, "count": len(entries)}


# -- Architecture Studio ---------------------------------------------------------
def architecture(store, merchant):
    """Actual runtime state for the topology view. Provider/breaker/cache
    state is global runtime (labelled); payments, consumers, ledger and
    experiments are scoped to this merchant."""
    with store.lock:
        providers = [p.to_dict() for p in sorted(
            store.providers.values(), key=lambda p: p.priority)]
        by_status = {}
        for payment in store.list_payments(merchant["id"]):
            by_status[payment["status"]] = by_status.get(
                payment["status"], 0) + 1
        consumers = events_ctx.consumers_status(store, merchant)
        trial = ledger_ctx.trial_balance(store, merchant)
        running = store.conn.execute(
            "SELECT COUNT(*) FROM experiments WHERE merchant_id=? "
            "AND status IN ('RUNNING','PAUSED')",
            (merchant["id"],)).fetchone()[0]
        cache = store.cache.stats()
        nodes = [
            {"id": "merchant", "label": merchant["name"], "kind": "client",
             "status": "ACTIVE"},
            {"id": "payflow-api", "label": "PayFlow API", "kind": "gateway",
             "status": "UP"},
            {"id": "payment-orchestration", "label": "Payment Orchestration",
             "kind": "service", "status": "UP",
             "paymentsByStatus": by_status},
        ]
        for provider in providers:
            nodes.append({
                "id": provider["code"], "label": provider["name"],
                "kind": "provider",
                "status": "OUTAGE" if provider["outage"]
                          else provider["circuitBreaker"]["state"],
                "healthy": provider["healthy"],
                "circuitBreaker": provider["circuitBreaker"]})
        nodes.append({"id": "ledger", "label": "Double-Entry Ledger",
                      "kind": "store",
                      "status": "BALANCED"
                                if all(t["balanced"] for t in trial)
                                else "UNBALANCED",
                      "trialBalance": trial})
        nodes.append({"id": "outbox", "label": "Transactional Outbox",
                      "kind": "queue",
                      "status": "PENDING" if consumers["unpublishedOutbox"]
                                else "DRAINED",
                      "unpublished": consumers["unpublishedOutbox"]})
        for consumer in consumers["consumers"]:
            nodes.append({
                "id": consumer["consumer"], "label": consumer["consumer"],
                "kind": "consumer",
                "status": "FAILING" if consumer["failing"]
                          else "LAGGING" if consumer["lag"] else "CAUGHT_UP",
                "lag": consumer["lag"], "processed": consumer["processed"],
                "deadLettered": consumer["deadLettered"],
                "offset": consumer["offset"]})
        nodes.append({"id": "cache", "label": "TTL Cache (Redis stand-in)",
                      "kind": "cache",
                      "status": "OUTAGE" if cache["outage"] else "UP",
                      "stats": cache})
        nodes.append({"id": "chaos-arena", "label": "Chaos Arena",
                      "kind": "simulation",
                      "status": "RUNNING" if running else "IDLE",
                      "runningExperiments": running})
        edges = [
            {"from": "merchant", "to": "payflow-api",
             "label": "HTTPS + API key"},
            {"from": "payflow-api", "to": "payment-orchestration",
             "label": "create payment"},
        ]
        for provider in providers:
            edges.append({"from": "payment-orchestration",
                          "to": provider["code"],
                          "label": f"priority {provider['priority']} charge"})
        edges += [
            {"from": "payment-orchestration", "to": "ledger",
             "label": "settle SUCCEEDED"},
            {"from": "payment-orchestration", "to": "outbox",
             "label": "events in same transaction"},
            {"from": "outbox", "to": "notification-worker",
             "label": "payment-events"},
            {"from": "outbox", "to": "analytics-worker",
             "label": "payment/ledger-events"},
            {"from": "payflow-api", "to": "cache",
             "label": "provider config / merchant lookup"},
            {"from": "chaos-arena", "to": "payment-orchestration",
             "label": "fault injection (runtime only)"},
        ]
        return {"merchantId": merchant["id"], "nodes": nodes,
                "edges": edges, "providers": providers,
                "paymentsByStatus": by_status, "consumers": consumers,
                "cache": cache, "trialBalance": trial,
                "runningExperiments": running,
                "scopeNote": "Providers, breaker and cache are global "
                             "runtime state; payments, consumers, ledger "
                             "and experiments are scoped to your merchant."}
