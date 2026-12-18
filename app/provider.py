"""Provider integration bounded context: adapter interface + mock providers.

A real provider would implement the same `charge()` contract over HTTP.
Outcomes:
- SUCCEEDED / FAILED: definitive. FAILED is a decline — do not retry.
- TIMEOUT: ambiguous. We do not know whether the provider processed the
  payment, so it becomes UNKNOWN and is NEVER retried (PRD central rule).
- CONNECTION_ERROR: the request never reached processing (connection
  refused / reset before the provider accepted it). This is the only
  outcome that is safe to retry, and safe to fall back from.

Release 2 adds a per-provider circuit breaker (config + state persisted):
CLOSED --(failure_threshold consecutive failures)--> OPEN (routing skips it,
traffic falls back) --(reset_timeout elapses)--> HALF_OPEN (one trial;
success closes, failure re-opens).
"""
import time
from dataclasses import dataclass, field

from .util import new_id

BEHAVIOURS = ("success", "failure", "timeout", "connection_error")


def _now_ms():
    return int(time.time() * 1000)


@dataclass
class Provider:
    code: str
    name: str
    priority: int
    id: str = field(default_factory=new_id)
    enabled: bool = True
    outage: bool = False          # set by Chaos Lab fault injection
    behaviour: str = "success"    # success | failure | timeout | connection_error
    latency_ms: int = 0
    timeout_ms: int = 300
    # Retry policy (only CONNECTION_ERROR is ever retried).
    retry_max_attempts: int = 3
    retry_backoff_ms: int = 10
    # Test/demo knob: fail this many charges with CONNECTION_ERROR, then
    # behave normally. Models a provider that recovers mid-retry.
    transient_failures: int = 0
    # Circuit breaker config + persisted state.
    breaker_failure_threshold: int = 3
    breaker_reset_timeout_ms: int = 30000
    breaker_state: str = "CLOSED"        # CLOSED | OPEN (HALF_OPEN is derived)
    breaker_failure_count: int = 0
    breaker_opened_at_ms: int = 0

    # -- circuit breaker ---------------------------------------------------
    @property
    def circuit_state(self):
        """Effective state: an OPEN breaker past its reset timeout is
        HALF_OPEN and allows one trial request through."""
        if self.breaker_state == "OPEN" and \
                _now_ms() - self.breaker_opened_at_ms >= self.breaker_reset_timeout_ms:
            return "HALF_OPEN"
        return self.breaker_state

    @property
    def healthy(self):
        return self.enabled and not self.outage and self.circuit_state != "OPEN"

    def record_success(self):
        self.breaker_state = "CLOSED"
        self.breaker_failure_count = 0
        self.breaker_opened_at_ms = 0

    def record_failure(self):
        """Count a failure; open (or re-open) the breaker at the threshold.
        A failed HALF_OPEN trial re-opens immediately."""
        was_half_open = self.circuit_state == "HALF_OPEN"
        self.breaker_failure_count += 1
        if was_half_open or \
                self.breaker_failure_count >= self.breaker_failure_threshold:
            self.breaker_state = "OPEN"
            self.breaker_opened_at_ms = _now_ms()

    def reset_breaker(self):
        self.record_success()

    def charge(self, payment):
        """Return (outcome, provider_reference, error)."""
        if self.transient_failures > 0:
            self.transient_failures -= 1
            return ("CONNECTION_ERROR", None,
                    "Connection refused before provider accepted the payment")
        if self.behaviour == "connection_error":
            return ("CONNECTION_ERROR", None,
                    "Connection refused before provider accepted the payment")
        if self.behaviour == "timeout" or self.latency_ms > self.timeout_ms:
            time.sleep(self.timeout_ms / 1000)
            return "TIMEOUT", None, "Provider did not respond within timeout"
        if self.latency_ms:
            time.sleep(self.latency_ms / 1000)
        reference = f"{self.code.lower()}_{new_id()[:12]}"
        if self.behaviour == "failure":
            return "FAILED", reference, "Provider declined the payment"
        return "SUCCEEDED", reference, None

    def to_dict(self):
        return {"id": self.id, "code": self.code, "name": self.name,
                "priority": self.priority, "enabled": self.enabled,
                "healthy": self.healthy, "outage": self.outage,
                "behaviour": self.behaviour, "latencyMs": self.latency_ms,
                "timeoutMs": self.timeout_ms,
                "retry": {"maxAttempts": self.retry_max_attempts,
                          "backoffMs": self.retry_backoff_ms,
                          "retryableOutcomes": ["CONNECTION_ERROR"]},
                "circuitBreaker": {
                    "state": self.circuit_state,
                    "failureCount": self.breaker_failure_count,
                    "failureThreshold": self.breaker_failure_threshold,
                    "resetTimeoutMs": self.breaker_reset_timeout_ms,
                    "openedAtMs": self.breaker_opened_at_ms or None}}


def seed_providers():
    return {
        "MOCK_PROVIDER_A": Provider("MOCK_PROVIDER_A", "Mock Provider A", priority=1),
        "MOCK_PROVIDER_B": Provider("MOCK_PROVIDER_B", "Mock Provider B", priority=2),
    }


def route(providers, exclude=()):
    """Highest-priority healthy provider (breaker not OPEN), or None."""
    healthy = [p for p in providers.values()
               if p.healthy and p.code not in exclude]
    return min(healthy, key=lambda p: p.priority) if healthy else None


def find_provider(providers, code_or_id):
    if code_or_id in providers:
        return providers[code_or_id]
    for provider in providers.values():
        if provider.id == code_or_id:
            return provider
    return None
