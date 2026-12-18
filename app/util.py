import hashlib
import json
import uuid
from datetime import datetime, timezone


def now_iso():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def new_id():
    return str(uuid.uuid4())


def sha256(text):
    return hashlib.sha256(text.encode()).hexdigest()


def fingerprint(payload):
    return sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")))
