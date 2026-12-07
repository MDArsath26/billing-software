from datetime import datetime
from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import models
from mongoengine import BooleanField, DateTimeField, DictField, Document, IntField, StringField

from accounts.validators import normalize_email, normalize_phone
from config.tenant_models import TenantScopedDocument

STORE_ROLE_CHOICES = ("OWNER", "MANAGER", "CASHIER")
CHALLENGE_CHANNEL_CHOICES = (
    ("EMAIL", "Email"),
    ("PHONE", "Phone"),
)
CHALLENGE_PURPOSE_CHOICES = (
    ("VERIFY_CONTACT", "Verify Contact"),
    ("PASSWORD_RESET", "Password Reset"),
)


class SuperAdminBootstrapState(models.Model):
    """Singleton relational marker locking one-time Super Admin bootstrap after completion."""

    singleton_key = models.CharField(
        max_length=50, unique=True, default="superadmin_bootstrap"
    )
    completed = models.BooleanField(default=True)
    bootstrapped_user_id = models.IntegerField()
    bootstrapped_username = models.CharField(max_length=150)
    method = models.CharField(max_length=32, default="API")
    completed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_superadmin_bootstrap"

    def __str__(self):
        return f"SuperAdminBootstrapState(completed={self.completed}, user={self.bootstrapped_username})"


class UserIdentity(models.Model):
    """Normalized relational identity and verification state linked to Django auth.User."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="identity",
    )
    email = models.EmailField(max_length=254, unique=True, null=True, blank=True)
    email_verified = models.BooleanField(default=False)
    phone = models.CharField(max_length=20, unique=True, null=True, blank=True)
    phone_verified = models.BooleanField(default=False)
    google_sub = models.CharField(max_length=255, unique=True, null=True, blank=True)
    allow_unverified_email_login = models.BooleanField(default=False)
    registration_policy = models.CharField(max_length=32, default="LEGACY")
    initial_trial_consumed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "accounts_user_identity"
        indexes = [
            models.Index(fields=["email"], name="acct_uid_email_idx"),
            models.Index(fields=["phone"], name="acct_uid_phone_idx"),
            models.Index(fields=["google_sub"], name="acct_uid_google_idx"),
        ]

    def clean(self):
        if isinstance(self.email, str):
            self.email = normalize_email(self.email)
        if isinstance(self.phone, str):
            try:
                self.phone = normalize_phone(self.phone)
            except ValueError as exc:
                raise DjangoValidationError({"phone": [str(exc)]}) from exc
        if isinstance(self.google_sub, str):
            cleaned_sub = self.google_sub.strip()
            self.google_sub = cleaned_sub or None

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"UserIdentity(user_id={self.user_id}, email={self.email}, phone={self.phone})"


class AuthChallengeToken(models.Model):
    """Hashed, single-use, attempt-limited verification and password-reset challenge."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="auth_challenges",
    )
    channel = models.CharField(max_length=16, choices=CHALLENGE_CHANNEL_CHOICES)
    purpose = models.CharField(max_length=32, choices=CHALLENGE_PURPOSE_CHOICES)
    target = models.CharField(max_length=255, db_index=True)
    token_hash = models.CharField(max_length=128, db_index=True)
    expires_at = models.DateTimeField(db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=5)
    consumed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_auth_challenge"
        indexes = [
            models.Index(
                fields=["channel", "purpose", "target", "consumed_at"],
                name="acct_chg_lookup_idx",
            ),
        ]

    def __str__(self):
        return f"AuthChallengeToken(channel={self.channel}, purpose={self.purpose}, target={self.target})"


RECOVERY_REQUEST_STATUS_CHOICES = (
    ("PENDING", "Pending Review"),
    ("UNDER_REVIEW", "Under Review"),
    ("APPROVED", "Approved"),
    ("REJECTED", "Rejected"),
    ("COMPLETED", "Completed"),
    ("EXPIRED", "Expired"),
)


