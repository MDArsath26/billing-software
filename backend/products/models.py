from mongoengine import StringField, DecimalField, IntField, BooleanField, DateTimeField, ReferenceField
from datetime import datetime
from config.tenant_models import TenantScopedDocument


class Category(TenantScopedDocument):
    name = StringField(required=True)
    created_at = DateTimeField(default=datetime.utcnow)

    meta = {
        "collection": "categories",
        "indexes": [
            "store_id",
            {"fields": ["store_id", "name"], "unique": True},
        ],
    }


class SubCategory(TenantScopedDocument):
    name = StringField(required=True)
    category = ReferenceField(Category, required=True, reverse_delete_rule=2)  # 2 = DENY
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
    name = StringField(required=True)
    sku = StringField(required=True)
    barcode = StringField(null=True)
    hsn_code = StringField(null=True)

    category = ReferenceField(Category, required=False)  # Making optional for migration, frontend will enforce
    subcategory = ReferenceField(SubCategory, required=False)

    cost_price = DecimalField(required=True, precision=2, min_value=0)
    selling_price = DecimalField(required=True, precision=2, min_value=0)

    gst_rate = DecimalField(default=0, precision=2, min_value=0)
    stock_qty = IntField(default=0, min_value=0)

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
