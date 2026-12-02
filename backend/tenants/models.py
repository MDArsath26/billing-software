import re
from datetime import datetime
from mongoengine import (
    BooleanField,
    DateTimeField,
    DecimalField,
    DictField,
    Document,
    StringField,
)
from mongoengine.errors import ValidationError

SLUG_REGEX = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

STORE_STATUS_CHOICES = (
    "ACTIVE",
    "TRIAL",
    "GRACE",
    "SUSPENDED",
    "EXPIRED",
    "PENDING_DELETION",
    "DELETED",
)

ALLOWED_STATUS_TRANSITIONS = {
    "ACTIVE": {"TRIAL", "GRACE", "SUSPENDED", "EXPIRED", "PENDING_DELETION"},
    "TRIAL": {"ACTIVE", "GRACE", "SUSPENDED", "EXPIRED", "PENDING_DELETION"},
    "GRACE": {"ACTIVE", "SUSPENDED", "EXPIRED", "PENDING_DELETION"},
    "SUSPENDED": {"ACTIVE", "GRACE", "EXPIRED", "PENDING_DELETION"},
    "EXPIRED": {"ACTIVE", "TRIAL", "GRACE", "SUSPENDED", "PENDING_DELETION"},
    "PENDING_DELETION": {"ACTIVE", "SUSPENDED", "DELETED"},
    "DELETED": set(),
}

REASON_REQUIRED_STATUSES = {"SUSPENDED", "PENDING_DELETION", "DELETED"}

BILLING_INTERVAL_CHOICES = ("MONTHLY", "YEARLY", "LIFETIME")

DEFAULT_PLAN_FEATURES = {
    "custom_logo": False,
    "clothing_variants": True,
    "thermal_printing": True,
    "advanced_reports": False,
    "export_excel": False,
    "multi_user": False,
    "barcode_scanner_mode": True,
}

DEFAULT_PLAN_LIMITS = {
    "product_limit": 100,
    "staff_limit": 1,
    "monthly_invoices": 300,
}


class SubscriptionPlan(Document):
    """Defines a SaaS subscription tier with feature flags and numeric quotas."""

    name = StringField(required=True, max_length=100)
    code = StringField(required=True, unique=True, max_length=50)
    description = StringField(default="", max_length=500)
    is_active = BooleanField(default=True)
    is_archived = BooleanField(default=False)
    price = DecimalField(default=0, precision=2, min_value=0)
    billing_interval = StringField(choices=BILLING_INTERVAL_CHOICES, default="MONTHLY")
    features = DictField(default=lambda: dict(DEFAULT_PLAN_FEATURES))
    limits = DictField(default=lambda: dict(DEFAULT_PLAN_LIMITS))
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    meta = {
        "collection": "subscription_plans",
        "indexes": ["code", "is_active", "is_archived"],
        "ordering": ["price", "created_at"],
    }

    def clean(self):
        if self.code:
            self.code = self.code.strip().upper()
        self.updated_at = datetime.utcnow()


class Store(Document):
    """Represents an independent retail business tenant on the platform."""

    name = StringField(required=True, max_length=150)
    slug = StringField(required=True, unique=True, max_length=100)
    status = StringField(choices=STORE_STATUS_CHOICES, default="ACTIVE", required=True)
    status_reason = StringField(default="", max_length=500)
    subscription_plan_id = StringField(required=True)
    plan_starts_at = DateTimeField(default=datetime.utcnow)
    plan_expires_at = DateTimeField(null=True)
    plan_overrides = DictField(default=lambda: {"features": {}, "limits": {}})
    currency = StringField(default="INR", max_length=10)
    time_zone = StringField(default="Asia/Kolkata", max_length=64)
    is_deleted = BooleanField(default=False)
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    meta = {
        "collection": "stores",
        "indexes": ["slug", "status", "subscription_plan_id", "created_at"],
        "ordering": ["-created_at"],
    }

    def clean(self):
        if self.slug:
            self.slug = self.slug.strip().lower()
            if not SLUG_REGEX.match(self.slug):
                raise ValidationError(
                    "Slug must contain only lowercase letters, numbers, and hyphens."
                )
        if self.plan_overrides is None:
            self.plan_overrides = {"features": {}, "limits": {}}
        self.updated_at = datetime.utcnow()


class PlatformConfig(Document):
    """Singleton platform-wide configuration and maintenance controls."""

    config_key = StringField(default="default", unique=True)
    platform_name = StringField(default="Billing SaaS", max_length=150)
    support_email = StringField(default="", max_length=200)
    support_phone = StringField(default="", max_length=30)
    maintenance_mode = BooleanField(default=False)
    maintenance_message = StringField(
        default="Platform is undergoing scheduled maintenance. Please try again shortly.",
        max_length=500,
    )
    allow_new_registrations = BooleanField(default=False)
    updated_at = DateTimeField(default=datetime.utcnow)
    updated_by = StringField(default="")

    meta = {
        "collection": "platform_config",
        "indexes": ["config_key"],
    }

    @classmethod
    def get_solo(cls):
        """Return the singleton platform config document, creating it if absent."""
        cfg = cls.objects(config_key="default").first()
        if not cfg:
            cfg = cls(config_key="default")
            cfg.save()
        return cfg

    def clean(self):
        self.updated_at = datetime.utcnow()
