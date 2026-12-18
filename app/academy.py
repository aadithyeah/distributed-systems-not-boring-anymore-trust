"""Academy bounded context: missions verified against backend state.

XP is awarded only when stored payment state proves the mission condition —
never on the client's say-so. Awarding is idempotent per merchant.
"""

MISSIONS = [
    {"id": "idempotent-replay", "title": "Retry without double-charging",
     "concept": "Idempotency", "xp": 100,
     "description": "Create a payment, then repeat the exact request with the "
                    "same Idempotency-Key. One payment, one provider attempt."},
    {"id": "unknown-resolution", "title": "UNKNOWN is not FAILED",
     "concept": "Timeouts & ambiguous outcomes", "xp": 150,
     "description": "Make a provider time out so a payment lands in UNKNOWN, "
                    "then resolve it explicitly instead of retrying it."},
    {"id": "provider-fallback", "title": "Survive a provider outage",
     "concept": "Routing & fault tolerance", "xp": 100,
     "description": "Inject an outage on Mock Provider A and create a new "
                    "payment; routing should fall back to Mock Provider B."},
]


def _conditions(store, merchant_id):
    payments = store.list_payments(merchant_id)
    return {
        "idempotent-replay": any(p["replayCount"] >= 1 for p in payments),
        "unknown-resolution": any(p["resolvedFromUnknown"] for p in payments),
        "provider-fallback": any(p["fallbackUsed"] and p["status"] == "SUCCEEDED"
                                 for p in payments),
    }


def progress(store, merchant):
    with store.lock:
        conditions = _conditions(store, merchant["id"])
        awarded = store.awarded_missions(merchant["id"])
        missions = []
        for mission in MISSIONS:
            completed = conditions[mission["id"]]
            newly_awarded = completed and mission["id"] not in awarded
            if newly_awarded:
                store.award_mission(merchant["id"], mission["id"], mission["xp"])
                awarded.add(mission["id"])
            missions.append({**mission, "completed": completed,
                             "xpAwarded": mission["xp"] if mission["id"] in awarded else 0,
                             "newlyAwarded": newly_awarded})
        return {"merchantId": merchant["id"],
                "totalXp": sum(m["xp"] for m in MISSIONS if m["id"] in awarded),
                "missions": missions}
