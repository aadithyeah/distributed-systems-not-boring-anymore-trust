"""Replication + consensus simulators (Release 7). EDUCATIONAL SIMULATION.

These are deterministic, tick-based teaching models — NOT Raft, NOT a
real replicated database, and labelled as such in every API response
(``"simulated": true``). They exist so a learner can *see* stale reads,
read-your-writes, leader election, quorum safety and the CAP choice
happen, reproducibly, instead of reading about them.

Design rules (same integrity bar as the rest of the lab):
- Deterministic: same seed + same sequence of operations = same state.
  No wall clock, no randomness outside the seed. Time advances only
  when the client explicitly ticks.
- Bounded: node/replica counts, lag, ticks per call, value sizes and
  log sizes are all capped; invalid input is a 400, never a crash.
- Merchant-scoped: each merchant gets an isolated pair of simulators.
  State is in-memory lab state (resets on restart, like a whiteboard);
  *evidence* of what the learner proved is persisted via
  academy_evidence, so XP proof survives restarts/resets.
- Concurrent ticks/writes serialise on the store lock: no torn state,
  no two leaders in one term on a majority side, ever.
"""
from .errors import ApiError

MAX_REPLICAS = 7
MAX_NODES = 9
MAX_LAG_TICKS = 50
MAX_TICKS_PER_CALL = 200
MAX_VALUE_LEN = 100
MAX_LOG_ENTRIES = 500
CONSISTENCY_LEVELS = ("eventual", "strong", "read-your-writes")
CAP_MODES = ("CP", "AP")


def _int_field(body, name, default, minimum, maximum):
    value = body.get(name, default)
    if not isinstance(value, int) or isinstance(value, bool) \
            or value < minimum or value > maximum:
        raise ApiError(400, "VALIDATION_ERROR",
                       f"{name} must be an integer between {minimum} "
                       f"and {maximum}")
    return value


def _value_field(body):
    value = body.get("value")
    if not isinstance(value, str) or not value.strip() \
            or len(value) > MAX_VALUE_LEN:
        raise ApiError(400, "VALIDATION_ERROR",
                       f"value is required (max {MAX_VALUE_LEN} chars)")
    return value.strip()


def _sim_state(store, merchant_id):
    """Per-merchant simulator pair, created lazily. Caller holds lock."""
    sims = getattr(store, "_simulators", None)
    if sims is None:
        sims = store._simulators = {}
    if merchant_id not in sims:
        sims[merchant_id] = {"replication": ReplicationSim(),
                             "consensus": ConsensusSim()}
    return sims[merchant_id]


