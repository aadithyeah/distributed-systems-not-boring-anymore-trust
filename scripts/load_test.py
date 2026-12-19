#!/usr/bin/env python3
"""Load test for the PayFlow Lab. Stdlib only, bounded by default.

Usage:
    python3 -m app &                       # server on :8000
    python3 scripts/load_test.py           # 200 payments, 20 workers
    python3 scripts/load_test.py --payments 500 --concurrency 50 \
        --duplicate-storm 50

What it measures:
- Payment creation latency p50/p95/p99 + error rate under concurrency
  (unique idempotency keys: real distinct payments).
- Idempotency storm: N concurrent copies of ONE request must produce
  exactly one payment (replayCount N-1) — correctness under load,
  not just speed.
- Ledger trial balance must still balance afterwards.

Safety: refuses non-localhost targets unless --allow-remote is given
(never load-test someone else's system by accident). Counts are
capped so a typo cannot launch a denial-of-service against your own
lab. The merchant API key is used in memory only and never printed.
"""
import argparse
import json
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

MAX_PAYMENTS = 5000
MAX_CONCURRENCY = 100
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def call(base, method, path, body=None, api_key=None, extra=None):
    req = urllib.request.Request(base + path, method=method)
    req.add_header("Content-Type", "application/json")
    if api_key:
        req.add_header("Authorization", "Bearer " + api_key)
    for key, value in (extra or {}).items():
        req.add_header(key, value)
    data = json.dumps(body).encode() if body is not None else None
    started = time.monotonic()
    try:
        # Never follow redirects: a local target bouncing the load
        # test to a remote host would defeat the guard above.
        opener = urllib.request.build_opener(_NoRedirect)
        with opener.open(req, data=data, timeout=30) as resp:
            payload = json.loads(resp.read() or b"{}")
            return resp.status, payload, (time.monotonic() - started) * 1000
    except urllib.error.HTTPError as exc:
        payload = json.loads(exc.read() or b"{}")
        return exc.code, payload, (time.monotonic() - started) * 1000


def percentile(values, pct):
    if not values:
        return None
    ordered = sorted(values)
    rank = max(0, min(len(ordered) - 1,
                      int(round(pct / 100 * len(ordered) + 0.5)) - 1))
    return round(ordered[rank], 2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--payments", type=int, default=200)
    parser.add_argument("--concurrency", type=int, default=20)
    parser.add_argument("--duplicate-storm", type=int, default=50,
                        help="concurrent copies of one idempotent "
                             "request (0 disables)")
    parser.add_argument("--allow-remote", action="store_true",
                        help="permit a non-localhost --base (only "
                             "for systems you own and may load-test)")
    args = parser.parse_args()

    parsed_base = urlparse(args.base)
    host = parsed_base.hostname
    if parsed_base.scheme not in ("http", "https"):
        print(f"Refusing non-http(s) base {args.base!r}.",
              file=sys.stderr)
        return 2
    if host not in LOCAL_HOSTS and not args.allow_remote:
        print(f"Refusing to load-test non-localhost host {host!r}. "
              "Pass --allow-remote only for systems you own.",
              file=sys.stderr)
        return 2
    if not 1 <= args.payments <= MAX_PAYMENTS:
        print(f"--payments must be 1..{MAX_PAYMENTS}", file=sys.stderr)
        return 2
    if not 1 <= args.concurrency <= MAX_CONCURRENCY:
        print(f"--concurrency must be 1..{MAX_CONCURRENCY}",
              file=sys.stderr)
        return 2
    if not 0 <= args.duplicate_storm <= MAX_PAYMENTS:
        print(f"--duplicate-storm must be 0..{MAX_PAYMENTS}",
              file=sys.stderr)
        return 2

    status, merchant, _ = call(args.base, "POST", "/api/v1/merchants",
                               {"name": "Load Test Merchant"})
    if status != 201:
        print(f"Merchant registration failed: {status} {merchant}",
              file=sys.stderr)
        return 1
    api_key = merchant["apiKey"]  # in memory only, never printed

    latencies, errors, statuses = [], [], {}
    lock = threading.Lock()

    def pay(i):
        status, body, ms = call(
            args.base, "POST", "/api/v1/payments",
            {"amount": 1000 + i, "currency": "INR",
             "merchantReference": f"load-{i}",
             "description": "load test"},
            api_key, {"Idempotency-Key": str(uuid.uuid4())})
        with lock:
            latencies.append(ms)
            statuses[status] = statuses.get(status, 0) + 1
            if status >= 400:
                errors.append((status, body.get("error", {}).get("code")))

    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        list(pool.map(pay, range(args.payments)))
    elapsed = time.monotonic() - started

    report = {
        "payments": args.payments,
        "concurrency": args.concurrency,
        "elapsedSeconds": round(elapsed, 3),
        "throughputPerSecond": round(args.payments / elapsed, 1),
        "latencyMs": {"p50": percentile(latencies, 50),
                      "p95": percentile(latencies, 95),
                      "p99": percentile(latencies, 99),
                      "mean": round(statistics.mean(latencies), 2)},
        "statuses": statuses,
        "errorRate": round(len(errors) / max(1, args.payments), 4),
    }

    ok = not errors
    if args.duplicate_storm:
        key = str(uuid.uuid4())
        results = []
        def duplicate(_):
            status, body, _ms = call(
                args.base, "POST", "/api/v1/payments",
                {"amount": 4999, "currency": "INR",
                 "merchantReference": "storm", "description": "storm"},
                api_key, {"Idempotency-Key": key})
            with lock:
                results.append((status, body.get("id"),
                                body.get("replayCount")))
        with ThreadPoolExecutor(
                max_workers=min(args.concurrency,
                                args.duplicate_storm)) as pool:
            list(pool.map(duplicate, range(args.duplicate_storm)))
        payment_ids = {r[1] for r in results}
        report["duplicateStorm"] = {
            "requests": args.duplicate_storm,
            "distinctPayments": len(payment_ids),
            "exactlyOnePayment": len(payment_ids) == 1,
        }
        ok = ok and len(payment_ids) == 1

    status, balance, _ = call(args.base, "GET",
                              "/api/v1/ledger/balance", api_key=api_key)
    trial = balance.get("trialBalance", [])
    report["trialBalanceBalanced"] = bool(trial) and all(
        t["balanced"] for t in trial)
    ok = ok and report["trialBalanceBalanced"]

    print(json.dumps(report, indent=2))
    print("LOAD TEST:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
