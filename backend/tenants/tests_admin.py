from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from bson import ObjectId
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from pymongo.errors import ServerSelectionTimeoutError
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from config.middleware import MAINTENANCE_CACHE_KEY
from tenants.services.entitlement_service import EntitlementService

User = get_user_model()


class SuperAdminAuthAndGuardTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.superuser = User.objects.create_superuser(
            username="admin@platform.com",
            email="admin@platform.com",
            password="AdminPassword123!",
        )
        self.shop_user = User.objects.create_user(
            username="owner@shop.com",
            email="owner@shop.com",
            password="OwnerPassword123!",
        )

    @patch("accounts.views_admin.record_platform_audit")
    def test_super_admin_login_succeeds_with_platform_admin_claims(self, mock_audit):
        resp = self.client.post(
            "/api/admin/auth/login/",
            {"username": "admin@platform.com", "password": "AdminPassword123!"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("access", resp.data)
        self.assertIn("refresh", resp.data)
        self.assertTrue(resp.data["user"]["is_platform_admin"])
        self.assertEqual(resp.data["user"]["role"], "SUPER_ADMIN")
        mock_audit.assert_called_once()
        self.assertEqual(
            mock_audit.call_args.kwargs["action"], "SUPER_ADMIN_LOGIN_SUCCESS"
        )

    def test_standard_shop_user_rejected_on_admin_login(self):
        resp = self.client.post(
            "/api/admin/auth/login/",
            {"username": "owner@shop.com", "password": "OwnerPassword123!"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            resp.data["detail"], "Access restricted to platform administrators."
        )

    def test_standard_user_jwt_rejected_by_admin_route_guard(self):
        refresh = RefreshToken.for_user(self.shop_user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
        resp = self.client.get("/api/admin/auth/me/")
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_super_admin_jwt_accepted_by_admin_route_guard(self):
        refresh = RefreshToken.for_user(self.superuser)
        refresh["is_platform_admin"] = True
        refresh["role"] = "SUPER_ADMIN"
        access = refresh.access_token
        access["is_platform_admin"] = True
        access["role"] = "SUPER_ADMIN"
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        resp = self.client.get("/api/admin/auth/me/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["username"], "admin@platform.com")

    def test_admin_refresh_rejects_non_admin_token(self):
        refresh = RefreshToken.for_user(self.shop_user)
        resp = self.client.post(
            "/api/admin/auth/refresh/",
            {"refresh": str(refresh)},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)


class MiddlewareTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.superuser = User.objects.create_superuser(
            username="root@platform.com",
            email="root@platform.com",
            password="RootPassword123!",
        )
        self.shop_user = User.objects.create_user(
            username="cashier@shop.com",
            email="cashier@shop.com",
            password="CashierPassword123!",
        )

    def test_maintenance_mode_blocks_shop_routes_but_allows_admin_routes(self):
        cache.set(
            MAINTENANCE_CACHE_KEY,
            {"maintenance_mode": True, "maintenance_message": "Upgrading database"},
            60,
        )
        shop_resp = self.client.get("/api/products/")
        self.assertEqual(shop_resp.status_code, 503)
        self.assertTrue(shop_resp.json()["maintenance_mode"])

        self.client.force_authenticate(user=self.superuser)
        admin_resp = self.client.get("/api/admin/auth/me/")
        self.assertEqual(admin_resp.status_code, status.HTTP_200_OK)

    @patch("config.middleware.Store")
    @patch("config.middleware.StoreMembership")
    def test_suspended_store_blocks_store_user_requests(
        self, mock_membership_cls, mock_store_cls
    ):
        cache.set(
            MAINTENANCE_CACHE_KEY,
            {"maintenance_mode": False, "maintenance_message": ""},
            60,
        )
        store_oid = ObjectId()
        mock_membership_cls.objects.return_value.first.return_value = SimpleNamespace(
            user_id=str(self.shop_user.id),
            store_id=str(store_oid),
            role="CASHIER",
            is_active=True,
        )
        mock_store_cls.objects.return_value.first.return_value = SimpleNamespace(
            id=store_oid,
            status="SUSPENDED",
            status_reason="Non-payment",
        )

        refresh = RefreshToken.for_user(self.shop_user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
        resp = self.client.get("/api/products/")
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.json()["status"], "SUSPENDED")

    @patch("accounts.services.recovery.record_platform_audit")
    def test_recovery_requests_exempt_from_tenant_scoping_and_admin_queue_protected(
        self, _mock_audit
    ):
        cache.set(
            MAINTENANCE_CACHE_KEY,
            {"maintenance_mode": False, "maintenance_message": ""},
            60,
        )
        # 1. Anonymous recovery submission succeeds without tenant context
        anon_resp = self.client.post(
            "/api/auth/recovery-requests/",
            {
                "identifier": "cashier@shop.com",
                "claimed_full_name": "Cashier User",
                "contact_phone": "9876543210",
            },
            format="json",
        )
        self.assertEqual(anon_resp.status_code, status.HTTP_202_ACCEPTED)

        # 2. Authenticated user with zero active stores using Bearer JWT is NOT blocked
        # by TenantScopingMiddleware on /api/auth/recovery-requests/ or .../complete/
        refresh = RefreshToken.for_user(self.shop_user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
        with patch("config.middleware.StoreMembership.objects") as mock_mem:
            mock_mem.return_value.first.return_value = None
            req_resp = self.client.post(
                "/api/auth/recovery-requests/",
                {
                    "identifier": "cashier@shop.com",
                    "claimed_full_name": "Cashier User",
                    "contact_phone": "9876543210",
                },
                format="json",
            )
            self.assertEqual(req_resp.status_code, status.HTTP_202_ACCEPTED)

            comp_resp = self.client.post(
                "/api/auth/recovery-requests/complete/",
                {
                    "identifier": "cashier@shop.com",
                    "token": "invalid-token",
                    "new_password": "NewStrongPass!987",
                    "confirm_password": "NewStrongPass!987",
                },
                format="json",
            )
            self.assertEqual(comp_resp.status_code, status.HTTP_400_BAD_REQUEST)

            # Super Admin recovery queue remains strictly forbidden to non-admins
            admin_q = self.client.get("/api/admin/recovery-requests/")
            self.assertEqual(admin_q.status_code, status.HTTP_403_FORBIDDEN)


class EntitlementServiceTests(APITestCase):
    def setUp(self):
        cache.clear()

    @patch("tenants.services.entitlement_service.EntitlementService.get_usage_metrics")
    @patch("tenants.services.entitlement_service.EntitlementService._resolve_plan_and_store")
    def test_overrides_take_precedence_over_plan_defaults(
        self, mock_resolve, mock_usage
    ):
        store_oid = ObjectId()
        plan_oid = ObjectId()
        mock_store = SimpleNamespace(
            id=store_oid,
            status="ACTIVE",
            subscription_plan_id=str(plan_oid),
            plan_overrides={
                "features": {"export_excel": True},
                "limits": {"product_limit": 250},
            },
        )
        mock_plan = SimpleNamespace(
            id=plan_oid,
            name="Free Core",
            code="FREE",
            features={"export_excel": False, "clothing_variants": True},
            limits={"product_limit": 100, "staff_limit": 1, "monthly_invoices": 300},
        )
        mock_resolve.return_value = (mock_store, mock_plan)
        mock_usage.return_value = {
            "product_limit": 150,
            "staff_limit": 1,
            "monthly_invoices": 10,
        }

        self.assertTrue(EntitlementService.has_feature(str(store_oid), "export_excel"))
        within, used, max_limit = EntitlementService.check_limit(
            str(store_oid), "product_limit"
        )
        self.assertTrue(within)
        self.assertEqual(used, 150)
        self.assertEqual(max_limit, 250)


class AdminPlanAndAuditEndpointsTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.superuser = User.objects.create_superuser(
            username="super@platform.com",
            email="super@platform.com",
            password="SuperPassword123!",
        )
        self.client.force_authenticate(user=self.superuser)

    @patch("tenants.views_admin.record_platform_audit")
    @patch("tenants.views_admin.SubscriptionPlan")
    def test_create_plan_validates_and_returns_201(self, mock_plan_cls, mock_audit):
        mock_plan_cls.objects.return_value.first.return_value = None
        plan_instance = MagicMock()
        plan_instance.id = ObjectId()
        plan_instance.name = "Starter"
        plan_instance.code = "STARTER"
        plan_instance.description = "Starter tier"
        plan_instance.is_active = True
        plan_instance.is_archived = False
        plan_instance.price = Decimal("499.00")
        plan_instance.billing_interval = "MONTHLY"
        plan_instance.features = {"export_excel": True}
        plan_instance.limits = {"product_limit": 200}
        plan_instance.created_at = datetime.utcnow()
        plan_instance.updated_at = datetime.utcnow()
        mock_plan_cls.return_value = plan_instance

        resp = self.client.post(
            "/api/admin/plans/",
            {
                "name": "Starter",
                "code": "starter",
                "price": "499.00",
                "billing_interval": "MONTHLY",
                "features": {"export_excel": True},
                "limits": {"product_limit": 200},
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["code"], "STARTER")
        mock_audit.assert_called_once()
        self.assertEqual(mock_audit.call_args.kwargs["action"], "PLAN_CREATED")

    @patch("accounts.views_admin._build_audit_queryset")
    def test_audit_log_csv_export_streams_utf8_csv(self, mock_build_qs):
        fake_log = SimpleNamespace(
            created_at=datetime(2026, 12, 2, 12, 0, 0),
            actor_email="super@platform.com",
            actor_role="SUPER_ADMIN",
            action="SHOP_PROVISIONED",
            entity_type="Store",
            entity_id="abc123",
            store_id="abc123",
            reason="",
            ip_address="127.0.0.1",
            before_state={},
            after_state={"name": "Arshad Menswear"},
        )
        mock_qs = MagicMock()
        mock_qs.limit.return_value = [fake_log]
        mock_build_qs.return_value = mock_qs

        resp = self.client.get("/api/admin/audit-logs/export/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("text/csv", resp["Content-Type"])
        body = b"".join(resp.streaming_content).decode("utf-8-sig")
        self.assertIn("SHOP_PROVISIONED", body)
        self.assertIn("Arshad Menswear", body)


class AdminShopLifecycleAndSettingsTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.superuser = User.objects.create_superuser(
            username="ops@platform.com",
            email="ops@platform.com",
            password="OpsPassword123!",
        )
        self.client.force_authenticate(user=self.superuser)

    @patch("tenants.views_admin._resolve_plan_map", return_value={})
    @patch("tenants.views_admin.Store")
    def test_manual_admin_shop_provisioning_retired_and_list_retained(
        self,
        mock_store_cls,
        _mock_plan_map,
    ):
        post_resp = self.client.post(
            "/api/admin/shops/",
            {"name": "Manual Shop", "slug": "manual-shop"},
            format="json",
        )
        self.assertEqual(post_resp.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

        mock_qs = MagicMock()
        mock_qs.order_by.return_value = mock_qs
        mock_qs.count.return_value = 0
        mock_qs.skip.return_value.limit.return_value = []
        mock_store_cls.objects.return_value = mock_qs

        list_resp = self.client.get("/api/admin/shops/")
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertIn("results", list_resp.data)

    @patch("tenants.views_admin.record_platform_audit")
    @patch("tenants.views_admin.EntitlementService.invalidate_store_cache")
    @patch("tenants.views_admin.Store")
    def test_suspend_shop_requires_reason_and_updates_status(
        self, mock_store_cls, mock_invalidate, mock_audit
    ):
        store_oid = ObjectId()
        store_instance = MagicMock()
        store_instance.id = store_oid
        store_instance.name = "Villianur Silks"
        store_instance.status = "ACTIVE"
        store_instance.status_reason = ""
        store_instance.updated_at = datetime.utcnow()
        mock_store_cls.objects.return_value.first.return_value = store_instance

        # Missing reason fails
        bad_resp = self.client.put(
            f"/api/admin/shops/{store_oid}/status/",
            {"status": "SUSPENDED", "reason": ""},
            format="json",
        )
        self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid suspension succeeds
        ok_resp = self.client.put(
            f"/api/admin/shops/{store_oid}/status/",
            {"status": "SUSPENDED", "reason": "Non-payment of setup fee"},
            format="json",
        )
        self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(ok_resp.data["status"], "SUSPENDED")
        mock_invalidate.assert_called_once_with(str(store_oid))
        mock_audit.assert_called_once()
        self.assertEqual(mock_audit.call_args.kwargs["action"], "SHOP_STATUS_CHANGED")

    @patch("tenants.views_admin.record_platform_audit")
    @patch("tenants.views_admin.PlatformConfig")
    def test_platform_settings_updates_maintenance_mode(self, mock_cfg_cls, mock_audit):
        cfg = MagicMock()
        cfg.platform_name = "Billing SaaS"
        cfg.support_email = "support@billingsaas.in"
        cfg.support_phone = "9999999999"
        cfg.maintenance_mode = False
        cfg.maintenance_message = "Scheduled maintenance"
        cfg.allow_new_registrations = False
        cfg.updated_at = datetime.utcnow()
        cfg.updated_by = ""
        mock_cfg_cls.get_solo.return_value = cfg

        resp = self.client.put(
            "/api/admin/settings/platform/",
            {"maintenance_mode": True, "maintenance_message": "Upgrading MongoDB"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["maintenance_mode"])
        self.assertEqual(resp.data["maintenance_message"], "Upgrading MongoDB")
        mock_audit.assert_called_once()
        self.assertEqual(
            mock_audit.call_args.kwargs["action"], "PLATFORM_SETTINGS_UPDATED"
        )

    @patch("tenants.views_admin.connection")
    @patch("tenants.views_admin.get_db")
    @patch("tenants.views_admin.PlatformConfig")
    def test_system_health_endpoint_reports_healthy(
        self, mock_cfg_cls, mock_get_db, mock_conn
    ):
        mock_db = MagicMock()
        mock_db.name = "billing_db"
        mock_get_db.return_value = mock_db
        mock_cfg_cls.get_solo.return_value = SimpleNamespace(maintenance_mode=False)

        resp = self.client.get("/api/admin/system/health/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["status"], "HEALTHY")
        self.assertEqual(resp.data["components"]["mongodb"]["status"], "HEALTHY")
        self.assertEqual(resp.data["components"]["sqlite"]["status"], "HEALTHY")

    @patch("tenants.views_admin.SubscriptionPlan")
    def test_monthly_plan_price_at_or_above_1000_rejected_by_policy(self, mock_plan_cls):
        mock_plan_cls.objects.return_value.first.return_value = None
        resp = self.client.post(
            "/api/admin/plans/",
            {
                "name": "TooExpensive",
                "code": "EXPENSIVE",
                "price": "1000.00",
                "billing_interval": "MONTHLY",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("price", resp.data)

    @patch("tenants.views_admin.Store")
    def test_deleted_store_cannot_transition_back_to_active(self, mock_store_cls):
        store_oid = ObjectId()
        store_instance = MagicMock()
        store_instance.id = store_oid
        store_instance.status = "DELETED"
        store_instance.status_reason = "Retention complete"
        mock_store_cls.objects.return_value.first.return_value = store_instance

        resp = self.client.put(
            f"/api/admin/shops/{store_oid}/status/",
            {"status": "ACTIVE", "reason": "Try restore"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", resp.data)

    @patch("tenants.services.entitlement_service.SubscriptionPlan")
    @patch("tenants.services.entitlement_service.EntitlementService._resolve_plan_and_store")
    def test_expired_store_downgrades_to_free_entitlements(
        self, mock_resolve, mock_plan_cls
    ):
        store_oid = ObjectId()
        plan_oid = ObjectId()
        mock_store = SimpleNamespace(
            id=store_oid,
            status="EXPIRED",
            subscription_plan_id=str(plan_oid),
            plan_overrides={
                "features": {"advanced_reports": True},
                "limits": {"product_limit": 9999},
            },
        )
        mock_pro_plan = SimpleNamespace(
            id=plan_oid,
            name="Pro",
            code="PRO",
            features={"advanced_reports": True, "export_excel": True},
            limits={"product_limit": 2000, "staff_limit": 10, "monthly_invoices": 5000},
        )
        mock_free_plan = SimpleNamespace(
            features={"advanced_reports": False, "export_excel": False},
            limits={"product_limit": 100, "staff_limit": 1, "monthly_invoices": 300},
        )
        mock_resolve.return_value = (mock_store, mock_pro_plan)
        mock_plan_cls.objects.return_value.first.return_value = mock_free_plan

        cfg = EntitlementService.get_effective_config(str(store_oid))
        self.assertFalse(cfg["features"]["advanced_reports"])
        self.assertEqual(cfg["limits"]["product_limit"], 100)


class TenantQuerySetIsolationTests(APITestCase):
    def test_tenant_queryset_fails_closed_without_context_and_scopes_with_context(self):
        from config.tenant_context import clear_current_tenant, set_current_tenant, tenant_scope
        from config.tenant_models import TenantContextError, TenantQuerySet
        from products.models import Product

        clear_current_tenant()
        qs_unscoped = TenantQuerySet(Product, MagicMock())
        with self.assertRaises(TenantContextError):
            _ = qs_unscoped._query

        p_no_ctx = Product(name="Shirt", sku="S-1", cost_price=10, selling_price=20)
        with self.assertRaises(TenantContextError):
            p_no_ctx.clean()

        set_current_tenant("store-alpha")
        try:
            qs_scoped = TenantQuerySet(Product, MagicMock())
            self.assertEqual(
                qs_scoped._query_obj.to_query(Product), {"store_id": "store-alpha"}
            )
            p = Product(name="Shirt", sku="S-1", cost_price=10, selling_price=20, store_id="store-beta")
            with self.assertRaises(Exception):
                p.clean()
        finally:
            clear_current_tenant()

        with tenant_scope("store-gamma"):
            qs_ctx = TenantQuerySet(Product, MagicMock())
            self.assertEqual(
                qs_ctx._query_obj.to_query(Product), {"store_id": "store-gamma"}
            )
        with self.assertRaises(TenantContextError):
            _ = TenantQuerySet(Product, MagicMock())._query


class AdminDashboardStatsTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.superuser = User.objects.create_superuser(
            username="statsadmin@platform.com",
            email="statsadmin@platform.com",
            password="AdminPassword123!",
        )
        self.shop_user = User.objects.create_user(
            username="statsowner@shop.com",
            email="statsowner@shop.com",
            password="OwnerPassword123!",
        )

    def test_dashboard_stats_requires_authentication(self):
        resp = self.client.get("/api/admin/dashboard/stats/")
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_dashboard_stats_rejects_non_super_admin(self):
        self.client.force_authenticate(user=self.shop_user)
        resp = self.client.get("/api/admin/dashboard/stats/")
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    @patch("tenants.views_admin.Store")
    def test_dashboard_stats_returns_503_when_mongodb_unavailable(self, mock_store_cls):
        self.client.force_authenticate(user=self.superuser)
        mock_store_cls._get_collection.return_value.aggregate.side_effect = (
            ServerSelectionTimeoutError(
                "SSL handshake failed: TLSV1_ALERT_INTERNAL_ERROR, ReplicaSetNoPrimary"
            )
        )

        with self.assertLogs("tenants.views_admin", level="ERROR") as captured:
            resp = self.client.get("/api/admin/dashboard/stats/")

        self.assertEqual(resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(
            resp.json(),
            {
                "detail": "Dashboard statistics are temporarily unavailable because MongoDB is unreachable.",
                "database_available": False,
            },
        )
        self.assertIn("ServerSelectionTimeoutError", "\n".join(captured.output))

    @patch("tenants.views_admin.StoreMembership")
    @patch("tenants.views_admin.StoreProfile")
    @patch("tenants.views_admin.SubscriptionPlan")
    @patch("tenants.views_admin.Invoice")
    @patch("tenants.views_admin.Product")
    @patch("tenants.views_admin.Store")
    def test_dashboard_stats_returns_200_kpis_when_mongodb_available(
        self,
        mock_store_cls,
        mock_product_cls,
        mock_invoice_cls,
        mock_plan_cls,
        mock_profile_cls,
        mock_membership_cls,
    ):
        self.client.force_authenticate(user=self.superuser)
        plan_oid = ObjectId()
        store_oid = ObjectId()
        now = datetime.utcnow()

        mock_store_cls._get_collection.return_value.aggregate.return_value = [
            {
                "by_status": [{"_id": "ACTIVE", "count": 2}, {"_id": "SUSPENDED", "count": 1}],
                "new_this_month": [{"count": 1}],
                "by_plan": [{"_id": str(plan_oid), "count": 3}],
            }
        ]
        mock_product_cls._get_collection.return_value.aggregate.return_value = [
            {"count": 42}
        ]
        mock_invoice_cls._get_collection.return_value.aggregate.return_value = [
            {"total_invoices": 15, "total_gmv": 12345.5}
        ]

        plan_obj = SimpleNamespace(id=plan_oid, name="Starter", code="STARTER")
        mock_plan_cls.objects.all.return_value = [plan_obj]

        recent_store = SimpleNamespace(
            id=store_oid,
            name="Alpha Mart",
            slug="alpha-mart",
            status="ACTIVE",
            status_reason="",
            subscription_plan_id=str(plan_oid),
            plan_starts_at=now,
            plan_expires_at=None,
            currency="INR",
            time_zone="Asia/Kolkata",
            created_at=now,
        )
        mock_store_cls.objects.return_value.order_by.return_value.limit.side_effect = [
            [recent_store],
            [],
        ]
        mock_profile_cls.objects.return_value.first.return_value = SimpleNamespace(
            trade_name="Alpha Owner",
            email="alpha@example.com",
            phone="9999999999",
            city="Chennai",
        )
        mock_membership_cls.objects.return_value.first.return_value = None

        resp = self.client.get("/api/admin/dashboard/stats/")

        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.json()
        self.assertEqual(data["total_shops"], 3)
        self.assertEqual(data["active_shops"], 2)
        self.assertEqual(data["suspended_shops"], 1)
        self.assertEqual(data["trial_shops"], 0)
        self.assertEqual(data["expired_shops"], 0)
        self.assertEqual(data["new_shops_this_month"], 1)
        self.assertEqual(data["total_products_across_platform"], 42)
        self.assertEqual(data["total_invoices_across_platform"], 15)
        self.assertEqual(data["total_platform_gmv"], "12345.50")
        self.assertEqual(len(data["plan_distribution"]), 1)
        self.assertEqual(data["plan_distribution"][0]["plan_code"], "STARTER")
        self.assertEqual(len(data["recent_shops"]), 1)
        self.assertEqual(data["recent_shops"][0]["slug"], "alpha-mart")
        self.assertEqual(data["at_risk_shops"], [])



class AdminShopVerifyOwnerTests(APITestCase):
    def setUp(self):
        from accounts.models import UserIdentity

        cache.clear()
        cache.set(
            MAINTENANCE_CACHE_KEY,
            {"maintenance_mode": False, "maintenance_message": ""},
            60,
        )
        self.client = APIClient()
        self.admin_user = User.objects.create_user(
            username="super_verify_admin",
            password="Password!123",
            is_staff=True,
            is_superuser=True,
        )
        self.owner_user = User.objects.create_user(
            username="shop_verify_owner",
            email="unverified_owner@example.com",
            password="Password!123",
        )
        UserIdentity.objects.create(
            user=self.owner_user,
            email="unverified_owner@example.com",
            email_verified=False,
        )
        self.regular_user = User.objects.create_user(
            username="regular_non_admin",
            password="Password!123",
        )
        self.store_oid = ObjectId()

    def _auth_admin(self, user):
        token = RefreshToken.for_user(user)
        token["admin_console"] = True
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {str(token.access_token)}")

    def test_non_admin_cannot_verify_shop_owner(self):
        self._auth_admin(self.regular_user)
        resp = self.client.post(
            f"/api/admin/shops/{self.store_oid}/verify-owner/",
            {"verified": True, "reason": "Unauthorized check"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    @patch("tenants.views_admin.record_platform_audit")
    @patch("tenants.views_admin.StoreProfile")
    @patch("tenants.views_admin.StoreMembership")
    @patch("tenants.views_admin.Store")
    def test_super_admin_can_verify_shop_owner_idempotently(
        self, mock_store_cls, mock_membership_cls, mock_profile_cls, mock_audit
    ):
        from accounts.models import UserIdentity

        self._auth_admin(self.admin_user)
        mock_store_cls.objects.return_value.first.return_value = SimpleNamespace(
            id=self.store_oid,
            name="Relaxwomenswear",
            slug="relaxwomenswear",
        )
        mock_membership_cls.objects.return_value.first.return_value = SimpleNamespace(
            user_id=str(self.owner_user.id),
            store_id=str(self.store_oid),
            role="OWNER",
            is_active=True,
        )
        mock_profile_cls.objects.return_value.first.return_value = SimpleNamespace(
            trade_name="Relaxwomenswear",
            email="unverified_owner@example.com",
            phone="+918270652229",
        )

        resp = self.client.post(
            f"/api/admin/shops/{self.store_oid}/verify-owner/",
            {"verified": True, "reason": "Confirmed via phone"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["email_verified"])
        self.assertTrue(UserIdentity.objects.get(user=self.owner_user).email_verified)
        self.assertEqual(mock_audit.call_count, 1)

        # Idempotent retry should not emit duplicate audit log
        resp2 = self.client.post(
            f"/api/admin/shops/{self.store_oid}/verify-owner/",
            {"verified": True, "reason": "Retry"},
            format="json",
        )
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.assertTrue(resp2.data["email_verified"])
        self.assertEqual(mock_audit.call_count, 1)
