import logging
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from bson import ObjectId
from bson.errors import InvalidId
from django.conf import settings
from mongoengine.connection import ConnectionFailure
from mongoengine.errors import NotUniqueError, OperationError
from pymongo import ReturnDocument
from pymongo.errors import PyMongoError
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import StoreProfile
from accounts.permissions import CanCancelOrReturnInvoice, CanCreateInvoice
from accounts.services.notifications import notify_store_owner
from config.audit_logger import record_platform_audit
from config.idempotency import (
    IdempotencyUnavailableError,
    acquire_idempotency_lock,
    complete_idempotent_response,
    compute_request_hash,
    extract_idempotency_key,
    release_idempotency_lock,
)
from customers.models import Customer
from products.models import Product, ProductVariant
from products.services.inventory import InsufficientStockError, atomic_adjust_stock
from tenants.services.entitlement_service import EntitlementService

from .models import Invoice, InvoiceItem, InvoiceReturn, InvoiceReturnItem
from .serializers import (
    InvoiceCancelSerializer,
    InvoiceCreateSerializer,
    InvoiceReturnCreateSerializer,
)
from .services import compute_line_tax_and_totals, money, next_sequential_number

logger = logging.getLogger(__name__)


def _rollback_stock_changes(
    *,
    store_id: str,
    applied_changes: list,
    reason_prefix: str,
    reference_type: str,
    reference_id: str,
    actor,
) -> None:
    """Compensate already-applied stock decrements or restocks in reverse order without hiding errors."""
    for p_id, v_id, original_delta in reversed(applied_changes):
        try:
            atomic_adjust_stock(
                store_id=store_id,
                product_id=p_id,
                variant_id=v_id,
                delta=-int(original_delta),
                movement_type="CORRECTION",
                reason=f"{reason_prefix} {reference_id}".strip(),
                reference_type=reference_type,
                reference_id=reference_id,
                actor=actor,
            )
        except Exception as comp_exc:
            logger.exception(
                "CRITICAL: Stock rollback compensation failed (store_id=%s, product_id=%s, variant_id=%s, delta=%s, ref=%s): %s",
                store_id,
                p_id,
                v_id,
                -int(original_delta),
                reference_id,
                type(comp_exc).__name__,
            )


def _validate_and_normalize_split_payments(payment_method: str, raw_split, total: Decimal):
    """Validate SPLIT tender breakdown against server-computed invoice total."""
    if payment_method != "SPLIT":
        return {}, None
    if not isinstance(raw_split, dict) or not raw_split:
        return None, {
            "split_payments": ["Split payment breakdown is required when payment_method is SPLIT."]
        }

    normalized = {}
    split_sum = Decimal("0.00")
    for raw_method, raw_amt in raw_split.items():
        method_key = str(raw_method or "").strip().upper()
        if not method_key:
            return None, {"split_payments": ["Split payment method keys cannot be blank."]}
        try:
            amt = money(raw_amt)
        except (InvalidOperation, TypeError, ValueError):
            return None, {
                "split_payments": [f"Invalid amount for split payment method '{method_key}'."]
            }
        if amt < Decimal("0.00"):
            return None, {
                "split_payments": [f"Split payment amount for '{method_key}' cannot be negative."]
            }
        if amt > Decimal("0.00"):
            normalized[method_key] = str(amt)
            split_sum += amt

    if split_sum <= Decimal("0.00") and total > Decimal("0.00"):
        return None, {"split_payments": ["Split payment amounts must sum to the invoice total."]}
    if abs(split_sum - total) > Decimal("0.01"):
        return None, {
            "split_payments": [
                f"Split payments total (₹{split_sum:.2f}) does not match invoice total (₹{total:.2f})."
            ]
        }
    return normalized, None


def _prior_refunds_for_invoice(store_id: str, invoice_id: str) -> Decimal:
    total = Decimal("0.00")
    for prev in InvoiceReturn.objects(store_id=store_id, invoice_id=str(invoice_id)).only("total_refund"):
        total += money(prev.total_refund or 0)
    return money(total)


def _serialize_invoice_item(x: InvoiceItem) -> dict:
    return {
        "product_id": x.product_id,
        "variant_id": x.variant_id,
        "variant_label": getattr(x, "variant_label", "") or "",
        "name": x.name,
        "sku": x.sku,
        "hsn_code": getattr(x, "hsn_code", "") or "",
        "qty": x.qty,
        "returned_qty": int(getattr(x, "returned_qty", 0) or 0),
        "unit_price": str(x.unit_price),
        "cost_price": str(getattr(x, "cost_price", 0) or "0.00"),
        "gst_rate": str(x.gst_rate),
        "line_subtotal": str(x.line_subtotal),
        "line_tax": str(x.line_tax),
        "line_cgst": str(getattr(x, "line_cgst", 0) or "0.00"),
        "line_sgst": str(getattr(x, "line_sgst", 0) or "0.00"),
        "line_igst": str(getattr(x, "line_igst", 0) or "0.00"),
        "line_total": str(x.line_total),
    }


