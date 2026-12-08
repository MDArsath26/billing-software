import re

from bson import ObjectId
from bson.errors import InvalidId
from django.conf import settings
from mongoengine.errors import DoesNotExist, NotUniqueError, ValidationError
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import CanAdjustInventory, CanManageProducts
from config.audit_logger import record_platform_audit
from tenants.services.entitlement_service import EntitlementService

from .models import Category, Product, ProductVariant, StockMovement, SubCategory
from .serializers import (
    CategorySerializer,
    ProductSerializer,
    ProductVariantSerializer,
    StockMovementSerializer,
    SubCategorySerializer,
)
from .services.inventory import (
    InsufficientStockError,
    atomic_adjust_stock,
    record_opening_stock_movement,
    sync_parent_product_stock,
)


class CategoryListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, CanManageProducts]

    def get(self, request):
        include_archived = request.query_params.get("include_archived") == "true"
        qs = Category.objects.all() if include_archived else Category.objects(is_archived__ne=True)
        serializer = CategorySerializer(qs, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = CategorySerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        try:
            category = Category(name=serializer.validated_data["name"].strip())
            category.save()
            record_platform_audit(
                action="CATEGORY_CREATED",
                entity_type="Category",
                entity_id=str(category.id),
                store_id=str(request.tenant.id),
                after={"name": category.name},
                request=request,
            )
            return Response(CategorySerializer(category).data, status=status.HTTP_201_CREATED)
        except NotUniqueError:
            return Response({"name": ["Category already exists."]}, status=status.HTTP_400_BAD_REQUEST)


class CategoryDetailAPIView(APIView):
    permission_classes = [IsAuthenticated, CanManageProducts]

    def get_object(self, category_id):
        return Category.objects.get(id=category_id)

    def put(self, request, category_id):
        try:
            category = self.get_object(category_id)
        except (DoesNotExist, ValidationError, InvalidId):
            return Response(status=status.HTTP_404_NOT_FOUND)

        name = (request.data.get("name") or "").strip()
        if not name and "is_archived" not in request.data:
            return Response({"name": ["Category name is required."]}, status=status.HTTP_400_BAD_REQUEST)

        before = {"name": category.name, "is_archived": bool(category.is_archived)}
        if name:
            category.name = name
        if "is_archived" in request.data:
            category.is_archived = bool(request.data["is_archived"])
        try:
            category.save()
        except NotUniqueError:
            return Response({"name": ["Category already exists."]}, status=status.HTTP_400_BAD_REQUEST)

        record_platform_audit(
            action="CATEGORY_UPDATED",
            entity_type="Category",
            entity_id=str(category.id),
            store_id=str(request.tenant.id),
            before=before,
            after={"name": category.name, "is_archived": bool(category.is_archived)},
            request=request,
        )
        return Response(CategorySerializer(category).data, status=status.HTTP_200_OK)

    def patch(self, request, category_id):
        return self.put(request, category_id)

    def delete(self, request, category_id):
        try:
            category = self.get_object(category_id)
        except (DoesNotExist, ValidationError, InvalidId):
            return Response(status=status.HTTP_404_NOT_FOUND)

        if SubCategory.objects(category=category).first():
            return Response(
                {"detail": "Cannot delete category while subcategories depend on it."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if Product.objects(category=category).first():
            return Response(
                {"detail": "Cannot delete category while products reference it. Reassign or archive products first."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            category.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class SubCategoryListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, CanManageProducts]

    def get(self, request):
        category_id = request.query_params.get("category_id")
        if category_id:
            qs = SubCategory.objects.filter(category=category_id, is_archived__ne=True)
        else:
            qs = SubCategory.objects.filter(is_archived__ne=True)

        serializer = SubCategorySerializer(qs, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = SubCategorySerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        try:
            category = Category.objects.get(id=serializer.validated_data["category_id"])
            subcategory = SubCategory(
                name=serializer.validated_data["name"].strip(),
                category=category,
            )
            subcategory.save()
            return Response(SubCategorySerializer(subcategory).data, status=status.HTTP_201_CREATED)
        except (DoesNotExist, ValidationError, InvalidId):
            return Response({"category_id": ["Category not found."]}, status=status.HTTP_400_BAD_REQUEST)
        except NotUniqueError:
            return Response(
                {"name": ["Subcategory already exists in this category."]},
                status=status.HTTP_400_BAD_REQUEST,
            )


class SubCategoryDetailAPIView(APIView):
    permission_classes = [IsAuthenticated, CanManageProducts]

    def put(self, request, subcategory_id):
        try:
            sub = SubCategory.objects.get(id=subcategory_id)
        except (DoesNotExist, ValidationError, InvalidId):
            return Response(status=status.HTTP_404_NOT_FOUND)

        name = (request.data.get("name") or "").strip()
        if name:
            sub.name = name
        if "is_archived" in request.data:
            sub.is_archived = bool(request.data["is_archived"])
        try:
            sub.save()
        except NotUniqueError:
            return Response(
                {"name": ["Subcategory already exists in this category."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(SubCategorySerializer(sub).data, status=status.HTTP_200_OK)

    def delete(self, request, subcategory_id):
        try:
            sub = SubCategory.objects.get(id=subcategory_id)
        except (DoesNotExist, ValidationError, InvalidId):
            return Response(status=status.HTTP_404_NOT_FOUND)

        if Product.objects(subcategory=sub).first():
            return Response(
                {"detail": "Cannot delete subcategory while products reference it."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        sub.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProductListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, CanManageProducts]

    def get(self, request):
        category_id = request.query_params.get("category_id")
        subcategory_id = request.query_params.get("subcategory_id")
        include_archived = request.query_params.get("include_archived") == "true"
        search = (request.query_params.get("search") or "").strip()

        qs = Product.objects.order_by("-created_at")
        if not include_archived:
            qs = qs.filter(is_active=True)

        if category_id:
            qs = qs.filter(category=category_id)
        if subcategory_id:
            qs = qs.filter(subcategory=subcategory_id)
        if search:
            escaped = re.escape(search)
            qs = qs.filter(
                __raw__={
                    "$or": [
                        {"name": {"$regex": escaped, "$options": "i"}},
                        {"sku": {"$regex": escaped, "$options": "i"}},
                        {"barcode": {"$regex": escaped, "$options": "i"}},
                    ]
                }
            )

        data = [ProductSerializer(p).data for p in qs]
        return Response(data)

    def post(self, request):
        store_id = str(request.tenant.id)
        if getattr(settings, "ENFORCE_SUBSCRIPTION_LIMITS", False):
            within, used, max_limit = EntitlementService.check_limit(store_id, "product_limit")
            if not within:
                return Response(
                    {
                        "detail": f"Product limit reached ({used}/{max_limit}). Upgrade your plan to add more products.",
                        "code": "PRODUCT_LIMIT_REACHED",
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

        serializer = ProductSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        try:
            product = serializer.save()
        except NotUniqueError:
            return Response({"sku": ["SKU already exists."]}, status=status.HTTP_400_BAD_REQUEST)
        except (DoesNotExist, ValidationError, InvalidId):
            return Response(
                {"detail": "Category or Subcategory not found."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        variants_payload = request.data.get("variants") if isinstance(request.data, dict) else None
        if isinstance(variants_payload, list) and len(variants_payload) > 0:
            product.has_variants = True
            product.save()
            for v_in in variants_payload:
                v_ser = ProductVariantSerializer(data=v_in)
                if not v_ser.is_valid():
                    return Response(v_ser.errors, status=status.HTTP_400_BAD_REQUEST)
                try:
                    variant = ProductVariant(product=product, **v_ser.validated_data)
                    variant.save()
                    record_opening_stock_movement(
                        store_id=store_id, product=product, variant=variant, actor=request.user
                    )
                except NotUniqueError:
                    return Response(
                        {"sku": [f"Variant SKU {v_in.get('sku')} already exists."]},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
            sync_parent_product_stock(store_id, str(product.id))
            product.reload()
        else:
            record_opening_stock_movement(store_id=store_id, product=product, actor=request.user)

        EntitlementService.invalidate_store_cache(store_id)
        record_platform_audit(
            action="PRODUCT_CREATED",
            entity_type="Product",
            entity_id=str(product.id),
            store_id=store_id,
            after={
                "name": product.name,
                "sku": product.sku,
                "selling_price": str(product.selling_price),
                "stock_qty": product.stock_qty,
            },
            request=request,
        )

        return Response(ProductSerializer(product).data, status=status.HTTP_201_CREATED)


class ProductDetailAPIView(APIView):
    permission_classes = [IsAuthenticated, CanManageProducts]

    def get_object(self, product_id: str):
        return Product.objects.get(id=product_id)

    def get(self, request, product_id):
        try:
            product = self.get_object(product_id)
        except (DoesNotExist, ValidationError, InvalidId):
            return Response({"detail": "Product not found."}, status=status.HTTP_404_NOT_FOUND)

        return Response(ProductSerializer(product).data)

    def put(self, request, product_id):
        try:
            product = self.get_object(product_id)
        except (DoesNotExist, ValidationError, InvalidId):
            return Response({"detail": "Product not found."}, status=status.HTTP_404_NOT_FOUND)

        old_stock = int(product.stock_qty or 0)
        before = {
            "name": product.name,
            "selling_price": str(product.selling_price),
            "cost_price": str(product.cost_price),
            "stock_qty": old_stock,
            "is_active": bool(product.is_active),
        }
        serializer = ProductSerializer(product, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        requested_stock = serializer.validated_data.pop("stock_qty", None)
        if (
            requested_stock is not None
            and getattr(product, "has_variants", False)
            and int(requested_stock) != old_stock
        ):
            return Response(
                {"stock_qty": ["Stock for variant products must be adjusted per variant."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            product = serializer.save()
        except NotUniqueError:
            return Response({"sku": ["SKU already exists."]}, status=status.HTTP_400_BAD_REQUEST)
        except (DoesNotExist, ValidationError, InvalidId):
            return Response(
                {"detail": "Category or Subcategory not found."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        store_id = str(request.tenant.id)
        if (
            requested_stock is not None
            and not getattr(product, "has_variants", False)
            and int(requested_stock) != old_stock
        ):
            delta = int(requested_stock) - old_stock
            try:
                atomic_adjust_stock(
                    store_id=store_id,
                    product_id=str(product.id),
                    delta=delta,
                    movement_type="ADJUSTMENT",
                    reason="Product stock update",
                    reference_type="Product",
                    reference_id=str(product.id),
                    actor=request.user,
                )
            except InsufficientStockError as exc:
                return Response({"stock_qty": [str(exc)]}, status=status.HTTP_400_BAD_REQUEST)
            product.reload()

        EntitlementService.invalidate_store_cache(store_id)
        record_platform_audit(
            action="PRODUCT_UPDATED",
            entity_type="Product",
            entity_id=str(product.id),
            store_id=store_id,
            before=before,
            after={
                "name": product.name,
                "selling_price": str(product.selling_price),
                "cost_price": str(product.cost_price),
                "stock_qty": int(product.stock_qty or 0),
                "is_active": bool(product.is_active),
            },
            request=request,
        )
        return Response(ProductSerializer(product).data)

    def patch(self, request, product_id):
        return self.put(request, product_id)

    def delete(self, request, product_id):
        try:
            product = self.get_object(product_id)
        except (DoesNotExist, ValidationError, InvalidId):
            return Response({"detail": "Product not found."}, status=status.HTTP_404_NOT_FOUND)

        store_id = str(request.tenant.id)
        # Soft-archive if variants exist or explicitly requested, otherwise delete cleanly
        if ProductVariant.objects(product=product).first():
            ProductVariant.objects(product=product).delete()
        product.delete()
        EntitlementService.invalidate_store_cache(store_id)
        record_platform_audit(
            action="PRODUCT_DELETED",
            entity_type="Product",
            entity_id=str(product_id),
            store_id=store_id,
            before={"name": product.name, "sku": product.sku},
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProductVariantListCreateAPIView(APIView):
    """List and create clothing/retail variants (size, colour, attributes) for a parent product."""

    permission_classes = [IsAuthenticated, CanManageProducts]

    def get(self, request, product_id):
        try:
            product = Product.objects.get(id=product_id)
        except (DoesNotExist, ValidationError, InvalidId):
            return Response({"detail": "Product not found."}, status=status.HTTP_404_NOT_FOUND)

        qs = ProductVariant.objects(product=product).order_by("created_at")
        return Response([ProductVariantSerializer(v).data for v in qs], status=status.HTTP_200_OK)

    def post(self, request, product_id):
        try:
            product = Product.objects.get(id=product_id)
        except (DoesNotExist, ValidationError, InvalidId):
            return Response({"detail": "Product not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = ProductVariantSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        store_id = str(request.tenant.id)
        try:
            variant = ProductVariant(product=product, **serializer.validated_data)
            variant.save()
        except NotUniqueError:
            return Response({"sku": ["Variant SKU already exists."]}, status=status.HTTP_400_BAD_REQUEST)

        product.has_variants = True
        product.save()
        sync_parent_product_stock(store_id, str(product.id))
        record_opening_stock_movement(
            store_id=store_id, product=product, variant=variant, actor=request.user
        )
        return Response(ProductVariantSerializer(variant).data, status=status.HTTP_201_CREATED)


class ProductVariantDetailAPIView(APIView):
    permission_classes = [IsAuthenticated, CanManageProducts]

    def put(self, request, variant_id):
        try:
            variant = ProductVariant.objects.get(id=variant_id)
        except (DoesNotExist, ValidationError, InvalidId):
            return Response({"detail": "Variant not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = ProductVariantSerializer(variant, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        for k, v in serializer.validated_data.items():
            setattr(variant, k, v)
        try:
            variant.save()
        except NotUniqueError:
            return Response({"sku": ["Variant SKU already exists."]}, status=status.HTTP_400_BAD_REQUEST)

        sync_parent_product_stock(str(request.tenant.id), str(variant.product.id))
        return Response(ProductVariantSerializer(variant).data, status=status.HTTP_200_OK)

    def delete(self, request, variant_id):
        try:
            variant = ProductVariant.objects.get(id=variant_id)
        except (DoesNotExist, ValidationError, InvalidId):
            return Response({"detail": "Variant not found."}, status=status.HTTP_404_NOT_FOUND)

        product_id = str(variant.product.id)
        variant.delete()
        sync_parent_product_stock(str(request.tenant.id), product_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class InventoryBalanceAPIView(APIView):
    """Lists current stock balances by product and clothing variant."""

    permission_classes = [IsAuthenticated, CanAdjustInventory]

    def get(self, request):
        search = (request.query_params.get("search") or "").strip().lower()
        low_stock_only = request.query_params.get("low_stock") == "true"

        rows = []
        for p in Product.objects(is_active=True).order_by("name"):
            threshold = int(p.low_stock_threshold if p.low_stock_threshold is not None else 5)
            if p.has_variants:
                variants = list(ProductVariant.objects(product=p.id, is_active=True))
                for v in variants:
                    if low_stock_only and v.stock_qty >= threshold:
                        continue
                    label = f"{p.name} ({' / '.join(filter(None, [v.size, v.colour])) or v.sku})"
                    if search and search not in label.lower() and search not in v.sku.lower():
                        continue
                    rows.append(
                        {
                            "product_id": str(p.id),
                            "variant_id": str(v.id),
                            "name": label,
                            "product_name": p.name,
                            "size": v.size,
                            "colour": v.colour,
                            "sku": v.sku,
                            "stock_qty": int(v.stock_qty),
                            "low_stock_threshold": threshold,
                            "is_low_stock": int(v.stock_qty) < threshold,
                            "cost_price": str(v.cost_price),
                            "selling_price": str(v.selling_price),
                        }
                    )
            else:
                if low_stock_only and p.stock_qty >= threshold:
                    continue
                if search and search not in p.name.lower() and search not in p.sku.lower():
                    continue
                rows.append(
                    {
                        "product_id": str(p.id),
                        "variant_id": None,
                        "name": p.name,
                        "product_name": p.name,
                        "size": "",
                        "colour": "",
                        "sku": p.sku,
                        "stock_qty": int(p.stock_qty),
                        "low_stock_threshold": threshold,
                        "is_low_stock": int(p.stock_qty) < threshold,
                        "cost_price": str(p.cost_price),
                        "selling_price": str(p.selling_price),
                    }
                )
        return Response(rows, status=status.HTTP_200_OK)


class InventoryAdjustAPIView(APIView):
    """Performs an atomic, auditable stock adjustment (PURCHASE, ADJUSTMENT, CORRECTION, OPENING)."""

    permission_classes = [IsAuthenticated, CanAdjustInventory]

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        product_id = (data.get("product_id") or "").strip()
        variant_id = (data.get("variant_id") or "").strip() or None
        movement_type = (data.get("movement_type") or "ADJUSTMENT").strip().upper()
        reason = (data.get("reason") or "").strip()

        try:
            quantity_delta = int(data.get("quantity_delta"))
        except (TypeError, ValueError):
            return Response(
                {"quantity_delta": ["A non-zero integer quantity_delta is required."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if quantity_delta == 0:
            return Response(
                {"quantity_delta": ["quantity_delta cannot be zero."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if movement_type not in ("OPENING", "PURCHASE", "ADJUSTMENT", "CORRECTION"):
            return Response(
                {"movement_type": ["Must be OPENING, PURCHASE, ADJUSTMENT, or CORRECTION."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not reason:
            return Response(
                {"reason": ["A reason is required for stock adjustments."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        store_id = str(request.tenant.id)
        try:
            movement = atomic_adjust_stock(
                store_id=store_id,
                product_id=product_id,
                variant_id=variant_id,
                delta=quantity_delta,
                movement_type=movement_type,
                reason=reason,
                reference_type="ManualAdjustment",
                reference_id="",
                actor=request.user,
            )
        except InsufficientStockError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        record_platform_audit(
            action="STOCK_ADJUSTED",
            entity_type="StockMovement",
            entity_id=str(movement.id),
            store_id=store_id,
            before={"stock_qty": movement.before_qty},
            after={
                "stock_qty": movement.after_qty,
                "delta": movement.quantity_delta,
                "movement_type": movement.movement_type,
                "sku": movement.sku,
            },
            reason=reason,
            request=request,
        )
        return Response(StockMovementSerializer(movement).data, status=status.HTTP_201_CREATED)


class StockMovementListAPIView(APIView):
    """Reads immutable stock movement ledger scoped to active store."""

    permission_classes = [IsAuthenticated, CanAdjustInventory]

    def get(self, request):
        product_id = (request.query_params.get("product_id") or "").strip()
        movement_type = (request.query_params.get("movement_type") or "").strip().upper()
        try:
            limit = min(max(int(request.query_params.get("limit", 100)), 1), 300)
        except ValueError:
            limit = 100

        qs = StockMovement.objects.order_by("-created_at")
        if product_id:
            qs = qs.filter(product_id=product_id)
        if movement_type:
            qs = qs.filter(movement_type=movement_type)

        items = [StockMovementSerializer(m).data for m in qs.limit(limit)]
        return Response(items, status=status.HTTP_200_OK)