# ---------------------------------------------------------------------------
# Replica lag simulator
# ---------------------------------------------------------------------------
class ReplicationSim:
    """One primary, N replicas, asynchronous replication with lag.

    A write lands on the primary immediately (version increments) and
    reaches each replica ``lag_ticks`` later (per-replica lag varies
    deterministically by index so staleness differs per replica, the
    way real replicas drift differently). A partitioned replica queues
    deliveries until healed. Reads:
    - eventual: served by a replica, may be stale (that's the lesson);
    - strong: served by the primary (always fresh, costs coordination);
    - read-your-writes: replica if it has caught up to your session
      version, otherwise the primary — you never lose your own write.
    """

    def __init__(self, replicas=3, lag_ticks=2, seed=42):
        self.configure(replicas, lag_ticks, seed)

    def configure(self, replicas, lag_ticks, seed):
        self.seed = seed
        self.tick = 0
        self.version = 0
        self.value = None
        self.history = []          # [{version, value, tick}]
        self.replicas = [{
            "id": f"replica-{i + 1}",
            "lagTicks": lag_ticks + ((seed + i) % 2 if lag_ticks else 0),
            "appliedVersion": 0,
            "value": None,
            "partitioned": False,
            "pending": [],         # [{version, value, deliverAtTick}]
        } for i in range(replicas)]
        self.stats = {"writes": 0, "staleReads": 0, "freshReads": 0,
                      "readYourWritesSaves": 0, "strongReads": 0}
        return self

    def write(self, value):
        if len(self.history) >= MAX_LOG_ENTRIES:
            raise ApiError(409, "INVALID_STATE",
                           "Simulator log is full; reset to continue")
        self.version += 1
        self.value = value
        self.history.append({"version": self.version, "value": value,
                             "tick": self.tick})
        for replica in self.replicas:
            replica["pending"].append({
                "version": self.version, "value": value,
                "deliverAtTick": self.tick + replica["lagTicks"]})
        self.stats["writes"] += 1
        # Lag 0 replicas apply immediately (synchronous-ish replica).
        self._deliver()
        return {"version": self.version, "value": value,
                "tick": self.tick, "simulated": True,
                "note": "Write is on the primary now; replicas catch "
                        "up after their lag. Read eventual to see "
                        "staleness, or tick to let replication flow."}

    def _deliver(self):
        for replica in self.replicas:
            if replica["partitioned"]:
                continue
            due = [p for p in replica["pending"]
                   if p["deliverAtTick"] <= self.tick]
            replica["pending"] = [p for p in replica["pending"]
                                  if p["deliverAtTick"] > self.tick]
            for entry in sorted(due, key=lambda p: p["version"]):
                if entry["version"] > replica["appliedVersion"]:
                    replica["appliedVersion"] = entry["version"]
                    replica["value"] = entry["value"]

    def advance(self, ticks):
        self.tick += ticks
        self._deliver()
        return self.state()

    def set_partition(self, replica_id, partitioned):
        for replica in self.replicas:
            if replica["id"] == replica_id:
                replica["partitioned"] = bool(partitioned)
                if not partitioned:
                    self._deliver()
                return self.state()
        raise ApiError(404, "NOT_FOUND", f"No replica {replica_id!r}")

    def read(self, consistency, replica_index=0, session_version=None):
        if consistency not in CONSISTENCY_LEVELS:
            raise ApiError(400, "VALIDATION_ERROR",
                           f"consistency must be one of "
                           f"{CONSISTENCY_LEVELS}")
        if not self.replicas:
            raise ApiError(409, "INVALID_STATE", "No replicas configured")
        if not isinstance(replica_index, int) \
                or isinstance(replica_index, bool) \
                or not 0 <= replica_index < len(self.replicas):
            raise ApiError(400, "VALIDATION_ERROR",
                           "replicaIndex out of range")
        replica = self.replicas[replica_index]
        if consistency == "strong":
            self.stats["strongReads"] += 1
            self.stats["freshReads"] += 1
            return self._read_result("primary", self.value, self.version,
                                     consistency, stale=False,
                                     note="Strong read: primary always "
                                          "has the latest write; you pay "
                                          "coordination/latency for it.")
        if consistency == "read-your-writes":
            if session_version is None:
                needed = self.version
            elif not isinstance(session_version, int) \
                    or isinstance(session_version, bool) \
                    or session_version < 0 \
                    or session_version > MAX_LOG_ENTRIES:
                raise ApiError(400, "VALIDATION_ERROR",
                               "sessionVersion must be a non-negative "
                               "integer")
            else:
                needed = session_version
            if replica["appliedVersion"] >= needed:
                stale = replica["appliedVersion"] < self.version
                self.stats["staleReads" if stale else "freshReads"] += 1
                return self._read_result(
                    replica["id"], replica["value"],
                    replica["appliedVersion"], consistency, stale=stale,
                    note="Replica had caught up to your session "
                         "version; served locally.")
            self.stats["readYourWritesSaves"] += 1
            self.stats["freshReads"] += 1
            return self._read_result(
                "primary", self.value, self.version, consistency,
                stale=False, savedByReadYourWrites=True,
                note=f"{replica['id']} is at version "
                     f"{replica['appliedVersion']}, behind your session "
                     f"version {needed}; read-your-writes routed you "
                     "to the primary so you never lose your own write.")
        # eventual
        stale = replica["appliedVersion"] < self.version
        self.stats["staleReads" if stale else "freshReads"] += 1
        return self._read_result(
            replica["id"], replica["value"], replica["appliedVersion"],
            consistency, stale=stale,
            note=("STALE READ: the replica has not received the latest "
                  "write yet. Eventual consistency promises it will "
                  "arrive — not when." if stale else
                  "Replica is caught up; eventual read is fresh "
                  "(this time)."))

    def _read_result(self, served_by, value, version, consistency,
                     stale, note, savedByReadYourWrites=False):
        return {"servedBy": served_by, "value": value,
                "version": version, "primaryVersion": self.version,
                "consistency": consistency, "stale": stale,
                "savedByReadYourWrites": savedByReadYourWrites,
                "tick": self.tick, "simulated": True, "note": note}

    def state(self):
        return {
            "simulated": True,
            "kind": "replication",
            "seed": self.seed, "tick": self.tick,
            "primary": {"version": self.version, "value": self.value},
            "replicas": [{
                "id": r["id"], "lagTicks": r["lagTicks"],
                "appliedVersion": r["appliedVersion"],
                "value": r["value"],
                "behindBy": self.version - r["appliedVersion"],
                "partitioned": r["partitioned"],
                "pendingDeliveries": len(r["pending"]),
            } for r in self.replicas],
            "stats": dict(self.stats),
            "glossary": ["replication", "consistency", "availability",
                         "cap-theorem"],
        }


