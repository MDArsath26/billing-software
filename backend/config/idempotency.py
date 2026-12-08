import hashlib
import json
import logging
import time
from datetime import datetime, timedelta
from typing import Any, Optional, Tuple

from mongoengine import DateTimeField, DictField, Document, IntField, StringField
from mongoengine.connection import ConnectionFailure
from mongoengine.errors import NotUniqueError, OperationError
from pymongo.errors import DuplicateKeyError, PyMongoError

logger = logging.getLogger(__name__)


class IdempotencyUnavailableError(Exception):
    """Raised when financial idempotency cannot be verified due to database unavailability."""


class IdempotencyRecord(Document):
    """Stores idempotent mutation responses scoped by tenant/user, endpoint scope, and key."""

    scope = StringField(required=True, max_length=100)
    owner_key = StringField(required=True, max_length=120)
    idempotency_key = StringField(required=True, max_length=128)
    request_hash = StringField(default="", max_length=64)
    state = StringField(default="COMPLETED", choices=("IN_PROGRESS", "COMPLETED"))
    locked_until = DateTimeField(null=True, default=None)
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


def acquire_idempotency_lock(
    *,
    scope: str,
    owner_key: str,
    idempotency_key: Optional[str],
    request_hash: str = "",
    lock_ttl_seconds: int = 30,
    wait_seconds: float = 2.5,
    fail_closed: bool = True,
) -> Tuple[str, Optional[dict], Optional[int]]:
    """
    Atomically acquire an idempotency execution lock or return a replay/conflict tuple.

    Returns (mode, response_body, status_code) where mode is one of:
    - "NONE": no idempotency key provided
    - "ACQUIRED": caller owns execution lock and MUST call complete_idempotent_response or release_idempotency_lock
    - "REPLAY": cached completed response returned
    - "CONFLICT": mismatched payload hash or in-progress duplicate request conflict (409)
    """
    if not idempotency_key:
        return "NONE", None, None

    owner_key_str = str(owner_key)
    try:
        # Ensure unique index exists before atomic collection insert_one
        IdempotencyRecord.ensure_indexes()
        col = IdempotencyRecord._get_collection()
        now = datetime.utcnow()
        doc = {
            "scope": scope,
            "owner_key": owner_key_str,
            "idempotency_key": idempotency_key,
            "request_hash": request_hash,
            "state": "IN_PROGRESS",
            "locked_until": now + timedelta(seconds=lock_ttl_seconds),
            "status_code": 0,
            "response_body": {},
            "created_at": now,
            "expires_at": now + timedelta(hours=24),
        }
        try:
            col.insert_one(doc)
            return "ACQUIRED", None, None
        except DuplicateKeyError:
            pass

        deadline = time.monotonic() + max(0.0, float(wait_seconds))
        while True:
            existing = col.find_one(
                {"scope": scope, "owner_key": owner_key_str, "idempotency_key": idempotency_key}
            )
            now = datetime.utcnow()
            if not existing:
                # Expired or released concurrently; attempt fresh acquire
                try:
                    doc["created_at"] = now
                    doc["locked_until"] = now + timedelta(seconds=lock_ttl_seconds)
                    doc["expires_at"] = now + timedelta(hours=24)
                    col.insert_one(doc)
                    return "ACQUIRED", None, None
                except DuplicateKeyError:
                    if time.monotonic() >= deadline:
                        return (
                            "CONFLICT",
                            {
                                "detail": "An identical request with this idempotency key is already in progress.",
                                "code": "IDEMPOTENCY_IN_PROGRESS",
                            },
                            409,
                        )
                    time.sleep(0.05)
                    continue

            existing_hash = existing.get("request_hash") or ""
            if existing_hash and request_hash and existing_hash != request_hash:
                return (
                    "CONFLICT",
                    {
                        "detail": "Idempotency key reused with a different request payload.",
                        "code": "IDEMPOTENCY_CONFLICT",
                    },
                    409,
                )

            rec_state = existing.get("state") or "COMPLETED"
            if rec_state == "COMPLETED":
                return (
                    "REPLAY",
                    existing.get("response_body") or {},
                    int(existing.get("status_code") or 200),
                )

            locked_until = existing.get("locked_until")
            if locked_until is not None and locked_until <= now:
                claimed = col.find_one_and_update(
                    {
                        "_id": existing["_id"],
                        "state": "IN_PROGRESS",
                        "locked_until": {"$lte": now},
                    },
                    {
                        "$set": {
                            "locked_until": now + timedelta(seconds=lock_ttl_seconds),
                            "created_at": now,
                        }
                    },
                )
                if claimed is not None:
                    return "ACQUIRED", None, None

            if time.monotonic() >= deadline:
                return (
                    "CONFLICT",
                    {
                        "detail": "An identical request with this idempotency key is already in progress. Please retry momentarily.",
                        "code": "IDEMPOTENCY_IN_PROGRESS",
                    },
                    409,
                )
            time.sleep(0.05)
    except (PyMongoError, OperationError, ConnectionFailure) as exc:
        logger.warning("Idempotency lock failed for scope=%s: %s", scope, type(exc).__name__)
        if fail_closed:
            raise IdempotencyUnavailableError(
                "Idempotency verification service is temporarily unavailable."
            ) from exc
        return "ACQUIRED", None, None


def complete_idempotent_response(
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
    now = datetime.utcnow()
    owner_key_str = str(owner_key)
    try:
        col = IdempotencyRecord._get_collection()
        col.update_one(
            {
                "scope": scope,
                "owner_key": owner_key_str,
                "idempotency_key": idempotency_key,
            },
            {
                "$set": {
                    "request_hash": request_hash,
                    "state": "COMPLETED",
                    "locked_until": None,
                    "status_code": int(status_code),
                    "response_body": response_body,
                    "expires_at": now + timedelta(hours=24),
                },
                "$setOnInsert": {"created_at": now},
            },
            upsert=True,
        )
    except Exception as exc:
        logger.warning("Failed to complete idempotency record for scope=%s: %s", scope, type(exc).__name__)


def release_idempotency_lock(
    *,
    scope: str,
    owner_key: str,
    idempotency_key: Optional[str],
) -> None:
    """Release an IN_PROGRESS lock after a failed/rejected mutation so the client can fix & retry."""
    if not idempotency_key:
        return
    try:
        IdempotencyRecord._get_collection().delete_one(
            {
                "scope": scope,
                "owner_key": str(owner_key),
                "idempotency_key": idempotency_key,
                "state": "IN_PROGRESS",
            }
        )
    except Exception as exc:
        logger.warning("Failed to release idempotency lock for scope=%s: %s", scope, type(exc).__name__)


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
        if getattr(rec, "state", "COMPLETED") != "COMPLETED":
            return (
                {"detail": "An identical request with this idempotency key is already in progress.", "code": "IDEMPOTENCY_IN_PROGRESS"},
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
            state="COMPLETED",
            status_code=status_code,
            response_body=response_body,
        ).save()
    except NotUniqueError:
        pass
    except Exception as exc:
        logger.warning("Failed to save idempotency record for scope=%s: %s", scope, exc)
