import hashlib
import json
import logging
from datetime import datetime, timedelta
from typing import Any, Optional, Tuple

from mongoengine import DateTimeField, DictField, Document, IntField, StringField
from mongoengine.errors import NotUniqueError

logger = logging.getLogger(__name__)


class IdempotencyRecord(Document):
    """Stores idempotent mutation responses scoped by tenant/user, endpoint scope, and key."""

    scope = StringField(required=True, max_length=100)
    owner_key = StringField(required=True, max_length=120)
    idempotency_key = StringField(required=True, max_length=128)
    request_hash = StringField(default="", max_length=64)
    status_code = IntField(default=200)
    response_body = DictField(default=dict)
    created_at = DateTimeField(default=datetime.utcnow)
    expires_at = DateTimeField(default=lambda: datetime.utcnow() + timedelta(hours=24))

    meta = {
        "collection": "idempotency_records",
        "indexes": [
            {"fields": ["scope", "owner_key", "idempotency_key"], "unique": True},
            {"fields": ["expires_at"], "expireAfterSeconds": 0},
        ],
    }


def extract_idempotency_key(request) -> Optional[str]:
    """Extract Idempotency-Key from header or request body."""
    header_key = (request.META.get("HTTP_IDEMPOTENCY_KEY") or "").strip()
    if header_key:
        return header_key[:128]
    data = getattr(request, "data", None)
    if isinstance(data, dict):
        body_key = (data.get("idempotency_key") or "").strip()
        if body_key:
            return body_key[:128]
    return None


def compute_request_hash(payload: Any) -> str:
    try:
        serialized = json.dumps(payload, sort_keys=True, default=str)
    except Exception:
        serialized = str(payload)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def lookup_idempotent_response(
    *, scope: str, owner_key: str, idempotency_key: Optional[str], request_hash: str = ""
) -> Tuple[Optional[dict], Optional[int], bool]:
    """Return (cached_body, status_code, conflict) if key was previously recorded."""
    if not idempotency_key:
        return None, None, False
    try:
        rec = IdempotencyRecord.objects(
            scope=scope,
            owner_key=str(owner_key),
            idempotency_key=idempotency_key,
        ).first()
        if not rec:
            return None, None, False
        if rec.request_hash and request_hash and rec.request_hash != request_hash:
            return (
                {"detail": "Idempotency key reused with a different request payload.", "code": "IDEMPOTENCY_CONFLICT"},
                409,
                True,
            )
        return rec.response_body, rec.status_code, False
    except Exception as exc:
        logger.warning("Idempotency lookup failed for scope=%s: %s", scope, exc)
        return None, None, False


def save_idempotent_response(
    *,
    scope: str,
    owner_key: str,
    idempotency_key: Optional[str],
    status_code: int,
    response_body: dict,
    request_hash: str = "",
) -> None:
    if not idempotency_key:
        return
    try:
        IdempotencyRecord(
            scope=scope,
            owner_key=str(owner_key),
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            status_code=status_code,
            response_body=response_body,
        ).save()
    except NotUniqueError:
        pass
    except Exception as exc:
        logger.warning("Failed to save idempotency record for scope=%s: %s", scope, exc)
