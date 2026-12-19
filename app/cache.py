"""In-process TTL cache — the Redis stand-in for this lab (labelled honestly).

Release 3 simulates Redis semantics, it does not run Redis: TTL expiry,
hit/miss stats, explicit invalidation on config change, and a cache-outage
fault under which every operation degrades gracefully to the database
(payments keep working; the cache is an optimisation, never a dependency).

Secrets rule: cache keys/values are internal only and never exposed via the
API — stats return counts, never keys. Merchant lookup is keyed by the
SHA-256 hash of the API key, never the raw key.
"""
import threading
import time


class TTLCache:
    def __init__(self, default_ttl_seconds=60):
        self.default_ttl = default_ttl_seconds
        self._data = {}          # key -> (value, expires_at_monotonic)
        self._lock = threading.Lock()
        self.outage = False      # chaos fault: cache unavailable
        self.hits = 0
        self.misses = 0
        self.errors = 0          # operations attempted during outage

    def get(self, key):
        with self._lock:
            if self.outage:
                self.errors += 1
                return None
            entry = self._data.get(key)
            if entry is None or entry[1] <= time.monotonic():
                self._data.pop(key, None)
                self.misses += 1
                return None
            self.hits += 1
            return entry[0]

    def set(self, key, value, ttl_seconds=None):
        with self._lock:
            if self.outage:
                self.errors += 1
                return
            ttl = self.default_ttl if ttl_seconds is None else ttl_seconds
            if key not in self._data and len(self._data) >= 10000:
                del self._data[next(iter(self._data))]
            self._data[key] = (value, time.monotonic() + ttl)

    def invalidate(self, key):
        with self._lock:
            self._data.pop(key, None)

    def clear(self):
        with self._lock:
            self._data.clear()

    def stats(self):
        with self._lock:
            total = self.hits + self.misses
            return {"backend": "in-process-ttl-cache (Redis stand-in)",
                    "outage": self.outage, "entries": len(self._data),
                    "hits": self.hits, "misses": self.misses,
                    "errors": self.errors,
                    "hitRate": round(self.hits / total, 4) if total else None}
