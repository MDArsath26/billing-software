import json
import logging
import time
from datetime import datetime

from bson import ObjectId
from bson.errors import InvalidId
from django.core.cache import cache
from django.db import connection
from django.http import HttpResponse
from mongoengine.connection import get_db
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import StoreMembership, StoreNotification, StoreProfile, SupportRequest
from accounts.permissions import IsStoreManager, IsStoreMember, IsStoreOwner
from config.audit_logger import record_platform_audit
from customers.models import Customer
from products.models import Category, Product, SubCategory
from sales.models import Invoice
from tenants.models import SubscriptionPlan
from tenants.services.entitlement_service import EntitlementService

logger = logging.getLogger(__name__)


class HealthCheckAPIView(APIView):
    """Lightweight liveness probe (SM8)."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response(
            {"status": "ok", "service": "kanakku-api", "timestamp": datetime.utcnow().isoformat()},
            status=status.HTTP_200_OK,
        )


class ReadinessCheckAPIView(APIView):
    """Readiness probe verifying relational DB, MongoDB, and cache connectivity (SM8)."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        checks = {}
        ready = True

        t0 = time.perf_counter()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            checks["relational_db"] = {"ok": True, "latency_ms": round((time.perf_counter() - t0) * 1000, 2)}
        except Exception as exc:
            ready = False
            checks["relational_db"] = {"ok": False, "error": type(exc).__name__}

        t1 = time.perf_counter()
        try:
            get_db().client.admin.command("ping")
            checks["mongodb"] = {"ok": True, "latency_ms": round((time.perf_counter() - t1) * 1000, 2)}
        except Exception as exc:
            ready = False
            checks["mongodb"] = {"ok": False, "error": type(exc).__name__}

        try:
            cache.set("health_probe", "1", 10)
            ok_cache = cache.get("health_probe") == "1"
            checks["cache"] = {"ok": ok_cache}
            if not ok_cache:
                ready = False
        except Exception as exc:
            ready = False
            checks["cache"] = {"ok": False, "error": type(exc).__name__}

        return Response(
            {"status": "ready" if ready else "degraded", "checks": checks},
            status=status.HTTP_200_OK if ready else status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class PublicPlansAPIView(APIView):
    """Public read-only plan catalogue for landing and pricing comparison."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        try:
            plans = SubscriptionPlan.objects(is_active=True, is_archived=False).order_by("price")
            data = [
                {
                    "id": str(p.id),
                    "name": p.name,
                    "code": p.code,
                    "description": p.description or "",
                    "price": str(p.price or 0),
                    "billing_interval": p.billing_interval,
                    "features": p.features or {},
                    "limits": p.limits or {},
                }
                for p in plans
            ]
            return Response({"plans": data, "trial_days": 14}, status=status.HTTP_200_OK)
        except Exception:
            return Response({"plans": [], "trial_days": 14}, status=status.HTTP_200_OK)


class StoreEntitlementsAPIView(APIView):
    """Returns effective plan, trial countdown, feature entitlements, and usage metrics for current store."""

    permission_classes = [IsStoreMember]

    def get(self, request):
        store = request.tenant
        store_id = str(store.id)
        effective = EntitlementService.get_effective_config(store_id)
        usage = EntitlementService.get_usage_metrics(store_id)

        days_remaining = None
        if store.status == "TRIAL" and store.plan_expires_at:
            delta = store.plan_expires_at - datetime.utcnow()
            days_remaining = max(0, delta.days + (1 if delta.seconds > 0 else 0))

        return Response(
            {
                "store_id": store_id,
                "store_name": store.name,
                "status": store.status,
                "plan_name": effective.get("plan_name"),
                "plan_code": effective.get("plan_code"),
                "plan_starts_at": store.plan_starts_at.isoformat() if store.plan_starts_at else None,
                "plan_expires_at": store.plan_expires_at.isoformat() if store.plan_expires_at else None,
                "trial_days_remaining": days_remaining,
                "subscription_required_at_launch": False,
                "features": effective.get("features", {}),
                "limits": effective.get("limits", {}),
                "usage": usage,
            },
            status=status.HTTP_200_OK,
        )


class StoreNotificationsAPIView(APIView):
    """List in-app notifications for the active store (SM7)."""

    permission_classes = [IsStoreMember]

    def get(self, request):
        qs = StoreNotification.objects.order_by("-created_at").limit(30)
        unread_count = StoreNotification.objects.filter(is_read=False).count()
        items = [
            {
                "id": str(n.id),
                "category": n.category,
                "title": n.title,
                "message": n.message,
                "severity": n.severity,
                "is_read": bool(n.is_read),
                "metadata": n.metadata or {},
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
            for n in qs
        ]
        return Response({"unread_count": unread_count, "results": items}, status=status.HTTP_200_OK)


class StoreNotificationReadAPIView(APIView):
    """Mark one or all store notifications as read."""

    permission_classes = [IsStoreMember]

    def post(self, request, notification_id=None):
        if notification_id:
            try:
                oid = ObjectId(notification_id)
            except (InvalidId, TypeError):
                return Response({"detail": "Invalid notification ID."}, status=status.HTTP_400_BAD_REQUEST)
            notif = StoreNotification.objects(id=oid).first()
            if not notif:
                return Response({"detail": "Notification not found."}, status=status.HTTP_404_NOT_FOUND)
            notif.is_read = True
            notif.save()
            return Response({"id": str(notif.id), "is_read": True}, status=status.HTTP_200_OK)

        StoreNotification.objects.filter(is_read=False).update(set__is_read=True)
        return Response({"all_read": True}, status=status.HTTP_200_OK)


def _serialize_support_request(req: SupportRequest) -> dict:
    return {
        "id": str(req.id),
        "store_id": req.store_id,
        "request_type": req.request_type,
        "subject": req.subject,
        "message": req.message,
        "status": req.status,
        "resolution_note": req.resolution_note,
        "requester_email": req.requester_email,
        "created_at": req.created_at.isoformat() if req.created_at else None,
        "updated_at": req.updated_at.isoformat() if req.updated_at else None,
    }


class SupportRequestListCreateAPIView(APIView):
    """Submit and view support, data export, or account cancellation/deletion requests (OWN-M15)."""

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsStoreManager()]
        return [IsStoreMember()]

    def get(self, request):
        qs = SupportRequest.objects.order_by("-created_at").limit(50)
        return Response([_serialize_support_request(r) for r in qs], status=status.HTTP_200_OK)

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        req_type = (data.get("request_type") or "SUPPORT").strip().upper()
        subject = (data.get("subject") or "").strip()
        message = (data.get("message") or "").strip()

        if req_type not in SupportRequest.REQUEST_TYPES:
            return Response(
                {"request_type": [f"Must be one of {SupportRequest.REQUEST_TYPES}."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if req_type == "ACCOUNT_DELETION" and request.tenant_role != "OWNER":
            return Response(
                {"detail": "Only the Store Owner can submit an account cancellation or deletion request."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if not subject:
            return Response({"subject": ["Subject is required."]}, status=status.HTTP_400_BAD_REQUEST)

        store_id = str(request.tenant.id)
        req_doc = SupportRequest(
            store_id=store_id,
            user_id=str(request.user.id),
            requester_email=getattr(request.user, "email", "") or request.user.username,
            request_type=req_type,
            subject=subject,
            message=message,
            status="OPEN",
        )
        req_doc.save()

        record_platform_audit(
            action=f"SUPPORT_REQUEST_{req_type}",
            entity_type="SupportRequest",
            entity_id=str(req_doc.id),
            store_id=store_id,
            after={"subject": subject, "request_type": req_type},
            request=request,
        )
        return Response(_serialize_support_request(req_doc), status=status.HTTP_201_CREATED)


class ShopDataExportAPIView(APIView):
    """Authenticated Owner data export bundle scoped strictly to active store (OWN-M15)."""

    permission_classes = [IsStoreOwner]

    def get(self, request):
        store = request.tenant
        store_id = str(store.id)
        profile = StoreProfile.objects(store_id=store_id).first()

        categories = [{"id": str(c.id), "name": c.name} for c in Category.objects.all()]
        subcategories = [
            {"id": str(s.id), "name": s.name, "category_id": str(s.category.id) if s.category else None}
            for s in SubCategory.objects.all()
        ]
        products = [
            {
                "id": str(p.id),
                "name": p.name,
                "sku": p.sku,
                "barcode": p.barcode,
                "hsn_code": p.hsn_code,
                "cost_price": str(p.cost_price),
                "selling_price": str(p.selling_price),
                "gst_rate": str(p.gst_rate),
                "stock_qty": p.stock_qty,
                "is_active": bool(p.is_active),
            }
            for p in Product.objects.all()
        ]
        customers = [
            {
                "id": str(c.id),
                "name": c.name,
                "phone": c.phone,
                "email": c.email,
                "address": c.address,
            }
            for c in Customer.objects.all()
        ]
        invoices = [
            {
                "id": str(inv.id),
                "invoice_no": inv.invoice_no,
                "status": getattr(inv, "status", "COMPLETED"),
                "customer_name": inv.customer_name,
                "customer_phone": inv.customer_phone,
                "payment_method": inv.payment_method,
                "is_gst_enabled": bool(inv.is_gst_enabled),
                "subtotal": str(inv.subtotal),
                "tax_amount": str(inv.tax_amount),
                "discount_amount": str(inv.discount_amount),
                "total": str(inv.total),
                "created_at": inv.created_at.isoformat() if inv.created_at else None,
                "items": [
                    {
                        "name": it.name,
                        "sku": it.sku,
                        "qty": it.qty,
                        "unit_price": str(it.unit_price),
                        "gst_rate": str(it.gst_rate),
                        "line_total": str(it.line_total),
                    }
                    for it in inv.items
                ],
            }
            for inv in Invoice.objects.order_by("-created_at")
        ]

        bundle = {
            "exported_at": datetime.utcnow().isoformat(),
            "store": {
                "id": store_id,
                "name": store.name,
                "slug": store.slug,
                "status": store.status,
                "gst_enabled": bool(profile.gst_enabled) if profile else False,
                "gstin": profile.gstin if profile else "",
            },
            "counts": {
                "categories": len(categories),
                "products": len(products),
                "customers": len(customers),
                "invoices": len(invoices),
            },
            "categories": categories,
            "subcategories": subcategories,
            "products": products,
            "customers": customers,
            "invoices": invoices,
        }

        record_platform_audit(
            action="SHOP_DATA_EXPORTED",
            entity_type="Store",
            entity_id=store_id,
            store_id=store_id,
            after=bundle["counts"],
            request=request,
        )

        response = HttpResponse(
            json.dumps(bundle, indent=2),
            content_type="application/json; charset=utf-8",
        )
        response["Content-Disposition"] = f'attachment; filename="{store.slug}-data-export.json"'
        return response
