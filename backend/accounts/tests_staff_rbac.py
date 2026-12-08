from bson import ObjectId
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TransactionTestCase
from mongoengine import connect, disconnect
from mongoengine.connection import get_db
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import StoreMembership, StoreProfile, UserIdentity
from config.middleware import MAINTENANCE_CACHE_KEY
from tenants.models import Store, SubscriptionPlan

User = get_user_model()

TEST_MONGO_URI = "mongodb://localhost:27017/kanakku_phase2_staff_test_db"


class Phase2StaffAndRBACIntegrationTests(TransactionTestCase):
    """Real MongoDB integration tests for P2.7 staff onboarding, verification, RBAC, and tenant isolation."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        disconnect(alias="default")
        connect(
            host=TEST_MONGO_URI,
            alias="default",
            serverSelectionTimeoutMS=2000,
            connectTimeoutMS=2000,
            socketTimeoutMS=5000,
        )

    @classmethod
    def tearDownClass(cls):
        try:
            get_db().client.drop_database("kanakku_phase2_staff_test_db")
        finally:
            disconnect(alias="default")
        super().tearDownClass()

    def setUp(self):
        super().setUp()
        cache.clear()
        cache.set(
            MAINTENANCE_CACHE_KEY,
            {"maintenance_mode": False, "maintenance_message": ""},
            60,
        )
        db = get_db()
        for col in (
            "stores",
            "subscription_plans",
            "store_memberships",
            "store_profiles",
            "store_notifications",
            "platform_audit_logs",
        ):
            db[col].delete_many({})

        self.owner = User.objects.create_user(username="p2s_owner", password="Password!123")
        self.manager = User.objects.create_user(username="p2s_mgr", password="Password!123")
        self.cashier = User.objects.create_user(username="p2s_cashier", password="Password!123")
        self.other_owner = User.objects.create_user(
            username="p2s_other", email="other@storeb.com", password="Password!123"
        )
        UserIdentity.objects.create(
            user=self.other_owner, email="other@storeb.com", email_verified=True
        )

        self.plan = SubscriptionPlan(name="Growth", code=f"GRW-{ObjectId()}", is_active=True)
        self.plan.save()

        self.store = Store(
            name="Staff Alpha",
            slug=f"sa-{ObjectId()}",
            status="ACTIVE",
            subscription_plan_id=str(self.plan.id),
        )
        self.store.save()
        self.other_store = Store(
            name="Staff Beta",
            slug=f"sb-{ObjectId()}",
            status="ACTIVE",
            subscription_plan_id=str(self.plan.id),
        )
        self.other_store.save()

        self.owner_mem = StoreMembership(
            store_id=str(self.store.id), user_id=str(self.owner.id), role="OWNER", is_active=True
        )
        self.owner_mem.save()
        StoreMembership(
            store_id=str(self.store.id), user_id=str(self.manager.id), role="MANAGER", is_active=True
        ).save()
        StoreMembership(
            store_id=str(self.store.id), user_id=str(self.cashier.id), role="CASHIER", is_active=True
        ).save()
        StoreMembership(
            store_id=str(self.other_store.id),
            user_id=str(self.other_owner.id),
            role="OWNER",
            is_active=True,
        ).save()

        StoreProfile(store_id=str(self.store.id), legal_name="Alpha Legal").save()

        self.owner_client = APIClient()
        self.owner_client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(self.owner).access_token}"
        )
        self.manager_client = APIClient()
        self.manager_client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(self.manager).access_token}"
        )
        self.cashier_client = APIClient()
        self.cashier_client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(self.cashier).access_token}"
        )

    def test_staff_invite_verification_flags_login_and_escalation_guards(self):
        # 1. Invite staff with email and extra forged escalation fields
        resp = self.owner_client.post(
            "/api/staff/",
            {
                "full_name": "Priya Cashier",
                "email": "priya.cashier@example.com",
                "phone": "9876543210",
                "password": "StrongPassword!123",
                "role": "CASHIER",
                "is_superuser": True,
                "is_staff": True,
                "store_id": str(self.other_store.id),
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        self.assertEqual(resp.data["role"], "CASHIER")

        ident = UserIdentity.objects.select_related("user").get(email="priya.cashier@example.com")
        self.assertFalse(ident.email_verified)
        self.assertFalse(ident.phone_verified)
        self.assertTrue(ident.allow_unverified_email_login)
        self.assertEqual(ident.registration_policy, "STAFF_INVITE")
        self.assertFalse(ident.user.is_superuser)
        self.assertFalse(ident.user.is_staff)
        self.assertEqual(StoreMembership.objects(user_id=str(ident.user.id)).first().store_id, str(self.store.id))

        # 2. Invited staff can log in via email + password without false verification flags
        anon = APIClient()
        login_resp = anon.post(
            "/api/auth/login/",
            {"identifier": "priya.cashier@example.com", "password": "StrongPassword!123"},
            format="json",
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK, login_resp.data)

        # 3. SUPER_ADMIN role rejected & cross-store user binding rejected (409)
        bad_role = self.owner_client.post(
            "/api/staff/",
            {
                "email": "escalate@example.com",
                "password": "StrongPassword!123",
                "role": "SUPER_ADMIN",
            },
            format="json",
        )
        self.assertEqual(bad_role.status_code, status.HTTP_400_BAD_REQUEST)

        cross_store = self.owner_client.post(
            "/api/staff/",
            {"email": "other@storeb.com", "role": "CASHIER"},
            format="json",
        )
        self.assertEqual(cross_store.status_code, status.HTTP_409_CONFLICT)

        # Last active OWNER cannot be demoted or deactivated
        self.assertEqual(
            self.owner_client.patch(
                f"/api/staff/{self.owner_mem.id}/", {"role": "MANAGER"}, format="json"
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.owner_client.delete(f"/api/staff/{self.owner_mem.id}/").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_role_permission_matrix_and_cross_tenant_header_isolation(self):
        # Staff management: OWNER read/write, MANAGER read-only (POST 403), CASHIER denied (GET 403)
        self.assertEqual(self.owner_client.get("/api/staff/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.manager_client.get("/api/staff/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.cashier_client.get("/api/staff/").status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.manager_client.post(
                "/api/staff/",
                {"email": "m@example.com", "password": "StrongPassword!123", "role": "CASHIER"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Store settings: GET allowed to all roles; PUT restricted to OWNER only
        self.assertEqual(self.cashier_client.get("/api/auth/settings/").status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.manager_client.put(
                "/api/auth/settings/", {"legal_name": "Hacked"}, format="json"
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.cashier_client.put(
                "/api/auth/settings/", {"legal_name": "Hacked"}, format="json"
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.owner_client.put(
                "/api/auth/settings/", {"legal_name": "Alpha Legal Updated"}, format="json"
            ).status_code,
            status.HTTP_200_OK,
        )

        # Profit & export reports: OWNER/MANAGER allowed, CASHIER denied 403
        self.assertEqual(self.cashier_client.get("/api/reports/profit/").status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.manager_client.get("/api/reports/profit/").status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.cashier_client.get("/api/reports/inventory/export/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Cross-tenant X-Tenant-ID spoofing denied 403
        spoofed = self.owner_client.get(
            "/api/auth/settings/", HTTP_X_TENANT_ID=str(self.other_store.id)
        )
        self.assertEqual(spoofed.status_code, status.HTTP_403_FORBIDDEN)
