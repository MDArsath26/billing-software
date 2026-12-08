from decimal import Decimal
import re
from uuid import uuid4

from rest_framework import serializers

from config.tenant_context import get_current_tenant

from .models import Category, Product, ProductVariant, StockMovement, SubCategory

_SAFE_IMAGE_DATA_RE = re.compile(
    r"^data:image/(png|jpeg|jpg|webp|gif);base64,[A-Za-z0-9+/=\s]+$",
    re.IGNORECASE,
)
_MAX_IMAGE_URL_LEN = 700_000


class CategorySerializer(serializers.Serializer):
    id = serializers.CharField(read_only=True)
    name = serializers.CharField(max_length=120)
    is_archived = serializers.BooleanField(required=False, default=False)


class SubCategorySerializer(serializers.Serializer):
    id = serializers.CharField(read_only=True)
    name = serializers.CharField(max_length=120)
    category_id = serializers.CharField(write_only=True)
    is_archived = serializers.BooleanField(required=False, default=False)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if instance.category:
            data["category_id"] = str(instance.category.id)
        return data


class ProductVariantSerializer(serializers.Serializer):
    id = serializers.CharField(read_only=True)
    product_id = serializers.SerializerMethodField()
    size = serializers.CharField(required=False, allow_blank=True, default="")
    colour = serializers.CharField(required=False, allow_blank=True, default="")
    attributes = serializers.DictField(required=False, default=dict)
    sku = serializers.CharField(max_length=100)
    barcode = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    cost_price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    selling_price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    stock_qty = serializers.IntegerField(min_value=0, required=False, default=0)
    is_active = serializers.BooleanField(required=False, default=True)

    def get_product_id(self, obj):
        return str(obj.product.id) if obj.product else None


class ProductSerializer(serializers.Serializer):
    id = serializers.CharField(read_only=True)
    name = serializers.CharField(max_length=200, trim_whitespace=True)
    sku = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)
    barcode = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    hsn_code = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    category_id = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    subcategory_id = serializers.CharField(required=False, allow_null=True, allow_blank=True)

    category_name = serializers.SerializerMethodField()
    subcategory_name = serializers.SerializerMethodField()

    cost_price = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0,
        required=False,
        allow_null=True,
        default=Decimal("0.00"),
    )
    selling_price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)

    gst_rate = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, required=False, default=0)
    stock_qty = serializers.IntegerField(min_value=0, required=False, default=0)
    low_stock_threshold = serializers.IntegerField(min_value=0, required=False, default=5)
    has_variants = serializers.BooleanField(required=False, default=False)
    image_url = serializers.CharField(required=False, allow_blank=True, allow_null=True, default="")

    is_active = serializers.BooleanField(required=False, default=True)
    variants = serializers.SerializerMethodField()

    def validate_name(self, value):
        cleaned = (value or "").strip()
        if not cleaned:
            raise serializers.ValidationError("Item name is required.")
        return cleaned

    def validate_cost_price(self, value):
        if value is None:
            return Decimal("0.00")
        return value

    def validate_image_url(self, value):
        if not value:
            return ""
        cleaned = str(value).strip()
        if not cleaned:
            return ""
        if len(cleaned) > _MAX_IMAGE_URL_LEN:
            raise serializers.ValidationError("Product image must be smaller than 500 KB.")
        lower = cleaned.lower()
        if lower.startswith(("https://", "http://")):
            return cleaned
        if _SAFE_IMAGE_DATA_RE.match(cleaned):
            return cleaned
        raise serializers.ValidationError(
            "Image must be a valid HTTP/HTTPS URL or PNG/JPEG/WEBP/GIF image upload."
        )

    def get_category_name(self, obj):
        return obj.category.name if obj.category else None

    def get_subcategory_name(self, obj):
        return obj.subcategory.name if obj.subcategory else None

    def get_variants(self, obj):
        if not getattr(obj, "has_variants", False):
            return []
        qs = ProductVariant.objects(product=obj.id, is_active=True)
        return [ProductVariantSerializer(v).data for v in qs]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if instance.category:
            data["category_id"] = str(instance.category.id)
        if instance.subcategory:
            data["subcategory_id"] = str(instance.subcategory.id)
        return data

    def _generate_unique_sku(self) -> str:
        store_id = get_current_tenant()
        for _ in range(8):
            candidate = f"ITM-{uuid4().hex[:8].upper()}"
            if not store_id or not Product.objects(store_id=store_id, sku=candidate).first():
                return candidate
        return f"ITM-{uuid4().hex[:12].upper()}"

    def create(self, validated_data):
        category_id = validated_data.pop("category_id", None)
        subcategory_id = validated_data.pop("subcategory_id", None)

        raw_sku = (validated_data.get("sku") or "").strip()
        validated_data["sku"] = raw_sku or self._generate_unique_sku()
        if validated_data.get("cost_price") is None:
            validated_data["cost_price"] = Decimal("0.00")
        if validated_data.get("image_url") is None:
            validated_data["image_url"] = ""

        product = Product(**validated_data)

        if category_id:
            product.category = Category.objects.get(id=category_id)
        if subcategory_id:
            product.subcategory = SubCategory.objects.get(id=subcategory_id)

        product.save()
        return product

    def update(self, instance, validated_data):
        category_id = validated_data.pop("category_id", None)
        subcategory_id = validated_data.pop("subcategory_id", None)

        if "sku" in validated_data:
            cleaned_sku = (validated_data["sku"] or "").strip()
            if cleaned_sku:
                validated_data["sku"] = cleaned_sku
            else:
                validated_data.pop("sku")

        if "cost_price" in validated_data and validated_data["cost_price"] is None:
            validated_data.pop("cost_price")

        if "image_url" in validated_data and validated_data["image_url"] is None:
            validated_data["image_url"] = ""

        if category_id is not None:
            instance.category = Category.objects.get(id=category_id) if category_id else None

        if subcategory_id is not None:
            instance.subcategory = SubCategory.objects.get(id=subcategory_id) if subcategory_id else None

        for k, v in validated_data.items():
            setattr(instance, k, v)
        instance.save()
        return instance


class StockMovementSerializer(serializers.Serializer):
    id = serializers.CharField(read_only=True)
    product_id = serializers.CharField()
    variant_id = serializers.CharField(allow_null=True)
    product_name = serializers.CharField()
    sku = serializers.CharField()
    movement_type = serializers.CharField()
    quantity_delta = serializers.IntegerField()
    before_qty = serializers.IntegerField()
    after_qty = serializers.IntegerField()
    reason = serializers.CharField()
    reference_type = serializers.CharField()
    reference_id = serializers.CharField()
    actor_id = serializers.CharField()
    actor_email = serializers.CharField()
    created_at = serializers.DateTimeField()