# ---------------------------------------------------------------------------
# Leader election / consensus / CAP simulator
# ---------------------------------------------------------------------------
class ConsensusSim:
    """Tick-based Raft-flavoured election + log replication model.

    Honest simplifications (documented, not hidden): heartbeats and
    vote RPCs complete within a tick; logs are value lists; commit =
    present on a majority. What is faithful: terms only increase, one
    vote per term, majority quorum required to lead or commit in CP
    mode, a minority partition cannot elect a leader or commit writes
    (CP: unavailable), AP mode accepts divergent writes on both sides
    and reconciles on heal with the higher-term log winning
    (conflicts counted, never silently merged).
    """

    def __init__(self, nodes=5, seed=42, mode="CP"):
        self.configure(nodes, seed, mode)

    def configure(self, nodes, seed, mode):
        if mode not in CAP_MODES:
            raise ApiError(400, "VALIDATION_ERROR",
                           f"mode must be one of {CAP_MODES}")
        self.seed = seed
        self.mode = mode
        self.tick = 0
        self._next_term = 1  # simulator-wide term allocation (see below)
        self.partition = None      # None = healed; else {node_id: group}
        self.nodes = []
        for i in range(nodes):
            self.nodes.append({
                "id": f"node-{i + 1}",
                "role": "follower",       # follower|candidate|leader
                "term": 0,
                "votedFor": None,
                "log": [],                # [{term, value}]
                "alive": True,
                # Deterministic staggered timeouts (seeded): nodes do
                # not all time out together, so elections resolve.
                "electionTimeout": 4 + ((seed + i * 3) % 5),
                "ticksSinceHeartbeat": 0,
            })
        self.stats = {"elections": 0, "leadersElected": 0,
                      "writesCommitted": 0, "writesRejectedNoQuorum": 0,
                      "divergentWrites": 0, "conflictsOnHeal": 0,
                      "partitions": 0}
        self.events = []
        return self

    # -- helpers ---------------------------------------------------------
    @property
    def quorum(self):
        return len(self.nodes) // 2 + 1

    def _node(self, node_id):
        for node in self.nodes:
            if node["id"] == node_id:
                return node
        raise ApiError(404, "NOT_FOUND", f"No node {node_id!r}")

    def _reachable(self, a, b):
        if not a["alive"] or not b["alive"]:
            return False
        if self.partition is None:
            return True
        return self.partition[a["id"]] == self.partition[b["id"]]

    def _event(self, kind, detail):
        self.events.append({"tick": self.tick, "kind": kind,
                            "detail": detail})
        self.events = self.events[-100:]

    def leader(self):
        leaders = [n for n in self.nodes
                   if n["role"] == "leader" and n["alive"]]
        if not leaders:
            return None
        # In AP divergence two sides may each hold a leader; report
        # the highest-term one as primary and flag the split.
        return max(leaders, key=lambda n: (n["term"], n["id"]))

    # -- tick engine -----------------------------------------------------
    def advance(self, ticks):
        for _ in range(ticks):
            self.tick += 1
            self._tick_once()
        return self.state()

    def _tick_once(self):
        # Leaders heartbeat reachable followers (resets their timers)
        # and push any log entries followers are missing.
        for node in self.nodes:
            if node["role"] != "leader" or not node["alive"]:
                continue
            for peer in self.nodes:
                if peer is node or not self._reachable(node, peer):
                    continue
                if peer["term"] > node["term"]:
                    node["role"] = "follower"   # discovered higher term
                    break
                if peer["role"] == "leader":
                    # A heartbeat from an equal/higher-term leader
                    # deposes the other: two leaders must never share
                    # a term (adversarial fuzzing found term mutation
                    # via heartbeat creating exactly that).
                    peer["role"] = "follower"
                peer["term"] = max(peer["term"], node["term"])
                peer["ticksSinceHeartbeat"] = 0
                if peer["role"] == "candidate" \
                        and peer["term"] <= node["term"]:
                    peer["role"] = "follower"
                self._replicate_to(node, peer)
        # Followers/candidates count toward their election timeout.
        for node in self.nodes:
            if not node["alive"] or node["role"] == "leader":
                continue
            node["ticksSinceHeartbeat"] += 1
            if node["ticksSinceHeartbeat"] >= node["electionTimeout"]:
                self._start_election(node)

    def _replicate_to(self, leader, follower):
        # Follower log converges to the leader's (entries it lacks are
        # appended; a divergent suffix from a lower term is truncated
        # and counted — the AP heal cost, made visible).
        common = 0
        for mine, theirs in zip(leader["log"], follower["log"]):
            if mine == theirs:
                common += 1
            else:
                break
        if common < len(follower["log"]):
            truncated = len(follower["log"]) - common
            if any(e["term"] < leader["term"]
                   for e in follower["log"][common:]):
                self.stats["conflictsOnHeal"] += truncated
                self._event("log_truncated",
                            f"{follower['id']} lost {truncated} "
                            "divergent entr"
                            f"{'y' if truncated == 1 else 'ies'} to "
                            f"leader {leader['id']} (term "
                            f"{leader['term']})")
            follower["log"] = follower["log"][:common]
        follower["log"].extend(
            dict(e) for e in leader["log"][common:])

    def _start_election(self, candidate):
        candidate["role"] = "candidate"
        # Terms are allocated simulator-wide, never reused: in real
        # Raft one-leader-per-term follows from majority voting, but
        # AP local elections on both partition sides could otherwise
        # mint the same term twice (found by adversarial fuzzing:
        # two leaders, same term, even in CP after heal races).
        candidate["term"] = max(candidate["term"] + 1, self._next_term)
        self._next_term = candidate["term"] + 1
        candidate["votedFor"] = candidate["id"]
        candidate["ticksSinceHeartbeat"] = 0
        self.stats["elections"] += 1
        votes = 1
        for peer in self.nodes:
            if peer is candidate or not self._reachable(candidate, peer):
                continue
            if peer["term"] < candidate["term"] and \
                    len(peer["log"]) <= len(candidate["log"]):
                peer["term"] = candidate["term"]
                peer["votedFor"] = candidate["id"]
                peer["role"] = "follower"
                peer["ticksSinceHeartbeat"] = 0
                votes += 1
        self._event("election",
                    f"{candidate['id']} ran for term "
                    f"{candidate['term']}, got {votes}/"
                    f"{len(self.nodes)} votes (quorum {self.quorum})")
        if votes >= self.quorum:
            candidate["role"] = "leader"
            self.stats["leadersElected"] += 1
            self._event("leader_elected",
                        f"{candidate['id']} leads term "
                        f"{candidate['term']} with {votes} votes")
        elif self.mode == "AP" and self.partition is not None:
            # AP: a side that cannot reach a quorum still elects a
            # local leader and accepts writes (availability over
            # consistency) — divergence is the price, shown on heal.
            reachable = [n for n in self.nodes
                         if self._reachable(candidate, n)]
            if votes >= len(reachable) // 2 + 1 and len(reachable) > 1 \
                    or len(reachable) == 1:
                candidate["role"] = "leader"
                self.stats["leadersElected"] += 1
                self._event("leader_elected_ap",
                            f"{candidate['id']} leads its partition "
                            f"side in AP mode (term "
                            f"{candidate['term']}, no global quorum)")

    # -- operations ------------------------------------------------------
    def write(self, value, node_id=None):
        target = self._node(node_id) if node_id else self.leader()
        if target is None:
            raise ApiError(409, "INVALID_STATE",
                           "No leader yet — tick the simulator to run "
                           "an election first")
        if not target["alive"]:
            raise ApiError(409, "INVALID_STATE",
                           f"{target['id']} is down")
        if target["role"] != "leader":
            leader = self.leader()
            raise ApiError(409, "INVALID_STATE",
                           f"{target['id']} is a {target['role']}; "
                           "writes go to the leader"
                           + (f" ({leader['id']})" if leader else ""))
        if len(target["log"]) >= MAX_LOG_ENTRIES:
            raise ApiError(409, "INVALID_STATE",
                           "Simulator log is full; reset to continue")
        entry = {"term": target["term"], "value": value}
        reachable = [n for n in self.nodes
                     if self._reachable(target, n)]
        if self.mode == "CP" and len(reachable) < self.quorum:
            self.stats["writesRejectedNoQuorum"] += 1
            self._event("write_rejected_no_quorum",
                        f"CP mode: {target['id']} can reach "
                        f"{len(reachable)}/{len(self.nodes)} nodes, "
                        f"quorum is {self.quorum}; write refused "
                        "rather than risk split-brain")
            return {"committed": False, "value": value,
                    "leader": target["id"], "term": target["term"],
                    "reachable": len(reachable), "quorum": self.quorum,
                    "mode": self.mode, "simulated": True,
                    "note": "CP choice: unavailable rather than "
                            "inconsistent. The minority side refuses "
                            "writes it cannot prove are safe."}
        target["log"].append(entry)
        copies = 1
        for peer in reachable:
            if peer is not target:
                self._replicate_to(target, peer)
                copies += 1
        committed = copies >= self.quorum
        divergent = not committed
        if committed:
            self.stats["writesCommitted"] += 1
        else:
            self.stats["divergentWrites"] += 1
        return {"committed": committed, "divergent": divergent,
                "value": value, "leader": target["id"],
                "term": target["term"], "copies": copies,
                "quorum": self.quorum, "mode": self.mode,
                "logLength": len(target["log"]), "simulated": True,
                "note": ("Committed: a majority holds the entry, so "
                         "it survives any minority failure."
                         if committed else
                         "AP choice: accepted locally without a "
                         "majority. Available now, divergent until "
                         "heal — the conflicting side may lose it.")}

    def set_partition(self, groups):
        """groups: list of lists of node ids, a partition of all nodes."""
        if not isinstance(groups, list) or not 2 <= len(groups) <= 4:
            raise ApiError(400, "VALIDATION_ERROR",
                           "groups must be 2-4 lists of node ids")
        flat = [nid for group in groups if isinstance(group, list)
                for nid in group]
        if len(flat) != sum(len(g) for g in groups
                            if isinstance(g, list)) \
                or sorted(flat) != sorted(n["id"] for n in self.nodes) \
                or any(not g for g in groups):
            raise ApiError(400, "VALIDATION_ERROR",
                           "groups must list every node exactly once, "
                           "with no empty group")
        self.partition = {nid: i for i, group in enumerate(groups)
                          for nid in group}
        self.stats["partitions"] += 1
        self._event("partition",
                    f"Network split into {len(groups)} groups: "
                    + " | ".join(",".join(g) for g in groups))
        return self.state()

    def heal(self):
        self.partition = None
        self._event("healed", "Partition healed; logs reconcile on "
                              "the next leader heartbeat")
        # Immediate reconciliation pass so the cost is visible now.
        leader = self.leader()
        if leader:
            for peer in self.nodes:
                if peer is not leader and peer["alive"]:
                    if peer["term"] > leader["term"]:
                        continue
                    peer["role"] = "follower"
                    peer["term"] = max(peer["term"], leader["term"])
                    peer["ticksSinceHeartbeat"] = 0
                    self._replicate_to(leader, peer)
        return self.state()

    def set_node_alive(self, node_id, alive):
        node = self._node(node_id)
        node["alive"] = bool(alive)
        if not alive and node["role"] == "leader":
            node["role"] = "follower"
        self._event("node_down" if not alive else "node_up",
                    f"{node_id} {'crashed' if not alive else 'recovered'}")
        return self.state()

    def state(self):
        leaders = [n["id"] for n in self.nodes
                   if n["role"] == "leader" and n["alive"]]
        return {
            "simulated": True, "kind": "consensus",
            "seed": self.seed, "tick": self.tick, "mode": self.mode,
            "quorum": self.quorum,
            "partitioned": self.partition is not None,
            "partition": (None if self.partition is None else
                          {nid: g for nid, g in
                           sorted(self.partition.items())}),
            "leaders": leaders,
            # Two leaders in different terms is normal during a
            # partition (the old leader does not know yet). Safety in
            # CP mode comes from quorum commit, not from there being
            # one leader; split-brain *damage* is divergent committed
            # writes, which CP prevents and AP accepts + reconciles.
            "multipleLeaders": len(leaders) > 1,
            "splitBrain": len(leaders) > 1 and self.mode == "AP",
            "nodes": [{
                "id": n["id"], "role": n["role"], "term": n["term"],
                "alive": n["alive"], "logLength": len(n["log"]),
                "log": [e["value"] for e in n["log"][-10:]],
                "electionTimeout": n["electionTimeout"],
                "ticksSinceHeartbeat": n["ticksSinceHeartbeat"],
                "group": (None if self.partition is None
                          else self.partition[n["id"]]),
            } for n in self.nodes],
            "stats": dict(self.stats),
            "events": self.events[-20:],
            "glossary": ["leader-election", "consensus", "quorum",
                         "cap-theorem", "partition"],
        }