class AccountRecoveryRequest(models.Model):
    """Platform-level, non-tenant-scoped support-assisted recovery workflow for unverified accounts."""

    reference_code = models.CharField(max_length=24, unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recovery_requests",
    )
    submitted_identifier = models.CharField(max_length=254, db_index=True)
    claimed_full_name = models.CharField(max_length=150, default="")
    claimed_shop_name = models.CharField(max_length=150, default="")
    contact_email = models.EmailField(max_length=254, default="", blank=True)
    contact_phone = models.CharField(max_length=20, default="", blank=True)
    reason = models.CharField(max_length=500, default="")
    status = models.CharField(
        max_length=20,
        choices=RECOVERY_REQUEST_STATUS_CHOICES,
        default="PENDING",
        db_index=True,
    )
    evidence_checklist = models.JSONField(default=dict, blank=True)
    verification_notes = models.TextField(default="", blank=True)
    rejection_reason = models.CharField(max_length=500, default="", blank=True)
    reviewed_by = models.CharField(max_length=254, default="", blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.CharField(max_length=254, default="", blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    recovery_token_hash = models.CharField(max_length=128, default="", blank=True, db_index=True)
    token_expires_at = models.DateTimeField(null=True, blank=True)
    token_consumed_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=5)
    request_ip = models.CharField(max_length=64, default="", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "accounts_account_recovery_request"
        indexes = [
            models.Index(fields=["status", "-created_at"], name="acct_rec_status_idx"),
            models.Index(fields=["user", "status"], name="acct_rec_user_status_idx"),
        ]

    def __str__(self):
        return f"AccountRecoveryRequest(ref={self.reference_code}, status={self.status})"


class UserProfile(Document):
    user_id = StringField(required=True, unique=True)
    store_name = StringField(default="My Billing Store")
    address = StringField(default="")
    phone = StringField(default="")
    gstin = StringField(default="")
    email = StringField(default="")

    meta = {"collection": "user_profiles"}


class StoreMembership(Document):
    """Bridges Django SQLite auth_user records to MongoDB Store tenants."""

    user_id = StringField(required=True)
    store_id = StringField(required=True)
    role = StringField(choices=STORE_ROLE_CHOICES, required=True, default="OWNER")
    is_active = BooleanField(default=True)
    created_at = DateTimeField(default=datetime.utcnow)

    meta = {
        "collection": "store_memberships",
        "indexes": [
            {"fields": ["user_id", "store_id"], "unique": True},
            "store_id",
            ("store_id", "role"),
        ],
    }


class StoreProfile(Document):
    """Store-scoped business metadata, GST details, and invoice configuration."""

    store_id = StringField(required=True, unique=True)
    legal_name = StringField(default="")
    trade_name = StringField(default="")
    business_type = StringField(default="")
    gst_enabled = BooleanField(default=False)
    gstin = StringField(default="", null=True)
    tax_inclusive = BooleanField(default=False)
    gst_type = StringField(choices=("INTRA_STATE", "INTER_STATE"), default="INTRA_STATE")
    phone = StringField(default="")
    email = StringField(default="")
    address_line1 = StringField(default="")
    address_line2 = StringField(default="")
    city = StringField(default="")
    state = StringField(default="")
    state_code = StringField(default="")
    pincode = StringField(default="")
    logo_url = StringField(default="", null=True)
    invoice_prefix = StringField(default="INV", max_length=12)
    receipt_format = StringField(choices=("A4", "THERMAL_80MM", "THERMAL_58MM"), default="A4")
    low_stock_threshold = IntField(default=5, min_value=0)
    invoice_footer_notes = StringField(default="Thank you for your business!")
    invoice_terms = StringField(default="Goods once sold cannot be taken back.")
    updated_at = DateTimeField(default=datetime.utcnow)

    meta = {
        "collection": "store_profiles",
        "indexes": ["store_id"],
    }

    def clean(self):
        if self.gstin:
            self.gstin = self.gstin.strip().upper()
        if self.invoice_prefix:
            self.invoice_prefix = self.invoice_prefix.strip().upper()[:12] or "INV"
        self.updated_at = datetime.utcnow()


class StoreNotification(TenantScopedDocument):
    """Store-scoped in-app notifications for account, trial, stock, and support events."""

    category = StringField(
        choices=("SYSTEM", "TRIAL", "STOCK", "SUPPORT", "SECURITY"),
        default="SYSTEM",
    )
    title = StringField(required=True, max_length=200)
    message = StringField(required=True, max_length=1000)
    severity = StringField(choices=("INFO", "WARNING", "SUCCESS", "ERROR"), default="INFO")
    is_read = BooleanField(default=False)
    metadata = DictField(default=dict)
    created_at = DateTimeField(default=datetime.utcnow)

    meta = {
        "collection": "store_notifications",
        "indexes": ["store_id", ("store_id", "is_read"), "-created_at"],
        "ordering": ["-created_at"],
    }


class SupportRequest(TenantScopedDocument):
    """Store-scoped support, data export, and account cancellation/deletion requests."""

    REQUEST_TYPES = ("SUPPORT", "DATA_EXPORT", "ACCOUNT_DELETION")
    STATUS_CHOICES = ("OPEN", "IN_PROGRESS", "RESOLVED", "CANCELLED")

    user_id = StringField(required=True)
    requester_email = StringField(default="")
    request_type = StringField(choices=REQUEST_TYPES, default="SUPPORT", required=True)
    subject = StringField(required=True, max_length=200)
    message = StringField(default="", max_length=2000)
    status = StringField(choices=STATUS_CHOICES, default="OPEN")
    resolution_note = StringField(default="", max_length=1000)
    resolved_by = StringField(default="")
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    meta = {
        "collection": "support_requests",
        "indexes": ["store_id", "status", "request_type", "-created_at"],
        "ordering": ["-created_at"],
    }

    def clean(self):
        super().clean()
        self.updated_at = datetime.utcnow()
