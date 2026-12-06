from django.contrib import admin
from django.urls import include, path

from accounts.views_onboarding import (
    SelfServiceShopProvisionAPIView,
    ShopSlugCheckAPIView,
)
from accounts.views_staff import StaffDetailAPIView, StaffListCreateAPIView
from accounts.views_support import (
    HealthCheckAPIView,
    PublicPlansAPIView,
    ReadinessCheckAPIView,
    ShopDataExportAPIView,
    StoreNotificationReadAPIView,
    StoreNotificationsAPIView,
    SupportRequestListCreateAPIView,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", HealthCheckAPIView.as_view(), name="health_check"),
    path("api/health/ready/", ReadinessCheckAPIView.as_view(), name="readiness_check"),
    path("api/public/plans/", PublicPlansAPIView.as_view(), name="public_plans"),
    path("api/onboarding/check-slug/", ShopSlugCheckAPIView.as_view(), name="onboarding_check_slug"),
    path("api/onboarding/shop/", SelfServiceShopProvisionAPIView.as_view(), name="onboarding_shop"),
    path("api/admin/", include("tenants.urls_admin")),
    path("api/auth/", include("accounts.urls")),
    path("api/staff/", StaffListCreateAPIView.as_view(), name="staff_list_create"),
    path("api/staff/<str:membership_id>/", StaffDetailAPIView.as_view(), name="staff_detail"),
    path("api/notifications/", StoreNotificationsAPIView.as_view(), name="store_notifications"),
    path("api/notifications/read-all/", StoreNotificationReadAPIView.as_view(), name="store_notifications_read_all"),
    path("api/notifications/<str:notification_id>/read/", StoreNotificationReadAPIView.as_view(), name="store_notification_read"),
    path("api/support/requests/", SupportRequestListCreateAPIView.as_view(), name="support_requests"),
    path("api/support/export-bundle/", ShopDataExportAPIView.as_view(), name="support_export_bundle"),
    path("api/products/", include("products.urls")),
    path("api/invoices/", include("sales.urls")),
    path("api/customers/", include("customers.urls")),
    path("api/reports/", include("reports.urls")),
]
