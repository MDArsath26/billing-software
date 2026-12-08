from decimal import Decimal

from bson import ObjectId
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TransactionTestCase
from mongoengine import connect, disconnect
from mongoengine.connection import get_db
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import StoreMembership, StoreProfile
from config.middleware import MAINTENANCE_CACHE_KEY
from config.tenant_context import tenant_scope
from customers.models import Customer
from sales.models import Invoice, InvoiceItem, InvoiceReturn, InvoiceReturnItem
from tenants.models import Store, SubscriptionPlan

User = get_user_model()

TEST_MONGO_URI = "mongodb://localhost:27017/kanakku_phase2_customers_test_db"


class Phase2CustomerIntegrationTests(TransactionTestCase):
    """Real MongoDB integration tests for P2.6 customer CRUD, archiving, history, and RBAC."""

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
            get_db().client.drop_database("kanakku_phase2_customers_test_db")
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
            "customers",
            "invoices",
            "invoice_returns",
            "platform_audit_logs",
        ):
            db[col].delete_many({})

        self.owner = User.objects.create_user(username="p2c_owner", password="Password!123")
        self.cashier = User.objects.create_user(username="p2c_cashier", password="Password!123")
        self.other_owner = User.objects.create_user(username="p2c_other", password="Password!123")

        self.plan = SubscriptionPlan(name="Starter", code=f"START-{ObjectId()}", is_active=True)
        self.plan.save()

        self.store = Store(
            name="Cust Alpha",
            slug=f"ca-{ObjectId()}",
            status="ACTIVE",
            subscription_plan_id=str(self.plan.id),
        )
        self.store.save()
        self.other_store = Store(
            name="Cust Beta",
            slug=f"cb-{ObjectId()}",
            status="ACTIVE",
            subscription_plan_id=str(self.plan.id),
        )
        self.other_store.save()

        StoreMembership(store_id=str(self.store.id), user_id=str(self.owner.id), role="OWNER", is_active=True).save()
        StoreMembership(store_id=str(self.store.id), user_id=str(self.cashier.id), role="CASHIER", is_active=True).save()
        StoreMembership(store_id=str(self.other_store.id), user_id=str(self.other_owner.id), role="OWNER", is_active=True).save()

        StoreProfile(store_id=str(self.store.id)).save()
        StoreProfile(store_id=str(self.other_store.id)).save()

        self.owner_client = APIClient()
        self.owner_client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(self.owner).access_token}"
        )
        self.cashier_client = APIClient()
        self.cashier_client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(self.cashier).access_token}"
        )
        self.other_client = APIClient()
        self.other_client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(self.other_owner).access_token}"
        )

    def test_customer_crud_blank_validation_duplicate_phone_and_tenant_isolation(self):
        # Whitespace-only name/phone rejected
        blank = self.cashier_client.post(
            "/api/customers/",
            {"name": "   ", "phone": "   "},
            format="json",
        )
        self.assertEqual(blank.status_code, status.HTTP_400_BAD_REQUEST)

        # Create customer as cashier
        c1 = self.cashier_client.post(
            "/api/customers/",
            {"name": "  Ananya Rao  ", "phone": " 9876543210 ", "email": " ananya@example.com "},
            format="json",
        )
        self.assertEqual(c1.status_code, status.HTTP_201_CREATED, c1.data)
        self.assertEqual(c1.data["name"], "Ananya Rao")
        self.assertEqual(c1.data["phone"], "9876543210")
        c1_id = c1.data["id"]

        # Duplicate phone in same store -> 400, same phone in different store -> 201
        dup = self.owner_client.post(
            "/api/customers/",
            {"name": "Another", "phone": "9876543210"},
            format="json",
        )
        self.assertEqual(dup.status_code, status.HTTP_400_BAD_REQUEST)

        other_c = self.other_client.post(
            "/api/customers/",
            {"name": "Store B Ananya", "phone": "9876543210"},
            format="json",
        )
        self.assertEqual(other_c.status_code, status.HTTP_201_CREATED)

        # Partial PATCH works and invalid ObjectId / cross-tenant GET returns 404
        patch_resp = self.cashier_client.patch(
            f"/api/customers/{c1_id}/",
            {"address": "Chennai"},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["address"], "Chennai")

        self.assertEqual(
            self.other_client.get(f"/api/customers/{c1_id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.owner_client.get("/api/customers/not-an-oid/").status_code,
            status.HTTP_404_NOT_FOUND,
        )
        search_a = self.owner_client.get("/api/customers/?search=Ananya")
        self.assertEqual(len(search_a.data), 1)
        self.assertEqual(search_a.data[0]["id"], c1_id)

        # Cashier cannot delete customers (403); owner deletes unreferenced customer (204)
        c2 = self.owner_client.post(
            "/api/customers/",
            {"name": "Temp Cust", "phone": "9111111111"},
            format="json",
        ).data["id"]
        self.assertEqual(
            self.cashier_client.delete(f"/api/customers/{c2}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.owner_client.delete(f"/api/customers/{c2}/").status_code,
            status.HTTP_204_NO_CONTENT,
        )

    def test_customer_archive_when_invoiced_and_net_history_spend_after_returns(self):
        c_resp = self.owner_client.post(
            "/api/customers/",
            {"name": "Karthik", "phone": "9222222222"},
            format="json",
        )
        cust_id = c_resp.data["id"]

        with tenant_scope(str(self.store.id)):
            inv_ok = Invoice(
                store_id=str(self.store.id),
                invoice_no="CUST-001",
                financial_year="2026-27",
                status="PARTIALLY_RETURNED",
                customer_id=cust_id,
                customer_phone="9222222222",
                payment_method="CASH",
                subtotal=Decimal("1000.00"),
                total=Decimal("1000.00"),
                created_by=str(self.owner.id),
                items=[
                    InvoiceItem(
                        product_id=str(ObjectId()),
                        name="Item",
                        sku="IT-1",
                        qty=2,
                        unit_price=Decimal("500.00"),
                        gst_rate=Decimal("0.00"),
                        line_subtotal=Decimal("1000.00"),
                        line_tax=Decimal("0.00"),
                        line_total=Decimal("1000.00"),
                    )
                ],
            )
            inv_ok.save()
            InvoiceReturn(
                store_id=str(self.store.id),
                return_no="RET-C1",
                invoice_id=str(inv_ok.id),
                invoice_no=inv_ok.invoice_no,
                refund_method="CASH",
                total_refund=Decimal("300.00"),
                reason="Partial return",
                created_by=str(self.owner.id),
                items=[
                    InvoiceReturnItem(
                        product_id=inv_ok.items[0].product_id,
                        name="Item",
                        sku="IT-1",
                        qty=1,
                        unit_price=Decimal("300.00"),
                        line_refund=Decimal("300.00"),
                    )
                ],
            ).save()

            # Cancelled invoice should contribute 0 to net spend
            inv_canc = Invoice(
                store_id=str(self.store.id),
                invoice_no="CUST-002",
                financial_year="2026-27",
                status="CANCELLED",
                customer_id=cust_id,
                payment_method="CASH",
                subtotal=Decimal("500.00"),
                total=Decimal("500.00"),
                created_by=str(self.owner.id),
                items=[],
            )
            inv_canc.save()

        # History shows net spend 1000 - 300 = 700.00
        hist = self.owner_client.get(f"/api/customers/{cust_id}/history/")
        self.assertEqual(hist.status_code, status.HTTP_200_OK)
        self.assertEqual(hist.data["invoice_count"], 2)
        self.assertEqual(hist.data["total_spend"], "700.00")

        # Cross-tenant history denied 404
        self.assertEqual(
            self.other_client.get(f"/api/customers/{cust_id}/history/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # DELETE on invoiced customer soft-archives rather than hard-deleting history link
        del_resp = self.owner_client.delete(f"/api/customers/{cust_id}/")
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(len(self.owner_client.get("/api/customers/").data), 0)
        archived_list = self.owner_client.get("/api/customers/?include_archived=true").data
        self.assertEqual(len(archived_list), 1)
        self.assertFalse(archived_list[0]["is_active"])
