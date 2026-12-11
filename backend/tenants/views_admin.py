import logging
import os
import platform
import secrets
import shutil
import string
import time
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

import django
from bson import ObjectId
from bson.errors import InvalidId
from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.db.models import Q
from mongoengine.connection import ConnectionFailure, get_db
from mongoengine.errors import NotUniqueError, OperationError, ValidationError
from pymongo.errors import PyMongoError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import StoreMembership, StoreProfile, SupportRequest, UserIdentity
from accounts.permissions import IsPlatformSuperAdmin
from accounts.services.bot_protection import get_public_captcha_config
from accounts.services.google_oauth import is_google_oauth_configured
from accounts.services.notifications import (
    is_email_delivery_configured,
    is_sms_delivery_configured,
    notify_store_owner,
)
from accounts.services.recovery import (
    RecoveryServiceError,
    approve_recovery_request,
    get_admin_recovery_request_detail,
    list_admin_recovery_requests,
    reject_recovery_request,
    review_recovery_request,
)
from config.audit_logger import record_platform_audit
from config.middleware import invalidate_maintenance_cache
from config.tenant_context import tenant_scope
from customers.models import Customer
from products.models import Product
from sales.models import Invoice
from tenants.models import (
    ALLOWED_STATUS_TRANSITIONS,
    BILLING_INTERVAL_CHOICES,
    DEFAULT_PLAN_FEATURES,
    DEFAULT_PLAN_LIMITS,
    REASON_REQUIRED_STATUSES,
    SLUG_REGEX,
    STORE_STATUS_CHOICES,
    PlatformConfig,
    Store,
    SubscriptionPlan,
)
from tenants.services.entitlement_service import EntitlementService

User = get_user_model()
logger = logging.getLogger(__name__)


def _parse_object_id(raw_id: str):
    try:
        return ObjectId(raw_id)
    except (InvalidId, TypeError):
        return None


def _serialize_plan(plan: SubscriptionPlan, subscriber_count: int = 0) -> dict:
    return {
        "id": str(plan.id),
        "name": plan.name,
        "code": plan.code,
        "description": plan.description or "",
        "is_active": bool(plan.is_active),
        "is_archived": bool(plan.is_archived),
        "price": str(plan.price if plan.price is not None else Decimal("0.00")),
        "billing_interval": plan.billing_interval,
        "features": plan.features or dict(DEFAULT_PLAN_FEATURES),
        "limits": plan.limits or dict(DEFAULT_PLAN_LIMITS),
        "subscriber_count": subscriber_count,
        "created_at": plan.created_at.isoformat() if plan.created_at else None,
        "updated_at": plan.updated_at.isoformat() if plan.updated_at else None,
    }


def _get_owner_info(store_id: str, profile: StoreProfile | None = None) -> dict:
    membership = StoreMembership.objects(
        store_id=str(store_id), role="OWNER", is_active=True
    ).first()
    if not membership:
        membership = StoreMembership.objects(store_id=str(store_id), is_active=True).first()

    owner_user = None
    if membership:
        try:
            owner_user = User.objects.filter(id=int(membership.user_id)).first()
        except (ValueError, TypeError):
            owner_user = None

    full_name = ""
    identity = None
    if owner_user:
        full_name = f"{owner_user.first_name} {owner_user.last_name}".strip() or owner_user.username
        identity = UserIdentity.objects.filter(user=owner_user).first()

    return {
        "user_id": str(owner_user.id) if owner_user else (membership.user_id if membership else None),
        "name": full_name or (profile.trade_name if profile else ""),
        "username": owner_user.username if owner_user else "",
        "email": (
            (identity.email if identity else None)
            or (owner_user.email if owner_user else "")
            or (profile.email if profile else "")
        ),
        "phone": (identity.phone if identity else None) or (profile.phone if profile else ""),
        "email_verified": bool(identity.email_verified) if identity else False,
        "phone_verified": bool(identity.phone_verified) if identity else False,
        "registration_policy": getattr(identity, "registration_policy", "LEGACY") if identity else "LEGACY",
    }


def _resolve_plan_map() -> dict:
    plans = SubscriptionPlan.objects.all()
    return {str(p.id): p for p in plans}


def _serialize_store_summary(store: Store, plan_map: dict | None = None) -> dict:
    if plan_map is None:
        plan_map = _resolve_plan_map()
    plan = plan_map.get(str(store.subscription_plan_id))
    profile = StoreProfile.objects(store_id=str(store.id)).first()
    owner = _get_owner_info(str(store.id), profile)
    return {
        "id": str(store.id),
        "name": store.name,
        "slug": store.slug,
        "status": store.status,
        "status_reason": store.status_reason or "",
        "plan_id": str(store.subscription_plan_id),
        "plan_name": plan.name if plan else "Unassigned",
        "plan_code": plan.code if plan else None,
        "plan_starts_at": store.plan_starts_at.isoformat() if store.plan_starts_at else None,
        "plan_expires_at": store.plan_expires_at.isoformat() if store.plan_expires_at else None,
        "owner_name": owner["name"],
        "owner_email": owner["email"],
        "owner_phone": owner["phone"],
        "owner_email_verified": owner["email_verified"],
        "owner_phone_verified": owner["phone_verified"],
        "owner_registration_policy": owner["registration_policy"],
        "city": profile.city if profile else "",
        "currency": store.currency,
        "time_zone": store.time_zone,
        "created_at": store.created_at.isoformat() if store.created_at else None,
    }


