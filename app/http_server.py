"""HTTP layer: routing, JSON errors, correlation ids. Stdlib http.server only."""
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import (academy, chaos, events, experiments, ledger,
               mentor, reconciliation)
from .dashboard import HTML
from .errors import ApiError
from .merchant import authenticate, register_merchant
from .payment import create_payment, get_payment, resolve_payment
from .provider import BEHAVIOURS, find_provider
from .store import Store
from .util import new_id


def make_handler(store):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        # -- plumbing -----------------------------------------------------
        def _send(self, status, body, content_type="application/json", extra=None):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Correlation-Id", self.correlation_id)
            self.send_header("X-Request-Id", self.correlation_id)
            for key, value in (extra or {}).items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(data)

        def _body(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise ApiError(400, "VALIDATION_ERROR", "Invalid Content-Length")
            if length < 0 or length > 1_000_000:
                raise ApiError(413, "PAYLOAD_TOO_LARGE",
                               "Request body exceeds the 1 MB limit")
            if not length:
                return {}
            try:
                return json.loads(self.rfile.read(length))
            except (ValueError, UnicodeDecodeError):
                raise ApiError(400, "VALIDATION_ERROR", "Request body must be valid JSON")

        def _auth(self):
            return authenticate(store, self.headers.get("Authorization"))

        # -- routing ------------------------------------------------------
        def _dispatch(self, method):
            self.correlation_id = self.headers.get("X-Correlation-Id") or new_id()
            parsed = urlparse(self.path)
            path, query = parsed.path.rstrip("/") or "/", parse_qs(parsed.query)
            try:
                self._route(method, path, query)
            except ApiError as exc:
                self._send(exc.status, {"error": {"code": exc.code, "message": exc.message,
                                                  "details": exc.details},
                                        "correlationId": self.correlation_id})
            except BrokenPipeError:
                pass
            except Exception:  # never leak internals/secrets in error responses
                self._send(500, {"error": {"code": "INTERNAL_ERROR",
                                           "message": "Internal server error"},
                                 "correlationId": self.correlation_id})

        def _route(self, method, path, query):
            if method == "GET" and path == "/":
                return self._send(200, HTML.encode(), "text/html; charset=utf-8")
            if method == "GET" and path in ("/health", "/api/v1/health"):
                return self._send(200, {"status": "UP", "service": "payflow-lab"})
            if method == "POST" and path == "/api/v1/merchants":
                return self._send(201, register_merchant(store, self._body().get("name")))

            merchant = self._auth()  # everything below requires a merchant API key

            if method == "POST" and path == "/api/v1/payments":
                payment, replayed = create_payment(
                    store, merchant, self._body(), self.headers.get("Idempotency-Key"),
                    correlation_id=self.correlation_id)
                extra = {"Idempotent-Replay": "true"} if replayed else {}
                return self._send(200 if replayed else 201, payment, extra=extra)
            if method == "GET" and path == "/api/v1/payments":
                items = store.list_payments(
                    merchant["id"], query.get("status", [None])[0])
                return self._send(200, {"payments": items, "count": len(items)})

            match = re.fullmatch(r"/api/v1/payments/([^/]+)(?:/(attempts|history|resolve))?", path)
            if match:
                payment_id, sub = match.groups()
                if method == "GET" and sub is None:
                    return self._send(200, get_payment(store, merchant, payment_id))
                if method == "GET" and sub in ("attempts", "history"):
                    get_payment(store, merchant, payment_id)  # ownership check
                    rows = (store.attempts_for(payment_id) if sub == "attempts"
                            else store.history_for(payment_id))
                    return self._send(200, {sub: rows, "count": len(rows)})
                if method == "POST" and sub == "resolve":
                    return self._send(200, resolve_payment(store, merchant, payment_id, self._body()))

            if method == "GET" and path == "/api/v1/providers":
                providers = sorted(store.providers.values(), key=lambda p: p.priority)
                return self._send(200, {"providers": [p.to_dict() for p in providers]})
            match = re.fullmatch(r"/api/v1/providers/([^/]+)", path)
            if method == "PATCH" and match:
                return self._send(200, self._patch_provider(match.group(1)))

            if method == "POST" and path == "/api/v1/chaos/faults":
                return self._send(201, chaos.inject_fault(store, self._body()))
            if method == "GET" and path == "/api/v1/chaos/faults":
                return self._send(200, {"faults": store.faults})
            if method in ("POST", "DELETE") and path in ("/api/v1/chaos/reset", "/api/v1/chaos/faults"):
                self._body()
                return self._send(200, chaos.reset_faults(store))

            if method == "GET" and path == "/api/v1/courses":
                return self._send(200, academy.list_courses(store, merchant))
            match = re.fullmatch(r"/api/v1/courses/([^/]+)", path)
            if method == "GET" and match:
                return self._send(200, academy.get_course(
                    store, merchant, match.group(1)))
            match = re.fullmatch(r"/api/v1/lessons/([^/]+)", path)
            if method == "GET" and match:
                return self._send(200, academy.get_lesson(match.group(1)))
            if method == "GET" and path == "/api/v1/missions":
                return self._send(200, academy.list_missions(store, merchant))
            if method in ("GET", "POST") and path == "/api/v1/missions/progress":
                if method == "POST":
                    self._body()  # payload ignored: XP is proved, not claimed
                return self._send(200, academy.progress(store, merchant))
            match = re.fullmatch(r"/api/v1/missions/([^/]+)/(start|submit)", path)
            if method == "POST" and match:
                self._body()  # payload ignored by design (see academy.py)
                fn = (academy.start_mission if match.group(2) == "start"
                      else academy.submit_mission)
                return self._send(200, fn(store, merchant, match.group(1)))
            if method == "GET" and path == "/api/v1/users/me/progress":
                return self._send(200, academy.player_progress(store, merchant))
            if method == "GET" and path == "/api/v1/users/me/achievements":
                return self._send(200, academy.list_achievements(store, merchant))
            if method == "GET" and path == "/api/v1/users/me/xp":
                return self._send(200, academy.xp_history(store, merchant))
            if method == "GET" and path == "/api/v1/leaderboard":
                raw_limit = query.get("limit", [None])[0]
                if raw_limit is None:
                    limit = 20
                else:
                    try:
                        limit = int(raw_limit)
                    except ValueError:
                        raise ApiError(400, "VALIDATION_ERROR",
                                       "limit must be an integer")
                    if str(limit) != raw_limit.strip():
                        raise ApiError(400, "VALIDATION_ERROR",
                                       "limit must be an integer")
                return self._send(200, academy.leaderboard(store, limit))
            if method == "GET" and path == "/api/v1/architecture":
                return self._send(200, academy.architecture(store, merchant))

            if method == "GET" and path == "/api/v1/ledger/accounts":
                accounts = ledger.list_accounts(store, merchant)
                return self._send(200, {"accounts": accounts, "count": len(accounts)})
            if method == "GET" and path == "/api/v1/ledger/transactions":
                txns = ledger.list_transactions(store, merchant)
                return self._send(200, {"transactions": txns, "count": len(txns),
                                        "trialBalance": ledger.trial_balance(store, merchant)})
            if method == "GET" and path == "/api/v1/ledger/balance":
                return self._send(200, ledger.balance(store, merchant))

            if method == "GET" and path == "/api/v1/events":
                items = events.list_events(
                    store, merchant, query.get("type", [None])[0],
                    query.get("status", [None])[0])
                return self._send(200, {"events": items, "count": len(items)})
            if method == "POST" and path == "/api/v1/events/dispatch":
                self._body()
                return self._send(200, events.dispatch(store))
            if method == "POST" and path == "/api/v1/events/redeliver":
                body = self._body()
                result = events.redeliver(store, merchant, body.get("consumer"),
                                          body.get("eventId"))
                if not result:
                    raise ApiError(404, "NOT_FOUND", "Event or consumer not found")
                return self._send(200, result)
            if method == "GET" and path == "/api/v1/events/consumers":
                return self._send(200, events.consumers_status(store, merchant))
            if method == "GET" and path == "/api/v1/events/dlq":
                items = events.list_dlq(store, merchant)
                return self._send(200, {"deadLetters": items, "count": len(items)})
            if method == "GET" and path == "/api/v1/cache/stats":
                return self._send(200, store.cache.stats())

            if method == "POST" and path == "/api/v1/experiments":
                return self._send(201, experiments.create_experiment(
                    store, merchant, self._body()))
            if method == "GET" and path == "/api/v1/experiments":
                items = experiments.list_experiments(store, merchant)
                return self._send(200, {"experiments": items, "count": len(items)})
            match = re.fullmatch(
                r"/api/v1/experiments/([^/]+)"
                r"(?:/(start|pause|resume|stop|reset|replay|faults|traffic|events|metrics))?",
                path)
            if match:
                experiment_id, sub = match.groups()
                if method == "GET" and sub is None:
                    return self._send(200, experiments.get_experiment(
                        store, merchant, experiment_id))
                if method == "GET" and sub == "events":
                    items = experiments.list_experiment_events(
                        store, merchant, experiment_id)
                    return self._send(200, {"events": items, "count": len(items)})
                if method == "GET" and sub == "metrics":
                    return self._send(200, experiments.metrics(
                        store, merchant, experiment_id))
                if method == "POST" and sub == "start":
                    return self._send(200, experiments.start_experiment(
                        store, merchant, experiment_id, self._body()))
                if method == "POST" and sub == "pause":
                    self._body()
                    return self._send(200, experiments.pause_experiment(
                        store, merchant, experiment_id))
                if method == "POST" and sub == "resume":
                    self._body()
                    return self._send(200, experiments.resume_experiment(
                        store, merchant, experiment_id))
                if method == "POST" and sub == "stop":
                    self._body()
                    return self._send(200, experiments.stop_experiment(
                        store, merchant, experiment_id))
                if method == "POST" and sub == "reset":
                    self._body()
                    return self._send(200, experiments.reset_experiment(
                        store, merchant, experiment_id))
                if method == "POST" and sub == "replay":
                    self._body()
                    return self._send(200, experiments.replay_experiment(
                        store, merchant, experiment_id))
                if method == "POST" and sub == "faults":
                    return self._send(201, experiments.inject_fault(
                        store, merchant, experiment_id, self._body()))
                if method == "POST" and sub == "traffic":
                    return self._send(200, experiments.generate_traffic(
                        store, merchant, experiment_id, self._body()))

            if method == "GET" and path == "/api/v1/reconciliation/provider-report":
                raw = query.get("discrepancies", [""])[0]
                injections = [d for d in raw.split(",") if d]
                return self._send(200, reconciliation.provider_report(
                    store, merchant,
                    query.get("provider", ["MOCK_PROVIDER_A"])[0],
                    injections))
            if method == "POST" and path == "/api/v1/reconciliation/imports":
                imported, replayed = reconciliation.import_report(
                    store, merchant, self._body())
                return self._send(200 if replayed else 201, imported)
            if method == "GET" and path == "/api/v1/reconciliation/imports":
                items = reconciliation.list_imports(store, merchant)
                return self._send(200, {"imports": items,
                                        "count": len(items)})
            if method == "POST" and path == "/api/v1/reconciliation/runs":
                run, replayed = reconciliation.create_run(
                    store, merchant, self._body())
                return self._send(200 if replayed else 201, run)
            if method == "GET" and path == "/api/v1/reconciliation/runs":
                items = reconciliation.list_runs(store, merchant)
                return self._send(200, {"runs": items, "count": len(items)})
            match = re.fullmatch(
                r"/api/v1/reconciliation/runs/([^/]+)"
                r"(?:/(discrepancies|apply-resolutions))?", path)
            if match:
                run_id, sub = match.groups()
                if method == "GET" and sub is None:
                    return self._send(200, reconciliation.get_run(
                        store, merchant, run_id))
                if method == "GET" and sub == "discrepancies":
                    items = reconciliation.list_discrepancies(
                        store, merchant, run_id)
                    return self._send(200, {"discrepancies": items,
                                            "count": len(items)})
                if method == "POST" and sub == "apply-resolutions":
                    self._body()
                    return self._send(200, reconciliation.apply_resolutions(
                        store, merchant, run_id))

            if method == "POST" and path == "/api/v1/settlements":
                settlement, replayed = reconciliation.create_settlement(
                    store, merchant, self._body(),
                    self.headers.get("Idempotency-Key"))
                extra = {"Idempotent-Replay": "true"} if replayed else {}
                return self._send(200 if replayed else 201, settlement,
                                  extra=extra)
            if method == "GET" and path == "/api/v1/settlements":
                items = reconciliation.list_settlements(store, merchant)
                return self._send(200, {"settlements": items,
                                        "count": len(items)})

            match = re.fullmatch(
                r"/api/v1/copilot/(explain|hint|analyze-incident|"
                r"evaluate-design|ask)", path)
            if method == "POST" and match:
                handler = {"explain": mentor.explain,
                           "hint": mentor.hint,
                           "analyze-incident": mentor.analyze_incident,
                           "evaluate-design": mentor.evaluate_design,
                           "ask": mentor.ask}[match.group(1)]
                return self._send(200, handler(store, merchant,
                                               self._body()))

            raise ApiError(404, "NOT_FOUND", f"No route for {method} {path}")

        def _patch_provider(self, code_or_id):
            body = self._body()
            with store.lock:
                provider = find_provider(store.providers, code_or_id)
                if not provider:
                    raise ApiError(404, "NOT_FOUND", "Provider not found")
                if "enabled" in body:
                    if not isinstance(body["enabled"], bool):
                        raise ApiError(400, "VALIDATION_ERROR", "enabled must be a boolean")
                    provider.enabled = body["enabled"]
                behaviour = body.get("behaviour", body.get("behavior"))
                if behaviour is not None:
                    if behaviour not in BEHAVIOURS:
                        raise ApiError(400, "VALIDATION_ERROR",
                                       f"behaviour must be one of {BEHAVIOURS}")
                    provider.behaviour = behaviour
                # Field-specific caps: an absurd timeout/latency would
                # otherwise let one request sleep for minutes (DoS).
                int_fields = (("latency_ms", "latency_ms", 0, 10000),
                              ("latencyMs", "latency_ms", 0, 10000),
                              ("timeout_ms", "timeout_ms", 1, 10000),
                              ("timeoutMs", "timeout_ms", 1, 10000),
                              ("retry_max_attempts", "retry_max_attempts", 1, 10),
                              ("retryMaxAttempts", "retry_max_attempts", 1, 10),
                              ("retry_backoff_ms", "retry_backoff_ms", 0, 5000),
                              ("retryBackoffMs", "retry_backoff_ms", 0, 5000),
                              ("transient_failures", "transient_failures", 0, 1000),
                              ("transientFailures", "transient_failures", 0, 1000),
                              ("breaker_failure_threshold", "breaker_failure_threshold", 1, 1000),
                              ("breakerFailureThreshold", "breaker_failure_threshold", 1, 1000),
                              ("breaker_reset_timeout_ms", "breaker_reset_timeout_ms", 0, 600000),
                              ("breakerResetTimeoutMs", "breaker_reset_timeout_ms", 0, 600000))
                for field, attr, minimum, maximum in int_fields:
                    if field in body:
                        value = body[field]
                        if not isinstance(value, int) or isinstance(value, bool) \
                                or value < minimum or value > maximum:
                            raise ApiError(400, "VALIDATION_ERROR",
                                           f"{field} must be an integer between "
                                           f"{minimum} and {maximum}")
                        setattr(provider, attr, value)
                if body.get("resetBreaker") is True:
                    provider.reset_breaker()
                store.save_provider(provider)
                return provider.to_dict()

        do_GET = lambda self: self._dispatch("GET")
        do_POST = lambda self: self._dispatch("POST")
        do_PATCH = lambda self: self._dispatch("PATCH")
        do_DELETE = lambda self: self._dispatch("DELETE")

    return Handler


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    # Default backlog (5) resets connections under the 50-concurrent-
    # duplicate-requests idempotency test; accept a realistic burst.
    request_queue_size = 128


def serve(host="127.0.0.1", port=8000, store=None, db_path=None):
    server = _Server((host, port),
                                 make_handler(store or Store(db_path)))
    print(f"PayFlow Lab listening on http://{host}:{server.server_address[1]}")
    return server
