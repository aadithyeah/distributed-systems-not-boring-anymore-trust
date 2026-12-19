"""HTTP layer: routing, JSON errors, correlation ids. Stdlib http.server only.

Release 7 hardening: security headers + CSP on every response,
Cache-Control: no-store on API responses (registration returns a key
exactly once — it must never sit in a cache), sanitised correlation
ids (reflected in a header and logs, so never trust them raw),
bounded bodies/headers, chunked-encoding refusal, method-tampering
405s, per-merchant + per-IP rate limiting (429 + Retry-After),
structured secret-free request logging and metrics (app/ops.py).
CORS posture: no CORS headers are emitted — the dashboard is
same-origin by design, and cross-origin browser access to a
bearer-key API is deliberately not offered.
"""
import json
import pathlib
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import (academy, chaos, events, experiments, glossary, ledger,
               mentor, ops, reconciliation, simulators, world)
from .dashboard import HTML
from .errors import ApiError
from .merchant import authenticate, register_merchant
from .payment import create_payment, get_payment, resolve_payment
from .provider import BEHAVIOURS, find_provider
from .store import Store
from .util import new_id

_CORRELATION_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
# Dashboard is one inline page: scripts/styles are inline by design,
# everything else is locked to same-origin. No external assets exist.
_CSP_HTML = ("default-src 'self'; script-src 'self' 'unsafe-inline'; "
             "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
             "connect-src 'self' blob:; media-src 'self' blob:; object-src 'none'; "
             "base-uri 'none'; form-action 'self'; "
             "frame-ancestors 'none'")
_CSP_JSON = "default-src 'none'; frame-ancestors 'none'"
_KNOWN_PATH = re.compile(
    r"^(/|/health|/ready|/static/three\.min\.js|/static/GLTFLoader\.js|/static/models/[a-z0-9-]+\.(glb|txt)|/static/sprites/[a-z-]+\.png|/static/textures/[a-z0-9-]+\.jpg|/static/intro\.mp4|/static/voice/[\w.-]+|/api/v1/(health|ready|metrics|merchants|"
    r"payments.*|providers.*|chaos/.*|courses.*|lessons/.*|missions.*|"
    r"users/me/.*|leaderboard|architecture|ledger/.*|events.*|"
    r"cache/stats|experiments.*|reconciliation/.*|settlements|world|"
    r"glossary.*|copilot/.*|simulators/.*))$")


def _limiter(store, kind, env_name, default):
    """Per-store limiter, cached; tests may pre-seed store attributes
    (store.rate_limit_per_minute / store.registration_limit_per_minute)
    to exercise 429s without waiting a minute."""
    attr = f"_{kind}_limiter"
    limiter = getattr(store, attr, None)
    if limiter is None:
        override = getattr(store, f"{kind}_limit_per_minute", None)
        limit = override if override is not None else ops._env_int(
            env_name, default)
        limiter = ops.RateLimiter(limit)
        setattr(store, attr, limiter)
    return limiter


def _metrics(store):
    metrics = getattr(store, "_metrics", None)
    if metrics is None:
        metrics = store._metrics = ops.Metrics()
    return metrics


_THREE_JS = None


def _three_js():
    global _THREE_JS
    if _THREE_JS is None:
        path = pathlib.Path(__file__).parent / "vendor" / "three.min.js"
        _THREE_JS = path.read_bytes() if path.exists() else b""
    return _THREE_JS or None


_VOICE_CLIPS_B64 = None
_INTRO_B64 = None


def _b64_parts(directory, pattern):
    merged = {}
    for part in sorted(directory.glob(pattern)):
        try:
            merged.update(json.loads(part.read_text()))
        except Exception:
            pass
    return merged


def _b64_named(merged, name):
    if name in merged:
        return merged[name]
    def _chunk_no(k):
        try:
            return int(k.rsplit('#', 1)[1])
        except (IndexError, ValueError):
            return 0
    chunks = [merged[k] for k in sorted(merged, key=_chunk_no)
              if k.startswith(name + '#')]
    return ''.join(chunks) if chunks else None


def _decode_b64(encoded):
    if not encoded:
        return None
    import base64
    try:
        return base64.b64decode(encoded, validate=True)
    except Exception:
        return None


