from datetime import datetime
from typing import Any, Dict, Tuple

from bson import ObjectId
from bson.errors import InvalidId
from django.core.cache import cache

from accounts.models import StoreMembership
from config.tenant_context import tenant_scope
from products.models import Product
from sales.models import Invoice
from tenants.models import (
    DEFAULT_PLAN_FEATURES,
    DEFAULT_PLAN_LIMITS,
    Store,
    SubscriptionPlan,
)

ENTITLEMENT_CACHE_TTL_SECONDS = 300


class EntitlementService:
    """Central resolver for plan features, numeric quotas, and shop-level overrides."""

    @staticmethod
    def _cache_key(store_id: str) -> str:
        return f"store_entitlements:{store_id}"

    @classmethod
    def invalidate_store_cache(cls, store_id: str) -> None:
        cache.delete(cls._cache_key(str(store_id)))

    @classmethod
    def invalidate_plan_cache(cls, plan_id: str) -> None:
        stores = Store.objects(subscription_plan_id=str(plan_id)).only("id")
        for store in stores:
            cls.invalidate_store_cache(str(store.id))

    @classmethod
    def _resolve_plan_and_store(cls, store_id: str) -> Tuple[Store | None, SubscriptionPlan | None]:
        store = Store.objects(id=str(store_id), is_deleted=False).first()
        if not store:
            return None, None
        plan = None
        if store.subscription_plan_id:
            try:
                ObjectId(store.subscription_plan_id)
                plan = SubscriptionPlan.objects(id=store.subscription_plan_id).first()
            except (InvalidId, TypeError):
                plan = SubscriptionPlan.objects(code=str(store.subscription_plan_id).upper()).first()
        return store, plan

    @classmethod
    def get_effective_config(cls, store_id: str) -> Dict[str, Any]:
        """Return cached effective features and limits merging plan defaults with overrides."""
        store_id = str(store_id)
        cached = cache.get(cls._cache_key(store_id))
        if cached is not None:
            return cached

        store, plan = cls._resolve_plan_and_store(store_id)
        if not store:
            return {"features": {}, "limits": {}, "plan_name": None, "plan_code": None, "status": None}

        features = dict(DEFAULT_PLAN_FEATURES)
        limits = dict(DEFAULT_PLAN_LIMITS)

        if store.status == "EXPIRED":
            free_plan = SubscriptionPlan.objects(code="FREE").first()
            if free_plan:
                features.update(free_plan.features or {})
                limits.update(free_plan.limits or {})
            override_features = {}
            override_limits = {}
        else:
            if plan:
                features.update(plan.features or {})
                limits.update(plan.limits or {})

            overrides = store.plan_overrides or {}
            override_features = overrides.get("features") or {}
            override_limits = overrides.get("limits") or {}

            for key, val in override_features.items():
                if val is not None:
                    features[key] = bool(val)

            for key, val in override_limits.items():
                if val is not None:
                    limits[key] = int(val)

        resolved = {
            "store_id": store_id,
            "status": store.status,
            "plan_id": str(plan.id) if plan else store.subscription_plan_id,
            "plan_name": plan.name if plan else "Custom / Unknown",
            "plan_code": plan.code if plan else None,
            "features": features,
            "limits": limits,
            "overrides": {
                "features": override_features,
                "limits": override_limits,
            },
        }
        cache.set(cls._cache_key(store_id), resolved, ENTITLEMENT_CACHE_TTL_SECONDS)
        return resolved

    @classmethod
    def has_feature(cls, store_id: str, feature_key: str) -> bool:
        config = cls.get_effective_config(store_id)
        return bool(config.get("features", {}).get(feature_key, False))

    @classmethod
    def get_usage_metrics(cls, store_id: str) -> Dict[str, int]:
        """Compute current product, staff, and current-month invoice counts for a store."""
        store_id = str(store_id)
        now = datetime.utcnow()
        month_start = datetime(now.year, now.month, 1)

        with tenant_scope(store_id):
            product_count = Product.objects(store_id=store_id, is_active=True).count()
            monthly_invoice_count = Invoice.objects(
                store_id=store_id, created_at__gte=month_start
            ).count()
        staff_count = StoreMembership.objects(store_id=store_id, is_active=True).count()

        return {
            "product_limit": product_count,
            "staff_limit": staff_count,
            "monthly_invoices": monthly_invoice_count,
        }

    @classmethod
    def check_limit(cls, store_id: str, limit_key: str) -> Tuple[bool, int, int]:
        """Return (within_limit, current_count, max_limit). max_limit == -1 means unlimited."""
        config = cls.get_effective_config(store_id)
        limits = config.get("limits", {})
        # Support both monthly_invoices and monthly_invoice_limit alias
        if limit_key == "monthly_invoice_limit" and "monthly_invoice_limit" not in limits:
            max_limit = int(limits.get("monthly_invoices", -1))
        elif limit_key == "monthly_invoices" and "monthly_invoices" not in limits:
            max_limit = int(limits.get("monthly_invoice_limit", -1))
        else:
            max_limit = int(limits.get(limit_key, -1))

        usage = cls.get_usage_metrics(store_id)
        usage_key = "monthly_invoices" if limit_key == "monthly_invoice_limit" else limit_key
        current_count = int(usage.get(usage_key, 0))

        if max_limit == -1:
            return True, current_count, -1
        return current_count < max_limit, current_count, max_limit