# ---------------------------------------------------------------------------
# API surface (merchant-scoped; evidence persisted for Academy proof)
# ---------------------------------------------------------------------------
def _evidence(store, merchant, kind, ref):
    store.record_evidence(merchant["id"], kind, ref)


def replication_state(store, merchant):
    with store.lock:
        return _sim_state(store, merchant["id"])["replication"].state()


def replication_configure(store, merchant, body):
    body = body if isinstance(body, dict) else {}
    replicas = _int_field(body, "replicas", 3, 1, MAX_REPLICAS)
    lag = _int_field(body, "lagTicks", 2, 0, MAX_LAG_TICKS)
    seed = _int_field(body, "seed", 42, 0, 10 ** 9)
    with store.lock:
        sim = _sim_state(store, merchant["id"])["replication"]
        sim.configure(replicas, lag, seed)
        return sim.state()


def replication_write(store, merchant, body):
    value = _value_field(body if isinstance(body, dict) else {})
    with store.lock:
        sim = _sim_state(store, merchant["id"])["replication"]
        result = sim.write(value)
        result["state"] = sim.state()
        return result


def replication_read(store, merchant, body):
    body = body if isinstance(body, dict) else {}
    with store.lock:
        sim = _sim_state(store, merchant["id"])["replication"]
        result = sim.read(body.get("consistency", "eventual"),
                          body.get("replicaIndex", 0),
                          body.get("sessionVersion"))
        if result["stale"]:
            _evidence(store, merchant, "stale_read_observed",
                      f"v{result['version']}<v{result['primaryVersion']}")
        if result.get("savedByReadYourWrites"):
            _evidence(store, merchant, "read_your_writes_save",
                      f"v{result['version']}")
        if result["consistency"] == "strong" and not result["stale"] \
                and result["primaryVersion"] > 0:
            _evidence(store, merchant, "strong_read", f"v{result['version']}")
        result["state"] = sim.state()
        return result


