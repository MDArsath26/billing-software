import logging
import uuid

from django.core.cache import cache
from django.http import JsonResponse
from rest_framework_simplejwt.authentication import JWTAuthentication

from accounts.models import StoreMembership
from config.tenant_context import (
    clear_correlation_id,
    clear_current_tenant,
    set_correlation_id,
    set_current_tenant,
)
from tenants.models import PlatformConfig, Store

logger = logging.getLogger(__name__)

MAINTENANCE_CACHE_KEY = "platform_maintenance_config"
MAINTENANCE_CACHE_TTL = 15


def invalidate_maintenance_cache():
    cache.delete(MAINTENANCE_CACHE_KEY)


def get_maintenance_state() -> dict:
    cached = cache.get(MAINTENANCE_CACHE_KEY)
    if cached is not None:
        return cached
    try:
        cfg = PlatformConfig.get_solo()
        state = {
            "maintenance_mode": bool(cfg.maintenance_mode),
            "maintenance_message": cfg.maintenance_message
            or "Platform is undergoing scheduled maintenance. Please try again shortly.",
        }
        cache.set(MAINTENANCE_CACHE_KEY, state, MAINTENANCE_CACHE_TTL)
        return state
    except Exception as exc:
        logger.debug("Skipping maintenance config lookup: %s", exc)
        fallback = {"maintenance_mode": False, "maintenance_message": ""}
        cache.set(MAINTENANCE_CACHE_KEY, fallback, 5)
        return fallback


class RequestCorrelationMiddleware:
    """Attaches a per-request correlation ID for structured logs and audit trails."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        raw_id = (request.META.get("HTTP_X_REQUEST_ID") or "").strip()
        cid = raw_id[:64] if raw_id else uuid.uuid4().hex[:16]
        request.correlation_id = cid
        set_correlation_id(cid)
        try:
            response = self.get_response(request)
            response["X-Request-ID"] = cid
            return response
        finally:
            clear_correlation_id()


class MaintenanceModeMiddleware:
    """Blocks non-admin API traffic with 503 when platform maintenance_mode is enabled."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = "/" + (request.path or "").lstrip("/").lower()
        if (
            path.startswith("/api/")
            and not path.startswith("/api/admin/")
            and not path.startswith("/api/health/")
        ):
            state = get_maintenance_state()
            if state.get("maintenance_mode"):
                return JsonResponse(
                    {
                        "detail": state.get("maintenance_message")
                        or "Platform is undergoing scheduled maintenance.",
                        "maintenance_mode": True,
                    },
                    status=503,
                )
        return self.get_response(request)


class TenantScopingMiddleware:
    """Resolves active store context and rejects unauthorized or blocked store requests."""

    EXEMPT_PREFIXES = (
        "/api/admin/",
        "/admin/",
        "/api/health/",
        "/api/public/",
        "/api/auth/login/",
        "/api/auth/refresh/",
        "/api/auth/me/",
        "/api/auth/forgot-password/",
        "/api/auth/reset-password/",
        "/api/auth/recovery-requests/",
        "/api/auth/change-password/",
        "/api/auth/register/",
        "/api/auth/verify/",
        "/api/auth/google/",
        "/api/auth/identity/",
        "/api/auth/onboarding/config/",
        "/api/onboarding/",
    )
    BLOCKED_STORE_STATUSES = {"SUSPENDED", "PENDING_DELETION", "DELETED"}

    def __init__(self, get_response):
        self.get_response = get_response
        self.jwt_auth = JWTAuthentication()

    def _authenticate_jwt(self, request):
        auth_header = request.META.get("HTTP_AUTHORIZATION", "")
        if not auth_header.startswith("Bearer "):
            return None, None
        try:
            auth_result = self.jwt_auth.authenticate(request)
            if auth_result:
                return auth_result
        except Exception:
            return None, None
        return None, None

    def __call__(self, request):
        clear_current_tenant()
        request.tenant = None
        request.tenant_role = None

        path = "/" + (request.path or "").lstrip("/").lower()
        if not path.startswith("/api/") or any(path.startswith(p) for p in self.EXEMPT_PREFIXES):
            try:
                return self.get_response(request)
            finally:
                clear_current_tenant()

        user, token = self._authenticate_jwt(request)
        if user is None and getattr(request, "user", None) and request.user.is_authenticated:
            user = request.user

        if user is not None:
            requested_tenant_id = request.META.get("HTTP_X_TENANT_ID") or (
                token.get("active_store_id") if token else None
            )
            try:
                membership = None
                if requested_tenant_id:
                    membership = StoreMembership.objects(
                        user_id=str(user.id),
                        store_id=str(requested_tenant_id),
                        is_active=True,
                    ).first()
                    if not membership:
                        return JsonResponse(
                            {"detail": "Access to tenant denied."},
                            status=403,
                        )
                else:
                    membership = StoreMembership.objects(
                        user_id=str(user.id), is_active=True
                    ).first()

                if not membership:
                    return JsonResponse(
                        {"detail": "Active store membership required to access store resources."},
                        status=403,
                    )

                store = Store.objects(id=membership.store_id, is_deleted=False).first()
                if not store:
                    return JsonResponse(
                        {"detail": "Store account not found."},
                        status=403,
                    )
                if store.status in self.BLOCKED_STORE_STATUSES:
                    return JsonResponse(
                        {
                            "detail": f"Store account is {store.status.lower().replace('_', ' ')}. Contact support.",
                            "status": store.status,
                            "reason": store.status_reason or "",
                        },
                        status=403,
                    )
                set_current_tenant(str(store.id))
                request.tenant = store
                request.tenant_role = membership.role
            except Exception as exc:
                logger.warning("Tenant scoping lookup failed: %s", exc)
                return JsonResponse(
                    {"detail": "Unable to verify store tenant context."},
                    status=503,
                )

        try:
            return self.get_response(request)
        finally:
            clear_current_tenant()
