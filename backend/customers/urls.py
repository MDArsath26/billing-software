from django.urls import path
from .views import (
    CustomerDetailView,
    CustomerExportView,
    CustomerHistoryView,
    CustomerListCreateView,
)

urlpatterns = [
    path("", CustomerListCreateView.as_view(), name="customer-list-create"),
    path("export/", CustomerExportView.as_view(), name="customer-export"),
    path("<str:id>/", CustomerDetailView.as_view(), name="customer-detail"),
    path("<str:id>/history/", CustomerHistoryView.as_view(), name="customer-history"),
]