def _voice_clip_b64(name):
    global _VOICE_CLIPS_B64
    if _VOICE_CLIPS_B64 is None:
        voice_dir = pathlib.Path(__file__).parent / "static" / "voice"
        _VOICE_CLIPS_B64 = _b64_parts(voice_dir, "clips*.b64.json")
    return _decode_b64(_VOICE_CLIPS_B64.get(name))



_SPRITES_B64 = None


def _sprite_png_b64(name):
    global _SPRITES_B64
    if _SPRITES_B64 is None:
        sprite_dir = pathlib.Path(__file__).parent / "static" / "sprites"
        _SPRITES_B64 = _b64_parts(sprite_dir, "sprites*.b64.json")
    return _cached_decode("sprite", name, _b64_named(_SPRITES_B64, name))


_TEXTURES_B64 = None


def _texture_jpg_b64(name):
    global _TEXTURES_B64
    if _TEXTURES_B64 is None:
        tex_dir = pathlib.Path(__file__).parent / "static" / "textures"
        _TEXTURES_B64 = _b64_parts(tex_dir, "textures*.b64.json")
    return _cached_decode("texture", name, _b64_named(_TEXTURES_B64, name))


_MODELS_B64 = None


_DECODED_CACHE = {}


def _cached_decode(kind, name, encoded):
    key = (kind, name)
    if key not in _DECODED_CACHE:
        _DECODED_CACHE[key] = _decode_b64(encoded)
    return _DECODED_CACHE[key]


def _model_glb_b64(name):
    global _MODELS_B64
    if _MODELS_B64 is None:
        model_dir = pathlib.Path(__file__).parent / "static" / "models"
        _MODELS_B64 = _b64_parts(model_dir, "models*.b64.json")
    return _cached_decode("model", name, _b64_named(_MODELS_B64, name))


def _intro_mp4():
    """Intro cinematic bytes: app/static/intro.mp4 if present, else
    reassembled from intro-*.b64.json parts so the repo can be pushed
    through UTF-8-only tooling like the voice clips. Part format is
    {'file': 'intro.mp4', 'part': n, 'of': m, 'data': '<b64 chunk>'};
    the legacy {'intro.mp4': '<b64 chunk>'} shape is also accepted."""
    static = pathlib.Path(__file__).parent / "static"
    direct = static / "intro.mp4"
    if direct.exists():
        return direct.read_bytes()
    global _INTRO_B64
    if _INTRO_B64 is None:
        numbered = []
        for part in static.glob("intro-*.b64.json"):
            try:
                data = json.loads(part.read_text())
            except Exception:
                continue
            if not isinstance(data, dict):
                continue
            chunk = data.get("data") or data.get("intro.mp4")
            if isinstance(chunk, str):
                try:
                    order = int(data.get("part"))
                except (TypeError, ValueError):
                    order = len(numbered) + 1
                numbered.append((order, chunk))
        _INTRO_B64 = "".join(chunk for _, chunk in sorted(numbered))
    return _decode_b64(_INTRO_B64)