def replication_tick(store, merchant, body):
    ticks = _int_field(body if isinstance(body, dict) else {},
                       "ticks", 1, 1, MAX_TICKS_PER_CALL)
    with store.lock:
        sim = _sim_state(store, merchant["id"])["replication"]
        return sim.advance(ticks)


def replication_partition(store, merchant, body):
    body = body if isinstance(body, dict) else {}
    replica_id = body.get("replicaId")
    if not isinstance(replica_id, str) or not replica_id:
        raise ApiError(400, "VALIDATION_ERROR", "replicaId is required")
    with store.lock:
        sim = _sim_state(store, merchant["id"])["replication"]
        return sim.set_partition(replica_id,
                                 body.get("partitioned", True))


def consensus_state(store, merchant):
    with store.lock:
        return _sim_state(store, merchant["id"])["consensus"].state()


def consensus_configure(store, merchant, body):
    body = body if isinstance(body, dict) else {}
    nodes = _int_field(body, "nodes", 5, 1, MAX_NODES)
    seed = _int_field(body, "seed", 42, 0, 10 ** 9)
    mode = body.get("mode", "CP")
    with store.lock:
        sim = _sim_state(store, merchant["id"])["consensus"]
        sim.configure(nodes, seed, mode)
        return sim.state()


def consensus_tick(store, merchant, body):
    ticks = _int_field(body if isinstance(body, dict) else {},
                       "ticks", 1, 1, MAX_TICKS_PER_CALL)
    with store.lock:
        sim = _sim_state(store, merchant["id"])["consensus"]
        before = sim.stats["leadersElected"]
        state = sim.advance(ticks)
        if sim.stats["leadersElected"] > before:
            _evidence(store, merchant, "leader_elected",
                      f"term-{max(n['term'] for n in sim.nodes)}")
            if state["partitioned"]:
                _evidence(store, merchant,
                          "leader_elected_during_partition",
                          f"tick-{sim.tick}")
        return state


