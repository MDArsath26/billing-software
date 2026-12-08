from typing import Optional

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ReturnDocument

from config.tenant_context import tenant_scope
from products.models import Product, ProductVariant, StockMovement


class InsufficientStockError(Exception):
    def __init__(self, product_name: str, available: int, requested: int):
        self.product_name = product_name
        self.available = available
        self.requested = requested
        super().__init__(
            f"Insufficient stock for {product_name} (available {available}, requested {requested})"
        )


def sync_parent_product_stock(store_id: str, product_id: str) -> int:
    """Recompute parent Product.stock_qty as sum of active variants' stock_qty."""
    with tenant_scope(store_id):
        variants = list(
            ProductVariant.objects(store_id=store_id, product=ObjectId(product_id), is_active=True)
        )
        total = sum(int(v.stock_qty or 0) for v in variants)
        Product._get_collection().update_one(
            {"_id": ObjectId(product_id), "store_id": store_id},
            {"$set": {"stock_qty": total, "has_variants": len(variants) > 0}},
        )
        return total


def atomic_adjust_stock(
    *,
    store_id: str,
    product_id: str,
    delta: int,
    movement_type: str,
    reason: str = "",
    reference_type: str = "",
    reference_id: str = "",
    actor=None,
    variant_id: Optional[str] = None,
) -> StockMovement:
    """Atomically increment/decrement stock using conditional MongoDB update and write immutable StockMovement."""
    delta = int(delta)
    store_id = str(store_id)
    actor_id = str(getattr(actor, "id", "") or "system")
    actor_email = getattr(actor, "email", "") or getattr(actor, "username", "") or "system"

    try:
        prod_oid = ObjectId(product_id)
    except (InvalidId, TypeError) as exc:
        raise ValueError(f"Invalid product_id: {product_id}") from exc

    with tenant_scope(store_id):
        product = Product.objects(id=prod_oid, store_id=store_id).first()
        if not product:
            raise ValueError(f"Product not found: {product_id}")

        if variant_id:
            try:
                var_oid = ObjectId(variant_id)
            except (InvalidId, TypeError) as exc:
                raise ValueError(f"Invalid variant_id: {variant_id}") from exc

            variant = ProductVariant.objects(id=var_oid, product=prod_oid, store_id=store_id).first()
            if not variant:
                raise ValueError(f"Product variant not found: {variant_id}")

            col = ProductVariant._get_collection()
            query = {"_id": var_oid, "store_id": store_id}
            if delta < 0:
                query["stock_qty"] = {"$gte": abs(delta)}
            updated = col.find_one_and_update(
                query,
                {"$inc": {"stock_qty": delta}},
                return_document=ReturnDocument.AFTER,
            )
            if updated is None:
                fresh = ProductVariant.objects(id=var_oid, store_id=store_id).first()
                avail = int(fresh.stock_qty) if fresh else 0
                label = f"{product.name} ({variant.size}/{variant.colour})"
                raise InsufficientStockError(label, avail, abs(delta))

            after_qty = int(updated["stock_qty"])
            before_qty = after_qty - delta

            # Atomic parent stock increment for active variants avoids stale read-modify-write races
            if getattr(variant, "is_active", True):
                Product._get_collection().update_one(
                    {"_id": prod_oid, "store_id": store_id},
                    {"$inc": {"stock_qty": delta}, "$set": {"has_variants": True}},
                )

            movement = StockMovement(
                store_id=store_id,
                product_id=str(prod_oid),
                variant_id=str(var_oid),
                product_name=f"{product.name} ({' / '.join(filter(None, [variant.size, variant.colour])) or variant.sku})",
                sku=variant.sku,
                movement_type=movement_type,
                quantity_delta=delta,
                before_qty=before_qty,
                after_qty=after_qty,
                reason=reason,
                reference_type=reference_type,
                reference_id=str(reference_id or ""),
                actor_id=actor_id,
                actor_email=actor_email,
            )
            try:
                movement.save()
            except Exception:
                # Compensate variant + parent stock if StockMovement persistence fails
                col.update_one({"_id": var_oid, "store_id": store_id}, {"$inc": {"stock_qty": -delta}})
                if getattr(variant, "is_active", True):
                    Product._get_collection().update_one(
                        {"_id": prod_oid, "store_id": store_id},
                        {"$inc": {"stock_qty": -delta}},
                    )
                raise
            return movement

        col = Product._get_collection()
        query = {"_id": prod_oid, "store_id": store_id}
        if delta < 0:
            query["stock_qty"] = {"$gte": abs(delta)}
        updated = col.find_one_and_update(
            query,
            {"$inc": {"stock_qty": delta}},
            return_document=ReturnDocument.AFTER,
        )
        if updated is None:
            fresh = Product.objects(id=prod_oid, store_id=store_id).first()
            avail = int(fresh.stock_qty) if fresh else 0
            raise InsufficientStockError(product.name, avail, abs(delta))

        after_qty = int(updated["stock_qty"])
        before_qty = after_qty - delta

        movement = StockMovement(
            store_id=store_id,
            product_id=str(prod_oid),
            variant_id=None,
            product_name=product.name,
            sku=product.sku,
            movement_type=movement_type,
            quantity_delta=delta,
            before_qty=before_qty,
            after_qty=after_qty,
            reason=reason,
            reference_type=reference_type,
            reference_id=str(reference_id or ""),
            actor_id=actor_id,
            actor_email=actor_email,
        )
        try:
            movement.save()
        except Exception:
            col.update_one({"_id": prod_oid, "store_id": store_id}, {"$inc": {"stock_qty": -delta}})
            raise
        return movement


def record_opening_stock_movement(*, store_id: str, product: Product, variant: Optional[ProductVariant] = None, actor=None) -> Optional[StockMovement]:
    """Record OPENING ledger entry when a product or variant is created with initial stock > 0."""
    qty = int(variant.stock_qty if variant else product.stock_qty)
    if qty <= 0:
        return None
    actor_id = str(getattr(actor, "id", "") or "system")
    actor_email = getattr(actor, "email", "") or getattr(actor, "username", "") or "system"
    with tenant_scope(store_id):
        label = (
            f"{product.name} ({' / '.join(filter(None, [variant.size, variant.colour])) or variant.sku})"
            if variant
            else product.name
        )
        movement = StockMovement(
            store_id=store_id,
            product_id=str(product.id),
            variant_id=str(variant.id) if variant else None,
            product_name=label,
            sku=variant.sku if variant else product.sku,
            movement_type="OPENING",
            quantity_delta=qty,
            before_qty=0,
            after_qty=qty,
            reason="Opening stock on creation",
            reference_type="ProductVariant" if variant else "Product",
            reference_id=str(variant.id if variant else product.id),
            actor_id=actor_id,
            actor_email=actor_email,
        )
        movement.save()
        return movement
