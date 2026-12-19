# Security policy

## Scope
PayFlow Lab is an educational simulator with mock providers. It
handles no real money and is not PCI-scoped. Do not use it in
production or expose it to the internet without TLS and a reverse
proxy in front of it.

## Standing secrets rule
- API keys are returned exactly once (merchant registration); only
  SHA-256 hashes are stored, compared in constant time.
- Keys/hashes never appear in logs, errors, metrics or other API
  responses. Structured request logs use a fixed field list.
- `.env*` (except value-free `.env.example`) and `*.db` are
  gitignored; Docker images bake in no secrets; CI scans for
  secret-shaped strings.

## Hardening in place (Release 7)
Security headers + CSP on every response, `Cache-Control: no-store`
on API responses, per-merchant and per-IP rate limiting
(429 + Retry-After), bounded bodies/headers, chunked-encoding
refusal, sanitised correlation ids, method-tampering 405s, no CORS
(same-origin dashboard by design), parameterised SQL everywhere,
dashboard rendering escapes user-controlled strings.

## Reporting a vulnerability
Please open a private report to the repository owner rather than a
public issue, with reproduction steps and impact. Do not include
real API keys or database files in reports. Educational findings
(e.g. a new way to farm XP without proof) are especially welcome —
XP integrity is a core invariant of the game.
