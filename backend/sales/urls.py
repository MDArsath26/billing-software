from django.urls import path
from .views import (
    InvoiceCancelAPIView,
    InvoiceCreateAPIView,
    InvoiceDetailAPIView,
    InvoicePaymentListCreateAPIView,
    InvoiceReturnListCreateAPIView,
)

urlpatterns = [
    path("", InvoiceCreateAPIView.as_view(), name="invoice_create_list"),
    path("returns/", InvoiceReturnListCreateAPIView.as_view(), name="invoice_returns_list"),
    path("<str:invoice_id>/", InvoiceDetailAPIView.as_view(), name="invoice_detail"),
    path("<str:invoice_id>/cancel/", InvoiceCancelAPIView.as_view(), name="invoice_cancel"),
    path("<str:invoice_id>/returns/", InvoiceReturnListCreateAPIView.as_view(), name="invoice_return_create"),
    path("<str:invoice_id>/payments/", InvoicePaymentListCreateAPIView.as_view(), name="invoice_payment_list_create"),
]
