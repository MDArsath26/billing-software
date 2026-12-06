import logging
from typing import Any, Dict, Optional

from mongoengine.connection import ConnectionFailure
from mongoengine.errors import OperationError
from pymongo.errors import PyMongoError

from accounts.audit_models import PlatformAuditLog
from config.tenant_context import get_correlation_id

logger = logging.getLogger(__name__)


def get_client_ip(request) -> str:
    """Extract client IP address from request headers or remote addr."""
    if not request:
        return ""
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "")


def _json_safe(obj: Any) -> Any:
    """Normalize dict payloads so MongoEngine DictField stores clean primitives."""
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    if isinstance(obj, (str, int, float, bool)) or obj is None:
        return obj
    return str(obj)


def record_platform_audit(
    *,
    action: str,
    entity_type: str,
    entity_id: str = "",
    store_id: Optional[str] = None,
    before: Optional[Dict[str, Any]] = None,
    after: Optional[Dict[str, Any]] = None,
    reason: str = "",
    actor=None,
    request=None,
) -> Optional[PlatformAuditLog]:
    """Create an immutable PlatformAuditLog record for an administrative action."""
    user = actor or (getattr(request, "user", None) if request else None)
    actor_id = str(getattr(user, "id", "") or "system")
    actor_email = getattr(user, "email", "") or getattr(user, "username", "") or "system"
    actor_role = "SUPER_ADMIN"
    if user and getattr(user, "is_authenticated", False) and not (
        getattr(user, "is_superuser", False) or getattr(user, "is_staff", False)
    ):
        actor_role = (
            (getattr(request, "tenant_role", None) if request else None)
            or getattr(user, "role", "USER")
        )

    correlation_id = (
        (getattr(request, "correlation_id", None) if request else None)
        or get_correlation_id()
        or ""
    )

    try:
        log = PlatformAuditLog(
            store_id=str(store_id) if store_id else None,
            actor_id=actor_id,
            actor_email=actor_email,
            actor_role=actor_role,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id or ""),
            reason=reason or "",
            before_state=_json_safe(before or {}),
            after_state=_json_safe(after or {}),
            ip_address=get_client_ip(request),
            correlation_id=str(correlation_id),
        )
        log.save()
        return log
    except (PyMongoError, OperationError, ConnectionFailure, OSError, TimeoutError) as exc:
        logger.exception("Failed to record platform audit log (%s): %s", action, exc)
        return None
