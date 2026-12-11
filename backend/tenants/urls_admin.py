from django.urls import path

from accounts.views_admin import (
    AdminAuditLogExportAPIView,
    AdminAuditLogListAPIView,
    AdminBootstrapAPIView,
    AdminLoginAPIView,
    AdminMeAPIView,
    AdminTokenRefreshAPIView,
)
from tenants.views_admin import (
    AdminDashboardStatsAPIView,
    AdminPlanDetailAPIView,
    AdminPlanListCreateAPIView,
    AdminPlatformSettingsAPIView,
    AdminRecoveryRequestApproveAPIView,
    AdminRecoveryRequestDetailAPIView,
    AdminRecoveryRequestListAPIView,
    AdminRecoveryRequestRejectAPIView,
    AdminRecoveryRequestReviewAPIView,
    AdminShopAssignPlanAPIView,
    AdminShopDetailAPIView,
    AdminShopListAPIView,
    AdminShopOverridesAPIView,
    AdminShopSlugCheckAPIView,
    AdminShopStatusAPIView,
    AdminShopVerifyOwnerAPIView,
    AdminSupportRequestListAPIView,
    AdminSupportRequestResolveAPIView,
    AdminSystemHealthAPIView,
)

urlpatterns = [
    # Auth (ADM-M1)
    path("auth/bootstrap/", AdminBootstrapAPIView.as_view(), name="admin_bootstrap"),
    path("auth/login/", AdminLoginAPIView.as_view(), name="admin_login"),
    path("auth/refresh/", AdminTokenRefreshAPIView.as_view(), name="admin_token_refresh"),
    path("auth/me/", AdminMeAPIView.as_view(), name="admin_me"),
    # Dashboard & System Health (ADM-M2)
    path("dashboard/stats/", AdminDashboardStatsAPIView.as_view(), name="admin_dashboard_stats"),
    path("system/health/", AdminSystemHealthAPIView.as_view(), name="admin_system_health"),
    # Shops & Lifecycle (ADM-M3, ADM-M4 — manual shop creation retired)
    path("shops/check-slug/", AdminShopSlugCheckAPIView.as_view(), name="admin_shop_check_slug"),
    path("shops/", AdminShopListAPIView.as_view(), name="admin_shop_list"),
    path("shops/<str:shop_id>/", AdminShopDetailAPIView.as_view(), name="admin_shop_detail"),
    # Support Tickets (ADM-M7) & Unverified Account Recovery Queue (V1.0)
    path("support-tickets/", AdminSupportRequestListAPIView.as_view(), name="admin_support_tickets"),
    path("support-tickets/<str:ticket_id>/", AdminSupportRequestResolveAPIView.as_view(), name="admin_support_ticket_resolve"),
    path("recovery-requests/", AdminRecoveryRequestListAPIView.as_view(), name="admin_recovery_request_list"),
    path("recovery-requests/<int:request_id>/", AdminRecoveryRequestDetailAPIView.as_view(), name="admin_recovery_request_detail"),
    path("recovery-requests/<int:request_id>/review/", AdminRecoveryRequestReviewAPIView.as_view(), name="admin_recovery_request_review"),
    path("recovery-requests/<int:request_id>/approve/", AdminRecoveryRequestApproveAPIView.as_view(), name="admin_recovery_request_approve"),
    path("recovery-requests/<int:request_id>/reject/", AdminRecoveryRequestRejectAPIView.as_view(), name="admin_recovery_request_reject"),
    path("shops/<str:shop_id>/status/", AdminShopStatusAPIView.as_view(), name="admin_shop_status"),
    path(
        "shops/<str:shop_id>/assign-plan/",
        AdminShopAssignPlanAPIView.as_view(),
        name="admin_shop_assign_plan",
    ),
    path(
        "shops/<str:shop_id>/overrides/",
        AdminShopOverridesAPIView.as_view(),
        name="admin_shop_overrides",
    ),
    path(
        "shops/<str:shop_id>/verify-owner/",
        AdminShopVerifyOwnerAPIView.as_view(),
        name="admin_shop_verify_owner",
    ),
    # Plans (ADM-M4)
    path("plans/", AdminPlanListCreateAPIView.as_view(), name="admin_plan_list_create"),
    path("plans/<str:plan_id>/", AdminPlanDetailAPIView.as_view(), name="admin_plan_detail"),
    # Platform Settings (ADM-M6)
    path(
        "settings/platform/",
        AdminPlatformSettingsAPIView.as_view(),
        name="admin_platform_settings",
    ),
    # Audit Logs (ADM-M7)
    path("audit-logs/", AdminAuditLogListAPIView.as_view(), name="admin_audit_logs"),
    path(
        "audit-logs/export/",
        AdminAuditLogExportAPIView.as_view(),
        name="admin_audit_logs_export",
    ),
]