def consensus_write(store, merchant, body):
    body = body if isinstance(body, dict) else {}
    value = _value_field(body)
    node_id = body.get("nodeId")
    if node_id is not None and not isinstance(node_id, str):
        raise ApiError(400, "VALIDATION_ERROR", "nodeId must be a string")
    with store.lock:
        sim = _sim_state(store, merchant["id"])["consensus"]
        result = sim.write(value, node_id)
        if result["committed"]:
            _evidence(store, merchant, "quorum_write_committed", value)
        elif result.get("divergent"):
            _evidence(store, merchant, "ap_divergent_write", value)
        else:
            _evidence(store, merchant, "cp_write_rejected_no_quorum",
                      value)
        result["state"] = sim.state()
        return result


def consensus_partition(store, merchant, body):
    body = body if isinstance(body, dict) else {}
    with store.lock:
        sim = _sim_state(store, merchant["id"])["consensus"]
        if body.get("heal") is True:
            before = sim.stats["conflictsOnHeal"]
            state = sim.heal()
            if sim.stats["conflictsOnHeal"] > before:
                _evidence(store, merchant, "ap_conflict_reconciled",
                          f"tick-{sim.tick}")
            return state
        groups = body.get("groups")
        if groups is None and isinstance(body.get("minoritySize"), int) \
                and not isinstance(body.get("minoritySize"), bool):
            size = body["minoritySize"]
            ids = [n["id"] for n in sim.nodes]
            if not 1 <= size < len(ids):
                raise ApiError(400, "VALIDATION_ERROR",
                               "minoritySize must leave both sides "
                               "non-empty")
            groups = [ids[:size], ids[size:]]
        return sim.set_partition(groups)


def consensus_node(store, merchant, body):
    body = body if isinstance(body, dict) else {}
    node_id = body.get("nodeId")
    if not isinstance(node_id, str) or not node_id:
        raise ApiError(400, "VALIDATION_ERROR", "nodeId is required")
    with store.lock:
        sim = _sim_state(store, merchant["id"])["consensus"]
        return sim.set_node_alive(node_id, body.get("alive", True))


def reset_simulators(store, merchant):
    with store.lock:
        sims = _sim_state(store, merchant["id"])
        sims["replication"].configure(3, 2, 42)
        sims["consensus"].configure(5, 42, "CP")
        return {"replication": sims["replication"].state(),
                "consensus": sims["consensus"].state(),
                "simulated": True,
                "note": "Simulator whiteboards wiped. Earned XP and "
                        "recorded evidence are untouched."}