def _serialize_invoice(inv: Invoice) -> dict:
    return {
        "id": str(inv.id),
        "invoice_no": inv.invoice_no,
        "financial_year": getattr(inv, "financial_year", "") or "",
        "status": getattr(inv, "status", "COMPLETED") or "COMPLETED",
        "created_at": inv.created_at.isoformat() if inv.created_at else None,
        "created_by": inv.created_by,
        "is_gst_enabled": bool(inv.is_gst_enabled),
        "tax_inclusive": bool(getattr(inv, "tax_inclusive", False)),
        "gst_type": getattr(inv, "gst_type", "INTRA_STATE") or "INTRA_STATE",
        "customer_id": getattr(inv, "customer_id", None),
        "customer_name": inv.customer_name,
        "customer_phone": inv.customer_phone,
        "customer_address": getattr(inv, "customer_address", "") or "",
        "payment_method": inv.payment_method,
        "split_payments": getattr(inv, "split_payments", {}) or {},
        "subtotal": str(inv.subtotal),
        "tax_amount": str(inv.tax_amount),
        "cgst_amount": str(getattr(inv, "cgst_amount", 0) or "0.00"),
        "sgst_amount": str(getattr(inv, "sgst_amount", 0) or "0.00"),
        "igst_amount": str(getattr(inv, "igst_amount", 0) or "0.00"),
        "discount_amount": str(inv.discount_amount),
        "total": str(inv.total),
        "cancelled_at": inv.cancelled_at.isoformat() if getattr(inv, "cancelled_at", None) else None,
        "cancellation_reason": getattr(inv, "cancellation_reason", "") or "",
        "items_count": len(inv.items),
        "items": [_serialize_invoice_item(x) for x in inv.items],
    }


def _serialize_return(ret: InvoiceReturn) -> dict:
    return {
        "id": str(ret.id),
        "return_no": ret.return_no,
        "invoice_id": ret.invoice_id,
        "invoice_no": ret.invoice_no,
        "return_type": ret.return_type,
        "refund_method": ret.refund_method,
        "total_refund": str(ret.total_refund),
        "tax_refund": str(ret.tax_refund),
        "reason": ret.reason,
        "created_by": ret.created_by,
        "created_at": ret.created_at.isoformat() if ret.created_at else None,
        "items": [
            {
                "product_id": x.product_id,
                "variant_id": x.variant_id,
                "name": x.name,
                "sku": x.sku,
                "qty": x.qty,
                "unit_price": str(x.unit_price),
                "tax_refund": str(x.tax_refund),
                "line_refund": str(x.line_refund),
                "restocked": bool(x.restocked),
            }
            for x in ret.items
        ],
    }


class InvoiceCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, CanCreateInvoice]

    def get(self, request):
        try:
            limit = int(request.query_params.get("limit", 50))
        except ValueError:
            limit = 50
        limit = min(max(limit, 1), 200)

        days = request.query_params.get("days")
        status_filter = (request.query_params.get("status") or "").strip().upper()
        qs = Invoice.objects.order_by("-created_at")

        if days:
            try:
                days_int = int(days)
                start_dt = datetime.utcnow() - timedelta(days=days_int)
                qs = qs.filter(created_at__gte=start_dt)
            except ValueError:
                return Response(
                    {"detail": "days must be a number"}, status=status.HTTP_400_BAD_REQUEST
                )
        if status_filter and status_filter != "ALL":
            qs = qs.filter(status=status_filter)

        qs = qs.limit(limit)
        data = [_serialize_invoice(inv) for inv in qs]
        return Response(data, status=status.HTTP_200_OK)

    def post(self, request):
        store_id = str(request.tenant.id)
        idempotency_key = extract_idempotency_key(request)
        req_hash = compute_request_hash(request.data)

        try:
            lock_mode, cached_body, cached_status = acquire_idempotency_lock(
                scope="invoice_create",
                owner_key=f"store:{store_id}",
                idempotency_key=idempotency_key,
                request_hash=req_hash,
                fail_closed=True,
            )
        except IdempotencyUnavailableError:
            return Response(
                {
                    "detail": "Checkout idempotency service is temporarily unavailable. Please retry.",
                    "code": "DATABASE_UNAVAILABLE",
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        if lock_mode in ("REPLAY", "CONFLICT"):
            return Response(cached_body, status=cached_status)

        lock_acquired = lock_mode == "ACQUIRED"
        completed = False
        try:
            if getattr(settings, "ENFORCE_SUBSCRIPTION_LIMITS", False):
                within, used, max_limit = EntitlementService.check_limit(store_id, "monthly_invoices")
                if not within:
                    return Response(
                        {
                            "detail": f"Monthly invoice limit reached ({used}/{max_limit}).",
                            "code": "INVOICE_LIMIT_REACHED",
                        },
                        status=status.HTTP_403_FORBIDDEN,
                    )

            serializer = InvoiceCreateSerializer(data=request.data)
            if not serializer.is_valid():
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

            data = serializer.validated_data
            items_payload = data["items"]
            if len(items_payload) == 0:
                return Response(
                    {"items": ["At least 1 item required."]}, status=status.HTTP_400_BAD_REQUEST
                )

            raw_customer_id = (data.get("customer_id") or "").strip() or None
            resolved_customer = None
            if raw_customer_id:
                try:
                    cust_oid = ObjectId(raw_customer_id)
                except InvalidId:
                    return Response(
                        {"customer_id": ["Invalid customer_id."]},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                resolved_customer = Customer.objects(id=cust_oid, store_id=store_id).first()
                if not resolved_customer:
                    return Response(
                        {"customer_id": ["Customer not found in active store."]},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            profile = StoreProfile.objects(store_id=store_id).first()
            shop_gst_enabled = bool(profile.gst_enabled) if profile else True
            if profile is not None and not shop_gst_enabled:
                is_gst_enabled = False
            else:
                is_gst_enabled = bool(data.get("is_gst_enabled", shop_gst_enabled))

            tax_inclusive = bool(
                data.get("tax_inclusive", profile.tax_inclusive if profile else False)
            )
            gst_type = (
                data.get("gst_type")
                or (profile.gst_type if profile else "INTRA_STATE")
                or "INTRA_STATE"
            )
            invoice_prefix = (profile.invoice_prefix if profile else "INV") or "INV"
            discount_amount = money(data.get("discount_amount", 0))

            resolved_items = []
            requested_totals_by_key = {}
            available_stock_by_key = {}
            label_by_key = {}

            for it in items_payload:
                try:
                    prod_oid = ObjectId(it["product_id"])
                except InvalidId:
                    return Response(
                        {"detail": f"Invalid product_id: {it['product_id']}"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                p = Product.objects(id=prod_oid, store_id=store_id, is_active=True).first()
                if not p:
                    return Response(
                        {"detail": f"Product not found: {it['product_id']}"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                variant = None
                variant_id = (it.get("variant_id") or "").strip() or None
                if variant_id:
                    try:
                        var_oid = ObjectId(variant_id)
                    except InvalidId:
                        return Response(
                            {"detail": f"Invalid variant_id: {variant_id}"},
                            status=status.HTTP_400_BAD_REQUEST,
                        )
                    variant = ProductVariant.objects(
                        id=var_oid, product=prod_oid, store_id=store_id, is_active=True
                    ).first()
                    if not variant:
                        return Response(
                            {"detail": f"Product variant not found: {variant_id}"},
                            status=status.HTTP_400_BAD_REQUEST,
                        )
                elif p.has_variants:
                    active_variants = list(
                        ProductVariant.objects(product=prod_oid, store_id=store_id, is_active=True)
                    )
                    if active_variants:
                        return Response(
                            {"detail": f"Please select a size/colour variant for {p.name}."},
                            status=status.HTTP_400_BAD_REQUEST,
                        )

                qty = int(it["qty"])
                key = (str(p.id), str(variant.id) if variant else None)
                avail_stock = int(variant.stock_qty if variant else p.stock_qty)
                label = f"{p.name} ({variant.size}/{variant.colour})" if variant else p.name
                requested_totals_by_key[key] = requested_totals_by_key.get(key, 0) + qty
                available_stock_by_key[key] = avail_stock
                label_by_key[key] = label

                resolved_items.append({"product": p, "variant": variant, "qty": qty})

            for key, agg_qty in requested_totals_by_key.items():
                avail_stock = available_stock_by_key[key]
                if avail_stock < agg_qty:
                    return Response(
                        {
                            "detail": f"Insufficient stock for {label_by_key[key]} (available {avail_stock}, requested {agg_qty})"
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            # Pre-compute invoice totals purely from server DB pricing before touching stock/sequence
            invoice_items = []
            subtotal = Decimal("0.00")
            tax_amount = Decimal("0.00")
            cgst_total = Decimal("0.00")
            sgst_total = Decimal("0.00")
            igst_total = Decimal("0.00")

            for entry in resolved_items:
                p = entry["product"]
                v = entry["variant"]
                qty = entry["qty"]
                unit_price = money(v.selling_price if v else p.selling_price)
                cost_price = money(v.cost_price if v else p.cost_price)
                calc = compute_line_tax_and_totals(
                    unit_price=unit_price,
                    qty=qty,
                    gst_rate=money(p.gst_rate),
                    gst_enabled=is_gst_enabled,
                    tax_inclusive=tax_inclusive,
                    gst_type=gst_type,
                )

                subtotal += calc["line_subtotal"]
                tax_amount += calc["line_tax"]
                cgst_total += calc["line_cgst"]
                sgst_total += calc["line_sgst"]
                igst_total += calc["line_igst"]

                variant_label = " / ".join(filter(None, [v.size, v.colour])) if v else ""

                invoice_items.append(
                    InvoiceItem(
                        product_id=str(p.id),
                        variant_id=str(v.id) if v else None,
                        variant_label=variant_label,
                        name=p.name,
                        sku=v.sku if v else p.sku,
                        hsn_code=p.hsn_code or "",
                        qty=qty,
                        returned_qty=0,
                        unit_price=unit_price,
                        cost_price=cost_price,
                        gst_rate=calc["gst_rate"],
                        line_subtotal=calc["line_subtotal"],
                        line_tax=calc["line_tax"],
                        line_cgst=calc["line_cgst"],
                        line_sgst=calc["line_sgst"],
                        line_igst=calc["line_igst"],
                        line_total=calc["line_total"],
                    )
                )

            subtotal = money(subtotal)
            tax_amount = money(tax_amount)
            cgst_total = money(cgst_total)
            sgst_total = money(sgst_total)
            igst_total = money(igst_total)
            total = money(subtotal + tax_amount - discount_amount)
            if total < Decimal("0.00"):
                total = Decimal("0.00")

            payment_method = data.get("payment_method", "CASH")
            split_payments, split_err = _validate_and_normalize_split_payments(
                payment_method, data.get("split_payments"), total
            )
            if split_err:
                return Response(split_err, status=status.HTTP_400_BAD_REQUEST)

            invoice_no, fy = next_sequential_number(store_id, prefix=invoice_prefix)

            # Atomic conditional stock decrements with compensation rollback if any item fails
            applied_decrements = []
            try:
                for entry in resolved_items:
                    p = entry["product"]
                    v = entry["variant"]
                    qty = entry["qty"]
                    atomic_adjust_stock(
                        store_id=store_id,
                        product_id=str(p.id),
                        variant_id=str(v.id) if v else None,
                        delta=-qty,
                        movement_type="SALE",
                        reason=f"POS Sale {invoice_no}",
                        reference_type="Invoice",
                        reference_id=invoice_no,
                        actor=request.user,
                    )
                    applied_decrements.append((str(p.id), str(v.id) if v else None, -qty))
            except InsufficientStockError as exc:
                _rollback_stock_changes(
                    store_id=store_id,
                    applied_changes=applied_decrements,
                    reason_prefix="Rollback failed checkout",
                    reference_type="CheckoutRollback",
                    reference_id=invoice_no,
                    actor=request.user,
                )
                return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
            except (PyMongoError, OperationError, ConnectionFailure, ValueError) as exc:
                logger.exception("Checkout stock deduction failed for invoice %s: %s", invoice_no, type(exc).__name__)
                _rollback_stock_changes(
                    store_id=store_id,
                    applied_changes=applied_decrements,
                    reason_prefix="Rollback errored checkout",
                    reference_type="CheckoutRollback",
                    reference_id=invoice_no,
                    actor=request.user,
                )
                return Response(
                    {"detail": "Checkout could not deduct stock safely. No changes were committed."},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )

            inv = Invoice(
                invoice_no=invoice_no,
                financial_year=fy,
                status="COMPLETED",
                is_gst_enabled=is_gst_enabled,
                tax_inclusive=tax_inclusive,
                gst_type=gst_type,
                customer_id=str(resolved_customer.id) if resolved_customer else None,
                customer_name=data.get("customer_name")
                or (resolved_customer.name if resolved_customer else None),
                customer_phone=data.get("customer_phone")
                or (resolved_customer.phone if resolved_customer else None),
                customer_address=data.get("customer_address")
                or (resolved_customer.address if resolved_customer else ""),
                payment_method=payment_method,
                split_payments=split_payments,
                subtotal=subtotal,
                tax_amount=tax_amount,
                cgst_amount=cgst_total,
                sgst_amount=sgst_total,
                igst_amount=igst_total,
                discount_amount=discount_amount,
                total=total,
                created_by=str(request.user.id),
                items=invoice_items,
            )
            try:
                try:
                    inv.save()
                except NotUniqueError:
                    invoice_no, fy = next_sequential_number(store_id, prefix=invoice_prefix)
                    inv.invoice_no = invoice_no
                    inv.financial_year = fy
                    inv.save()
            except Exception as save_exc:
                logger.exception(
                    "Invoice persistence failed after stock deduction (store_id=%s, invoice_no=%s): %s",
                    store_id,
                    invoice_no,
                    type(save_exc).__name__,
                )
                _rollback_stock_changes(
                    store_id=store_id,
                    applied_changes=applied_decrements,
                    reason_prefix="Rollback unpersisted invoice",
                    reference_type="CheckoutRollback",
                    reference_id=invoice_no,
                    actor=request.user,
                )
                return Response(
                    {
                        "detail": "Invoice could not be saved; stock changes have been rolled back.",
                        "code": "CHECKOUT_SAVE_FAILED",
                    },
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )

            response_body = _serialize_invoice(inv)
            if idempotency_key:
                complete_idempotent_response(
                    scope="invoice_create",
                    owner_key=f"store:{store_id}",
                    idempotency_key=idempotency_key,
                    status_code=201,
                    response_body=response_body,
                    request_hash=req_hash,
                )
            completed = True

            EntitlementService.invalidate_store_cache(store_id)
            record_platform_audit(
                action="INVOICE_CREATED",
                entity_type="Invoice",
                entity_id=str(inv.id),
                store_id=store_id,
                after={
                    "invoice_no": inv.invoice_no,
                    "total": str(inv.total),
                    "is_gst_enabled": is_gst_enabled,
                    "items_count": len(inv.items),
                },
                request=request,
            )

            # Non-blocking low-stock check
            threshold = int(
                profile.low_stock_threshold if profile and profile.low_stock_threshold is not None else 5
            )
            seen_products = set()
            for entry in resolved_items:
                p = entry["product"]
                if str(p.id) in seen_products:
                    continue
                seen_products.add(str(p.id))
                p.reload()
                if int(p.stock_qty) < threshold:
                    notify_store_owner(
                        store_id=store_id,
                        category="STOCK",
                        severity="WARNING",
                        title=f"Low stock alert: {p.name}",
                        message=f"{p.name} (SKU: {p.sku}) is down to {p.stock_qty} unit(s).",
                        metadata={"product_id": str(p.id), "stock_qty": p.stock_qty},
                    )

            return Response(response_body, status=status.HTTP_201_CREATED)
        finally:
            if idempotency_key and lock_acquired and not completed:
                release_idempotency_lock(
                    scope="invoice_create",
                    owner_key=f"store:{store_id}",
                    idempotency_key=idempotency_key,
                )


class InvoiceDetailAPIView(APIView):
    permission_classes = [IsAuthenticated, CanCreateInvoice]

    def get(self, request, invoice_id):
        try:
            oid = ObjectId(invoice_id)
        except InvalidId:
            return Response({"detail": "Invalid invoice id."}, status=status.HTTP_400_BAD_REQUEST)

        inv = Invoice.objects(id=oid).first()
        if not inv:
            return Response({"detail": "Invoice not found."}, status=status.HTTP_404_NOT_FOUND)

        returns = [_serialize_return(r) for r in InvoiceReturn.objects(invoice_id=str(inv.id))]
        payload = _serialize_invoice(inv)
        payload["returns"] = returns
        return Response(payload, status=status.HTTP_200_OK)

    def delete(self, request, invoice_id):
        return Response(
            {
                "detail": "Completed financial invoices cannot be hard-deleted. Use cancellation or return workflow.",
                "code": "INVOICE_IMMUTABLE",
            },
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class InvoiceCancelAPIView(APIView):
    """Authorized invoice cancellation with optional atomic restocking and credit-note audit."""

    permission_classes = [IsAuthenticated, CanCancelOrReturnInvoice]

    def post(self, request, invoice_id):
        store_id = str(request.tenant.id)
        idempotency_key = extract_idempotency_key(request)
        req_hash = compute_request_hash(request.data)

        try:
            lock_mode, cached_body, cached_status = acquire_idempotency_lock(
                scope=f"invoice_cancel:{invoice_id}",
                owner_key=f"store:{store_id}",
                idempotency_key=idempotency_key,
                request_hash=req_hash,
                fail_closed=True,
            )
        except IdempotencyUnavailableError:
            return Response(
                {
                    "detail": "Cancellation idempotency service is temporarily unavailable.",
                    "code": "DATABASE_UNAVAILABLE",
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        if lock_mode in ("REPLAY", "CONFLICT"):
            return Response(cached_body, status=cached_status)

        lock_acquired = lock_mode == "ACQUIRED"
        completed = False
        try:
            try:
                oid = ObjectId(invoice_id)
            except InvalidId:
                return Response({"detail": "Invalid invoice id."}, status=status.HTTP_400_BAD_REQUEST)

            inv = Invoice.objects(id=oid, store_id=store_id).first()
            if not inv:
                return Response({"detail": "Invoice not found."}, status=status.HTTP_404_NOT_FOUND)

            if inv.status in ("CANCELLED", "RETURNED"):
                return Response(
                    {"detail": f"Invoice is already {inv.status.lower()}."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            serializer = InvoiceCancelSerializer(data=request.data)
            if not serializer.is_valid():
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

            reason = serializer.validated_data["reason"].strip()
            restock = serializer.validated_data["restock"]

            pending_ops = []
            return_items = []
            total_refund = Decimal("0.00")
            tax_refund = Decimal("0.00")
            expected_returned_map = {}

            for idx, item in enumerate(inv.items):
                prev_ret = int(getattr(item, "returned_qty", 0) or 0)
                expected_returned_map[idx] = prev_ret
                rem_qty = int(item.qty) - prev_ret
                if rem_qty <= 0:
                    continue
                unit_tax = money(item.line_tax / Decimal(item.qty)) if item.qty else Decimal("0.00")
                unit_total = money(item.line_total / Decimal(item.qty)) if item.qty else Decimal("0.00")
                item_tax_ref = money(unit_tax * rem_qty)
                item_line_ref = money(unit_total * rem_qty)

                pending_ops.append((idx, item, rem_qty))
                total_refund += item_line_ref
                tax_refund += item_tax_ref
                return_items.append(
                    InvoiceReturnItem(
                        product_id=item.product_id,
                        variant_id=item.variant_id,
                        name=item.name,
                        sku=item.sku,
                        qty=rem_qty,
                        unit_price=item.unit_price,
                        tax_refund=item_tax_ref,
                        line_refund=item_line_ref,
                        restocked=restock,
                    )
                )

            prior_refunds = _prior_refunds_for_invoice(store_id, str(inv.id))
            max_refundable = max(Decimal("0.00"), money(inv.total or 0) - prior_refunds)
            total_refund = min(money(total_refund), max_refundable)

            now = datetime.utcnow()
            claim_filter = {
                "_id": oid,
                "store_id": store_id,
                "status": {"$in": ["COMPLETED", "PARTIALLY_RETURNED"]},
            }
            update_fields = {
                "status": "CANCELLED",
                "cancelled_at": now,
                "cancelled_by": str(request.user.id),
                "cancellation_reason": reason,
            }
            for idx, item in enumerate(inv.items):
                claim_filter[f"items.{idx}.returned_qty"] = expected_returned_map[idx]
                update_fields[f"items.{idx}.returned_qty"] = int(item.qty)

            claimed = Invoice._get_collection().find_one_and_update(
                claim_filter,
                {"$set": update_fields},
                return_document=ReturnDocument.BEFORE,
            )
            if claimed is None:
                return Response(
                    {
                        "detail": "Invoice was modified or already cancelled concurrently.",
                        "code": "INVOICE_STATE_CONFLICT",
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            return_no, _ = next_sequential_number(store_id, prefix="CN")
            applied_restocks = []
            try:
                if restock:
                    for _, item, rem_qty in pending_ops:
                        atomic_adjust_stock(
                            store_id=store_id,
                            product_id=item.product_id,
                            variant_id=item.variant_id,
                            delta=rem_qty,
                            movement_type="CANCELLATION",
                            reason=f"Cancelled invoice {inv.invoice_no}: {reason}",
                            reference_type="InvoiceCancellation",
                            reference_id=inv.invoice_no,
                            actor=request.user,
                        )
                        applied_restocks.append((item.product_id, item.variant_id, rem_qty))

                ret = InvoiceReturn(
                    return_no=return_no,
                    invoice_id=str(inv.id),
                    invoice_no=inv.invoice_no,
                    return_type="CANCELLATION",
                    refund_method=inv.payment_method or "CASH",
                    total_refund=money(total_refund),
                    tax_refund=money(tax_refund),
                    reason=reason,
                    items=return_items,
                    created_by=str(request.user.id),
                )
                ret.save()
            except Exception as exc:
                logger.exception(
                    "Invoice cancellation failed after atomic claim (invoice_id=%s): %s",
                    invoice_id,
                    type(exc).__name__,
                )
                revert_fields = {
                    "status": claimed.get("status", "COMPLETED"),
                    "cancelled_at": claimed.get("cancelled_at"),
                    "cancelled_by": claimed.get("cancelled_by", ""),
                    "cancellation_reason": claimed.get("cancellation_reason", ""),
                }
                for idx, old_ret in expected_returned_map.items():
                    revert_fields[f"items.{idx}.returned_qty"] = old_ret
                Invoice._get_collection().update_one(
                    {"_id": oid, "store_id": store_id},
                    {"$set": revert_fields},
                )
                _rollback_stock_changes(
                    store_id=store_id,
                    applied_changes=applied_restocks,
                    reason_prefix="Rollback failed cancellation",
                    reference_type="CancellationRollback",
                    reference_id=inv.invoice_no,
                    actor=request.user,
                )
                return Response(
                    {"detail": "Failed to cancel invoice; state and stock were safely restored."},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )

            inv.reload()
            payload = {"invoice": _serialize_invoice(inv), "credit_note": _serialize_return(ret)}
            if idempotency_key:
                complete_idempotent_response(
                    scope=f"invoice_cancel:{invoice_id}",
                    owner_key=f"store:{store_id}",
                    idempotency_key=idempotency_key,
                    status_code=200,
                    response_body=payload,
                    request_hash=req_hash,
                )
            completed = True

            record_platform_audit(
                action="INVOICE_CANCELLED",
                entity_type="Invoice",
                entity_id=str(inv.id),
                store_id=store_id,
                before={"status": claimed.get("status", "COMPLETED")},
                after={"status": "CANCELLED", "return_no": return_no, "restocked": restock},
                reason=reason,
                request=request,
            )
            return Response(payload, status=status.HTTP_200_OK)
        finally:
            if idempotency_key and lock_acquired and not completed:
                release_idempotency_lock(
                    scope=f"invoice_cancel:{invoice_id}",
                    owner_key=f"store:{store_id}",
                    idempotency_key=idempotency_key,
                )


class InvoiceReturnListCreateAPIView(APIView):
    """List returns/credit notes or process partial/full return with conditional restocking."""

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), CanCancelOrReturnInvoice()]
        return [IsAuthenticated(), CanCreateInvoice()]

    def get(self, request, invoice_id=None):
        if invoice_id:
            qs = InvoiceReturn.objects(invoice_id=str(invoice_id)).order_by("-created_at")
        else:
            qs = InvoiceReturn.objects.order_by("-created_at").limit(100)
        return Response([_serialize_return(r) for r in qs], status=status.HTTP_200_OK)

    def post(self, request, invoice_id):
        store_id = str(request.tenant.id)
        idempotency_key = extract_idempotency_key(request)
        req_hash = compute_request_hash(request.data)

        try:
            lock_mode, cached_body, cached_status = acquire_idempotency_lock(
                scope=f"invoice_return:{invoice_id}",
                owner_key=f"store:{store_id}",
                idempotency_key=idempotency_key,
                request_hash=req_hash,
                fail_closed=True,
            )
        except IdempotencyUnavailableError:
            return Response(
                {
                    "detail": "Return idempotency service is temporarily unavailable.",
                    "code": "DATABASE_UNAVAILABLE",
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        if lock_mode in ("REPLAY", "CONFLICT"):
            return Response(cached_body, status=cached_status)

        lock_acquired = lock_mode == "ACQUIRED"
        completed = False
        try:
            try:
                oid = ObjectId(invoice_id)
            except InvalidId:
                return Response({"detail": "Invalid invoice id."}, status=status.HTTP_400_BAD_REQUEST)

            inv = Invoice.objects(id=oid, store_id=store_id).first()
            if not inv:
                return Response({"detail": "Invoice not found."}, status=status.HTTP_404_NOT_FOUND)

            if inv.status in ("CANCELLED", "RETURNED"):
                return Response(
                    {"detail": f"Cannot return items on a {inv.status.lower()} invoice."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            serializer = InvoiceReturnCreateSerializer(data=request.data)
            if not serializer.is_valid():
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

            data = serializer.validated_data
            req_items = data["items"]
            if not req_items:
                return Response(
                    {"items": ["Select at least one item to return."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Group invoice lines by (product_id, variant_id) so repeated lines never overwrite each other
            lines_by_key = {}
            expected_returned = {}
            for idx, item in enumerate(inv.items):
                expected_returned[idx] = int(getattr(item, "returned_qty", 0) or 0)
                key = (item.product_id, item.variant_id or None)
                lines_by_key.setdefault(key, []).append((idx, item))

            # Track simulated remaining returnable qty per invoice line to prevent duplicate-line over-returns
            simulated_remaining = {
                idx: int(item.qty) - expected_returned[idx] for idx, item in enumerate(inv.items)
            }
            allocated_per_idx = {}
            validated_ops = []

            for r_item in req_items:
                v_id = (r_item.get("variant_id") or "").strip() or None
                key = (r_item["product_id"], v_id)
                matching_lines = lines_by_key.get(key)
                if not matching_lines:
                    return Response(
                        {"detail": f"Item {r_item['product_id']} not found on this invoice."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                qty_needed = int(r_item["qty"])
                total_available_for_key = sum(simulated_remaining[idx] for idx, _ in matching_lines)
                if qty_needed > total_available_for_key:
                    sample_name = matching_lines[0][1].name
                    return Response(
                        {
                            "detail": f"Cannot return {qty_needed} of {sample_name}; only {total_available_for_key} returnable."
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                restock = bool(r_item.get("restock", True))
                to_allocate = qty_needed
                for idx, orig in matching_lines:
                    if to_allocate <= 0:
                        break
                    avail_here = simulated_remaining[idx]
                    if avail_here <= 0:
                        continue
                    take = min(to_allocate, avail_here)
                    simulated_remaining[idx] -= take
                    allocated_per_idx[idx] = allocated_per_idx.get(idx, 0) + take
                    validated_ops.append((orig, take, restock))
                    to_allocate -= take

            new_status = (
                "RETURNED"
                if all(simulated_remaining[idx] <= 0 for idx in range(len(inv.items)))
                else "PARTIALLY_RETURNED"
            )

            return_items = []
            total_refund = Decimal("0.00")
            tax_refund = Decimal("0.00")
            for orig, qty, restock in validated_ops:
                unit_tax = money(orig.line_tax / Decimal(orig.qty)) if orig.qty else Decimal("0.00")
                unit_total = money(orig.line_total / Decimal(orig.qty)) if orig.qty else Decimal("0.00")
                line_tax_ref = money(unit_tax * qty)
                line_ref = money(unit_total * qty)
                total_refund += line_ref
                tax_refund += line_tax_ref
                return_items.append(
                    InvoiceReturnItem(
                        product_id=orig.product_id,
                        variant_id=orig.variant_id,
                        name=orig.name,
                        sku=orig.sku,
                        qty=qty,
                        unit_price=orig.unit_price,
                        tax_refund=line_tax_ref,
                        line_refund=line_ref,
                        restocked=restock,
                    )
                )

            prior_refunds = _prior_refunds_for_invoice(store_id, str(inv.id))
            max_refundable = max(Decimal("0.00"), money(inv.total or 0) - prior_refunds)
            total_refund = min(money(total_refund), max_refundable)

            claim_filter = {
                "_id": oid,
                "store_id": store_id,
                "status": {"$in": ["COMPLETED", "PARTIALLY_RETURNED"]},
            }
            update_fields = {"status": new_status}
            for idx, inc_qty in allocated_per_idx.items():
                claim_filter[f"items.{idx}.returned_qty"] = expected_returned[idx]
                update_fields[f"items.{idx}.returned_qty"] = expected_returned[idx] + inc_qty

            claimed = Invoice._get_collection().find_one_and_update(
                claim_filter,
                {"$set": update_fields},
                return_document=ReturnDocument.BEFORE,
            )
            if claimed is None:
                return Response(
                    {
                        "detail": "Invoice quantities changed concurrently. Please refresh and retry.",
                        "code": "INVOICE_CONCURRENT_MODIFICATION",
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            return_no, _ = next_sequential_number(store_id, prefix="CN")
            applied_restocks = []
            try:
                for orig, qty, restock in validated_ops:
                    if restock:
                        atomic_adjust_stock(
                            store_id=store_id,
                            product_id=orig.product_id,
                            variant_id=orig.variant_id,
                            delta=qty,
                            movement_type="RETURN",
                            reason=f"Return {return_no} for {inv.invoice_no}: {data['reason']}",
                            reference_type="InvoiceReturn",
                            reference_id=return_no,
                            actor=request.user,
                        )
                        applied_restocks.append((orig.product_id, orig.variant_id, qty))

                ret = InvoiceReturn(
                    return_no=return_no,
                    invoice_id=str(inv.id),
                    invoice_no=inv.invoice_no,
                    return_type="RETURN",
                    refund_method=data["refund_method"],
                    total_refund=money(total_refund),
                    tax_refund=money(tax_refund),
                    reason=data["reason"].strip(),
                    items=return_items,
                    created_by=str(request.user.id),
                )
                ret.save()
            except Exception as exc:
                logger.exception(
                    "Invoice return failed after atomic claim (invoice_id=%s): %s",
                    invoice_id,
                    type(exc).__name__,
                )
                revert_fields = {"status": claimed.get("status", "COMPLETED")}
                for idx in allocated_per_idx:
                    revert_fields[f"items.{idx}.returned_qty"] = expected_returned[idx]
                Invoice._get_collection().update_one(
                    {"_id": oid, "store_id": store_id},
                    {"$set": revert_fields},
                )
                _rollback_stock_changes(
                    store_id=store_id,
                    applied_changes=applied_restocks,
                    reason_prefix="Rollback failed return",
                    reference_type="ReturnRollback",
                    reference_id=return_no,
                    actor=request.user,
                )
                return Response(
                    {"detail": "Failed to process return; invoice and stock were restored."},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )

            inv.reload()
            payload = {"invoice": _serialize_invoice(inv), "credit_note": _serialize_return(ret)}
            if idempotency_key:
                complete_idempotent_response(
                    scope=f"invoice_return:{invoice_id}",
                    owner_key=f"store:{store_id}",
                    idempotency_key=idempotency_key,
                    status_code=201,
                    response_body=payload,
                    request_hash=req_hash,
                )
            completed = True

            record_platform_audit(
                action="INVOICE_RETURN_PROCESSED",
                entity_type="InvoiceReturn",
                entity_id=str(ret.id),
                store_id=store_id,
                after={
                    "return_no": return_no,
                    "invoice_no": inv.invoice_no,
                    "total_refund": str(ret.total_refund),
                    "invoice_status": inv.status,
                },
                reason=data["reason"],
                request=request,
            )
            return Response(payload, status=status.HTTP_201_CREATED)
        finally:
            if idempotency_key and lock_acquired and not completed:
                release_idempotency_lock(
                    scope=f"invoice_return:{invoice_id}",
                    owner_key=f"store:{store_id}",
                    idempotency_key=idempotency_key,
                )
