# Runbook: Payments stuck in UNKNOWN

**Signals:** `GET /api/v1/payments?status=UNKNOWN` non-empty;
metrics `unknownPayments` > 0. The provider may have taken the
money; the response was lost. This is the most dangerous state in
payments and the reason this lab exists.

**Diagnose:**
1. Attempts for the payment: exactly one `TIMEOUT` attempt is
   expected — proof it was not retried.
2. Provider state: latency fault? outage after acceptance?
3. Reconciliation is the evidence path: generate/import the
   provider report and run reconciliation; UNKNOWN payments get a
   *proposed* resolution from provider evidence.

**Act:**
- Resolve from evidence: `POST /api/v1/payments/{id}/resolve` with
  the investigated outcome, or apply reconciliation proposals
  (`POST /api/v1/reconciliation/runs/{id}/apply-resolutions`) —
  exactly once either way; the ledger posts in the same transaction.
- Age UNKNOWN payments: anything older than your investigation SLA
  escalates to a human with the provider reference.

**Never:** retry an UNKNOWN payment through another provider, mark
it FAILED to tidy the dashboard, or refund blind. Each risks
charging the customer twice or refunding money never taken.
