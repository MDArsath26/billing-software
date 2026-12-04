from datetime import datetime
from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import models
from mongoengine import BooleanField, DateTimeField, Document, StringField

from accounts.validators import normalize_email, normalize_phone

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
    gstin = StringField(default="", null=True)
    phone = StringField(default="")
    email = StringField(default="")
    address_line1 = StringField(default="")
    address_line2 = StringField(default="")
    city = StringField(default="")
    state = StringField(default="")
    state_code = StringField(default="")
    pincode = StringField(default="")
    logo_url = StringField(default="", null=True)
    invoice_footer_notes = StringField(default="Thank you for your business!")
    invoice_terms = StringField(default="Goods once sold cannot be taken back.")
    updated_at = DateTimeField(default=datetime.utcnow)

    meta = {
        "collection": "store_profiles",
        "indexes": ["store_id"],
    }

    def clean(self):
        self.updated_at = datetime.utcnow()
