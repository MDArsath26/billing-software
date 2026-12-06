from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pymongo import ReturnDocument

from config.tenant_context import tenant_scope
from sales.models import InvoiceSequence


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
