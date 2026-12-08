from decimal import Decimal
import re

from bson.errors import InvalidId
from mongoengine.errors import DoesNotExist, NotUniqueError, ValidationError
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import (
    CanExportCustomers,
    CanManageCustomers,
    IsStoreManager,
)
from config.audit_logger import record_platform_audit
from config.csv_utils import stream_csv_response
from sales.models import Invoice, InvoiceReturn

from .models import Customer
from .serializers import CustomerSerializer


class CustomerListCreateView(APIView):
    permission_classes = [IsAuthenticated, CanManageCustomers]

    def get(self, request):
        search = (request.query_params.get("search") or "").strip()
        include_archived = request.query_params.get("include_archived") == "true"

        filters = {"store_id": str(request.tenant.id)}
        if not include_archived:
            filters["is_active"] = {"$ne": False}
        if search:
            escaped = re.escape(search)
            filters["$or"] = [
                {"name": {"$regex": escaped, "$options": "i"}},
                {"phone": {"$regex": escaped, "$options": "i"}},
                {"email": {"$regex": escaped, "$options": "i"}},
            ]

        customers = Customer.objects(__raw__=filters)
        serializer = CustomerSerializer(customers, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = CustomerSerializer(data=request.data)
        if serializer.is_valid():
            try:
                customer = serializer.save()
                record_platform_audit(
                    action="CUSTOMER_CREATED",
                    entity_type="Customer",
                    entity_id=str(customer.id),
                    store_id=str(request.tenant.id),
                    after={"name": customer.name, "phone": customer.phone},
                    request=request,
                )
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            except NotUniqueError:
                return Response(
                    {"phone": ["Customer with this phone number already exists."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class CustomerDetailView(APIView):
    def get_permissions(self):
        if self.request.method == "DELETE":
            return [IsAuthenticated(), IsStoreManager()]
        return [IsAuthenticated(), CanManageCustomers()]

    def get_object(self, id):
        try:
            return Customer.objects.get(id=id)
        except (DoesNotExist, ValidationError, InvalidId):
            return None

    def get(self, request, id):
        customer = self.get_object(id)
        if not customer:
            return Response(status=status.HTTP_404_NOT_FOUND)
        serializer = CustomerSerializer(customer)
        return Response(serializer.data)

    def put(self, request, id):
        customer = self.get_object(id)
        if not customer:
            return Response(status=status.HTTP_404_NOT_FOUND)

        before = {
            "name": customer.name,
            "phone": customer.phone,
            "email": customer.email,
            "address": customer.address,
            "is_active": bool(getattr(customer, "is_active", True)),
        }
        serializer = CustomerSerializer(
            customer, data=request.data, partial=(request.method == "PATCH")
        )
        if serializer.is_valid():
            try:
                updated = serializer.save()
                record_platform_audit(
                    action="CUSTOMER_UPDATED",
                    entity_type="Customer",
                    entity_id=str(updated.id),
                    store_id=str(request.tenant.id),
                    before=before,
                    after={
                        "name": updated.name,
                        "phone": updated.phone,
                        "email": updated.email,
                        "address": updated.address,
                        "is_active": bool(getattr(updated, "is_active", True)),
                    },
                    request=request,
                )
                return Response(serializer.data)
            except NotUniqueError:
                return Response(
                    {"phone": ["Customer with this phone number already exists."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, id):
        return self.put(request, id)

    def delete(self, request, id):
        customer = self.get_object(id)
        if not customer:
            return Response(status=status.HTTP_404_NOT_FOUND)

        store_id = str(request.tenant.id)
        cust_id = str(customer.id)
        has_invoices = bool(
            Invoice.objects(
                store_id=store_id,
                __raw__={
                    "$or": [
                        {"customer_id": cust_id},
                        {"customer_phone": customer.phone},
                    ]
                },
            ).first()
        )
        if has_invoices:
            customer.is_active = False
            customer.save()
            record_platform_audit(
                action="CUSTOMER_ARCHIVED",
                entity_type="Customer",
                entity_id=cust_id,
                store_id=store_id,
                before={"name": customer.name, "phone": customer.phone, "is_active": True},
                after={"is_active": False},
                request=request,
            )
            return Response(status=status.HTTP_204_NO_CONTENT)

        before = {"name": customer.name, "phone": customer.phone}
        customer.delete()
        record_platform_audit(
            action="CUSTOMER_DELETED",
            entity_type="Customer",
            entity_id=cust_id,
            store_id=store_id,
            before=before,
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class CustomerHistoryView(APIView):
    """Returns purchase history and spend summary for a store customer (OWN-M10)."""

    permission_classes = [IsAuthenticated, CanManageCustomers]

    def get(self, request, id):
        try:
            customer = Customer.objects.get(id=id)
        except (DoesNotExist, ValidationError, InvalidId):
            return Response({"detail": "Customer not found."}, status=status.HTTP_404_NOT_FOUND)

        store_id = str(request.tenant.id)
        invoices = list(
            Invoice.objects(
                store_id=store_id,
                __raw__={
                    "$or": [
                        {"customer_id": str(customer.id)},
                        {"customer_phone": customer.phone},
                    ]
                },
            ).order_by("-created_at")
        )
        inv_ids = [str(inv.id) for inv in invoices]
        refunds_by_invoice = {}
        if inv_ids:
            for ret in InvoiceReturn.objects(store_id=store_id, invoice_id__in=inv_ids):
                inv_key = str(ret.invoice_id)
                refunds_by_invoice[inv_key] = refunds_by_invoice.get(inv_key, Decimal("0.00")) + Decimal(
                    str(ret.total_refund or "0.00")
                )

        total_spend = Decimal("0.00")
        history = []
        for inv in invoices:
            inv_id = str(inv.id)
            inv_status = getattr(inv, "status", "COMPLETED") or "COMPLETED"
            gross = Decimal(str(inv.total or "0.00"))
            refunded = refunds_by_invoice.get(inv_id, Decimal("0.00"))
            if inv_status == "CANCELLED":
                net = Decimal("0.00")
            else:
                net = max(Decimal("0.00"), gross - refunded)
                total_spend += net
            history.append(
                {
                    "id": inv_id,
                    "invoice_no": inv.invoice_no,
                    "status": inv_status,
                    "payment_method": inv.payment_method,
                    "total": f"{gross:.2f}",
                    "refunded_amount": f"{refunded:.2f}",
                    "net_total": f"{net:.2f}",
                    "items_count": len(inv.items),
                    "created_at": inv.created_at.isoformat() if inv.created_at else None,
                }
            )
        return Response(
            {
                "customer": CustomerSerializer(customer).data,
                "invoice_count": len(history),
                "total_spend": f"{total_spend:.2f}",
                "invoices": history,
            },
            status=status.HTTP_200_OK,
        )


class CustomerExportView(APIView):
    """Restricted CSV export of store customers (OWNER/MANAGER only, audited)."""

    permission_classes = [IsAuthenticated, CanExportCustomers]

    def get(self, request):
        store_id = str(request.tenant.id)
        count = Customer.objects(store_id=store_id, is_active__ne=False).count()

        record_platform_audit(
            action="CUSTOMERS_EXPORTED",
            entity_type="Customer",
            entity_id=store_id,
            store_id=store_id,
            after={"count": count},
            request=request,
        )

        def row_iter():
            for c in Customer.objects(store_id=store_id, is_active__ne=False).no_cache():
                yield [
                    c.name,
                    c.phone,
                    c.email or "",
                    c.address or "",
                    c.created_at.isoformat() if c.created_at else "",
                ]

        return stream_csv_response(
            "customers_export.csv",
            ["Name", "Phone", "Email", "Address", "Created At"],
            row_iter(),
            store_id=store_id,
        )
