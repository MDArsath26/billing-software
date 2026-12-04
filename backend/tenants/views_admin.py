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
from mongoengine.connection import ConnectionFailure, get_db
from mongoengine.errors import NotUniqueError, OperationError, ValidationError
from pymongo.errors import PyMongoError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import StoreMembership, StoreProfile
from accounts.permissions import IsPlatformSuperAdmin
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
    if owner_user:
        full_name = f"{owner_user.first_name} {owner_user.last_name}".strip() or owner_user.username

    return {
        "user_id": str(owner_user.id) if owner_user else (membership.user_id if membership else None),
        "name": full_name or (profile.trade_name if profile else ""),
        "username": owner_user.username if owner_user else "",
        "email": (owner_user.email if owner_user else "") or (profile.email if profile else ""),
        "phone": profile.phone if profile else "",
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


class AdminShopListCreateAPIView(APIView):
    """Lists shops with server-side filtering/pagination and provisions new shops."""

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

            user_ids = [
                str(u.id)
                for u in User.objects.filter(email__icontains=search).only("id")[:50]
            ]
            if user_ids:
                for m in StoreMembership.objects(user_id__in=user_ids).only("store_id"):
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

    def post(self, request):
        data = request.data or {}
        name = (data.get("name") or "").strip()
        slug = (data.get("slug") or "").strip().lower()
        owner_name = (data.get("owner_name") or "").strip()
        owner_email = (data.get("owner_email") or "").strip().lower()
        owner_phone = (data.get("owner_phone") or "").strip()
        plan_id = (data.get("plan_id") or "").strip()
        initial_password = data.get("initial_password") or ""
        city = (data.get("city") or "").strip()
        legal_name = (data.get("legal_name") or name).strip()
        initial_status = (data.get("status") or "ACTIVE").strip().upper()
        plan_expires_raw = data.get("plan_expires_at")

        errors = {}
        if not name:
            errors["name"] = ["Shop name is required."]
        if not slug:
            errors["slug"] = ["Store slug is required."]
        elif not SLUG_REGEX.match(slug):
            errors["slug"] = ["Slug must contain only lowercase letters, numbers, and hyphens."]
        elif Store.objects(slug=slug).first():
            errors["slug"] = ["This store slug is already taken."]

        if not owner_email or "@" not in owner_email:
            errors["owner_email"] = ["Valid owner email is required."]
        if not owner_phone:
            errors["owner_phone"] = ["Owner phone is required."]
        if not plan_id:
            errors["plan_id"] = ["Subscription plan is required."]
        if initial_status not in STORE_STATUS_CHOICES:
            errors["status"] = [f"Status must be one of {STORE_STATUS_CHOICES}."]

        plan = None
        if plan_id:
            if _parse_object_id(plan_id):
                plan = SubscriptionPlan.objects(id=plan_id).first()
            if not plan:
                plan = SubscriptionPlan.objects(code=plan_id.upper()).first()
            if not plan:
                errors["plan_id"] = ["Selected subscription plan not found."]

        plan_expires_at = None
        if plan_expires_raw:
            try:
                plan_expires_at = datetime.fromisoformat(str(plan_expires_raw).replace("Z", "+00:00")).replace(tzinfo=None)
            except ValueError:
                errors["plan_expires_at"] = ["Invalid expiry date format (expected ISO-8601)."]

        if errors:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)

        generated_password = None
        if not initial_password:
            alphabet = string.ascii_letters + string.digits
            generated_password = "".join(secrets.choice(alphabet) for _ in range(12))
            initial_password = generated_password

        store = None
        membership = None
        profile = None

        try:
            store = Store(
                name=name,
                slug=slug,
                status=initial_status,
                subscription_plan_id=str(plan.id),
                plan_starts_at=datetime.utcnow(),
                plan_expires_at=plan_expires_at,
                plan_overrides={"features": {}, "limits": {}},
            )
            store.save()

            with transaction.atomic():
                user = User.objects.filter(email__iexact=owner_email).first()
                user_created = False
                if not user:
                    user = User.objects.filter(username=owner_email).first()
                if not user:
                    first_name = owner_name.split(" ")[0] if owner_name else ""
                    last_name = " ".join(owner_name.split(" ")[1:]) if owner_name else ""
                    user = User.objects.create_user(
                        username=owner_email,
                        email=owner_email,
                        password=initial_password,
                        first_name=first_name,
                        last_name=last_name,
                    )
                    user_created = True

            membership = StoreMembership(
                user_id=str(user.id),
                store_id=str(store.id),
                role="OWNER",
                is_active=True,
            )
            membership.save()

            profile = StoreProfile(
                store_id=str(store.id),
                legal_name=legal_name or name,
                trade_name=name,
                phone=owner_phone,
                email=owner_email,
                city=city,
            )
            profile.save()
        except Exception as exc:
            # Rollback any created MongoDB records if provisioning failed midway
            if profile and getattr(profile, "id", None):
                profile.delete()
            if membership and getattr(membership, "id", None):
                membership.delete()
            if store and getattr(store, "id", None):
                store.delete()
            return Response(
                {"detail": f"Failed to provision shop: {str(exc)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        summary = _serialize_store_summary(store, {str(plan.id): plan})
        record_platform_audit(
            action="SHOP_PROVISIONED",
            entity_type="Store",
            entity_id=str(store.id),
            store_id=str(store.id),
            after={
                "name": store.name,
                "slug": store.slug,
                "status": store.status,
                "plan_name": plan.name,
                "owner_email": owner_email,
            },
            request=request,
        )

        return Response(
            {
                "shop": summary,
                "credentials": {
                    "username": user.username,
                    "email": owner_email,
                    "user_created": user_created,
                    "initial_password": initial_password if user_created else None,
                },
            },
            status=status.HTTP_201_CREATED,
        )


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
        return {
            "platform_name": cfg.platform_name,
            "support_email": cfg.support_email,
            "support_phone": cfg.support_phone,
            "maintenance_mode": bool(cfg.maintenance_mode),
            "maintenance_message": cfg.maintenance_message,
            "allow_new_registrations": bool(cfg.allow_new_registrations),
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
