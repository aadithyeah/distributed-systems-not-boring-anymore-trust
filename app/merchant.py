"""Merchant bounded context: registration + API-key auth.

Secrets rule: the raw API key is returned exactly once, in the registration
response. Only its SHA-256 hash is stored; neither key nor hash is ever
logged or included in any other API response.
"""
import hmac
import secrets

from .errors import ApiError
from .util import new_id, now_iso, sha256


def register_merchant(store, name):
    if not isinstance(name, str) or not name.strip() or len(name) > 120:
        raise ApiError(400, "VALIDATION_ERROR",
                       "name is required (max 120 characters)")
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
    if not authorization_header or not authorization_header.startswith("Bearer "):
        raise ApiError(401, "UNAUTHORIZED", "Authorization: Bearer <api_key> is required")
    key_hash = sha256(authorization_header[len("Bearer "):].strip())
    merchant = store.merchant_by_key_hash(key_hash)
    if not merchant or not hmac.compare_digest(merchant["api_key_hash"], key_hash):
        raise ApiError(401, "UNAUTHORIZED", "Invalid API key")
    # Never hand the hash to callers that serialise the merchant.
    return {"id": merchant["id"], "name": merchant["name"],
            "status": merchant["status"], "created_at": merchant["created_at"]}