def make_handler(store):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = 120  # slow-loris guard; large GLB downloads on busy clients

        def log_message(self, *args):
            pass

        # -- plumbing -----------------------------------------------------
        def _send(self, status, body, content_type="application/json", extra=None):
            self._status = status
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Correlation-Id", self.correlation_id)
            self.send_header("X-Request-Id", self.correlation_id)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy",
                             _CSP_HTML if "text/html" in content_type
                             else _CSP_JSON)
            # API responses may contain a once-only API key or account
            # state: never let a cache store them.
            if not extra or "Cache-Control" not in extra:
                self.send_header("Cache-Control", "no-store")
            for key, value in (extra or {}).items():
                self.send_header(key, value)
            self.end_headers()
            if getattr(self, "_head_only", False):
                return
            self.wfile.write(data)

        def _body(self):
            if self.headers.get("Transfer-Encoding"):
                # BaseHTTPRequestHandler does not decode chunked
                # bodies; refusing beats silently ignoring a body
                # (request-smuggling-shaped ambiguity).
                raise ApiError(400, "VALIDATION_ERROR",
                               "Chunked transfer encoding is not "
                               "supported; send Content-Length")
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise ApiError(400, "VALIDATION_ERROR", "Invalid Content-Length")
            if length < 0 or length > 1_000_000:
                raise ApiError(413, "PAYLOAD_TOO_LARGE",
                               "Request body exceeds the 1 MB limit")
            if not length:
                return {}
            raw = self.rfile.read(length)
            # Explicit nesting cap: relying on RecursionError is
            # stack-size dependent (a deeper thread parses 5000-deep
            # JSON happily). Scan outside strings, cap at 100.
            depth = 0
            in_string = escaped = False
            for byte in raw:
                char = chr(byte)
                if in_string:
                    if escaped:
                        escaped = False
                    elif char == "\\":
                        escaped = True
                    elif char == '"':
                        in_string = False
                elif char == '"':
                    in_string = True
                elif char in "[{":
                    depth += 1
                    if depth > 100:
                        raise ApiError(
                            400, "VALIDATION_ERROR",
                            "Request body JSON is nested too deeply")
                elif char in "]}":
                    depth -= 1
            def _no_duplicates(pairs):
                obj = {}
                for key, value in pairs:
                    if key in obj:
                        raise ValueError(f"duplicate key {key!r}")
                    obj[key] = value
                return obj
            try:
                # Strict JSON: NaN/Infinity constants and duplicate
                # keys are rejected (amount smuggling via
                # {"amount":100,"amount":999999} must not parse as
                # last-wins), and pathological nesting is a 400,
                # never a RecursionError 500.
                parsed = json.loads(
                    raw,
                    object_pairs_hook=_no_duplicates,
                    parse_constant=lambda c: (_ for _ in ()).throw(
                        ValueError(f"invalid constant {c}")))
            except (ValueError, UnicodeDecodeError, RecursionError):
                raise ApiError(400, "VALIDATION_ERROR", "Request body must be valid JSON")
            if not isinstance(parsed, dict):
                raise ApiError(400, "VALIDATION_ERROR",
                               "Request body must be a JSON object")
            return parsed

        def _rate_check(self, limiter, identity):
            allowed, retry = limiter.allow(identity)
            if not allowed:
                raise ApiError(
                    429, "RATE_LIMITED",
                    "Too many requests; slow down and retry later",
                    details={"retryAfterSeconds": retry},
                    headers={"Retry-After": str(retry)})

        def _auth(self):
            try:
                merchant = authenticate(
                    store, self.headers.get("Authorization"))
            except ApiError:
                # Online key-guessing guard: failed auth is rate
                # limited per client IP (X-Forwarded-For is never
                # trusted — it is spoofable without a known proxy).
                self._rate_check(
                    _limiter(store, "authfail",
                             "PAYFLOW_AUTH_FAILURE_LIMIT_PER_MINUTE",
                             300),
                    f"ip:{self.client_address[0]}")
                raise
            self._rate_check(
                _limiter(store, "rate", "PAYFLOW_RATE_LIMIT_PER_MINUTE",
                         600),
                f"merchant:{merchant['id']}")
            return merchant

        # -- routing ------------------------------------------------------
        def _dispatch(self, method):
            started = time.monotonic()
            self._status = 500
            self._head_only = method == "HEAD"
            # Correlation ids are reflected in response headers and
            # logs: accept only a safe shape, else mint our own.
            supplied = self.headers.get("X-Correlation-Id") or ""
            self.correlation_id = supplied if _CORRELATION_RE.match(
                supplied) else new_id()
            parsed = urlparse(self.path)
            path, query = parsed.path.rstrip("/") or "/", parse_qs(parsed.query)
            try:
                if ".." in path.split("/") or "\\" in path:
                    # No route serves files, but traversal-shaped
                    # paths are refused outright, not reinterpreted.
                    raise ApiError(400, "VALIDATION_ERROR",
                                   "Invalid path")
                if method not in ("POST", "PATCH") and not (
                        method == "DELETE" and path in
                        ("/api/v1/chaos/reset", "/api/v1/chaos/faults")):
                    # Routes for these methods never read a body. Drain
                    # a declared one (bounded) so its bytes cannot be
                    # parsed as the next request on a keep-alive
                    # connection (request-smuggling shape); oversized
                    # or chunked bodies just close the connection.
                    try:
                        declared = int(
                            self.headers.get("Content-Length") or 0)
                    except ValueError:
                        declared = -1
                    if self.headers.get("Transfer-Encoding") \
                            or declared < 0 or declared > 1_000_000:
                        self.close_connection = True
                    elif declared:
                        self.rfile.read(declared)
                header_bytes = sum(len(k) + len(v)
                                   for k, v in self.headers.items())
                if header_bytes > 32768 or len(self.headers) > 100:
                    raise ApiError(431, "HEADERS_TOO_LARGE",
                                   "Request headers too large")
                self._route("GET" if method == "HEAD" else method,
                            path, query)
            except ApiError as exc:
                self._send(exc.status, {"error": {"code": exc.code, "message": exc.message,
                                                  "details": exc.details},
                                        "correlationId": self.correlation_id},
                           extra=exc.headers)
            except BrokenPipeError:
                pass
            except Exception:  # never leak internals/secrets in error responses
                try:
                    self._send(500, {"error": {"code": "INTERNAL_ERROR",
                                               "message": "Internal server error"},
                                     "correlationId": self.correlation_id})
                except Exception:
                    pass
            finally:
                duration_ms = (time.monotonic() - started) * 1000
                _metrics(store).record(
                    method, ops.route_template(path), self._status,
                    duration_ms)
                ops.log_request(method, path, self._status,
                                duration_ms, self.correlation_id)

        def _route(self, method, path, query):
            if method == "GET" and path == "/":
                return self._send(200, HTML.encode(), "text/html; charset=utf-8")
            if method == "GET" and path == "/static/three.min.js":
                # Vendored Three.js r149 (MIT, app/vendor/THREE-LICENSE.txt):
                # same-origin so the 3D world works offline, zero install.
                data = _three_js()
                if data is None:
                    raise ApiError(404, "NOT_FOUND", "three.min.js missing")
                return self._send(
                    200, data, "text/javascript; charset=utf-8",
                    extra={"Cache-Control":
                           "public, max-age=31536000, immutable"})
            if method == "GET" and (path == "/static/GLTFLoader.js" or
                    re.fullmatch(r"/static/models/[a-z0-9-]+\.(glb|txt)", path)):
                # Vendored GLTFLoader (MIT) + CC0 character models
                # (app/static/models/license.txt), same-origin offline.
                if path.endswith("GLTFLoader.js"):
                    fpath = (pathlib.Path(__file__).parent / "vendor" /
                             "GLTFLoader.js")
                    ctype = "text/javascript; charset=utf-8"
                else:
                    fpath = (pathlib.Path(__file__).parent / "static" /
                             "models" / path.rsplit("/", 1)[-1])
                    ctype = ("model/gltf-binary" if path.endswith(".glb")
                             else "text/plain; charset=utf-8")
                data = fpath.read_bytes() if fpath.exists() else \
                    _model_glb_b64(fpath.name)
                if not data:
                    raise ApiError(404, "NOT_FOUND", "Model not found")
                return self._send(
                    200, data, ctype,
                    extra={"Cache-Control":
                           "public, max-age=31536000, immutable"})
            if method == "GET" and re.fullmatch(
                    r"/static/sprites/[a-z-]+\.png", path):
                # HD-2D painted sprite art (transparent PNG), served
                # from disk or sprites-*.b64.json parts (push tooling).
                name = path.rsplit("/", 1)[-1]
                fpath = (pathlib.Path(__file__).parent / "static" /
                         "sprites" / name)
                data = fpath.read_bytes() if fpath.exists() else \
                    _sprite_png_b64(name)
                if not data:
                    raise ApiError(404, "NOT_FOUND", "Sprite not found")
                return self._send(
                    200, data, "image/png",
                    extra={"Cache-Control":
                           "public, max-age=31536000, immutable"})
            if method == "GET" and re.fullmatch(
                    r"/static/textures/[a-z0-9-]+\.jpg", path):
                # CC0 PBR granite/stone textures (Poly Haven), served
                # from disk or textures-*.b64.json parts (push tooling).
                name = path.rsplit("/", 1)[-1]
                fpath = (pathlib.Path(__file__).parent / "static" /
                         "textures" / name)
                data = fpath.read_bytes() if fpath.exists() else \
                    _texture_jpg_b64(name)
                if not data:
                    raise ApiError(404, "NOT_FOUND", "Texture not found")
                return self._send(
                    200, data, "image/jpeg",
                    extra={"Cache-Control":
                           "public, max-age=31536000, immutable"})
            if method == "GET" and path == "/static/intro.mp4":
                # Intro cinematic (concept cutscene). Served from
                # app/static/intro.mp4 or intro-*.b64.json parts.
                data = _intro_mp4()
                if not data:
                    raise ApiError(404, "NOT_FOUND",
                                   "Intro cinematic not installed")
                return self._send(
                    200, data, "video/mp4",
                    extra={"Cache-Control":
                           "public, max-age=31536000, immutable",
                           "Accept-Ranges": "bytes"})
            if method == "GET" and path.startswith("/static/voice/"):
                # Pre-generated Tamil voice clips + manifest. Strict
                # filename whitelist shape; no traversal, no listing.
                name = path.rsplit("/", 1)[-1]
                if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\.(mp3|json)", name):
                    raise ApiError(404, "NOT_FOUND", "Voice clip not found")
                fpath = (pathlib.Path(__file__).parent / "static" /
                         "voice" / name)
                ctype = ("audio/mpeg" if name.endswith(".mp3")
                         else "application/json")
                if fpath.exists():
                    data = fpath.read_bytes()
                elif name.endswith(".mp3"):
                    # Clips are also stored base64 in clips.b64.json so
                    # the repo can be pushed through UTF-8-only tooling;
                    # a fresh clone serves identical audio from there.
                    data = _voice_clip_b64(name)
                    if data is None:
                        raise ApiError(404, "NOT_FOUND",
                                       "Voice clip not found")
                else:
                    raise ApiError(404, "NOT_FOUND", "Voice clip not found")
                return self._send(
                    200, data, ctype,
                    extra={"Cache-Control":
                           "public, max-age=31536000, immutable"})
            if method == "GET" and path in ("/health", "/api/v1/health"):
                # Liveness: unauthenticated, leak-free (no versions,
                # counts or config — just "the process answers").
                return self._send(200, {"status": "UP", "service": "payflow-lab"})
            if method == "GET" and path in ("/ready", "/api/v1/ready"):
                # Readiness: the DB answers and migrations applied.
                try:
                    with store.lock:
                        store.conn.execute("SELECT 1").fetchone()
                        applied = store.conn.execute(
                            "SELECT COUNT(*) FROM schema_migrations"
                        ).fetchone()[0]
                    if not applied:
                        raise RuntimeError("no migrations")
                except Exception:
                    return self._send(503, {"status": "NOT_READY",
                                            "service": "payflow-lab"})
                return self._send(200, {"status": "READY",
                                        "service": "payflow-lab"})
            if method == "POST" and path == "/api/v1/merchants":
                # The one unauthenticated write: rate-limit per IP so
                # merchant creation cannot be used as a spam cannon.
                self._rate_check(
                    _limiter(store, "registration",
                             "PAYFLOW_REGISTRATION_LIMIT_PER_MINUTE",
                             120),
                    f"ip:{self.client_address[0]}")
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
                return self._send(200, self._patch_provider(
                    match.group(1), merchant))

            if method == "POST" and path == "/api/v1/chaos/faults":
                return self._send(201, chaos.inject_fault(
                    store, self._body(), merchant))
            if method == "GET" and path == "/api/v1/chaos/faults":
                return self._send(200, {"faults": store.faults})
            if method in ("POST", "DELETE") and path in ("/api/v1/chaos/reset", "/api/v1/chaos/faults"):
                self._body()
                return self._send(200, chaos.reset_faults(store, merchant))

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

            if method == "GET" and path == "/api/v1/world":
                return self._send(200, world.world_state(store, merchant))
            if method == "GET" and path == "/api/v1/glossary":
                return self._send(200, glossary.list_terms(
                    query.get("q", [None])[0]))
            match = re.fullmatch(r"/api/v1/glossary/([^/]+)", path)
            if method == "GET" and match:
                from urllib.parse import unquote
                return self._send(200, glossary.get_term(
                    unquote(match.group(1))))

            if method == "GET" and path == "/api/v1/metrics":
                # Authenticated: operational detail is not public.
                return self._send(200, {
                    "service": "payflow-lab",
                    "requests": _metrics(store).snapshot(),
                    "gauges": ops.lab_gauges(store, merchant)})

            # Release 7 simulators (educational, labelled simulated;
            # merchant-scoped whiteboards, evidence persisted).
            if method == "GET" and path == "/api/v1/simulators/replication":
                return self._send(200, simulators.replication_state(
                    store, merchant))
            if method == "POST" and path == "/api/v1/simulators/replication/configure":
                return self._send(200, simulators.replication_configure(
                    store, merchant, self._body()))
            if method == "POST" and path == "/api/v1/simulators/replication/write":
                return self._send(200, simulators.replication_write(
                    store, merchant, self._body()))
            if method == "POST" and path == "/api/v1/simulators/replication/read":
                return self._send(200, simulators.replication_read(
                    store, merchant, self._body()))
            if method == "POST" and path == "/api/v1/simulators/replication/tick":
                return self._send(200, simulators.replication_tick(
                    store, merchant, self._body()))
            if method == "POST" and path == "/api/v1/simulators/replication/partition":
                return self._send(200, simulators.replication_partition(
                    store, merchant, self._body()))
            if method == "GET" and path == "/api/v1/simulators/consensus":
                return self._send(200, simulators.consensus_state(
                    store, merchant))
            if method == "POST" and path == "/api/v1/simulators/consensus/configure":
                return self._send(200, simulators.consensus_configure(
                    store, merchant, self._body()))
            if method == "POST" and path == "/api/v1/simulators/consensus/tick":
                return self._send(200, simulators.consensus_tick(
                    store, merchant, self._body()))
            if method == "POST" and path == "/api/v1/simulators/consensus/write":
                return self._send(200, simulators.consensus_write(
                    store, merchant, self._body()))
            if method == "POST" and path == "/api/v1/simulators/consensus/partition":
                return self._send(200, simulators.consensus_partition(
                    store, merchant, self._body()))
            if method == "POST" and path == "/api/v1/simulators/consensus/node":
                return self._send(200, simulators.consensus_node(
                    store, merchant, self._body()))
            if method == "POST" and path == "/api/v1/simulators/reset":
                self._body()
                return self._send(200, simulators.reset_simulators(
                    store, merchant))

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

            if _KNOWN_PATH.match(path):
                # Known resource, wrong verb (method tampering, e.g.
                # PUT/OPTIONS where only GET/POST exist): 405, and no
                # CORS preflight is ever granted.
                raise ApiError(405, "METHOD_NOT_ALLOWED",
                               f"{method} is not supported for {path}",
                               headers={"Allow": "GET, POST, PATCH, "
                                                 "DELETE"})
            raise ApiError(404, "NOT_FOUND", f"No route for {method} {path}")

        def _patch_provider(self, code_or_id, merchant=None):
            body = self._body()
            with store.lock:
                chaos.guard_no_foreign_experiment(store, merchant)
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

        def send_error(self, code, message=None, explain=None):
            # Stdlib default reflects the raw method/path in an HTML
            # page. Answer with sanitised JSON instead; unsupported
            # methods (TRACE/CONNECT/anything) are a clean 405.
            status = 405 if code == 501 else code
            try:
                self.correlation_id = getattr(
                    self, "correlation_id", None) or new_id()
                self._head_only = False
                self._send(status, {"error": {
                    "code": "METHOD_NOT_ALLOWED" if status == 405
                            else "BAD_REQUEST",
                    "message": "Method not allowed" if status == 405
                               else "Bad request"},
                    "correlationId": self.correlation_id})
            except Exception:
                pass
            self.close_connection = True

        do_GET = lambda self: self._dispatch("GET")
        do_POST = lambda self: self._dispatch("POST")
        do_PATCH = lambda self: self._dispatch("PATCH")
        do_DELETE = lambda self: self._dispatch("DELETE")
        do_PUT = lambda self: self._dispatch("PUT")
        do_OPTIONS = lambda self: self._dispatch("OPTIONS")
        do_HEAD = lambda self: self._dispatch("HEAD")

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
