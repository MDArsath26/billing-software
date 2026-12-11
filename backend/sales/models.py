from datetime import datetime
from mongoengine import (
    BooleanField,
    DateTimeField,
    DecimalField,
    DictField,
    EmbeddedDocument,
    EmbeddedDocumentListField,
    IntField,
    StringField,
)
from config.tenant_models import TenantScopedDocument


class InvoiceSequence(TenantScopedDocument):
    """Per-shop financial-year sequential counter for invoices and credit notes."""

    sequence_key = StringField(required=True, max_length=64)
    last_seq = IntField(default=0, min_value=0)

    meta = {
        "collection": "invoice_sequences",
        "indexes": [
            {"fields": ["store_id", "sequence_key"], "unique": True},
        ],
    }


class InvoiceItem(EmbeddedDocument):
    product_id = StringField(required=True)
    variant_id = StringField(null=True, default=None)
    variant_label = StringField(default="")
    name = StringField(required=True)
    sku = StringField(required=True)
    hsn_code = StringField(default="")

    qty = IntField(required=True, min_value=1)
    returned_qty = IntField(default=0, min_value=0)
    unit_price = DecimalField(required=True, precision=2, min_value=0)
    cost_price = DecimalField(default=0, precision=2, min_value=0)
    gst_rate = DecimalField(default=0, precision=2, min_value=0)

    line_subtotal = DecimalField(required=True, precision=2, min_value=0)
    line_tax = DecimalField(default=0, precision=2, min_value=0)
    line_cgst = DecimalField(default=0, precision=2, min_value=0)
    line_sgst = DecimalField(default=0, precision=2, min_value=0)
    line_igst = DecimalField(default=0, precision=2, min_value=0)
    line_total = DecimalField(required=True, precision=2, min_value=0)


class Invoice(TenantScopedDocument):
    STATUS_CHOICES = ("COMPLETED", "CANCELLED", "PARTIALLY_RETURNED", "RETURNED")
    PAYMENT_STATUS_CHOICES = (
        "UNPAID",
        "PARTIAL",
        "PAID",
        "PARTIALLY_REFUNDED",
        "REFUNDED",
    )

    invoice_no = StringField(required=True)
    financial_year = StringField(default="")
    status = StringField(choices=STATUS_CHOICES, default="COMPLETED")

    is_gst_enabled = BooleanField(default=False)
    tax_inclusive = BooleanField(default=False)
    gst_type = StringField(choices=("INTRA_STATE", "INTER_STATE"), default="INTRA_STATE")

    customer_id = StringField(null=True, default=None)
    customer_name = StringField(null=True)
    customer_phone = StringField(null=True)
    customer_address = StringField(null=True, default="")

    payment_method = StringField(default="CASH")  # CASH/UPI/CARD/SPLIT
    split_payments = DictField(default=dict)

    payment_tracking_initialized = BooleanField(default=False)
    payment_status = StringField(choices=PAYMENT_STATUS_CHOICES, default="UNPAID")
    total_received = DecimalField(default=0, precision=2, min_value=0)
    total_refunded = DecimalField(default=0, precision=2, min_value=0)
    total_balance_adjusted = DecimalField(default=0, precision=2, min_value=0)
    total_returned_value = DecimalField(default=0, precision=2, min_value=0)
    balance_due = DecimalField(default=0, precision=2, min_value=0)
    last_change_amount = DecimalField(default=0, precision=2, min_value=0)
    payment_lock_token = StringField(default="", null=True)
    payment_lock_expires_at = DateTimeField(null=True, default=None)

    subtotal = DecimalField(default=0, precision=2)
    tax_amount = DecimalField(default=0, precision=2)
    cgst_amount = DecimalField(default=0, precision=2)
    sgst_amount = DecimalField(default=0, precision=2)
    igst_amount = DecimalField(default=0, precision=2)
    discount_amount = DecimalField(default=0, precision=2)
    total = DecimalField(default=0, precision=2)

    cancelled_at = DateTimeField(null=True)
    cancelled_by = StringField(default="")
    cancellation_reason = StringField(default="")

    created_by = StringField(required=True)
    created_at = DateTimeField(default=datetime.utcnow)

    items = EmbeddedDocumentListField(InvoiceItem)

    meta = {
        "collection": "invoices",
        "indexes": [
            {"fields": ["store_id", "invoice_no"], "unique": True},
            ("store_id", "created_at"),
            ("store_id", "status"),
            ("store_id", "customer_phone"),
        ],
    }


class InvoiceReturnItem(EmbeddedDocument):
    product_id = StringField(required=True)
    variant_id = StringField(null=True, default=None)
    name = StringField(required=True)
    sku = StringField(required=True)
    qty = IntField(required=True, min_value=1)
    unit_price = DecimalField(required=True, precision=2, min_value=0)
    tax_refund = DecimalField(default=0, precision=2, min_value=0)
    line_refund = DecimalField(required=True, precision=2, min_value=0)
    restocked = BooleanField(default=True)


class InvoiceReturn(TenantScopedDocument):
    """Immutable credit note / return / cancellation reversal linked to original Invoice."""

    RETURN_TYPES = ("RETURN", "CANCELLATION")

    return_no = StringField(required=True)
    invoice_id = StringField(required=True)
    invoice_no = StringField(required=True)
    return_type = StringField(choices=RETURN_TYPES, default="RETURN")
    refund_method = StringField(default="CASH")
    returned_item_value = DecimalField(default=0, precision=2, min_value=0)
    balance_adjustment_amount = DecimalField(default=0, precision=2, min_value=0)
    total_refund = DecimalField(default=0, precision=2, min_value=0)
    tax_refund = DecimalField(default=0, precision=2, min_value=0)
    reason = StringField(default="", max_length=500)
    items = EmbeddedDocumentListField(InvoiceReturnItem)
    created_by = StringField(required=True)
    created_at = DateTimeField(default=datetime.utcnow)

    meta = {
        "collection": "invoice_returns",
        "indexes": [
            {"fields": ["store_id", "return_no"], "unique": True},
            ("store_id", "invoice_id"),
            ("store_id", "-created_at"),
        ],
        "ordering": ["-created_at"],
    }


class InvoicePayment(TenantScopedDocument):
    """Immutable append-only payment receipt record linked to an Invoice."""

    PAYMENT_METHODS = ("CASH", "UPI", "CARD", "SPLIT")

    receipt_no = StringField(required=True)
    invoice_id = StringField(required=True)
    invoice_no = StringField(required=True)
    payment_method = StringField(choices=PAYMENT_METHODS, required=True, default="CASH")
    split_payments = DictField(default=dict)
    amount_tendered = DecimalField(required=True, precision=2, min_value=0)
    applied_amount = DecimalField(required=True, precision=2, min_value=0)
    change_amount = DecimalField(default=0, precision=2, min_value=0)
    notes = StringField(default="", max_length=300)
    idempotency_key = StringField(null=True, default=None, max_length=128)
    collected_by = StringField(required=True)
    created_at = DateTimeField(default=datetime.utcnow)

    meta = {
        "collection": "invoice_payments",
        "indexes": [
            {"fields": ["store_id", "receipt_no"], "unique": True},
            ("store_id", "invoice_id", "created_at"),
            {
                "fields": ["store_id", "invoice_id", "idempotency_key"],
                "unique": True,
                "partialFilterExpression": {"idempotency_key": {"$type": "string"}},
            },
        ],
        "ordering": ["created_at"],
    }
