from datetime import datetime
from mongoengine import (
    BooleanField,
    DateTimeField,
    DecimalField,
    DictField,
    IntField,
    ReferenceField,
    StringField,
)
from config.tenant_models import TenantScopedDocument


class Category(TenantScopedDocument):
    name = StringField(required=True, max_length=120)
    is_archived = BooleanField(default=False)
    created_at = DateTimeField(default=datetime.utcnow)

    meta = {
        "collection": "categories",
        "indexes": [
            "store_id",
            {"fields": ["store_id", "name"], "unique": True},
        ],
    }


class SubCategory(TenantScopedDocument):
    name = StringField(required=True, max_length=120)
    category = ReferenceField(Category, required=True, reverse_delete_rule=2)  # 2 = DENY
    is_archived = BooleanField(default=False)
    created_at = DateTimeField(default=datetime.utcnow)

    meta = {
        "collection": "subcategories",
        "indexes": [
            "store_id",
            ("store_id", "category"),
            {"fields": ["store_id", "category", "name"], "unique": True},
        ],
    }


class Product(TenantScopedDocument):
    name = StringField(required=True, max_length=200)
    sku = StringField(required=True, max_length=100)
    barcode = StringField(null=True, max_length=100)
    hsn_code = StringField(null=True, max_length=30)

    category = ReferenceField(Category, required=False)
    subcategory = ReferenceField(SubCategory, required=False)

    cost_price = DecimalField(default=0, precision=2, min_value=0)
    selling_price = DecimalField(required=True, precision=2, min_value=0)

    gst_rate = DecimalField(default=0, precision=2, min_value=0)
    stock_qty = IntField(default=0, min_value=0)
    low_stock_threshold = IntField(default=5, min_value=0)
    has_variants = BooleanField(default=False)
    image_url = StringField(default="", max_length=750000)

    is_active = BooleanField(default=True)
    created_at = DateTimeField(default=datetime.utcnow)

    meta = {
        "collection": "products",
        "indexes": [
            {"fields": ["store_id", "sku"], "unique": True},
            ("store_id", "barcode"),
            ("store_id", "created_at"),
        ],
    }


class ProductVariant(TenantScopedDocument):
    """Clothing / retail sellable variant (size, colour, extensible attributes) with own SKU/price/stock."""

    product = ReferenceField(Product, required=True, reverse_delete_rule=2)
    size = StringField(default="", max_length=40)
    colour = StringField(default="", max_length=60)
    attributes = DictField(default=dict)
    sku = StringField(required=True, max_length=100)
    barcode = StringField(null=True, max_length=100)
    cost_price = DecimalField(required=True, precision=2, min_value=0)
    selling_price = DecimalField(required=True, precision=2, min_value=0)
    stock_qty = IntField(default=0, min_value=0)
    is_active = BooleanField(default=True)
    created_at = DateTimeField(default=datetime.utcnow)

    meta = {
        "collection": "product_variants",
        "indexes": [
            {"fields": ["store_id", "sku"], "unique": True},
            ("store_id", "product"),
            ("store_id", "barcode"),
        ],
    }


class StockMovement(TenantScopedDocument):
    """Immutable inventory ledger capturing every stock change with actor, reason, and before/after balances."""

    MOVEMENT_TYPES = (
        "OPENING",
        "PURCHASE",
        "SALE",
        "RETURN",
        "CANCELLATION",
        "ADJUSTMENT",
        "CORRECTION",
    )

    product_id = StringField(required=True)
    variant_id = StringField(null=True, default=None)
    product_name = StringField(required=True)
    sku = StringField(required=True)
    movement_type = StringField(choices=MOVEMENT_TYPES, required=True)
    quantity_delta = IntField(required=True)
    before_qty = IntField(required=True)
    after_qty = IntField(required=True)
    reason = StringField(default="", max_length=500)
    reference_type = StringField(default="", max_length=64)
    reference_id = StringField(default="", max_length=64)
    actor_id = StringField(required=True)
    actor_email = StringField(default="")
    created_at = DateTimeField(default=datetime.utcnow)

    meta = {
        "collection": "stock_movements",
        "indexes": [
            "store_id",
            ("store_id", "product_id", "-created_at"),
            ("store_id", "variant_id", "-created_at"),
            ("store_id", "-created_at"),
        ],
        "ordering": ["-created_at"],
    }
