import csv
from decimal import Decimal
from io import StringIO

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
from config.csv_utils import sanitize_csv_cell
from config.middleware import MAINTENANCE_CACHE_KEY
from config.tenant_context import tenant_scope
from customers.models import Customer
from products.models import Product
from sales.models import Invoice, InvoiceItem
from tenants.models import Store, SubscriptionPlan

User = get_user_model()

TEST_MONGO_URI = "mongodb://localhost:27017/kanakku_phase2_exports_test_db"


class Phase2CSVExportIntegrationTests(TransactionTestCase):
    """Real MongoDB integration tests for P2.8 CSV sanitization, streaming, RBAC, and tenant isolation."""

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
            get_db().client.drop_database("kanakku_phase2_exports_test_db")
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
            "products",
            "customers",
            "invoices",
            "invoice_returns",
            "platform_audit_logs",
        ):
            db[col].delete_many({})

        self.owner = User.objects.create_user(username="p2e_owner", password="Password!123")
        self.manager = User.objects.create_user(username="p2e_mgr", password="Password!123")
        self.cashier = User.objects.create_user(username="p2e_cashier", password="Password!123")
        self.other_owner = User.objects.create_user(username="p2e_other", password="Password!123")

        self.plan = SubscriptionPlan(name="Scale", code=f"SCL-{ObjectId()}", is_active=True)
        self.plan.save()

        self.store = Store(
            name="Export Alpha",
            slug=f"ea-{ObjectId()}",
            status="ACTIVE",
            subscription_plan_id=str(self.plan.id),
        )
        self.store.save()
        self.other_store = Store(
            name="Export Beta",
            slug=f"eb-{ObjectId()}",
            status="ACTIVE",
            subscription_plan_id=str(self.plan.id),
        )
        self.other_store.save()

        StoreMembership(store_id=str(self.store.id), user_id=str(self.owner.id), role="OWNER", is_active=True).save()
        StoreMembership(store_id=str(self.store.id), user_id=str(self.manager.id), role="MANAGER", is_active=True).save()
        StoreMembership(store_id=str(self.store.id), user_id=str(self.cashier.id), role="CASHIER", is_active=True).save()
        StoreMembership(store_id=str(self.other_store.id), user_id=str(self.other_owner.id), role="OWNER", is_active=True).save()

        StoreProfile(store_id=str(self.store.id)).save()
        StoreProfile(store_id=str(self.other_store.id)).save()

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

    def _read_csv(self, response):
        chunks = [
            chunk.decode("utf-8") if isinstance(chunk, bytes) else chunk
            for chunk in response.streaming_content
        ]
        raw = "".join(chunks)
        self.assertTrue(raw.startswith("\ufeff"))
        parsed = list(csv.reader(StringIO(raw.lstrip("\ufeff"))))
        return chunks, parsed

    def test_sanitize_csv_cell_neutralizes_formulas_and_preserves_numbers(self):
        self.assertEqual(sanitize_csv_cell("=CMD|' /C calc'!A0"), "'=CMD|' /C calc'!A0")
        self.assertEqual(sanitize_csv_cell("+1+1"), "'+1+1")
        self.assertEqual(sanitize_csv_cell("-2+3"), "'-2+3")
        self.assertEqual(sanitize_csv_cell("@SUM(1,2)"), "'@SUM(1,2)")
        self.assertEqual(sanitize_csv_cell("\t=1"), "'\t=1")
        self.assertEqual(sanitize_csv_cell("\r=1"), "'\r=1")
        self.assertEqual(sanitize_csv_cell("   =HYPERLINK()"), "'   =HYPERLINK()")
        self.assertEqual(sanitize_csv_cell(Decimal("-150.00")), "-150.00")
        self.assertEqual(sanitize_csv_cell(-42), "-42")

    def test_empty_exports_rbac_unicode_formula_escaping_and_tenant_isolation(self):
        # Empty exports return 200 with header only for OWNER/MANAGER; CASHIER blocked 403
        for path in (
            "/api/reports/sales/export/",
            "/api/reports/inventory/export/",
            "/api/reports/profit/export/",
            "/api/customers/export/",
        ):
            self.assertEqual(self.cashier_client.get(path).status_code, status.HTTP_403_FORBIDDEN)
            resp = self.manager_client.get(path)
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            _, parsed = self._read_csv(resp)
            self.assertEqual(len(parsed), 1)

        with tenant_scope(str(self.store.id)):
            Product(
                store_id=str(self.store.id),
                name='=CMD|"/c calc" & தமிழ், "Quote"\nLine2 ₹999',
                sku="-2+3",
                cost_price=Decimal("400.00"),
                selling_price=Decimal("300.00"),
                stock_qty=5,
                is_active=True,
            ).save()
            Customer(
                store_id=str(self.store.id),
                name="+SUM(1,2)",
                phone="9000000111",
                email="@SUM(A1)",
                address="Coimbatore, Tamil Nadu\n641001",
            ).save()
            Invoice(
                store_id=str(self.store.id),
                invoice_no="EXP-1",
                financial_year="2026-27",
                payment_method="CASH",
                subtotal=Decimal("300.00"),
                tax_amount=Decimal("0.00"),
                total=Decimal("300.00"),
                created_by=str(self.owner.id),
                items=[
                    InvoiceItem(
                        product_id=str(ObjectId()),
                        name="Loss Item",
                        sku="LS-1",
                        qty=1,
                        unit_price=Decimal("300.00"),
                        cost_price=Decimal("450.00"),
                        gst_rate=Decimal("0.00"),
                        line_subtotal=Decimal("300.00"),
                        line_tax=Decimal("0.00"),
                        line_total=Decimal("300.00"),
                    )
                ],
            ).save()

        with tenant_scope(str(self.other_store.id)):
            Product(
                store_id=str(self.other_store.id),
                name="Store B Secret Product",
                sku="SEC-B",
                cost_price=Decimal("10.00"),
                selling_price=Decimal("20.00"),
                stock_qty=1,
                is_active=True,
            ).save()
            Customer(
                store_id=str(self.other_store.id),
                name="Store B Secret Customer",
                phone="9888888888",
            ).save()

        inv_resp = self.owner_client.get("/api/reports/inventory/export/")
        self.assertEqual(inv_resp.status_code, status.HTTP_200_OK)
        _, inv_rows = self._read_csv(inv_resp)
        self.assertEqual(len(inv_rows), 2)
        self.assertTrue(inv_rows[1][0].startswith("'="))
        self.assertIn("தமிழ்", inv_rows[1][0])
        self.assertIn("₹999", inv_rows[1][0])
        self.assertEqual(inv_rows[1][1], "'-2+3")

        # Profit export preserves negative numeric loss (-150.00) cleanly
        prof_resp = self.owner_client.get("/api/reports/profit/export/")
        self.assertEqual(prof_resp.status_code, status.HTTP_200_OK)
        _, prof_rows = self._read_csv(prof_resp)
        self.assertEqual(len(prof_rows), 2)
        self.assertEqual(prof_rows[1][3], "-150.00")

        # Customer export escapes formula prefixes, preserves special chars, excludes other tenant
        cust_resp = self.owner_client.get("/api/customers/export/")
        _, cust_rows = self._read_csv(cust_resp)
        self.assertEqual(len(cust_rows), 2)
        self.assertEqual(cust_rows[1][0], "'+SUM(1,2)")
        self.assertEqual(cust_rows[1][2], "'@SUM(A1)")

    def test_large_customer_export_streams_incrementally_without_data_loss(self):
        total_rows = 2500
        with tenant_scope(str(self.store.id)):
            Customer.objects.insert(
                [
                    Customer(
                        store_id=str(self.store.id),
                        name=f"Cust {i}",
                        phone=f"910000{i:04d}",
                    )
                    for i in range(total_rows)
                ],
                load_bulk=False,
            )

        resp = self.owner_client.get("/api/customers/export/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.streaming)
        chunks, parsed = self._read_csv(resp)
        # Incremental row streaming produces header + 2500 individual chunks
        self.assertEqual(len(chunks), total_rows + 1)
        self.assertEqual(len(parsed), total_rows + 1)
