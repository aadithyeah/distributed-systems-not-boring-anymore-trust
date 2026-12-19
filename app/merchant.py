"""Merchant bounded context: registration + API-key auth.

Secrets rule: the raw API key is returned exactly once, in the registration
response. Only its SHA-256 hash is stored; neither key nor hash is ever
logged or included in any other API response.
"""
import hmac
import secrets
import unicodedata

from .errors import ApiError
from .util import new_id, now_iso, sha256


def register_merchant(store, name):
    if not isinstance(name, str) or not name.strip() or len(name) > 120 \
            or any(unicodedata.category(c) == "Cc" for c in name) \
            or any(c in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067"
                         "\u2068\u2069\ufeff" for c in name):
        # Control/bidi-override characters in a display name are a
        # log-injection / spoofing vector on the leaderboard.
        raise ApiError(400, "VALIDATION_ERROR",
                       "name is required (max 120 characters, no "
                       "control characters)")
    api_key = "pf_live_" + secrets.token_urlsafe(32)
    merchant = {
        "id": new_id(),
        "name": name.strip(),
        "api_key_hash": sha256(api_key),
        "status": "ACTIVE",
        "created_at": now_iso(),
    }
    store.insert_merchant(merchant)
    return {"id": merchant["id"], "name": merchant["name"], "status": "ACTIVE",
            "apiKey": api_key, "createdAt": merchant["created_at"]}


def authenticate(store, authorization_header):
    # Scheme is case-insensitive per RFC 9110; the key itself must be
    # one bounded token — anything else is rejected before hashing,
    # so a giant/garbage header costs nothing and reveals nothing.
    if not authorization_header \
            or len(authorization_header) > 512 \
            or not authorization_header.lower().startswith("bearer "):
        raise ApiError(401, "UNAUTHORIZED", "Authorization: Bearer <api_key> is required")
    presented = authorization_header[len("Bearer "):].strip()
    if not presented or any(c.isspace() for c in presented):
        raise ApiError(401, "UNAUTHORIZED", "Invalid API key")
    key_hash = sha256(presented)
    merchant = store.merchant_by_key_hash(key_hash)
    if not merchant or merchant.get("status") != "ACTIVE" \
            or not hmac.compare_digest(merchant["api_key_hash"], key_hash):
        raise ApiError(401, "UNAUTHORIZED", "Invalid API key")
    # Never hand the hash to callers that serialise the merchant.
    return {"id": merchant["id"], "name": merchant["name"],
            "status": merchant["status"], "created_at": merchant["created_at"]}
