import threading
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from unittest.mock import patch

from bson import ObjectId
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connections
from django.test import TransactionTestCase
from mongoengine import connect, disconnect
from mongoengine.connection import get_db
from pymongo.errors import PyMongoError
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import StoreMembership, StoreProfile
from config.idempotency import IdempotencyRecord
from config.middleware import MAINTENANCE_CACHE_KEY
from config.tenant_context import tenant_scope
from customers.models import Customer
from products.models import Product, ProductVariant, StockMovement
from sales.models import Invoice, InvoiceReturn, InvoiceSequence
from tenants.models import Store, SubscriptionPlan

User = get_user_model()

TEST_MONGO_URI = "mongodb://localhost:27017/kanakku_phase2_sales_test_db"


class Phase2SalesIntegrationTests(TransactionTestCase):
    """Real MongoDB integration and concurrency tests for P2.1-P2.4."""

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
            get_db().client.drop_database("kanakku_phase2_sales_test_db")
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
            "product_variants",
            "stock_movements",
            "invoices",
            "invoice_sequences",
            "invoice_returns",
            "customers",
            "idempotency_records",
            "platform_audit_logs",
        ):
            db[col].delete_many({})

        self.owner = User.objects.create_user(username="p2_owner", password="Password!123")
        self.cashier = User.objects.create_user(username="p2_cashier", password="Password!123")
        self.other_owner = User.objects.create_user(username="p2_other", password="Password!123")

        self.plan = SubscriptionPlan(
            name="Growth",
            code=f"GROWTH-{ObjectId()}",
            is_active=True,
        )
        self.plan.save()

        self.store = Store(
            name="Alpha Store",
            slug=f"alpha-{ObjectId()}",
            status="ACTIVE",
            subscription_plan_id=str(self.plan.id),
        )
        self.store.save()
        self.other_store = Store(
            name="Beta Store",
            slug=f"beta-{ObjectId()}",
            status="ACTIVE",
            subscription_plan_id=str(self.plan.id),
        )
        self.other_store.save()

        StoreMembership(
            store_id=str(self.store.id),
            user_id=str(self.owner.id),
            role="OWNER",
            is_active=True,
        ).save()
        StoreMembership(
            store_id=str(self.store.id),
            user_id=str(self.cashier.id),
            role="CASHIER",
            is_active=True,
        ).save()
        StoreMembership(
            store_id=str(self.other_store.id),
            user_id=str(self.other_owner.id),
            role="OWNER",
            is_active=True,
        ).save()

        StoreProfile(
            store_id=str(self.store.id),
            gst_enabled=True,
            tax_inclusive=False,
            gst_type="INTRA_STATE",
            invoice_prefix="ALP",
        ).save()

        self.owner_token = str(RefreshToken.for_user(self.owner).access_token)
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.owner_token}")

    def _make_product(self, sku="SKU-1", price="500.00", stock=10, gst="12.00", store=None):
        sid = str((store or self.store).id)
        with tenant_scope(sid):
            p = Product(
                store_id=sid,
                name=f"Product {sku}",
                sku=sku,
                cost_price=Decimal("200.00"),
                selling_price=Decimal(price),
                gst_rate=Decimal(gst),
                stock_qty=stock,
                is_active=True,
            )
            p.save()
        return p

    def _make_variant(self, product, sku="VAR-M", price="750.00", stock=5):
        with tenant_scope(product.store_id):
            product.has_variants = True
            product.save()
            v = ProductVariant(
                store_id=product.store_id,
                product=product,
                sku=sku,
                size="M",
                colour="Blue",
                selling_price=Decimal(price),
                cost_price=Decimal("300.00"),
                stock_qty=stock,
                is_active=True,
            )
            v.save()
            product.stock_qty = sum(
                item.stock_qty for item in ProductVariant.objects(product=product, is_active=True)
            )
            product.save()
        return v

    def test_pos_checkout_server_pricing_ignores_client_tampering_and_validates_split_and_customer(self):
        p1 = self._make_product(sku="KURTA-1", price="1000.00", stock=10, gst="12.00")
        with tenant_scope(str(self.other_store.id)):
            cust_b = Customer(store_id=str(self.other_store.id), name="Other Cust", phone="9000000001")
            cust_b.save()
        with tenant_scope(str(self.store.id)):
            cust_a = Customer(store_id=str(self.store.id), name="Alpha Cust", phone="9000000002")
            cust_a.save()

        # 1. Cross-tenant customer rejected with 400 and zero stock deducted
        bad_cust_resp = self.client.post(
            "/api/invoices/",
            {
                "customer_id": str(cust_b.id),
                "payment_method": "CASH",
                "items": [{"product_id": str(p1.id), "qty": 1}],
            },
            format="json",
        )
        self.assertEqual(bad_cust_resp.status_code, status.HTTP_400_BAD_REQUEST)
        with tenant_scope(str(self.store.id)):
            p1.reload()
            self.assertEqual(p1.stock_qty, 10)
            self.assertEqual(InvoiceSequence.objects(store_id=str(self.store.id)).count(), 0)

        # 2. Invalid split sum rejected without side effects
        bad_split = self.client.post(
            "/api/invoices/",
            {
                "customer_id": str(cust_a.id),
                "payment_method": "SPLIT",
                "split_payments": {"CASH": "500.00", "UPI": "100.00"},
                "items": [{"product_id": str(p1.id), "qty": 1}],
            },
            format="json",
        )
        self.assertEqual(bad_split.status_code, status.HTTP_400_BAD_REQUEST)
        with tenant_scope(str(self.store.id)):
            self.assertEqual(Invoice.objects(store_id=str(self.store.id)).count(), 0)
            p1.reload()
            self.assertEqual(p1.stock_qty, 10)

        # 3. Tampered prices/totals ignored; server uses catalog price (1000 + 12% GST = 1120)
        good_resp = self.client.post(
            "/api/invoices/",
            {
                "customer_id": str(cust_a.id),
                "payment_method": "SPLIT",
                "split_payments": {"CASH": "620.00", "UPI": "500.00"},
                "items": [
                    {
                        "product_id": str(p1.id),
                        "qty": 1,
                        "unit_price": "1.00",
                        "total": "1.00",
                        "tax_amount": "0.00",
                    }
                ],
                "subtotal": "1.00",
                "total": "1.00",
            },
            format="json",
        )
        self.assertEqual(good_resp.status_code, status.HTTP_201_CREATED, good_resp.data)
        self.assertEqual(good_resp.data["subtotal"], "1000.00")
        self.assertEqual(good_resp.data["tax_amount"], "120.00")
        self.assertEqual(good_resp.data["total"], "1120.00")
        self.assertEqual(len(good_resp.data["split_payments"]), 2)
        with tenant_scope(str(self.store.id)):
            p1.reload()
            self.assertEqual(p1.stock_qty, 9)
            self.assertEqual(StockMovement.objects(store_id=str(self.store.id), movement_type="SALE").count(), 1)

    def test_duplicate_sku_lines_and_partial_failure_rollback_preserve_stock_and_sequence(self):
        p1 = self._make_product(sku="DUP-1", price="200.00", stock=3)
        p2 = self._make_product(sku="OK-2", price="100.00", stock=5)

        # Duplicate cart lines for same product totaling 4 > 3 must fail without incrementing sequence
        resp = self.client.post(
            "/api/invoices/",
            {
                "payment_method": "CASH",
                "items": [
                    {"product_id": str(p2.id), "qty": 2},
                    {"product_id": str(p1.id), "qty": 2},
                    {"product_id": str(p1.id), "qty": 2},
                ],
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        with tenant_scope(str(self.store.id)):
            p1.reload()
            p2.reload()
            self.assertEqual(p1.stock_qty, 3)
            self.assertEqual(p2.stock_qty, 5)
            self.assertEqual(InvoiceSequence.objects(store_id=str(self.store.id)).count(), 0)

        # Simulated Invoice.save failure returns 503 and rolls back both deducted products cleanly
        with patch.object(Invoice, "save", side_effect=RuntimeError("db failure")):
            fail_resp = self.client.post(
                "/api/invoices/",
                {
                    "payment_method": "CASH",
                    "items": [
                        {"product_id": str(p1.id), "qty": 2},
                        {"product_id": str(p2.id), "qty": 1},
                    ],
                },
                format="json",
            )
        self.assertEqual(fail_resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        with tenant_scope(str(self.store.id)):
            p1.reload()
            p2.reload()
            self.assertEqual(p1.stock_qty, 3)
            self.assertEqual(p2.stock_qty, 5)
            self.assertEqual(
                StockMovement.objects(store_id=str(self.store.id), movement_type="CORRECTION").count(),
                2,
            )

    def test_concurrent_checkouts_on_limited_variant_stock_never_oversell(self):
        parent = self._make_product(sku="PARENT-CONC", price="500.00", stock=0)
        variant = self._make_variant(parent, sku="VAR-CONC-M", price="500.00", stock=3)

        barrier = threading.Barrier(6)

        def worker(_idx):
            c = APIClient()
            c.credentials(HTTP_AUTHORIZATION=f"Bearer {self.owner_token}")
            barrier.wait(timeout=5)
            try:
                return c.post(
                    "/api/invoices/",
                    {
                        "payment_method": "CASH",
                        "items": [
                            {
                                "product_id": str(parent.id),
                                "variant_id": str(variant.id),
                                "qty": 1,
                            }
                        ],
                    },
                    format="json",
                )
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=6) as pool:
            responses = list(pool.map(worker, range(6)))

        created = [r for r in responses if r.status_code == status.HTTP_201_CREATED]
        rejected = [r for r in responses if r.status_code == status.HTTP_400_BAD_REQUEST]
        self.assertEqual(len(created), 3, [r.status_code for r in responses])
        self.assertEqual(len(rejected), 3, [r.status_code for r in responses])

        with tenant_scope(str(self.store.id)):
            variant.reload()
            parent.reload()
            self.assertEqual(variant.stock_qty, 0)
            self.assertEqual(parent.stock_qty, 0)
            self.assertEqual(Invoice.objects(store_id=str(self.store.id)).count(), 3)
        inv_numbers = {r.data["invoice_no"] for r in created}
        self.assertEqual(len(inv_numbers), 3)

    def test_concurrent_duplicate_idempotency_key_executes_once_and_rejects_mismatch_or_outage(self):
        prod = self._make_product(sku="IDEM-1", price="400.00", stock=10)
        idem_key = f"pos-{ObjectId()}"
        payload = {
            "payment_method": "CASH",
            "items": [{"product_id": str(prod.id), "qty": 2}],
        }

        barrier = threading.Barrier(5)

        def worker(_idx):
            c = APIClient()
            c.credentials(HTTP_AUTHORIZATION=f"Bearer {self.owner_token}")
            barrier.wait(timeout=5)
            try:
                return c.post(
                    "/api/invoices/",
                    payload,
                    format="json",
                    HTTP_IDEMPOTENCY_KEY=idem_key,
                )
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=5) as pool:
            responses = list(pool.map(worker, range(5)))

        self.assertTrue(
            all(r.status_code == status.HTTP_201_CREATED for r in responses),
            [(r.status_code, getattr(r, "data", None)) for r in responses],
        )
        invoice_ids = {r.data["id"] for r in responses}
        self.assertEqual(len(invoice_ids), 1)
        with tenant_scope(str(self.store.id)):
            prod.reload()
            self.assertEqual(prod.stock_qty, 8)
            self.assertEqual(Invoice.objects(store_id=str(self.store.id)).count(), 1)

        # Same key with different payload -> 409 CONFLICT
        conflict = self.client.post(
            "/api/invoices/",
            {
                "payment_method": "CASH",
                "items": [{"product_id": str(prod.id), "qty": 3}],
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=idem_key,
        )
        self.assertEqual(conflict.status_code, status.HTTP_409_CONFLICT)

        # Mongo unreachable on idempotency store fails closed with 503
        with patch.object(
            IdempotencyRecord,
            "_get_collection",
            side_effect=PyMongoError("down"),
        ):
            outage = self.client.post(
                "/api/invoices/",
                payload,
                format="json",
                HTTP_IDEMPOTENCY_KEY=f"pos-{ObjectId()}",
            )
        self.assertEqual(outage.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)

    def test_partial_returns_discount_cap_and_concurrent_return_and_cancel(self):
        StoreProfile.objects(store_id=str(self.store.id)).update(gst_enabled=False)
        prod = self._make_product(sku="RET-1", price="500.00", stock=10, gst="0.00")

        # Buy 2 units @ 500 with 100 discount -> total 900
        inv_resp = self.client.post(
            "/api/invoices/",
            {
                "payment_method": "CASH",
                "discount_amount": "100.00",
                "items": [{"product_id": str(prod.id), "qty": 2}],
            },
            format="json",
        )
        self.assertEqual(inv_resp.status_code, status.HTTP_201_CREATED, inv_resp.data)
        inv_id = inv_resp.data["id"]
        with tenant_scope(str(self.store.id)):
            prod.reload()
            self.assertEqual(prod.stock_qty, 8)

        # Duplicate return lines summing 3 > 2 must fail
        over_ret = self.client.post(
            f"/api/invoices/{inv_id}/returns/",
            {
                "reason": "Too many",
                "items": [
                    {"product_id": str(prod.id), "qty": 2},
                    {"product_id": str(prod.id), "qty": 1},
                ],
            },
            format="json",
        )
        self.assertEqual(over_ret.status_code, status.HTTP_400_BAD_REQUEST)

        # First partial return (qty 1): unit_price 500, capped by total 900
        r1 = self.client.post(
            f"/api/invoices/{inv_id}/returns/",
            {"reason": "Size mismatch", "items": [{"product_id": str(prod.id), "qty": 1}]},
            format="json",
        )
        self.assertEqual(r1.status_code, status.HTTP_201_CREATED, r1.data)
        self.assertEqual(r1.data["credit_note"]["total_refund"], "500.00")
        with tenant_scope(str(self.store.id)):
            prod.reload()
            self.assertEqual(prod.stock_qty, 9)

        # Second partial return (remaining qty 1): capped to remaining 400 (900 - 500)
        r2_idem = f"ret-{ObjectId()}"
        barrier = threading.Barrier(4)

        def ret_worker(_idx):
            c = APIClient()
            c.credentials(HTTP_AUTHORIZATION=f"Bearer {self.owner_token}")
            barrier.wait(timeout=5)
            try:
                return c.post(
                    f"/api/invoices/{inv_id}/returns/",
                    {"reason": "Rest returned", "items": [{"product_id": str(prod.id), "qty": 1}]},
                    format="json",
                    HTTP_IDEMPOTENCY_KEY=r2_idem,
                )
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=4) as pool:
            ret_resps = list(pool.map(ret_worker, range(4)))

        self.assertTrue(
            all(r.status_code == status.HTTP_201_CREATED for r in ret_resps),
            [(r.status_code, getattr(r, "data", None)) for r in ret_resps],
        )
        self.assertEqual(len({r.data["credit_note"]["id"] for r in ret_resps}), 1)
        self.assertEqual(ret_resps[0].data["credit_note"]["total_refund"], "400.00")
        with tenant_scope(str(self.store.id)):
            prod.reload()
            self.assertEqual(prod.stock_qty, 10)
            self.assertEqual(InvoiceReturn.objects(invoice_id=inv_id).count(), 2)

        # Returned invoice cannot be cancelled
        bad_cancel = self.client.post(
            f"/api/invoices/{inv_id}/cancel/",
            {"reason": "Should fail"},
            format="json",
        )
        self.assertEqual(bad_cancel.status_code, status.HTTP_400_BAD_REQUEST)

        # Fresh invoice concurrent cancellation without idempotency key restocks only once
        inv2 = self.client.post(
            "/api/invoices/",
            {"payment_method": "CASH", "items": [{"product_id": str(prod.id), "qty": 2}]},
            format="json",
        ).data["id"]
        with tenant_scope(str(self.store.id)):
            prod.reload()
            self.assertEqual(prod.stock_qty, 8)

        c_barrier = threading.Barrier(4)

        def cancel_worker(_idx):
            c = APIClient()
            c.credentials(HTTP_AUTHORIZATION=f"Bearer {self.owner_token}")
            c_barrier.wait(timeout=5)
            try:
                return c.post(
                    f"/api/invoices/{inv2}/cancel/",
                    {"reason": "Customer cancelled"},
                    format="json",
                )
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=4) as pool:
            c_resps = list(pool.map(cancel_worker, range(4)))

        ok_cancels = [r for r in c_resps if r.status_code == status.HTTP_200_OK]
        self.assertEqual(len(ok_cancels), 1, [r.status_code for r in c_resps])
        with tenant_scope(str(self.store.id)):
            prod.reload()
            self.assertEqual(prod.stock_qty, 10)
