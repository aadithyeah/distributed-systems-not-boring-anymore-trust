"""Merchant bounded context: registration + API-key auth."""
import hmac
import secrets

from .errors import ApiError
from .util import new_id, now_iso, sha256


def register_merchant(store, name):
    if not isinstance(name, str) or not name.strip():
        raise ApiError(400, "VALIDATION_ERROR", "name is required")
    api_key = "pf_live_" + secrets.token_urlsafe(32)
    merchant = {
        "id": new_id(),
        "name": name.strip(),
        "api_key_hash": sha256(api_key),
        "status": "ACTIVE",
        "created_at": now_iso(),
    }
    with store.lock:
        store.merchants[merchant["id"]] = merchant
        store.merchant_by_key_hash[merchant["api_key_hash"]] = merchant["id"]
    # The raw key is returned exactly once, at registration.
    return {"id": merchant["id"], "name": merchant["name"], "status": "ACTIVE",
            "apiKey": api_key, "createdAt": merchant["created_at"]}


def authenticate(store, authorization_header):
    if not authorization_header or not authorization_header.startswith("Bearer "):
        raise ApiError(401, "UNAUTHORIZED", "Authorization: Bearer <api_key> is required")
    key_hash = sha256(authorization_header[len("Bearer "):].strip())
    merchant_id = store.merchant_by_key_hash.get(key_hash)
    if not merchant_id:
        raise ApiError(401, "UNAUTHORIZED", "Invalid API key")
    merchant = store.merchants[merchant_id]
    if not hmac.compare_digest(merchant["api_key_hash"], key_hash):
        raise ApiError(401, "UNAUTHORIZED", "Invalid API key")
    return merchant
