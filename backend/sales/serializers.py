from decimal import Decimal
from rest_framework import serializers


class InvoiceItemCreateSerializer(serializers.Serializer):
    product_id = serializers.CharField()
    variant_id = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    qty = serializers.IntegerField(min_value=1)


class InvoiceCreateSerializer(serializers.Serializer):
    is_gst_enabled = serializers.BooleanField(required=False)
    tax_inclusive = serializers.BooleanField(required=False)
    gst_type = serializers.ChoiceField(choices=["INTRA_STATE", "INTER_STATE"], required=False)
    customer_id = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    customer_name = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    customer_phone = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    customer_address = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    payment_method = serializers.ChoiceField(
        choices=["CASH", "UPI", "CARD", "SPLIT"], default="CASH"
    )
    split_payments = serializers.DictField(required=False, default=dict)
    amount_received = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, allow_null=True, min_value=0
    )
    payment_notes = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, max_length=300
    )
    discount_amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, default=0, min_value=0
    )
    idempotency_key = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    items = InvoiceItemCreateSerializer(many=True)


class InvoicePaymentCreateSerializer(serializers.Serializer):
    amount_received = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=True, min_value=Decimal("0.01")
    )
    payment_method = serializers.ChoiceField(
        choices=["CASH", "UPI", "CARD", "SPLIT"], default="CASH"
    )
    split_payments = serializers.DictField(required=False, default=dict)
    notes = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, max_length=300
    )
    idempotency_key = serializers.CharField(required=False, allow_blank=True, allow_null=True)


class ReturnItemSerializer(serializers.Serializer):
    product_id = serializers.CharField()
    variant_id = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    qty = serializers.IntegerField(min_value=1)
    restock = serializers.BooleanField(default=True)


class InvoiceReturnCreateSerializer(serializers.Serializer):
    reason = serializers.CharField(required=True, max_length=500, trim_whitespace=True)
    refund_method = serializers.ChoiceField(
        choices=["CASH", "UPI", "CARD", "STORE_CREDIT"], default="CASH"
    )
    items = ReturnItemSerializer(many=True)

    def validate_reason(self, value):
        cleaned = (value or "").strip()
        if not cleaned:
            raise serializers.ValidationError("A return reason is required.")
        return cleaned


class InvoiceCancelSerializer(serializers.Serializer):
    reason = serializers.CharField(required=True, max_length=500, trim_whitespace=True)
    restock = serializers.BooleanField(default=True)

    def validate_reason(self, value):
        cleaned = (value or "").strip()
        if not cleaned:
            raise serializers.ValidationError("A cancellation reason is required.")
        return cleaned
