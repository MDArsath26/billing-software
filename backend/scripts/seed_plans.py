"""Idempotent script to seed default SaaS subscription plans aligned with BUSINESS_POLICIES.md V1.0.

Usage:
    cd backend && ./venv/bin/python scripts/seed_plans.py
"""

import os
import sys
from decimal import Decimal
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from tenants.models import SubscriptionPlan  # noqa: E402

DEFAULT_PLANS = [
    {
        "name": "Free",
        "code": "FREE",
        "description": "Free-core launch plan with essential retail billing, inventory, and reporting.",
        "price": Decimal("0.00"),
        "billing_interval": "MONTHLY",
        "features": {
            "custom_logo": False,
            "clothing_variants": True,
            "thermal_printing": True,
            "advanced_reports": False,
            "export_excel": False,
            "multi_user": False,
            "barcode_scanner_mode": True,
        },
        "limits": {
            "product_limit": 100,
            "staff_limit": 1,
            "monthly_invoices": 300,
        },
    },
    {
        "name": "Starter",
        "code": "STARTER",
        "description": "Entry paid tier for growing retail shops with custom branding and multi-staff support.",
        "price": Decimal("199.00"),
        "billing_interval": "MONTHLY",
        "features": {
            "custom_logo": True,
            "clothing_variants": True,
            "thermal_printing": True,
            "advanced_reports": False,
            "export_excel": True,
            "multi_user": True,
            "barcode_scanner_mode": True,
        },
        "limits": {
            "product_limit": 500,
            "staff_limit": 3,
            "monthly_invoices": 1000,
        },
    },
    {
        "name": "Pro",
        "code": "PRO",
        "description": "Full apparel POS suite with advanced profit reports, exports, and multi-staff teams.",
        "price": Decimal("499.00"),
        "billing_interval": "MONTHLY",
        "features": {
            "custom_logo": True,
            "clothing_variants": True,
            "thermal_printing": True,
            "advanced_reports": True,
            "export_excel": True,
            "multi_user": True,
            "barcode_scanner_mode": True,
        },
        "limits": {
            "product_limit": 2000,
            "staff_limit": 10,
            "monthly_invoices": 5000,
        },
    },
    {
        "name": "Enterprise",
        "code": "ENTERPRISE",
        "description": "High-volume retail tier with unlimited products, staff, and monthly invoices.",
        "price": Decimal("899.00"),
        "billing_interval": "MONTHLY",
        "features": {
            "custom_logo": True,
            "clothing_variants": True,
            "thermal_printing": True,
            "advanced_reports": True,
            "export_excel": True,
            "multi_user": True,
            "barcode_scanner_mode": True,
        },
        "limits": {
            "product_limit": -1,
            "staff_limit": -1,
            "monthly_invoices": -1,
        },
    },
]


def seed_default_plans():
    created_count = 0
    updated_count = 0
    for spec in DEFAULT_PLANS:
        existing = SubscriptionPlan.objects(code=spec["code"]).first()
        if existing:
            existing.name = spec["name"]
            existing.description = spec["description"]
            existing.price = spec["price"]
            existing.billing_interval = spec["billing_interval"]
            existing.features = spec["features"]
            existing.limits = spec["limits"]
            existing.is_active = True
            existing.is_archived = False
            existing.save()
            updated_count += 1
            print(f"Updated plan: {spec['name']} ({spec['code']}) - ₹{spec['price']}/mo")
        else:
            plan = SubscriptionPlan(**spec, is_active=True, is_archived=False)
            plan.save()
            created_count += 1
            print(f"Created plan: {spec['name']} ({spec['code']}) - ₹{spec['price']}/mo")

    print(f"Done. Created={created_count}, Updated={updated_count}")


if __name__ == "__main__":
    seed_default_plans()
