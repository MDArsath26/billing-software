import csv
from io import StringIO

from django.http import StreamingHttpResponse
from mongoengine.errors import DoesNotExist, NotUniqueError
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
from sales.models import Invoice

from .models import Customer
from .serializers import CustomerSerializer


class CustomerListCreateView(APIView):
    permission_classes = [IsAuthenticated, CanManageCustomers]

    def get(self, request):
        search = (request.query_params.get("search") or "").strip()
        if search:
            customers = Customer.objects(
                __raw__={
                    "$or": [
                        {"name": {"$regex": search, "$options": "i"}},
                        {"phone": {"$regex": search, "$options": "i"}},
                        {"email": {"$regex": search, "$options": "i"}},
                    ]
                }
            )
        else:
            customers = Customer.objects.all()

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
        except (DoesNotExist, Exception):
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

        serializer = CustomerSerializer(customer, data=request.data)
        if serializer.is_valid():
            try:
                serializer.save()
                return Response(serializer.data)
            except NotUniqueError:
                return Response(
                    {"phone": ["Customer with this phone number already exists."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, id):
        customer = self.get_object(id)
        if not customer:
            return Response(status=status.HTTP_404_NOT_FOUND)
        customer.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CustomerHistoryView(APIView):
    """Returns purchase history and spend summary for a store customer (OWN-M10)."""

    permission_classes = [IsAuthenticated, CanManageCustomers]

    def get(self, request, id):
        try:
            customer = Customer.objects.get(id=id)
        except (DoesNotExist, Exception):
            return Response({"detail": "Customer not found."}, status=status.HTTP_404_NOT_FOUND)

        invoices = list(
            Invoice.objects(
                __raw__={
                    "$or": [
                        {"customer_id": str(customer.id)},
                        {"customer_phone": customer.phone},
                    ]
                }
            ).order_by("-created_at")
        )
        total_spend = sum(float(inv.total or 0) for inv in invoices if getattr(inv, "status", "COMPLETED") != "CANCELLED")
        history = [
            {
                "id": str(inv.id),
                "invoice_no": inv.invoice_no,
                "status": getattr(inv, "status", "COMPLETED"),
                "payment_method": inv.payment_method,
                "total": str(inv.total),
                "items_count": len(inv.items),
                "created_at": inv.created_at.isoformat() if inv.created_at else None,
            }
            for inv in invoices
        ]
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
        customers = list(Customer.objects.all())

        buf = StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Name", "Phone", "Email", "Address", "Created At"])
        for c in customers:
            writer.writerow(
                [
                    c.name,
                    c.phone,
                    c.email or "",
                    c.address or "",
                    c.created_at.isoformat() if c.created_at else "",
                ]
            )

        record_platform_audit(
            action="CUSTOMERS_EXPORTED",
            entity_type="Customer",
            entity_id=store_id,
            store_id=store_id,
            after={"count": len(customers)},
            request=request,
        )

        resp = StreamingHttpResponse(
            iter(["\ufeff" + buf.getvalue()]),
            content_type="text/csv; charset=utf-8",
        )
        resp["Content-Disposition"] = 'attachment; filename="customers_export.csv"'
        return resp
