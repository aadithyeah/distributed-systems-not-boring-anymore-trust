# Contributing

Thanks for helping make distributed systems not boring.

## Ground rules (non-negotiable)
1. **No secrets, ever.** Never commit API keys, tokens, `.env.local`
   or database files. Only the value-free `.env.example` may be
   committed. Code must never log or return secrets (keys are shown
   once at registration; only hashes are stored). CI runs a
   secret-pattern scan; run it locally before pushing:
   `grep -RInE 'pf_live_[A-Za-z0-9_-]{16,}|sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{16,}' --exclude-dir=.git .`
2. **XP is proved, never claimed.** Mission completion is evaluated
   from stored backend state only; client payloads are ignored.
3. **`UNKNOWN` ≠ `FAILED`.** Never add a code path that blindly
   retries an ambiguous payment through another provider.
4. **Simulated means labelled.** Kafka/Redis/Raft stand-ins must say
   so in API responses, UI and docs. Never claim real infrastructure.
5. **Zero dependencies.** Python standard library only; dashboard is
   inline HTML/CSS/JS/canvas with no external assets.

## Workflow
- Run the full suite before and after: `python3 -m unittest discover -s tests -v`
- New behaviour needs tests, including edge cases (bounds,
  concurrency, isolation, malformed input) — see `tests/test_phase7.py`
  for the bar.
- New missions need: catalog entry, backend-verified condition,
  world encounter + story quest, curriculum-map row (tests enforce).
- Decisions get an ADR in `docs/adr/` (next number, honest
  limitations section).
- Keep the Starry Night theme and `prefers-reduced-motion` support.

## Reporting bugs
Include: what you did (quest/API calls), expected vs actual,
correlation id from the response header, and whether it reproduces
from a fresh database (`PAYFLOW_DB_PATH=/tmp/fresh.db python3 -m app`).
Never paste a real API key into an issue.
