from datetime import datetime
from django.db import models
from mongoengine import BooleanField, DateTimeField, Document, StringField

STORE_ROLE_CHOICES = ("OWNER", "MANAGER", "CASHIER")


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
