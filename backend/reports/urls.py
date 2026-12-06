from django.urls import path
from .views import (
    DashboardStatsAPIView,
    InventoryReportAPIView,
    InventoryReportExportAPIView,
    ProfitReportAPIView,
    ProfitReportExportAPIView,
    SalesReportAPIView,
    SalesReportExportAPIView,
)

urlpatterns = [
    path("dashboard/", DashboardStatsAPIView.as_view(), name="dashboard-stats"),
    path("sales/", SalesReportAPIView.as_view(), name="sales-report"),
    path("sales/export/", SalesReportExportAPIView.as_view(), name="sales-report-export"),
    path("inventory/", InventoryReportAPIView.as_view(), name="inventory-report"),
    path("inventory/export/", InventoryReportExportAPIView.as_view(), name="inventory-report-export"),
    path("profit/", ProfitReportAPIView.as_view(), name="profit-report"),
    path("profit/export/", ProfitReportExportAPIView.as_view(), name="profit-report-export"),
]
