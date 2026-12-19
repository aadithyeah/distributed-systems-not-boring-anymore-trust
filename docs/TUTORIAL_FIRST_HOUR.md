# Your first hour in the PayFlow Lab

No installs: Python 3.10+ and this repo. You will break a payment
system on purpose and learn why each protection exists.

## Minute 0–5: Run it, enter the world
```bash
python3 -m app            # http://127.0.0.1:8000
# or: docker compose up --build
```
Open the dashboard, click **Enter the World**, register a merchant
(your API key is shown once — the server stores only its hash), and
walk Raja Raja Chozhan around Periya Koil. Press **F** any time a
word looks like jargon; every term gets an ELI5, a real example and
a temple analogy.

## Minute 5–15: First payment + the retry that must not double-charge
Do the **First Light** quest, then **Token Shrine** (idempotent
replay): send the same payment twice with one idempotency key and
watch exactly one charge exist. Lesson: networks drop responses;
retries are inevitable; idempotency makes them safe.

## Minute 15–25: Kill a provider, then make one lie slowly
**Provider Fallback**: knock out Provider A, watch B carry traffic.
Then **Mist Shrine** (UNKNOWN): make A slower than the timeout. The
payment lands in `UNKNOWN` with exactly one attempt — not retried,
not failed. Resolve it from evidence. This is the central rule of
payments: ambiguity is a state, not an error.

## Minute 25–35: Money truth — ledger, reconciliation, payout
**Ledger Keeper**: settle a payment, read the trial balance
(debit = credit, per currency). **Reconciliation Detective**:
corrupt a provider report, find the mismatch. **First Payout**:
settle part of your payable exactly once.

## Minute 35–45: Events, lag and the dead-letter shrine
Dispatch the outbox, redeliver an event (absorbed), poison a
consumer into the DLQ, drain lag to zero. At-least-once delivery +
idempotent consumers = exactly-once effects.

## Minute 45–55: Chaos Arena + the beach council
Run 🔥 Provider Meltdown as a seeded experiment and replay it —
same seed, same disaster, same outcome. Then walk to the beach:
🚣 **Replica Boats** (stale reads, read-your-writes), 🗼
**Lighthouse Council** (leader election, quorum), 🌊 **Broken
Bridge** (CAP: CP refuses, AP diverges, heal reconciles).

## Minute 55–60: Ask the mentor, check your rank
`POST /api/v1/copilot/analyze-incident` (or the Night Mentor in the
plaza) reads your actual system state. Check XP/rank, then pick
your next quest from the minimap — gold markers are available,
grey are locked behind prerequisites.

**Where next:** [CURRICULUM_MAP.md](CURRICULUM_MAP.md) maps every
concept to its place in the world; the ADRs in [adr/](adr/) explain
why the system is built the way it is; runbooks in
[runbooks/](runbooks/) teach the operational moves.
