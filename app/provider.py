"""Provider integration bounded context: adapter interface + mock providers.

A real provider would implement the same `charge()` contract over HTTP.
Outcomes are definitive (SUCCEEDED / FAILED) or ambiguous (TIMEOUT):
a timeout means we do not know whether the provider processed the payment.
"""
import time
from dataclasses import dataclass, field

from .util import new_id

BEHAVIOURS = ("success", "failure", "timeout")


@dataclass
class Provider:
    code: str
    name: str
    priority: int
    id: str = field(default_factory=new_id)
    enabled: bool = True
    outage: bool = False          # set by Chaos Lab fault injection
    behaviour: str = "success"    # success | failure | timeout
    latency_ms: int = 0
    timeout_ms: int = 300

    @property
    def healthy(self):
        return self.enabled and not self.outage

    def charge(self, payment):
        """Return (outcome, provider_reference, error). Outcome may be TIMEOUT."""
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
                "timeoutMs": self.timeout_ms}


def seed_providers():
    return {
        "MOCK_PROVIDER_A": Provider("MOCK_PROVIDER_A", "Mock Provider A", priority=1),
        "MOCK_PROVIDER_B": Provider("MOCK_PROVIDER_B", "Mock Provider B", priority=2),
    }


def route(providers):
    """Highest-priority healthy, enabled provider, or None."""
    healthy = [p for p in providers.values() if p.healthy]
    return min(healthy, key=lambda p: p.priority) if healthy else None


def find_provider(providers, code_or_id):
    if code_or_id in providers:
        return providers[code_or_id]
    for provider in providers.values():
        if provider.id == code_or_id:
            return provider
    return None
