"""In-memory store. One lock guards payment creation end-to-end.

Holding the lock across the (mock) provider call is deliberately simple:
it makes idempotency exactly-once under concurrency trivially correct for
this Phase 1 slice. A production version would use a DB unique constraint
on (merchant_id, idempotency_key) plus row locking instead.
"""
import threading

from .provider import seed_providers


class Store:
    def __init__(self):
        self.lock = threading.RLock()
        self.merchants = {}          # id -> dict (api_key_hash only, never raw)
        self.merchant_by_key_hash = {}
        self.payments = {}           # id -> dict
        self.attempts = []           # list of dicts
        self.history = []            # list of dicts
        self.idempotency = {}        # (merchant_id, key) -> {fingerprint, payment_id}
        self.providers = seed_providers()  # code -> Provider
        self.faults = []             # active chaos faults
        self.awarded_xp = {}         # merchant_id -> set(mission_id)