class AdminDashboardStatsAPIView(APIView):
    """Cross-tenant executive KPIs using MongoDB aggregation pipelines."""

    permission_classes = [IsPlatformSuperAdmin]

    def get(self, request):
        try:
            payload = self._build_dashboard_stats()
        except (PyMongoError, OperationError, ConnectionFailure):
            logger.exception("MongoDB unavailable while loading admin dashboard statistics.")
            return Response(
                {
                    "detail": "Dashboard statistics are temporarily unavailable because MongoDB is unreachable.",
                    "database_available": False,
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(payload, status=status.HTTP_200_OK)

    def _build_dashboard_stats(self) -> dict:
        now = datetime.utcnow()
        month_start = datetime(now.year, now.month, 1)

        store_col = Store._get_collection()
        product_col = Product._get_collection()
        invoice_col = Invoice._get_collection()

        # 1) Store counts by status & new shops this month via aggregation
        store_agg = list(
            store_col.aggregate(
                [
                    {"$match": {"is_deleted": {"$ne": True}}},
                    {
                        "$facet": {
                            "by_status": [
                                {"$group": {"_id": "$status", "count": {"$sum": 1}}}
                            ],
                            "new_this_month": [
                                {"$match": {"created_at": {"$gte": month_start}}},
                                {"$count": "count"},
                            ],
                            "by_plan": [
                                {
                                    "$group": {
                                        "_id": "$subscription_plan_id",
                                        "count": {"$sum": 1},
                                    }
                                }
                            ],
                        }
                    },
                ]
            )
        )

        status_counts = {}
        new_shops_this_month = 0
        plan_buckets = []
        if store_agg:
            facet_res = store_agg[0]
            for row in facet_res.get("by_status", []):
                status_counts[row["_id"] or "UNKNOWN"] = row["count"]
            if facet_res.get("new_this_month"):
                new_shops_this_month = facet_res["new_this_month"][0].get("count", 0)
            plan_buckets = facet_res.get("by_plan", [])

        total_shops = sum(status_counts.values())
        active_shops = status_counts.get("ACTIVE", 0)
        suspended_shops = status_counts.get("SUSPENDED", 0)
        trial_shops = status_counts.get("TRIAL", 0)
        expired_shops = status_counts.get("EXPIRED", 0)

        # 2) Product count across platform via aggregation
        prod_agg = list(
            product_col.aggregate(
                [
                    {"$match": {"is_active": {"$ne": False}}},
                    {"$count": "count"},
                ]
            )
        )
        total_products = prod_agg[0]["count"] if prod_agg else 0

        # 3) Invoice count and GMV across platform via aggregation
        inv_agg = list(
            invoice_col.aggregate(
                [
                    {
                        "$group": {
                            "_id": None,
                            "total_invoices": {"$sum": 1},
                            "total_gmv": {
                                "$sum": {
                                    "$convert": {
                                        "input": "$total",
                                        "to": "double",
                                        "onError": 0.0,
                                        "onNull": 0.0,
                                    }
                                }
                            },
                        }
                    }
                ]
            )
        )
        total_invoices = inv_agg[0]["total_invoices"] if inv_agg else 0
        total_gmv_float = inv_agg[0]["total_gmv"] if inv_agg else 0.0
        total_platform_gmv = f"{Decimal(str(total_gmv_float)):.2f}"

        # 4) Plan distribution
        plan_map = _resolve_plan_map()
        plan_distribution = []
        for bucket in plan_buckets:
            pid = bucket.get("_id")
            plan_obj = plan_map.get(str(pid)) if pid else None
            plan_distribution.append(
                {
                    "plan_id": str(pid) if pid else None,
                    "plan_name": plan_obj.name if plan_obj else "Unassigned",
                    "plan_code": plan_obj.code if plan_obj else None,
                    "count": bucket.get("count", 0),
                }
            )
        plan_distribution.sort(key=lambda item: item["count"], reverse=True)

        # 5) Recent shops & At-risk shops
        recent_qs = Store.objects(is_deleted=False).order_by("-created_at").limit(5)
        recent_shops = [
            {
                "id": s_data["id"],
                "name": s_data["name"],
                "slug": s_data["slug"],
                "status": s_data["status"],
                "owner_email": s_data["owner_email"],
                "plan": s_data["plan_name"],
                "created_at": s_data["created_at"],
            }
            for s_data in (_serialize_store_summary(s, plan_map) for s in recent_qs)
        ]

        at_risk_qs = (
            Store.objects(
                is_deleted=False,
                status__in=["SUSPENDED", "EXPIRED", "GRACE", "PENDING_DELETION"],
            )
            .order_by("-updated_at")
            .limit(5)
        )
        at_risk_shops = [
            _serialize_store_summary(s, plan_map) for s in at_risk_qs
        ]

        return {
            "total_shops": total_shops,
            "active_shops": active_shops,
            "suspended_shops": suspended_shops,
            "trial_shops": trial_shops,
            "expired_shops": expired_shops,
            "new_shops_this_month": new_shops_this_month,
            "total_products_across_platform": total_products,
            "total_invoices_across_platform": total_invoices,
            "total_platform_gmv": total_platform_gmv,
            "plan_distribution": plan_distribution,
            "recent_shops": recent_shops,
            "at_risk_shops": at_risk_shops,
        }


class AdminSystemHealthAPIView(APIView):
    """Checks MongoDB, SQLite, disk space, and runtime/maintenance health."""

    permission_classes = [IsPlatformSuperAdmin]

    def get(self, request):
        overall_healthy = True

        # MongoDB check
        mongo_status = {"status": "HEALTHY", "latency_ms": None, "database": None, "error": None}
        t0 = time.perf_counter()
        try:
            db = get_db()
            db.client.admin.command("ping")
            mongo_status["latency_ms"] = round((time.perf_counter() - t0) * 1000, 2)
            mongo_status["database"] = db.name
        except Exception as exc:
            overall_healthy = False
            mongo_status["status"] = "DOWN"
            mongo_status["latency_ms"] = round((time.perf_counter() - t0) * 1000, 2)
            mongo_status["error"] = str(exc)

        # SQLite check
        sqlite_status = {"status": "HEALTHY", "latency_ms": None, "error": None}
        t1 = time.perf_counter()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            sqlite_status["latency_ms"] = round((time.perf_counter() - t1) * 1000, 2)
        except Exception as exc:
            overall_healthy = False
            sqlite_status["status"] = "DOWN"
            sqlite_status["latency_ms"] = round((time.perf_counter() - t1) * 1000, 2)
            sqlite_status["error"] = str(exc)

        # Disk utilization
        disk_status = {"status": "HEALTHY"}
        try:
            usage = shutil.disk_usage(os.getcwd())
            used_pct = round((usage.used / usage.total) * 100, 1) if usage.total else 0.0
            disk_status.update(
                {
                    "total_gb": round(usage.total / (1024**3), 2),
                    "used_gb": round(usage.used / (1024**3), 2),
                    "free_gb": round(usage.free / (1024**3), 2),
                    "used_percent": used_pct,
                }
            )
            if used_pct >= 90.0:
                overall_healthy = False
                disk_status["status"] = "WARNING"
        except Exception as exc:
            disk_status["status"] = "UNKNOWN"
            disk_status["error"] = str(exc)

        # Background / platform runtime
        maintenance_mode = False
        if mongo_status["status"] == "HEALTHY":
            try:
                maintenance_mode = bool(PlatformConfig.get_solo().maintenance_mode)
            except Exception:
                pass

        worker_status = {
            "status": "HEALTHY",
            "python_version": platform.python_version(),
            "django_version": django.get_version(),
            "maintenance_mode": maintenance_mode,
        }

        return Response(
            {
                "status": "HEALTHY" if overall_healthy else "DEGRADED",
                "checked_at": datetime.utcnow().isoformat(),
                "components": {
                    "mongodb": mongo_status,
                    "sqlite": sqlite_status,
                    "disk": disk_status,
                    "worker": worker_status,
                },
            },
            status=status.HTTP_200_OK,
        )


class AdminShopSlugCheckAPIView(APIView):
    """Checks whether a proposed store slug is valid and available."""

    permission_classes = [IsPlatformSuperAdmin]

    def get(self, request):
        slug = (request.query_params.get("slug") or "").strip().lower()
        if not slug or not SLUG_REGEX.match(slug):
            return Response(
                {
                    "available": False,
                    "valid": False,
                    "detail": "Slug must contain only lowercase letters, numbers, and hyphens.",
                },
                status=status.HTTP_200_OK,
            )
        exists = Store.objects(slug=slug).first() is not None
        return Response(
            {"available": not exists, "valid": True, "slug": slug},
            status=status.HTTP_200_OK,
        )


class AdminShopListAPIView(APIView):
    """Lists self-registered and existing shops with server-side filtering and pagination (ADM-M3)."""

    permission_classes = [IsPlatformSuperAdmin]

    def get(self, request):
        search = (request.query_params.get("search") or "").strip()
        status_filter = (request.query_params.get("status") or "").strip().upper()
        plan_filter = (request.query_params.get("plan") or "").strip()

        try:
            page = max(int(request.query_params.get("page", 1)), 1)
        except ValueError:
            page = 1
        try:
            page_size = min(max(int(request.query_params.get("page_size", 15)), 1), 100)
        except ValueError:
            page_size = 15

        qs = Store.objects(is_deleted=False).order_by("-created_at")

        if status_filter and status_filter != "ALL":
            qs = qs.filter(status=status_filter)

        if plan_filter and plan_filter != "ALL":
            plan_obj = None
            if _parse_object_id(plan_filter):
                plan_obj = SubscriptionPlan.objects(id=plan_filter).first()
            if not plan_obj:
                plan_obj = SubscriptionPlan.objects(code=plan_filter.upper()).first()
            if plan_obj:
                qs = qs.filter(subscription_plan_id=str(plan_obj.id))
            else:
                qs = qs.filter(subscription_plan_id=plan_filter)

        if search:
            # Find matching store IDs via StoreProfile (phone/email) and SQLite Users
            matched_store_ids = set()
            profile_matches = StoreProfile.objects(
                __raw__={
                    "$or": [
                        {"phone": {"$regex": search, "$options": "i"}},
                        {"email": {"$regex": search, "$options": "i"}},
                        {"legal_name": {"$regex": search, "$options": "i"}},
                    ]
                }
            ).only("store_id")
            for p in profile_matches:
                matched_store_ids.add(p.store_id)

            user_ids = {
                str(u.id)
                for u in User.objects.filter(email__icontains=search).only("id")[:50]
            }
            for uid in UserIdentity.objects.filter(
                Q(email__icontains=search) | Q(phone__icontains=search)
            ).values_list("user_id", flat=True)[:50]:
                user_ids.add(str(uid))
            if user_ids:
                for m in StoreMembership.objects(user_id__in=list(user_ids)).only("store_id"):
                    matched_store_ids.add(m.store_id)

            or_clauses = [
                {"name": {"$regex": search, "$options": "i"}},
                {"slug": {"$regex": search, "$options": "i"}},
            ]
            valid_oids = [oid for oid in (_parse_object_id(sid) for sid in matched_store_ids) if oid]
            if valid_oids:
                or_clauses.append({"_id": {"$in": valid_oids}})

            qs = qs.filter(__raw__={"$or": or_clauses})

        total = qs.count()
        offset = (page - 1) * page_size
        stores = list(qs.skip(offset).limit(page_size))
        plan_map = _resolve_plan_map()

        results = [_serialize_store_summary(s, plan_map) for s in stores]
        return Response(
            {
                "results": results,
                "pagination": {
                    "page": page,
                    "page_size": page_size,
                    "total": total,
                    "total_pages": max((total + page_size - 1) // page_size, 1),
                },
            },
            status=status.HTTP_200_OK,
        )


AdminShopListCreateAPIView = AdminShopListAPIView


class AdminShopDetailAPIView(APIView):
    """Returns full store profile, owner info, plan entitlements, and usage metrics."""

    permission_classes = [IsPlatformSuperAdmin]

    def get(self, request, shop_id):
        if not _parse_object_id(shop_id):
            return Response({"detail": "Invalid shop ID."}, status=status.HTTP_400_BAD_REQUEST)

        store = Store.objects(id=shop_id, is_deleted=False).first()
        if not store:
            return Response({"detail": "Shop not found."}, status=status.HTTP_404_NOT_FOUND)

        profile = StoreProfile.objects(store_id=str(store.id)).first()
        owner = _get_owner_info(str(store.id), profile)
        effective = EntitlementService.get_effective_config(str(store.id))
        usage = EntitlementService.get_usage_metrics(str(store.id))

        plan = None
        if _parse_object_id(store.subscription_plan_id):
            plan = SubscriptionPlan.objects(id=store.subscription_plan_id).first()

        limits = effective.get("limits", {})
        with tenant_scope(str(store.id)):
            customer_count = Customer.objects(store_id=str(store.id)).count()

        return Response(
            {
                "id": str(store.id),
                "name": store.name,
                "slug": store.slug,
                "status": store.status,
                "status_reason": store.status_reason or "",
                "currency": store.currency,
                "time_zone": store.time_zone,
                "plan_starts_at": store.plan_starts_at.isoformat() if store.plan_starts_at else None,
                "plan_expires_at": store.plan_expires_at.isoformat() if store.plan_expires_at else None,
                "created_at": store.created_at.isoformat() if store.created_at else None,
                "updated_at": store.updated_at.isoformat() if store.updated_at else None,
                "owner": owner,
                "profile": {
                    "legal_name": profile.legal_name if profile else store.name,
                    "trade_name": profile.trade_name if profile else store.name,
                    "gstin": profile.gstin if profile else "",
                    "phone": profile.phone if profile else "",
                    "email": profile.email if profile else "",
                    "address_line1": profile.address_line1 if profile else "",
                    "address_line2": profile.address_line2 if profile else "",
                    "city": profile.city if profile else "",
                    "state": profile.state if profile else "",
                    "state_code": profile.state_code if profile else "",
                    "pincode": profile.pincode if profile else "",
                },
                "plan": _serialize_plan(plan) if plan else None,
                "overrides": store.plan_overrides or {"features": {}, "limits": {}},
                "effective_entitlements": {
                    "features": effective.get("features", {}),
                    "limits": limits,
                },
                "usage": {
                    "products": {
                        "used": usage.get("product_limit", 0),
                        "limit": limits.get("product_limit", -1),
                    },
                    "staff": {
                        "used": usage.get("staff_limit", 0),
                        "limit": limits.get("staff_limit", -1),
                    },
                    "monthly_invoices": {
                        "used": usage.get("monthly_invoices", 0),
                        "limit": limits.get("monthly_invoices", -1),
                    },
                    "customers_count": customer_count,
                },
            },
            status=status.HTTP_200_OK,
        )


class AdminShopStatusAPIView(APIView):
    """Updates shop lifecycle status (ACTIVE, SUSPENDED, EXPIRED, TRIAL)."""

    permission_classes = [IsPlatformSuperAdmin]

    def put(self, request, shop_id):
        if not _parse_object_id(shop_id):
            return Response({"detail": "Invalid shop ID."}, status=status.HTTP_400_BAD_REQUEST)

        store = Store.objects(id=shop_id, is_deleted=False).first()
        if not store:
            return Response({"detail": "Shop not found."}, status=status.HTTP_404_NOT_FOUND)

        new_status = (request.data.get("status") or "").strip().upper()
        reason = (request.data.get("reason") or "").strip()

        if new_status not in STORE_STATUS_CHOICES:
            return Response(
                {"status": [f"Status must be one of {STORE_STATUS_CHOICES}."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if new_status != store.status:
            allowed = ALLOWED_STATUS_TRANSITIONS.get(store.status, set())
            if new_status not in allowed:
                return Response(
                    {
                        "status": [
                            f"Transition from {store.status} to {new_status} is not permitted."
                        ]
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if new_status in REASON_REQUIRED_STATUSES and not reason:
            return Response(
                {
                    "reason": [
                        f"A reason is required when transitioning a shop to {new_status}."
                    ]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        before_state = {"status": store.status, "status_reason": store.status_reason or ""}
        store.status = new_status
        store.status_reason = (
            reason
            if new_status in ("SUSPENDED", "EXPIRED", "GRACE", "PENDING_DELETION", "DELETED")
            else ""
        )
        store.save()

        EntitlementService.invalidate_store_cache(str(store.id))

        record_platform_audit(
            action="SHOP_STATUS_CHANGED",
            entity_type="Store",
            entity_id=str(store.id),
            store_id=str(store.id),
            before=before_state,
            after={"status": store.status, "status_reason": store.status_reason},
            reason=reason,
            request=request,
        )

        return Response(
            {
                "id": str(store.id),
                "name": store.name,
                "status": store.status,
                "status_reason": store.status_reason,
                "updated_at": store.updated_at.isoformat() if store.updated_at else None,
            },
            status=status.HTTP_200_OK,
        )


class AdminShopVerifyOwnerAPIView(APIView):
    """Allows a Super Admin to manually verify or unverify a shop owner's email identity."""

    permission_classes = [IsPlatformSuperAdmin]

    def post(self, request, shop_id):
        if not _parse_object_id(shop_id):
            return Response({"detail": "Invalid shop ID."}, status=status.HTTP_400_BAD_REQUEST)

        store = Store.objects(id=shop_id, is_deleted=False).first()
        if not store:
            return Response({"detail": "Shop not found."}, status=status.HTTP_404_NOT_FOUND)

        membership = (
            StoreMembership.objects(store_id=str(store.id), role="OWNER", is_active=True).first()
            or StoreMembership.objects(store_id=str(store.id), role="OWNER").first()
        )
        owner_user = None
        if membership:
            try:
                owner_user = User.objects.filter(id=int(membership.user_id)).first()
            except (TypeError, ValueError):
                owner_user = None

        if not owner_user:
            return Response(
                {"detail": "Shop owner account not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        verified = request.data.get("verified", True)
        if not isinstance(verified, bool):
            verified = str(verified).strip().lower() in ("1", "true", "yes")
        reason = (request.data.get("reason") or "").strip()

        profile = StoreProfile.objects(store_id=str(store.id)).first()
        fallback_email = (
            (owner_user.email or (profile.email if profile else "") or "").strip().lower()
            or None
        )
        identity, _ = UserIdentity.objects.get_or_create(
            user=owner_user,
            defaults={"email": fallback_email},
        )

        before_verified = bool(identity.email_verified)
        if before_verified != verified:
            identity.email_verified = verified
            identity.save()

            record_platform_audit(
                action="OWNER_EMAIL_VERIFIED" if verified else "OWNER_EMAIL_UNVERIFIED",
                entity_type="UserIdentity",
                entity_id=str(identity.id),
                store_id=str(store.id),
                before={"email_verified": before_verified, "email": identity.email},
                after={"email_verified": verified, "email": identity.email},
                reason=reason or "Manual verification by Super Admin",
                request=request,
            )

        owner_info = _get_owner_info(str(store.id), profile)
        return Response(
            {
                "shop_id": str(store.id),
                "owner": owner_info,
                "email_verified": owner_info["email_verified"],
                "detail": (
                    "Shop owner email marked as verified."
                    if verified
                    else "Shop owner email marked as unverified."
                ),
            },
            status=status.HTTP_200_OK,
        )


class AdminPlanListCreateAPIView(APIView):
    """Lists all subscription plans and creates new plans."""

    permission_classes = [IsPlatformSuperAdmin]

    def get(self, request):
        include_archived = request.query_params.get("include_archived", "true").lower() == "true"
        qs = SubscriptionPlan.objects.order_by("price", "created_at")
        if not include_archived:
            qs = qs.filter(is_archived=False)

        # Aggregate active subscriber count per plan
        counts_agg = list(
            Store._get_collection().aggregate(
                [
                    {"$match": {"is_deleted": {"$ne": True}}},
                    {"$group": {"_id": "$subscription_plan_id", "count": {"$sum": 1}}},
                ]
            )
        )
        sub_counts = {str(row["_id"]): row["count"] for row in counts_agg if row.get("_id")}

        data = [_serialize_plan(p, sub_counts.get(str(p.id), 0)) for p in qs]
        return Response(data, status=status.HTTP_200_OK)

    def post(self, request):
        data = request.data or {}
        name = (data.get("name") or "").strip()
        code = (data.get("code") or "").strip().upper()
        description = (data.get("description") or "").strip()
        billing_interval = (data.get("billing_interval") or "MONTHLY").strip().upper()

        errors = {}
        if not name:
            errors["name"] = ["Plan name is required."]
        if not code:
            errors["code"] = ["Plan code is required."]
        elif SubscriptionPlan.objects(code=code).first():
            errors["code"] = ["A plan with this code already exists."]
        if billing_interval not in BILLING_INTERVAL_CHOICES:
            errors["billing_interval"] = [
                f"Billing interval must be one of {BILLING_INTERVAL_CHOICES}."
            ]

        try:
            price = Decimal(str(data.get("price", "0.00")))
            if price < 0:
                raise InvalidOperation()
        except (InvalidOperation, ValueError):
            errors["price"] = ["Price must be a non-negative decimal."]
            price = Decimal("0.00")

        if billing_interval == "MONTHLY" and price >= Decimal("1000.00"):
            errors["price"] = [
                "Business policy limits proposed monthly plan prices to below ₹1,000."
            ]

        if errors:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)

        features = dict(DEFAULT_PLAN_FEATURES)
        if isinstance(data.get("features"), dict):
            for k, v in data["features"].items():
                features[str(k)] = bool(v)

        limits = dict(DEFAULT_PLAN_LIMITS)
        if isinstance(data.get("limits"), dict):
            for k, v in data["limits"].items():
                try:
                    limits[str(k)] = int(v)
                except (ValueError, TypeError):
                    return Response(
                        {"limits": [f"Limit '{k}' must be an integer (-1 for unlimited)."]},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

        try:
            plan = SubscriptionPlan(
                name=name,
                code=code,
                description=description,
                price=price,
                billing_interval=billing_interval,
                features=features,
                limits=limits,
                is_active=bool(data.get("is_active", True)),
                is_archived=False,
            )
            plan.save()
        except (NotUniqueError, ValidationError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        serialized = _serialize_plan(plan, 0)
        record_platform_audit(
            action="PLAN_CREATED",
            entity_type="SubscriptionPlan",
            entity_id=str(plan.id),
            after=serialized,
            request=request,
        )
        return Response(serialized, status=status.HTTP_201_CREATED)


class AdminPlanDetailAPIView(APIView):
    """Updates or soft-archives a subscription plan."""

    permission_classes = [IsPlatformSuperAdmin]

    def put(self, request, plan_id):
        if not _parse_object_id(plan_id):
            return Response({"detail": "Invalid plan ID."}, status=status.HTTP_400_BAD_REQUEST)

        plan = SubscriptionPlan.objects(id=plan_id).first()
        if not plan:
            return Response({"detail": "Plan not found."}, status=status.HTTP_404_NOT_FOUND)

        before_state = _serialize_plan(plan)
        data = request.data or {}

        if "name" in data:
            name = (data.get("name") or "").strip()
            if not name:
                return Response({"name": ["Plan name cannot be empty."]}, status=status.HTTP_400_BAD_REQUEST)
            plan.name = name

        if "description" in data:
            plan.description = (data.get("description") or "").strip()

        if "price" in data:
            try:
                price = Decimal(str(data["price"]))
                if price < 0:
                    raise InvalidOperation()
                plan.price = price
            except (InvalidOperation, ValueError):
                return Response(
                    {"price": ["Price must be a non-negative decimal."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if "billing_interval" in data:
            interval = (data.get("billing_interval") or "").strip().upper()
            if interval not in BILLING_INTERVAL_CHOICES:
                return Response(
                    {"billing_interval": [f"Must be one of {BILLING_INTERVAL_CHOICES}."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            plan.billing_interval = interval

        if plan.billing_interval == "MONTHLY" and plan.price >= Decimal("1000.00"):
            return Response(
                {
                    "price": [
                        "Business policy limits proposed monthly plan prices to below ₹1,000."
                    ]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if "is_active" in data:
            plan.is_active = bool(data["is_active"])
        if "is_archived" in data:
            plan.is_archived = bool(data["is_archived"])

        if isinstance(data.get("features"), dict):
            updated_features = dict(plan.features or DEFAULT_PLAN_FEATURES)
            for k, v in data["features"].items():
                updated_features[str(k)] = bool(v)
            plan.features = updated_features

        if isinstance(data.get("limits"), dict):
            updated_limits = dict(plan.limits or DEFAULT_PLAN_LIMITS)
            for k, v in data["limits"].items():
                try:
                    updated_limits[str(k)] = int(v)
                except (ValueError, TypeError):
                    return Response(
                        {"limits": [f"Limit '{k}' must be an integer."]},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
            plan.limits = updated_limits

        plan.save()
        EntitlementService.invalidate_plan_cache(str(plan.id))

        sub_count = Store.objects(subscription_plan_id=str(plan.id), is_deleted=False).count()
        after_state = _serialize_plan(plan, sub_count)

        record_platform_audit(
            action="PLAN_MODIFIED",
            entity_type="SubscriptionPlan",
            entity_id=str(plan.id),
            before=before_state,
            after=after_state,
            request=request,
        )
        return Response(after_state, status=status.HTTP_200_OK)

    def delete(self, request, plan_id):
        if not _parse_object_id(plan_id):
            return Response({"detail": "Invalid plan ID."}, status=status.HTTP_400_BAD_REQUEST)

        plan = SubscriptionPlan.objects(id=plan_id).first()
        if not plan:
            return Response({"detail": "Plan not found."}, status=status.HTTP_404_NOT_FOUND)

        before_state = {"is_active": plan.is_active, "is_archived": plan.is_archived}
        plan.is_active = False
        plan.is_archived = True
        plan.save()
        EntitlementService.invalidate_plan_cache(str(plan.id))

        record_platform_audit(
            action="PLAN_ARCHIVED",
            entity_type="SubscriptionPlan",
            entity_id=str(plan.id),
            before=before_state,
            after={"is_active": False, "is_archived": True},
            request=request,
        )
        return Response(
            {"detail": "Plan archived. Existing subscribers remain unaffected.", "id": str(plan.id)},
            status=status.HTTP_200_OK,
        )


class AdminShopAssignPlanAPIView(APIView):
    """Assigns or changes a shop's subscription plan."""

    permission_classes = [IsPlatformSuperAdmin]

    def post(self, request, shop_id):
        if not _parse_object_id(shop_id):
            return Response({"detail": "Invalid shop ID."}, status=status.HTTP_400_BAD_REQUEST)

        store = Store.objects(id=shop_id, is_deleted=False).first()
        if not store:
            return Response({"detail": "Shop not found."}, status=status.HTTP_404_NOT_FOUND)

        plan_id = (request.data.get("plan_id") or "").strip()
        if not plan_id:
            return Response({"plan_id": ["Plan ID is required."]}, status=status.HTTP_400_BAD_REQUEST)

        plan = None
        if _parse_object_id(plan_id):
            plan = SubscriptionPlan.objects(id=plan_id).first()
        if not plan:
            plan = SubscriptionPlan.objects(code=plan_id.upper()).first()
        if not plan:
            return Response({"plan_id": ["Plan not found."]}, status=status.HTTP_404_NOT_FOUND)

        before_state = {
            "subscription_plan_id": store.subscription_plan_id,
            "plan_starts_at": store.plan_starts_at.isoformat() if store.plan_starts_at else None,
            "plan_expires_at": store.plan_expires_at.isoformat() if store.plan_expires_at else None,
        }

        now = datetime.utcnow()
        store.subscription_plan_id = str(plan.id)
        store.plan_starts_at = now

        explicit_expiry = request.data.get("plan_expires_at")
        if explicit_expiry:
            try:
                store.plan_expires_at = datetime.fromisoformat(
                    str(explicit_expiry).replace("Z", "+00:00")
                ).replace(tzinfo=None)
            except ValueError:
                return Response(
                    {"plan_expires_at": ["Invalid date format."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        elif plan.price and Decimal(str(plan.price)) > 0:
            if plan.billing_interval == "MONTHLY":
                store.plan_expires_at = now + timedelta(days=30)
            elif plan.billing_interval == "YEARLY":
                store.plan_expires_at = now + timedelta(days=365)
            else:
                store.plan_expires_at = None
        else:
            store.plan_expires_at = None

        store.save()
        EntitlementService.invalidate_store_cache(str(store.id))

        after_state = {
            "subscription_plan_id": store.subscription_plan_id,
            "plan_name": plan.name,
            "plan_starts_at": store.plan_starts_at.isoformat() if store.plan_starts_at else None,
            "plan_expires_at": store.plan_expires_at.isoformat() if store.plan_expires_at else None,
        }

        record_platform_audit(
            action="PLAN_ASSIGNED",
            entity_type="Store",
            entity_id=str(store.id),
            store_id=str(store.id),
            before=before_state,
            after=after_state,
            request=request,
        )

        return Response(
            {
                "store_id": str(store.id),
                "plan": _serialize_plan(plan),
                "plan_starts_at": after_state["plan_starts_at"],
                "plan_expires_at": after_state["plan_expires_at"],
            },
            status=status.HTTP_200_OK,
        )


class AdminShopOverridesAPIView(APIView):
    """Configures shop-specific feature flag and quota limit overrides."""

    permission_classes = [IsPlatformSuperAdmin]

    def put(self, request, shop_id):
        if not _parse_object_id(shop_id):
            return Response({"detail": "Invalid shop ID."}, status=status.HTTP_400_BAD_REQUEST)

        store = Store.objects(id=shop_id, is_deleted=False).first()
        if not store:
            return Response({"detail": "Shop not found."}, status=status.HTTP_404_NOT_FOUND)

        data = request.data or {}
        features_in = data.get("features")
        limits_in = data.get("limits")

        clean_features = {}
        if isinstance(features_in, dict):
            for k, v in features_in.items():
                if v is not None:
                    clean_features[str(k)] = bool(v)

        clean_limits = {}
        if isinstance(limits_in, dict):
            for k, v in limits_in.items():
                if v is None or v == "":
                    continue
                try:
                    int_val = int(v)
                    if int_val < -1:
                        raise ValueError()
                    clean_limits[str(k)] = int_val
                except (ValueError, TypeError):
                    return Response(
                        {"limits": [f"Limit override '{k}' must be an integer >= -1."]},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

        before_state = store.plan_overrides or {"features": {}, "limits": {}}
        new_overrides = {"features": clean_features, "limits": clean_limits}
        store.plan_overrides = new_overrides
        store.save()

        EntitlementService.invalidate_store_cache(str(store.id))
        effective = EntitlementService.get_effective_config(str(store.id))

        record_platform_audit(
            action="SHOP_OVERRIDES_UPDATED",
            entity_type="Store",
            entity_id=str(store.id),
            store_id=str(store.id),
            before=before_state,
            after=new_overrides,
            request=request,
        )

        return Response(
            {
                "store_id": str(store.id),
                "overrides": new_overrides,
                "effective_entitlements": {
                    "features": effective.get("features", {}),
                    "limits": effective.get("limits", {}),
                },
            },
            status=status.HTTP_200_OK,
        )


class AdminPlatformSettingsAPIView(APIView):
    """Reads and updates global platform configuration and maintenance mode."""

    permission_classes = [IsPlatformSuperAdmin]

    @staticmethod
    def _serialize(cfg: PlatformConfig) -> dict:
        captcha_cfg = get_public_captcha_config()
        return {
            "platform_name": cfg.platform_name,
            "support_email": cfg.support_email,
            "support_phone": cfg.support_phone,
            "maintenance_mode": bool(cfg.maintenance_mode),
            "maintenance_message": cfg.maintenance_message,
            "allow_new_registrations": bool(cfg.allow_new_registrations),
            "onboarding_channels": {
                "email_otp": is_email_delivery_configured(),
                "phone_otp": is_sms_delivery_configured(),
                "google_oauth": is_google_oauth_configured(),
                "captcha_enabled": captcha_cfg["enabled"],
                "captcha_configured": captcha_cfg["configured"],
                "captcha_provider": captcha_cfg["provider"],
            },
            "updated_at": cfg.updated_at.isoformat() if cfg.updated_at else None,
            "updated_by": cfg.updated_by,
        }

    def get(self, request):
        cfg = PlatformConfig.get_solo()
        return Response(self._serialize(cfg), status=status.HTTP_200_OK)

    def put(self, request):
        cfg = PlatformConfig.get_solo()
        before_state = self._serialize(cfg)
        data = request.data or {}

        if "platform_name" in data:
            name = (data.get("platform_name") or "").strip()
            if not name:
                return Response(
                    {"platform_name": ["Platform name cannot be empty."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            cfg.platform_name = name
        if "support_email" in data:
            cfg.support_email = (data.get("support_email") or "").strip()
        if "support_phone" in data:
            cfg.support_phone = (data.get("support_phone") or "").strip()
        if "maintenance_mode" in data:
            cfg.maintenance_mode = bool(data["maintenance_mode"])
        if "maintenance_message" in data:
            cfg.maintenance_message = (data.get("maintenance_message") or "").strip()
        if "allow_new_registrations" in data:
            cfg.allow_new_registrations = bool(data["allow_new_registrations"])

        cfg.updated_by = getattr(request.user, "email", "") or getattr(request.user, "username", "")
        cfg.save()
        invalidate_maintenance_cache()

        after_state = self._serialize(cfg)
        record_platform_audit(
            action="PLATFORM_SETTINGS_UPDATED",
            entity_type="PlatformConfig",
            entity_id="default",
            before=before_state,
            after=after_state,
            request=request,
        )
        return Response(after_state, status=status.HTTP_200_OK)


class AdminSupportRequestListAPIView(APIView):
    """Cross-tenant support, data-export, and account-deletion ticket queue (ADM-M7)."""

    permission_classes = [IsPlatformSuperAdmin]

    def get(self, request):
        status_filter = (request.query_params.get("status") or "").strip().upper()
        req_type = (request.query_params.get("request_type") or "").strip().upper()

        col = SupportRequest._get_collection()
        query = {}
        if status_filter and status_filter != "ALL":
            query["status"] = status_filter
        if req_type and req_type != "ALL":
            query["request_type"] = req_type

        docs = list(col.find(query).sort("created_at", -1).limit(100))
        store_ids = list({str(d.get("store_id")) for d in docs if d.get("store_id")})
        store_map = {}
        for sid in store_ids:
            oid = _parse_object_id(sid)
            if oid:
                s = Store.objects(id=oid).only("name", "slug").first()
                if s:
                    store_map[sid] = {"name": s.name, "slug": s.slug}

        results = []
        for d in docs:
            sid = str(d.get("store_id") or "")
            s_info = store_map.get(sid, {})
            results.append(
                {
                    "id": str(d["_id"]),
                    "store_id": sid,
                    "store_name": s_info.get("name", "Unknown Store"),
                    "store_slug": s_info.get("slug", ""),
                    "requester_email": d.get("requester_email", ""),
                    "request_type": d.get("request_type", "SUPPORT"),
                    "subject": d.get("subject", ""),
                    "message": d.get("message", ""),
                    "status": d.get("status", "OPEN"),
                    "resolution_note": d.get("resolution_note", ""),
                    "created_at": d["created_at"].isoformat() if d.get("created_at") else None,
                    "updated_at": d["updated_at"].isoformat() if d.get("updated_at") else None,
                }
            )
        return Response({"results": results}, status=status.HTTP_200_OK)


class AdminSupportRequestResolveAPIView(APIView):
    """Update status and resolution note for a tenant support ticket (ADM-M7)."""

    permission_classes = [IsPlatformSuperAdmin]

    def put(self, request, ticket_id):
        oid = _parse_object_id(ticket_id)
        if not oid:
            return Response({"detail": "Invalid ticket ID."}, status=status.HTTP_400_BAD_REQUEST)

        col = SupportRequest._get_collection()
        existing = col.find_one({"_id": oid})
        if not existing:
            return Response({"detail": "Support ticket not found."}, status=status.HTTP_404_NOT_FOUND)

        data = request.data if isinstance(request.data, dict) else {}
        new_status = (data.get("status") or existing.get("status", "OPEN")).strip().upper()
        if new_status not in SupportRequest.STATUS_CHOICES:
            return Response(
                {"status": [f"Must be one of {SupportRequest.STATUS_CHOICES}."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        resolution_note = (data.get("resolution_note") or existing.get("resolution_note") or "").strip()
        col.update_one(
            {"_id": oid},
            {
                "$set": {
                    "status": new_status,
                    "resolution_note": resolution_note,
                    "resolved_by": getattr(request.user, "email", "") or request.user.username,
                    "updated_at": datetime.utcnow(),
                }
            },
        )
        store_id = str(existing.get("store_id") or "")
        record_platform_audit(
            action="SUPPORT_TICKET_UPDATED",
            entity_type="SupportRequest",
            entity_id=str(oid),
            store_id=store_id or None,
            before={"status": existing.get("status")},
            after={"status": new_status, "resolution_note": resolution_note},
            request=request,
        )
        if store_id:
            notify_store_owner(
                store_id=store_id,
                category="SUPPORT",
                severity="INFO" if new_status != "RESOLVED" else "SUCCESS",
                title=f"Support ticket updated: {existing.get('subject', '')}",
                message=f"Status: {new_status}. {resolution_note}".strip(),
            )
        return Response(
            {
                "id": str(oid),
                "status": new_status,
                "resolution_note": resolution_note,
            },
            status=status.HTTP_200_OK,
        )


class AdminRecoveryRequestListAPIView(APIView):
    """Super Admin queue of unverified-account support-assisted recovery requests."""

    permission_classes = [IsPlatformSuperAdmin]

    def get(self, request):
        try:
            page = int(request.query_params.get("page", 1))
        except (TypeError, ValueError):
            page = 1
        try:
            page_size = int(request.query_params.get("page_size", 20))
        except (TypeError, ValueError):
            page_size = 20

        payload = list_admin_recovery_requests(
            status_filter=request.query_params.get("status") or "ALL",
            search=request.query_params.get("search") or "",
            page=page,
            page_size=page_size,
        )
        return Response(payload, status=status.HTTP_200_OK)


class AdminRecoveryRequestDetailAPIView(APIView):
    """Inspect a support-assisted recovery request and linked shop verification context."""

    permission_classes = [IsPlatformSuperAdmin]

    def get(self, request, request_id):
        try:
            payload = get_admin_recovery_request_detail(int(request_id))
            return Response(payload, status=status.HTTP_200_OK)
        except RecoveryServiceError as exc:
            return Response(exc.payload, status=exc.status_code)


class AdminRecoveryRequestReviewAPIView(APIView):
    """Record manual identity verification evidence before approval or rejection."""

    permission_classes = [IsPlatformSuperAdmin]

    def post(self, request, request_id):
        data = request.data if isinstance(request.data, dict) else {}
        try:
            payload = review_recovery_request(
                request_id=int(request_id),
                admin_user=request.user,
                verification_notes=data.get("verification_notes") or "",
                evidence_checklist=data.get("evidence_checklist"),
                request=request,
            )
            return Response(payload, status=status.HTTP_200_OK)
        except RecoveryServiceError as exc:
            return Response(exc.payload, status=exc.status_code)


class AdminRecoveryRequestApproveAPIView(APIView):
    """Approve manual verification and issue a one-time short-lived out-of-band token."""

    permission_classes = [IsPlatformSuperAdmin]

    def post(self, request, request_id):
        data = request.data if isinstance(request.data, dict) else {}
        try:
            payload = approve_recovery_request(
                request_id=int(request_id),
                admin_user=request.user,
                verification_notes=data.get("verification_notes") or "",
                evidence_checklist=data.get("evidence_checklist"),
                request=request,
            )
            resp = Response(payload, status=status.HTTP_200_OK)
            resp["Cache-Control"] = "no-store"
            return resp
        except RecoveryServiceError as exc:
            return Response(exc.payload, status=exc.status_code)


class AdminRecoveryRequestRejectAPIView(APIView):
    """Reject a support-assisted recovery request with an auditable reason."""

    permission_classes = [IsPlatformSuperAdmin]

    def post(self, request, request_id):
        data = request.data if isinstance(request.data, dict) else {}
        try:
            payload = reject_recovery_request(
                request_id=int(request_id),
                admin_user=request.user,
                rejection_reason=data.get("rejection_reason") or data.get("reason") or "",
                request=request,
            )
            return Response(payload, status=status.HTTP_200_OK)
        except RecoveryServiceError as exc:
            return Response(exc.payload, status=exc.status_code)
