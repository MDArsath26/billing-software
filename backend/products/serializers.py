from rest_framework import serializers
from .models import Category, Product, ProductVariant, StockMovement, SubCategory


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
    name = serializers.CharField(max_length=200)
    sku = serializers.CharField(max_length=100)
    barcode = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    hsn_code = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    category_id = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    subcategory_id = serializers.CharField(required=False, allow_null=True, allow_blank=True)

    category_name = serializers.SerializerMethodField()
    subcategory_name = serializers.SerializerMethodField()

    cost_price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    selling_price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)

    gst_rate = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, required=False, default=0)
    stock_qty = serializers.IntegerField(min_value=0, required=False, default=0)
    low_stock_threshold = serializers.IntegerField(min_value=0, required=False, default=5)
    has_variants = serializers.BooleanField(required=False, default=False)

    is_active = serializers.BooleanField(required=False, default=True)
    variants = serializers.SerializerMethodField()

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

    def create(self, validated_data):
        category_id = validated_data.pop("category_id", None)
        subcategory_id = validated_data.pop("subcategory_id", None)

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
