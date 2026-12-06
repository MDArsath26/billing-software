import csv
from datetime import datetime, timedelta
from io import StringIO

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.http import StreamingHttpResponse
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.audit_models import PlatformAuditLog
from accounts.permissions import IsPlatformSuperAdmin
from accounts.services.admin_bootstrap import (
    BootstrapAuthError,
    BootstrapDisabledError,
    BootstrapValidationError,
    bootstrap_initial_superadmin,
)
from config.audit_logger import record_platform_audit

User = get_user_model()


class AdminBootstrapAPIView(APIView):
    """Protected one-time endpoint to provision the initial Super Admin without Render Shell."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        provided_secret = (
            request.META.get("HTTP_X_BOOTSTRAP_SECRET")
            or data.get("bootstrap_secret")
            or ""
        )

        try:
            user_info = bootstrap_initial_superadmin(
                provided_secret=provided_secret,
                username=data.get("username"),
                email=data.get("email"),
                password=data.get("password"),
                method="API",
                request=request,
            )
        except BootstrapDisabledError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except BootstrapAuthError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except BootstrapValidationError as exc:
            return Response(exc.errors, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                "detail": "Initial Super Admin account created. Bootstrap is now permanently disabled.",
                "user": user_info,
            },
            status=status.HTTP_201_CREATED,
        )


class AdminLoginAPIView(APIView):
    """Dedicated Super Admin login endpoint issuing platform-admin JWT claims."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        identifier = (
            data.get("username") or data.get("email") or data.get("identifier") or ""
        ).strip()
        raw_password = data.get("password")
        password = raw_password if isinstance(raw_password, str) else ""

        if not identifier or not password:
            return Response(
                {"detail": "Username/email and password are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = authenticate(request=request, username=identifier, password=password)
        if user is None and "@" in identifier:
            matched_user = User.objects.filter(email__iexact=identifier).first()
            if matched_user:
                user = authenticate(
                    request=request, username=matched_user.username, password=password
                )

        if user is None:
            return Response(
                {"detail": "Invalid administrator credentials."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if not user.is_active:
            return Response(
                {"detail": "Administrator account is disabled."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if not (user.is_superuser or user.is_staff):
            return Response(
                {"detail": "Access restricted to platform administrators."},
                status=status.HTTP_403_FORBIDDEN,
            )

        refresh = RefreshToken.for_user(user)
        refresh["is_platform_admin"] = True
        refresh["role"] = "SUPER_ADMIN"
        refresh["username"] = user.username
        refresh["email"] = user.email

        access = refresh.access_token
        access["is_platform_admin"] = True
        access["role"] = "SUPER_ADMIN"
        access["username"] = user.username
        access["email"] = user.email

        if getattr(settings, "MONGO_URI", None):
            record_platform_audit(
                action="SUPER_ADMIN_LOGIN_SUCCESS",
                entity_type="AdminSession",
                entity_id=str(user.id),
                after={"username": user.username, "email": user.email},
                actor=user,
                request=request,
            )

        return Response(
            {
                "access": str(access),
                "refresh": str(refresh),
                "user": {
                    "id": user.id,
                    "username": user.username,
                    "email": user.email,
                    "is_superuser": user.is_superuser,
                    "is_staff": user.is_staff,
                    "is_platform_admin": True,
                    "role": "SUPER_ADMIN",
                },
            },
            status=status.HTTP_200_OK,
        )


class AdminTokenRefreshAPIView(APIView):
    """Refreshes a Super Admin access token only if the refresh token carries admin claims."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        raw_refresh = request.data.get("refresh")
        if not raw_refresh:
            return Response(
                {"detail": "Refresh token is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            refresh = RefreshToken(raw_refresh)
            if not refresh.get("is_platform_admin"):
                return Response(
                    {"detail": "Access restricted to platform administrators."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            access = refresh.access_token
            access["is_platform_admin"] = True
            access["role"] = "SUPER_ADMIN"
            access["username"] = refresh.get("username", "")
            access["email"] = refresh.get("email", "")
            return Response({"access": str(access)}, status=status.HTTP_200_OK)
        except TokenError:
            return Response(
                {"detail": "Invalid or expired refresh token."},
                status=status.HTTP_401_UNAUTHORIZED,
            )


class AdminMeAPIView(APIView):
    """Returns the currently authenticated Super Admin identity."""

    permission_classes = [IsPlatformSuperAdmin]

    def get(self, request):
        user = request.user
        return Response(
            {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "is_superuser": user.is_superuser,
                "is_staff": user.is_staff,
                "is_platform_admin": True,
                "role": "SUPER_ADMIN",
            },
            status=status.HTTP_200_OK,
        )


def _build_audit_queryset(params):
    qs = PlatformAuditLog.objects.order_by("-created_at")

    action = (params.get("action") or "").strip()
    actor = (params.get("actor") or "").strip()
    entity_type = (params.get("entity_type") or "").strip()
    store_id = (params.get("store_id") or "").strip()
    date_from = (params.get("date_from") or "").strip()
    date_to = (params.get("date_to") or "").strip()
    search = (params.get("search") or "").strip()

    if action:
        qs = qs.filter(action=action)
    if actor:
        qs = qs.filter(actor_email__icontains=actor)
    if entity_type:
        qs = qs.filter(entity_type=entity_type)
    if store_id:
        qs = qs.filter(store_id=store_id)
    if date_from:
        try:
            dt_from = datetime.strptime(date_from, "%Y-%m-%d")
            qs = qs.filter(created_at__gte=dt_from)
        except ValueError:
            pass
    if date_to:
        try:
            dt_to = datetime.strptime(date_to, "%Y-%m-%d") + timedelta(days=1)
            qs = qs.filter(created_at__lt=dt_to)
        except ValueError:
            pass
    if search:
        qs = qs.filter(
            __raw__={
                "$or": [
                    {"action": {"$regex": search, "$options": "i"}},
                    {"actor_email": {"$regex": search, "$options": "i"}},
                    {"entity_type": {"$regex": search, "$options": "i"}},
                    {"entity_id": {"$regex": search, "$options": "i"}},
                    {"reason": {"$regex": search, "$options": "i"}},
                ]
            }
        )
    return qs


def _serialize_audit_log(log: PlatformAuditLog) -> dict:
    return {
        "id": str(log.id),
        "store_id": log.store_id,
        "actor_id": log.actor_id,
        "actor_email": log.actor_email,
        "actor_role": log.actor_role,
        "action": log.action,
        "entity_type": log.entity_type,
        "entity_id": log.entity_id,
        "reason": log.reason,
        "before_state": log.before_state or {},
        "after_state": log.after_state or {},
        "ip_address": log.ip_address,
        "correlation_id": getattr(log, "correlation_id", "") or "",
        "created_at": log.created_at.isoformat() if log.created_at else None,
    }


class AdminAuditLogListAPIView(APIView):
    """Paginated query endpoint for Super Admin platform audit logs."""

    permission_classes = [IsPlatformSuperAdmin]

    def get(self, request):
        qs = _build_audit_queryset(request.query_params)
        try:
            page = max(int(request.query_params.get("page", 1)), 1)
        except ValueError:
            page = 1
        try:
            page_size = min(max(int(request.query_params.get("page_size", 20)), 1), 100)
        except ValueError:
            page_size = 20

        total = qs.count()
        offset = (page - 1) * page_size
        items = [_serialize_audit_log(entry) for entry in qs.skip(offset).limit(page_size)]

        available_actions = sorted(PlatformAuditLog.objects.distinct("action"))
        return Response(
            {
                "results": items,
                "pagination": {
                    "page": page,
                    "page_size": page_size,
                    "total": total,
                    "total_pages": max((total + page_size - 1) // page_size, 1),
                },
                "available_actions": available_actions,
            },
            status=status.HTTP_200_OK,
        )


class _EchoBuffer:
    def write(self, value):
        return value


class AdminAuditLogExportAPIView(APIView):
    """Streams filtered platform audit logs as downloadable UTF-8 CSV."""

    permission_classes = [IsPlatformSuperAdmin]

    def get(self, request):
        qs = _build_audit_queryset(request.query_params).limit(5000)

        def row_stream():
            pseudo_buffer = _EchoBuffer()
            writer = csv.writer(pseudo_buffer)
            yield "\ufeff" + writer.writerow(
                [
                    "Timestamp (UTC)",
                    "Actor Email",
                    "Actor Role",
                    "Action",
                    "Entity Type",
                    "Entity ID",
                    "Store ID",
                    "Reason",
                    "IP Address",
                    "Before State",
                    "After State",
                ]
            )
            for log in qs:
                yield writer.writerow(
                    [
                        log.created_at.isoformat() if log.created_at else "",
                        log.actor_email,
                        log.actor_role,
                        log.action,
                        log.entity_type,
                        log.entity_id,
                        log.store_id or "",
                        log.reason or "",
                        log.ip_address or "",
                        str(log.before_state or {}),
                        str(log.after_state or {}),
                    ]
                )

        response = StreamingHttpResponse(row_stream(), content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="platform_audit_logs.csv"'
        return response
