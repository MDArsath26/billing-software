import uuid
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from bson.decimal128 import Decimal128
from pymongo import ReturnDocument

from config.tenant_context import tenant_scope
from sales.models import Invoice, InvoicePayment, InvoiceReturn, InvoiceSequence


class LockOwnershipLostError(Exception):
    """Raised when an invoice payment lock expires or is reclaimed before conditional update."""


def money(val) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def get_financial_year(dt: datetime | None = None) -> str:
    dt = dt or datetime.utcnow()
    if dt.month >= 4:
        start_year = dt.year
        end_year = dt.year + 1
    else:
        start_year = dt.year - 1
        end_year = dt.year
    return f"{start_year}-{str(end_year)[-2:]}"


def next_sequential_number(store_id: str, prefix: str = "INV", dt: datetime | None = None) -> tuple[str, str]:
    """Atomically increment and return (formatted_number, financial_year) per shop/FY."""
    fy = get_financial_year(dt)
    clean_prefix = (prefix or "INV").strip().upper()[:12]
    seq_key = f"{clean_prefix}:{fy}"
    with tenant_scope(str(store_id)):
        doc = InvoiceSequence._get_collection().find_one_and_update(
            {"store_id": str(store_id), "sequence_key": seq_key},
            {"$inc": {"last_seq": 1}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        seq = int(doc["last_seq"])
    return f"{clean_prefix}/{fy}/{seq:04d}", fy


def compute_line_tax_and_totals(
    *,
    unit_price: Decimal,
    qty: int,
    gst_rate: Decimal,
    gst_enabled: bool,
    tax_inclusive: bool,
    gst_type: str,
) -> dict:
    """Compute exact line subtotal, tax, CGST/SGST/IGST split, and total."""
    unit_price = money(unit_price)
    qty = int(qty)
    rate = money(gst_rate) if gst_enabled else Decimal("0.00")

    if not gst_enabled or rate <= Decimal("0.00"):
        line_subtotal = money(unit_price * qty)
        return {
            "gst_rate": Decimal("0.00"),
            "line_subtotal": line_subtotal,
            "line_tax": Decimal("0.00"),
            "line_cgst": Decimal("0.00"),
            "line_sgst": Decimal("0.00"),
            "line_igst": Decimal("0.00"),
            "line_total": line_subtotal,
        }

    if tax_inclusive:
        line_total = money(unit_price * qty)
        divisor = Decimal("1.00") + (rate / Decimal("100"))
        line_subtotal = money(line_total / divisor)
        line_tax = money(line_total - line_subtotal)
    else:
        line_subtotal = money(unit_price * qty)
        line_tax = money(line_subtotal * (rate / Decimal("100")))
        line_total = money(line_subtotal + line_tax)

    if gst_type == "INTER_STATE":
        line_cgst = Decimal("0.00")
        line_sgst = Decimal("0.00")
        line_igst = line_tax
    else:
        line_cgst = money(line_tax / Decimal("2"))
        line_sgst = money(line_tax - line_cgst)
        line_igst = Decimal("0.00")

    return {
        "gst_rate": rate,
        "line_subtotal": line_subtotal,
        "line_tax": line_tax,
        "line_cgst": line_cgst,
        "line_sgst": line_sgst,
        "line_igst": line_igst,
        "line_total": line_total,
    }


PAYMENT_LOCK_TTL_SECONDS = 30


def normalize_split_payments(payment_method: str, raw_split, expected_applied: Decimal):
    """Validate SPLIT tender breakdown against server-computed applied payment amount."""
    if payment_method != "SPLIT":
        return {}, None
    if money(expected_applied) <= Decimal("0.00"):
        return None, {
            "split_payments": ["Split payment requires an amount received greater than ₹0.00."]
        }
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

    if split_sum <= Decimal("0.00"):
        return None, {"split_payments": ["Split payment amounts must be greater than ₹0.00."]}
    if abs(split_sum - money(expected_applied)) > Decimal("0.01"):
        return None, {
            "split_payments": [
                f"Split payments total (₹{split_sum:.2f}) does not match applied amount (₹{money(expected_applied):.2f})."
            ]
        }
    return normalized, None


def derive_payment_status(
    gross_received: Decimal,
    total_refunded: Decimal,
    net_collected: Decimal,
    balance_due: Decimal,
) -> str:
    """Determine invoice payment_status independently of invoice lifecycle status."""
    gross = money(gross_received)
    refunded = money(total_refunded)
    net = money(net_collected)
    due = money(balance_due)

    if refunded > Decimal("0.00"):
        return "REFUNDED" if net <= Decimal("0.00") else "PARTIALLY_REFUNDED"
    if gross <= Decimal("0.00"):
        return "UNPAID"
    return "PAID" if due <= Decimal("0.00") else "PARTIAL"


def compute_payment_application(
    *,
    payment_method: str,
    amount_received,
    balance_due: Decimal,
    raw_split=None,
    allow_zero: bool = False,
):
    """Validate tender and compute (applied_amount, change_amount, normalized_split)."""
    try:
        tendered = money(amount_received)
    except (InvalidOperation, TypeError, ValueError):
        return None, {"amount_received": ["Invalid amount_received value."]}

    due = max(Decimal("0.00"), money(balance_due))
    if tendered < Decimal("0.00"):
        return None, {"amount_received": ["Amount received cannot be negative."]}
    if not allow_zero and tendered <= Decimal("0.00"):
        return None, {"amount_received": ["Amount received must be greater than zero."]}

    method = (payment_method or "CASH").strip().upper()
    if method == "CASH":
        applied = min(tendered, due)
        change = max(Decimal("0.00"), money(tendered - due))
        return (applied, change, {}), None

    if tendered > due:
        return None, {
            "amount_received": [
                f"{method} payment (₹{tendered:.2f}) cannot exceed balance due (₹{due:.2f})."
            ]
        }

    normalized_split, split_err = normalize_split_payments(method, raw_split, tendered)
    if split_err:
        return None, split_err

    return (tendered, Decimal("0.00"), normalized_split), None


def compute_return_accounting(
    *,
    invoice_total: Decimal,
    gross_received: Decimal,
    total_refunded: Decimal,
    total_returned_value: Decimal,
    returned_item_value: Decimal,
) -> dict:
    """
    Separate returned_item_value into balance_adjustment_amount (unpaid credit)
    and actual_refund_amount (cash/money refunded), never exceeding net_collected.
    """
    inv_total = max(Decimal("0.00"), money(invoice_total))
    gross = max(Decimal("0.00"), money(gross_received))
    refunded_so_far = max(Decimal("0.00"), money(total_refunded))
    returned_so_far = max(Decimal("0.00"), money(total_returned_value))
    item_val = max(Decimal("0.00"), money(returned_item_value))

    net_collected_before = max(Decimal("0.00"), money(gross - refunded_so_far))
    net_bill_payable_before = max(Decimal("0.00"), money(inv_total - returned_so_far))
    current_balance_due = max(Decimal("0.00"), money(net_bill_payable_before - net_collected_before))

    effective_return_val = min(item_val, net_bill_payable_before)
    balance_adjustment = min(effective_return_val, current_balance_due)
    actual_refund = max(
        Decimal("0.00"),
        min(money(effective_return_val - balance_adjustment), net_collected_before),
    )

    new_total_returned_value = min(inv_total, money(returned_so_far + effective_return_val))
    new_net_bill_payable = max(Decimal("0.00"), money(inv_total - new_total_returned_value))
    new_total_refunded = money(refunded_so_far + actual_refund)
    new_net_collected = max(Decimal("0.00"), money(gross - new_total_refunded))
    new_balance_due = max(Decimal("0.00"), money(new_net_bill_payable - new_net_collected))
    new_payment_status = derive_payment_status(
        gross, new_total_refunded, new_net_collected, new_balance_due
    )

    return {
        "returned_item_value": effective_return_val,
        "balance_adjustment_amount": balance_adjustment,
        "actual_refund_amount": actual_refund,
        "new_total_returned_value": new_total_returned_value,
        "new_net_bill_payable": new_net_bill_payable,
        "new_total_refunded": new_total_refunded,
        "new_net_collected": new_net_collected,
        "new_balance_due": new_balance_due,
        "payment_status": new_payment_status,
    }


def _reconcile_invoice_payment_summary(
    inv: Invoice,
    *,
    store_id: str | None = None,
    lock_token: str | None = None,
    persist: bool = True,
    preloaded_payments: list | None = None,
    preloaded_returns: list | None = None,
) -> dict:
    """
    Reconcile invoice payment & refund accounting from append-only ledgers.
    Preserves legacy pre-feature invoices via payment_tracking_initialized == False.
    """
    sid = str(store_id or inv.store_id)
    inv_id = str(inv.id)
    invoice_total = max(Decimal("0.00"), money(inv.total or 0))

    with tenant_scope(sid):
        payments = (
            preloaded_payments
            if preloaded_payments is not None
            else list(
                InvoicePayment.objects(store_id=sid, invoice_id=inv_id).order_by("created_at")
            )
        )
        returns = (
            preloaded_returns
            if preloaded_returns is not None
            else list(InvoiceReturn.objects(store_id=sid, invoice_id=inv_id))
        )

    initialized = bool(getattr(inv, "payment_tracking_initialized", False))
    is_legacy = (not initialized) and len(payments) == 0

    total_refunded = sum((money(r.total_refund or 0) for r in returns), Decimal("0.00"))
    total_balance_adjusted = sum(
        (money(getattr(r, "balance_adjustment_amount", 0) or 0) for r in returns),
        Decimal("0.00"),
    )
    raw_returned_value = sum(
        (
            money(
                getattr(r, "returned_item_value", None)
                if getattr(r, "returned_item_value", None) not in (None, Decimal("0.00"), 0)
                else (
                    money(getattr(r, "balance_adjustment_amount", 0) or 0)
                    + money(r.total_refund or 0)
                )
            )
            for r in returns
        ),
        Decimal("0.00"),
    )
    total_returned_value = min(invoice_total, money(raw_returned_value))

    if is_legacy:
        gross_received = invoice_total
        last_change_amount = Decimal("0.00")
        net_collected = max(Decimal("0.00"), money(gross_received - total_refunded))
        net_bill_payable = (
            Decimal("0.00")
            if inv.status == "CANCELLED"
            else max(Decimal("0.00"), money(invoice_total - total_returned_value))
        )
        balance_due = Decimal("0.00")
    else:
        gross_received = sum((money(p.applied_amount or 0) for p in payments), Decimal("0.00"))
        last_change_amount = money(payments[-1].change_amount or 0) if payments else Decimal("0.00")
        net_collected = max(Decimal("0.00"), money(gross_received - total_refunded))
        net_bill_payable = (
            Decimal("0.00")
            if inv.status == "CANCELLED"
            else max(Decimal("0.00"), money(invoice_total - total_returned_value))
        )
        balance_due = (
            Decimal("0.00")
            if inv.status == "CANCELLED"
            else max(Decimal("0.00"), money(net_bill_payable - net_collected))
        )

    payment_status = derive_payment_status(
        gross_received, total_refunded, net_collected, balance_due
    )

    if persist and (initialized or len(payments) > 0):
        update_filter = {"_id": inv.id, "store_id": sid}
        if lock_token:
            update_filter["payment_lock_token"] = lock_token
        with tenant_scope(sid):
            res = Invoice._get_collection().update_one(
                update_filter,
                {
                    "$set": {
                        "payment_tracking_initialized": True,
                        "total_received": Decimal128(money(gross_received)),
                        "total_refunded": Decimal128(money(total_refunded)),
                        "total_balance_adjusted": Decimal128(money(total_balance_adjusted)),
                        "total_returned_value": Decimal128(money(total_returned_value)),
                        "balance_due": Decimal128(money(balance_due)),
                        "last_change_amount": Decimal128(money(last_change_amount)),
                        "payment_status": payment_status,
                    }
                },
            )
            if lock_token and res.matched_count == 0:
                raise LockOwnershipLostError(
                    "Payment lock ownership was lost before updating invoice summary."
                )
            inv.reload()

    return {
        "payment_tracking_initialized": initialized,
        "payment_status": payment_status,
        "gross_received": gross_received,
        "total_received": gross_received,
        "total_refunded": total_refunded,
        "total_balance_adjusted": total_balance_adjusted,
        "total_returned_value": total_returned_value,
        "net_collected": net_collected,
        "net_bill_payable": net_bill_payable,
        "balance_due": balance_due,
        "refundable_balance": net_collected,
        "last_change_amount": last_change_amount,
        "latest_receipt_no": payments[-1].receipt_no if payments else None,
        "payments": payments,
    }


def acquire_invoice_payment_lock(store_id: str, invoice_oid) -> str | None:
    """Acquire a 30-second per-invoice payment lock lease atomically."""
    token = uuid.uuid4().hex
    now = datetime.utcnow()
    expires_at = now + timedelta(seconds=PAYMENT_LOCK_TTL_SECONDS)
    with tenant_scope(str(store_id)):
        doc = Invoice._get_collection().find_one_and_update(
            {
                "_id": invoice_oid,
                "store_id": str(store_id),
                "$or": [
                    {"payment_lock_token": {"$in": [None, ""]}},
                    {"payment_lock_expires_at": {"$lt": now}},
                ],
            },
            {
                "$set": {
                    "payment_lock_token": token,
                    "payment_lock_expires_at": expires_at,
                }
            },
            return_document=ReturnDocument.AFTER,
        )
    return token if doc else None


def renew_invoice_payment_lock(store_id: str, invoice_oid, lock_token: str) -> bool:
    """Renew lock lease only if this caller still owns the lock token."""
    if not lock_token:
        return False
    expires_at = datetime.utcnow() + timedelta(seconds=PAYMENT_LOCK_TTL_SECONDS)
    with tenant_scope(str(store_id)):
        res = Invoice._get_collection().update_one(
            {
                "_id": invoice_oid,
                "store_id": str(store_id),
                "payment_lock_token": lock_token,
            },
            {"$set": {"payment_lock_expires_at": expires_at}},
        )
    return res.matched_count == 1


def release_invoice_payment_lock(store_id: str, invoice_oid, lock_token: str) -> None:
    """Release lock only if this caller still owns the lock token."""
    if not lock_token:
        return
    with tenant_scope(str(store_id)):
        Invoice._get_collection().update_one(
            {
                "_id": invoice_oid,
                "store_id": str(store_id),
                "payment_lock_token": lock_token,
            },
            {
                "$set": {
                    "payment_lock_token": "",
                    "payment_lock_expires_at": None,
                }
            },
        )
