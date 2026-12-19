# Runbook: Provider outage / circuit breaker open

**Signals:** payments succeeding via `MOCK_PROVIDER_B` with
`fallbackUsed: true`; `GET /api/v1/providers` shows Provider A
`outage: true` or breaker `OPEN`; metrics gauges show the same.

**Diagnose:**
1. `GET /api/v1/providers` — outage vs breaker vs behaviour.
2. `GET /api/v1/payments?status=FAILED` — declines are definitive;
   a spike of declines trips the breaker by design.
3. `POST /api/v1/copilot/analyze-incident` — state-grounded summary.

**Act:**
- Let fallback carry traffic; that is what it is for.
- If a chaos fault caused it: `DELETE /api/v1/chaos/faults` (or stop
  the experiment — cleanup restores the baseline).
- Breaker recovery is automatic: after
  `breakerResetTimeoutMs` it half-opens and one trial request tests
  the provider. Watch it close; do not force traffic at a dead
  provider.

**Never:** disable the breaker to "see if it works now" under load —
that converts fast fallback into slow timeouts and UNKNOWN payments.
