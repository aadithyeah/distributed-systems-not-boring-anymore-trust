# Runbooks

Operational playbooks for the PayFlow Lab. Each runbook follows the
same shape: **signals** (what you observe), **diagnose** (which
endpoint proves it), **act** (the safe move), **never** (the tempting
wrong move). The golden rule of this system: `UNKNOWN` is not
`FAILED` — never blindly retry an ambiguous payment.

| Incident | Runbook |
|---|---|
| Provider outage / breaker open | [provider-outage.md](provider-outage.md) |
| Consumer lag / DLQ backlog | [dlq-backlog.md](dlq-backlog.md) |
| Payments stuck in UNKNOWN | [unknown-stuck.md](unknown-stuck.md) |
| Database backup & restore | [db-backup-restore.md](db-backup-restore.md) |

First signals for any incident: `GET /ready` (process + DB),
`GET /api/v1/metrics` (UNKNOWN count, lag, DLQ, breaker states),
`GET /api/v1/copilot/analyze-incident` (the Night Mentor reads the
same stored state and names the next step).
