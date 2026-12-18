# ADR 0006 — Reconciliation, settlement, and a rule-based mentor

Status: accepted (Release 6)

## Context

The PRD's Release 6 pairs advanced financial workflows (double-entry
ledger, reconciliation, settlement) with an AI copilot (FastAPI + LLM).
The ledger landed in Phase 2. Two constraints shape this release:
UNKNOWN payments must be resolved from evidence, never guessed; and
there is no AI API key available, so an LLM copilot cannot be built
honestly — a fake "AI" that invents operational facts would violate
the PRD's own copilot guardrail ("AI does not determine whether a
payment succeeded… or invent operational facts").

## Decisions

1. **Reconciliation as evidence, not automation.** Provider settlement
   reports are imported (bounded, validated, hash-idempotent) and
   matched row-by-row against internal payments and ledger postings.
   Every disagreement is a persisted discrepancy (matched / duplicate /
   missing_internally / missing_at_provider / amount, currency, status
   and provider mismatches / ledger gaps). An UNKNOWN payment whose
   provider row says SUCCEEDED/FAILED gets a *proposed* resolution.
   Nothing auto-resolves: `apply-resolutions` is an explicit act that
   goes through the existing resolve path (state machine, history,
   outbox, ledger) exactly once, in one transaction with the
   discrepancy bookkeeping. Re-running against unchanged internal
   state returns the same run (state fingerprint); after a resolution
   the fingerprint changes and a fresh run is legitimate.
2. **Mock provider truth is declared.** The generated report derives
   from stored payments; for UNKNOWN (timed-out) payments the provider
   reports SUCCEEDED — "processed, response lost" — which is precisely
   the ambiguity reconciliation exists to settle. Discrepancy injection
   (missing/amount/status/duplicate/unknown-reference) is explicit and
   reported in the response, never silent.
3. **Settlement is a ledger transaction, not a balance edit.** Payout
   posts DEBIT `merchant_payable` / CREDIT `settlement_clearing`
   (migration 6 makes `ledger_transactions.payment_id` nullable and
   adds `UNIQUE(settlement_id)`). The derived payable balance is
   checked inside the same transaction that posts, under the store
   lock, exactly once per idempotency key — concurrent settlements
   cannot overdraw, partial payouts are allowed, and the trial
   balance stays balanced. No stored balance column, as ever.
4. **Rule-based mentor instead of an LLM.** Deterministic knowledge
   base (18 concepts tied to PayFlow mechanics), keyword matching,
   honest "I don't know" outside its topics, escalating Socratic /
   direct hints (level persisted per merchant/mission), incident
   analysis and design review whose every factual claim is read from
   stored state at answer time. Prompt-injection requests (reveal
   keys, award XP, modify/delete state) are refused by rule. Its only
   write is hint-level bookkeeping; payments, ledger and XP are
   read-only to it, proven by test.
5. **Academy grows by proof.** Two missions (reconciliation detective,
   first payout) and two achievements verify from persisted
   discrepancies/settlements/evidence, following ADR 0005's
   proved-not-claimed rule.

## Consequences

- UNKNOWN resolution now has a production-shaped path: provider
  report → discrepancy → proposal → explicit apply → ledger. The
  manual resolve endpoint remains for investigation outcomes.
- Settlement completes the money loop locally: charge → settle to
  payable → reconcile → pay out, all balanced and auditable.
- The mentor is genuinely useful for learning and incident triage
  offline, and its guardrails (state-grounded facts, no financial
  writes, no secret access) are exactly the contract a future LLM
  copilot must keep. Swapping the knowledge base for retrieval + a
  model later changes the answer engine, not the safety boundary.
- Limitations: reports are JSON uploads / mock-generated (no SFTP/CSV
  provider files, no bank rails); settlement is a ledger payout, not
  money movement; experiment reset remains a lab cleanup that can
  delete settled experiment payments (documented in README).
