from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connections
from django.test import TransactionTestCase
from mongoengine import connect, disconnect
from mongoengine.connection import get_db
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import StoreMembership, StoreProfile
from config.middleware import MAINTENANCE_CACHE_KEY
from config.tenant_context import tenant_scope
from products.models import Product
from sales.models import Invoice, InvoicePayment, InvoiceReturn
from sales.services import (
    _reconcile_invoice_payment_summary,
    acquire_invoice_payment_lock,
    release_invoice_payment_lock,
    renew_invoice_payment_lock,
)
from tenants.models import Store, SubscriptionPlan

User = get_user_model()

TEST_MONGO_URI = "mongodb://localhost:27017/kanakku_step2_payments_test_db"


class InvoicePaymentIntegrationTests(TransactionTestCase):
    """Real MongoDB integration, concurrency, crash-recovery, and RBAC tests for InvoicePayment."""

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
            get_db().client.drop_database("kanakku_step2_payments_test_db")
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
            "invoice_payments",
            "invoice_sequences",
            "invoice_returns",
            "idempotency_records",
            "platform_audit_logs",
            "store_notifications",
        ):
            db.drop_collection(col)

        self.plan = SubscriptionPlan(
            name="Pro",
            code="PRO",
            price=Decimal("499.00"),
            features={
                "clothing_variants": True,
                "thermal_printing": True,
                "advanced_reports": True,
                "multi_user": True,
            },
            limits={"product_limit": -1, "staff_limit": -1, "monthly_invoices": -1},
        ).save()

        self.store_a = Store(
            name="Store Alpha",
            slug="store-alpha",
            status="ACTIVE",
            subscription_plan_id=str(self.plan.id),
        ).save()
        StoreProfile(store_id=str(self.store_a.id), invoice_prefix="ALP", gst_enabled=False).save()

        self.store_b = Store(
            name="Store Beta",
            slug="store-beta",
            status="ACTIVE",
            subscription_plan_id=str(self.plan.id),
        ).save()
        StoreProfile(store_id=str(self.store_b.id), invoice_prefix="BET", gst_enabled=False).save()

        self.owner_a = User.objects.create_user(username="pay_owner_a", password="Password!123")
        self.manager_a = User.objects.create_user(username="pay_manager_a", password="Password!123")
        self.cashier_a = User.objects.create_user(username="pay_cashier_a", password="Password!123")
        self.owner_b = User.objects.create_user(username="pay_owner_b", password="Password!123")
        self.outsider = User.objects.create_user(username="pay_outsider", password="Password!123")

        StoreMembership(user_id=str(self.owner_a.id), store_id=str(self.store_a.id), role="OWNER", is_active=True).save()
        StoreMembership(user_id=str(self.manager_a.id), store_id=str(self.store_a.id), role="MANAGER", is_active=True).save()
        StoreMembership(user_id=str(self.cashier_a.id), store_id=str(self.store_a.id), role="CASHIER", is_active=True).save()
        StoreMembership(user_id=str(self.owner_b.id), store_id=str(self.store_b.id), role="OWNER", is_active=True).save()

        with tenant_scope(str(self.store_a.id)):
            self.prod_a = Product(
                name="Kurta",
                sku="KRT-500",
                cost_price=Decimal("300.00"),
                selling_price=Decimal("500.00"),
                stock_qty=50,
            ).save()

    def _client_for(self, user, store=None):
        client = APIClient()
        token = str(RefreshToken.for_user(user).access_token)
        headers = {"HTTP_AUTHORIZATION": f"Bearer {token}"}
        if store is not None:
            headers["HTTP_X_STORE_ID"] = str(store.id)
        client.credentials(**headers)
        return client

    def _create_invoice(self, client, qty=5, **extra):
        payload = {
            "payment_method": "CASH",
            "items": [{"product_id": str(self.prod_a.id), "qty": qty}],
            **extra,
        }
        return client.post("/api/invoices/", payload, format="json")

    def test_initial_payment_modes_full_partial_zero_overpay_upi_split_and_backward_compat(self):
        client = self._client_for(self.owner_a, self.store_a)

        # 1. Backward compatible (no amount_received) -> PAID
        r_compat = self._create_invoice(client, qty=2)
        self.assertEqual(r_compat.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r_compat.data["payment_status"], "PAID")
        self.assertEqual(r_compat.data["total_received"], "1000.00")
        self.assertEqual(r_compat.data["balance_due"], "0.00")
        self.assertEqual(len(r_compat.data["payments"]), 1)
        self.assertTrue(r_compat.data["payments"][0]["receipt_no"].startswith("RCP/"))

        # 2. Partial payment (2500 total, 1500 received)
        r_part = self._create_invoice(client, qty=5, amount_received="1500.00")
        self.assertEqual(r_part.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r_part.data["payment_status"], "PARTIAL")
        self.assertEqual(r_part.data["total_received"], "1500.00")
        self.assertEqual(r_part.data["balance_due"], "1000.00")
        self.assertEqual(r_part.data["last_change_amount"], "0.00")

        # 3. Zero payment (UNPAID, must NOT be misclassified as legacy PAID)
        r_zero = self._create_invoice(client, qty=5, amount_received="0.00")
        self.assertEqual(r_zero.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r_zero.data["payment_status"], "UNPAID")
        self.assertEqual(r_zero.data["total_received"], "0.00")
        self.assertEqual(r_zero.data["balance_due"], "2500.00")
        self.assertEqual(len(r_zero.data["payments"]), 0)
        self.assertTrue(r_zero.data["payment_tracking_initialized"])

        # 4. Cash overpayment -> change calculated, applied == total
        r_over = self._create_invoice(client, qty=2, amount_received="1200.00")
        self.assertEqual(r_over.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r_over.data["payment_status"], "PAID")
        self.assertEqual(r_over.data["total_received"], "1000.00")
        self.assertEqual(r_over.data["last_change_amount"], "200.00")
        self.assertEqual(r_over.data["payments"][0]["amount_tendered"], "1200.00")
        self.assertEqual(r_over.data["payments"][0]["applied_amount"], "1000.00")
        self.assertEqual(r_over.data["payments"][0]["change_amount"], "200.00")

        # 5. UPI/Card overpayment rejected
        r_upi_over = self._create_invoice(
            client, qty=2, payment_method="UPI", amount_received="1200.00"
        )
        self.assertEqual(r_upi_over.status_code, status.HTTP_400_BAD_REQUEST)

        # 6. Split payment validation (valid + mismatch)
        r_split_bad = self._create_invoice(
            client,
            qty=2,
            payment_method="SPLIT",
            amount_received="1000.00",
            split_payments={"CASH": 400, "UPI": 400},
        )
        self.assertEqual(r_split_bad.status_code, status.HTTP_400_BAD_REQUEST)

        r_split_ok = self._create_invoice(
            client,
            qty=2,
            payment_method="SPLIT",
            amount_received="1000.00",
            split_payments={"CASH": 400, "UPI": 600},
        )
        self.assertEqual(r_split_ok.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r_split_ok.data["payment_status"], "PAID")
        self.assertEqual(r_split_ok.data["payments"][0]["split_payments"], {"CASH": "400.00", "UPI": "600.00"})

    def test_legacy_invoice_remains_paid_while_new_unpaid_stays_unpaid(self):
        client = self._client_for(self.owner_a, self.store_a)
        with tenant_scope(str(self.store_a.id)):
            legacy_inv = Invoice(
                invoice_no="ALP/LEGACY/0001",
                status="COMPLETED",
                payment_method="CASH",
                payment_tracking_initialized=False,
                subtotal=Decimal("500.00"),
                total=Decimal("500.00"),
                created_by=str(self.owner_a.id),
                items=[],
            ).save()

        resp = client.get(f"/api/invoices/{legacy_inv.id}/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["payment_status"], "PAID")
        self.assertEqual(resp.data["total_received"], "500.00")
        self.assertEqual(resp.data["balance_due"], "0.00")

    def test_subsequent_payments_idempotency_overpay_and_method_disallowed(self):
        client = self._client_for(self.cashier_a, self.store_a)
        inv_resp = self._create_invoice(client, qty=5, amount_received="1500.00")
        self.assertEqual(inv_resp.status_code, status.HTTP_201_CREATED)
        inv_id = inv_resp.data["id"]
        inv_no = inv_resp.data["invoice_no"]

        # Subsequent partial payment via UPI
        p2 = client.post(
            f"/api/invoices/{inv_id}/payments/",
            {"amount_received": "400.00", "payment_method": "UPI"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="pay-retry-key-1",
        )
        self.assertEqual(p2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(p2.data["invoice"]["payment_status"], "PARTIAL")
        self.assertEqual(p2.data["invoice"]["balance_due"], "600.00")
        self.assertEqual(p2.data["payment"]["invoice_no"], inv_no)

        # Duplicate idempotency replay returns same receipt without duplicate record
        p2_replay = client.post(
            f"/api/invoices/{inv_id}/payments/",
            {"amount_received": "400.00", "payment_method": "UPI"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="pay-retry-key-1",
        )
        self.assertEqual(p2_replay.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            p2_replay.data["payment"]["receipt_no"], p2.data["payment"]["receipt_no"]
        )

        # Idempotency key conflict with different payload -> 409
        p2_conflict = client.post(
            f"/api/invoices/{inv_id}/payments/",
            {"amount_received": "500.00", "payment_method": "UPI"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="pay-retry-key-1",
        )
        self.assertEqual(p2_conflict.status_code, status.HTTP_409_CONFLICT)

        # Final cash payment with overpayment -> change returned, status PAID, unique RCP numbers
        p3 = client.post(
            f"/api/invoices/{inv_id}/payments/",
            {"amount_received": "700.00", "payment_method": "CASH"},
            format="json",
        )
        self.assertEqual(p3.status_code, status.HTTP_201_CREATED)
        self.assertEqual(p3.data["invoice"]["payment_status"], "PAID")
        self.assertEqual(p3.data["invoice"]["total_received"], "2500.00")
        self.assertEqual(p3.data["invoice"]["balance_due"], "0.00")
        self.assertEqual(p3.data["payment"]["change_amount"], "100.00")

        receipts = [p["receipt_no"] for p in p3.data["invoice"]["payments"]]
        self.assertEqual(len(receipts), 3)
        self.assertEqual(len(set(receipts)), 3)

        # Additional payment on already PAID invoice rejected
        p4 = client.post(
            f"/api/invoices/{inv_id}/payments/",
            {"amount_received": "50.00", "payment_method": "CASH"},
            format="json",
        )
        self.assertEqual(p4.status_code, status.HTTP_400_BAD_REQUEST)

        # Append-only: PUT / PATCH / DELETE disallowed on /payments/
        self.assertEqual(
            client.put(f"/api/invoices/{inv_id}/payments/", {}, format="json").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            client.delete(f"/api/invoices/{inv_id}/payments/").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def test_concurrent_payments_cannot_overcollect_balance(self):
        client = self._client_for(self.owner_a, self.store_a)
        inv_resp = self._create_invoice(client, qty=2, amount_received="0.00")
        inv_id = inv_resp.data["id"]

        def attempt_pay(i):
            connections.close_all()
            c = self._client_for(self.owner_a, self.store_a)
            return c.post(
                f"/api/invoices/{inv_id}/payments/",
                {"amount_received": "1000.00", "payment_method": "UPI"},
                format="json",
            )

        with ThreadPoolExecutor(max_workers=4) as pool:
            responses = list(pool.map(attempt_pay, range(4)))

        successes = [r for r in responses if r.status_code == status.HTTP_201_CREATED]
        self.assertEqual(len(successes), 1)
        detail = client.get(f"/api/invoices/{inv_id}/")
        self.assertEqual(detail.data["total_received"], "1000.00")
        self.assertEqual(detail.data["balance_due"], "0.00")
        self.assertEqual(len(detail.data["payments"]), 1)

    def test_lock_ownership_expired_recovery_and_crash_reconciliation(self):
        client = self._client_for(self.owner_a, self.store_a)
        inv_resp = self._create_invoice(client, qty=2, amount_received="0.00")
        inv_id = inv_resp.data["id"]

        with tenant_scope(str(self.store_a.id)):
            inv = Invoice.objects.get(id=inv_id)
            token1 = acquire_invoice_payment_lock(str(self.store_a.id), inv.id)
            self.assertIsNotNone(token1)
            # Wrong token cannot renew or release lock
            self.assertFalse(renew_invoice_payment_lock(str(self.store_a.id), inv.id, "wrong-token"))
            release_invoice_payment_lock(str(self.store_a.id), inv.id, "wrong-token")
            inv.reload()
            self.assertEqual(inv.payment_lock_token, token1)

            # Simulate expired lock lease recovery
            Invoice._get_collection().update_one(
                {"_id": inv.id, "store_id": str(self.store_a.id)},
                {"$set": {"payment_lock_expires_at": datetime.utcnow() - timedelta(seconds=5)}},
            )
            token2 = acquire_invoice_payment_lock(str(self.store_a.id), inv.id)
            self.assertIsNotNone(token2)
            self.assertNotEqual(token1, token2)
            release_invoice_payment_lock(str(self.store_a.id), inv.id, token2)

            # Simulate crash: InvoicePayment saved with idempotency_key, but Invoice summary still shows 0 received
            InvoicePayment(
                receipt_no="RCP/CRASH/0001",
                invoice_id=str(inv.id),
                invoice_no=inv.invoice_no,
                payment_method="UPI",
                amount_tendered=Decimal("400.00"),
                applied_amount=Decimal("400.00"),
                change_amount=Decimal("0.00"),
                idempotency_key="crash-retry-key",
                collected_by=str(self.owner_a.id),
            ).save()

        # Retry with same idempotency_key heals summary & returns existing payment without duplicating
        retry_resp = client.post(
            f"/api/invoices/{inv_id}/payments/",
            {"amount_received": "400.00", "payment_method": "UPI"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="crash-retry-key",
        )
        self.assertEqual(retry_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(retry_resp.data["payment"]["receipt_no"], "RCP/CRASH/0001")
        self.assertEqual(retry_resp.data["invoice"]["total_received"], "400.00")
        self.assertEqual(retry_resp.data["invoice"]["balance_due"], "600.00")
        self.assertEqual(len(retry_resp.data["invoice"]["payments"]), 1)

    def test_returns_and_cancellation_separate_balance_adjustment_and_actual_refund(self):
        client = self._client_for(self.owner_a, self.store_a)

        # A. Partially paid: 2500 total (5 x 500), 1500 paid -> balance_due = 1000
        r_part = self._create_invoice(client, qty=5, amount_received="1500.00")
        inv_part_id = r_part.data["id"]

        # Return 1 unit (500) -> adjusts unpaid balance_due (1000 -> 500), actual cash refund = 0
        ret1 = client.post(
            f"/api/invoices/{inv_part_id}/returns/",
            {
                "reason": "Size issue",
                "refund_method": "CASH",
                "items": [{"product_id": str(self.prod_a.id), "qty": 1, "restock": True}],
            },
            format="json",
        )
        self.assertEqual(ret1.status_code, status.HTTP_201_CREATED)
        self.assertEqual(ret1.data["credit_note"]["returned_item_value"], "500.00")
        self.assertEqual(ret1.data["credit_note"]["balance_adjustment_amount"], "500.00")
        self.assertEqual(ret1.data["credit_note"]["actual_refund_amount"], "0.00")
        self.assertEqual(ret1.data["invoice"]["balance_due"], "500.00")
        self.assertEqual(ret1.data["invoice"]["payment_status"], "PARTIAL")

        # Return 2 more units (1000) -> 500 clears remaining balance_due, 500 actual cash refund
        ret2 = client.post(
            f"/api/invoices/{inv_part_id}/returns/",
            {
                "reason": "Returned rest",
                "refund_method": "CASH",
                "items": [{"product_id": str(self.prod_a.id), "qty": 2, "restock": True}],
            },
            format="json",
        )
        self.assertEqual(ret2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(ret2.data["credit_note"]["returned_item_value"], "1000.00")
        self.assertEqual(ret2.data["credit_note"]["balance_adjustment_amount"], "500.00")
        self.assertEqual(ret2.data["credit_note"]["actual_refund_amount"], "500.00")
        self.assertEqual(ret2.data["invoice"]["balance_due"], "0.00")
        self.assertEqual(ret2.data["invoice"]["net_collected"], "1000.00")
        self.assertEqual(ret2.data["invoice"]["payment_status"], "PARTIALLY_REFUNDED")

        # B. Unpaid invoice cancelled -> actual_refund = 0, payment_status remains UNPAID, stock restored once
        with tenant_scope(str(self.store_a.id)):
            self.prod_a.reload()
            stock_before = self.prod_a.stock_qty

        r_unpaid = self._create_invoice(client, qty=2, amount_received="0.00")
        inv_unpaid_id = r_unpaid.data["id"]

        cancel_resp = client.post(
            f"/api/invoices/{inv_unpaid_id}/cancel/",
            {"reason": "Customer walked out", "restock": True},
            format="json",
        )
        self.assertEqual(cancel_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(cancel_resp.data["credit_note"]["actual_refund_amount"], "0.00")
        self.assertEqual(cancel_resp.data["credit_note"]["balance_adjustment_amount"], "1000.00")
        self.assertEqual(cancel_resp.data["invoice"]["status"], "CANCELLED")
        self.assertEqual(cancel_resp.data["invoice"]["payment_status"], "UNPAID")
        self.assertEqual(cancel_resp.data["invoice"]["balance_due"], "0.00")

        with tenant_scope(str(self.store_a.id)):
            self.prod_a.reload()
            self.assertEqual(self.prod_a.stock_qty, stock_before)

        # Cancelled invoice rejects payment
        pay_cancelled = client.post(
            f"/api/invoices/{inv_unpaid_id}/payments/",
            {"amount_received": "100.00", "payment_method": "CASH"},
            format="json",
        )
        self.assertEqual(pay_cancelled.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cross_tenant_isolation_and_permissions(self):
        client_a = self._client_for(self.owner_a, self.store_a)
        inv_resp = self._create_invoice(client_a, qty=2, amount_received="500.00")
        inv_id = inv_resp.data["id"]

        # Store B owner cannot read or pay Store A invoice
        client_b = self._client_for(self.owner_b, self.store_b)
        self.assertEqual(
            client_b.get(f"/api/invoices/{inv_id}/payments/").status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            client_b.post(
                f"/api/invoices/{inv_id}/payments/",
                {"amount_received": "500.00", "payment_method": "CASH"},
                format="json",
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Outsider without store membership -> 403
        client_out = self._client_for(self.outsider, self.store_a)
        self.assertEqual(
            client_out.get(f"/api/invoices/{inv_id}/payments/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Unauthenticated -> 401
        anon = APIClient()
        self.assertEqual(
            anon.get(f"/api/invoices/{inv_id}/payments/").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_two_payments_without_idempotency_key_and_partial_index_uniqueness(self):
        with tenant_scope(str(self.store_a.id)):
            InvoicePayment.ensure_indexes()
            idx_info = InvoicePayment._get_collection().index_information()
            partial_indexes = [
                v for v in idx_info.values() if v.get("partialFilterExpression") == {"idempotency_key": {"$type": "string"}}
            ]
            self.assertEqual(len(partial_indexes), 1)

        client = self._client_for(self.owner_a, self.store_a)
        inv_resp = self._create_invoice(client, qty=3, amount_received="0.00")
        inv_id = inv_resp.data["id"]

        # Two subsequent payments WITHOUT Idempotency-Key (idempotency_key=None) on the same invoice
        p1 = client.post(
            f"/api/invoices/{inv_id}/payments/",
            {"amount_received": "500.00", "payment_method": "CASH"},
            format="json",
        )
        self.assertEqual(p1.status_code, status.HTTP_201_CREATED)

        p2 = client.post(
            f"/api/invoices/{inv_id}/payments/",
            {"amount_received": "500.00", "payment_method": "UPI"},
            format="json",
        )
        self.assertEqual(p2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(p2.data["invoice"]["total_received"], "1000.00")
        self.assertEqual(p2.data["invoice"]["balance_due"], "500.00")

        # Duplicate non-null idempotency_key directly at MongoDB partial index level is rejected
        from pymongo.errors import DuplicateKeyError
        with tenant_scope(str(self.store_a.id)):
            InvoicePayment(
                receipt_no="RCP/UNIQ/0001",
                invoice_id=inv_id,
                invoice_no=inv_resp.data["invoice_no"],
                payment_method="CASH",
                amount_tendered=Decimal("100.00"),
                applied_amount=Decimal("100.00"),
                idempotency_key="dup-key-test",
                collected_by=str(self.owner_a.id),
            ).save()
            with self.assertRaises((DuplicateKeyError, Exception)):
                InvoicePayment(
                    receipt_no="RCP/UNIQ/0002",
                    invoice_id=inv_id,
                    invoice_no=inv_resp.data["invoice_no"],
                    payment_method="CASH",
                    amount_tendered=Decimal("100.00"),
                    applied_amount=Decimal("100.00"),
                    idempotency_key="dup-key-test",
                    collected_by=str(self.owner_a.id),
                ).save()

    def test_card_overpayment_rejected_subsequent_split_and_manager_role(self):
        manager_client = self._client_for(self.manager_a, self.store_a)

        # CARD overpayment rejected at checkout
        r_card_over = self._create_invoice(
            manager_client, qty=2, payment_method="CARD", amount_received="1200.00"
        )
        self.assertEqual(r_card_over.status_code, status.HTTP_400_BAD_REQUEST)

        # Create partial invoice (total 1500, received 500 -> balance 1000)
        inv_resp = self._create_invoice(manager_client, qty=3, amount_received="500.00")
        self.assertEqual(inv_resp.status_code, status.HTTP_201_CREATED)
        inv_id = inv_resp.data["id"]

        # CARD overpayment rejected on subsequent payment
        p_card_over = manager_client.post(
            f"/api/invoices/{inv_id}/payments/",
            {"amount_received": "1200.00", "payment_method": "CARD"},
            format="json",
        )
        self.assertEqual(p_card_over.status_code, status.HTTP_400_BAD_REQUEST)

        # Mismatched SPLIT rejected on subsequent payment
        p_split_bad = manager_client.post(
            f"/api/invoices/{inv_id}/payments/",
            {
                "amount_received": "1000.00",
                "payment_method": "SPLIT",
                "split_payments": {"CASH": 300, "CARD": 300},
            },
            format="json",
        )
        self.assertEqual(p_split_bad.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid SPLIT collected by MANAGER -> PAID
        p_split_ok = manager_client.post(
            f"/api/invoices/{inv_id}/payments/",
            {
                "amount_received": "1000.00",
                "payment_method": "SPLIT",
                "split_payments": {"CASH": 400, "CARD": 600},
            },
            format="json",
        )
        self.assertEqual(p_split_ok.status_code, status.HTTP_201_CREATED)
        self.assertEqual(p_split_ok.data["invoice"]["payment_status"], "PAID")
        self.assertEqual(p_split_ok.data["payment"]["split_payments"], {"CASH": "400.00", "CARD": "600.00"})

    def test_initial_checkout_payment_save_failure_rolls_back_invoice_and_stock(self):
        client = self._client_for(self.owner_a, self.store_a)
        with tenant_scope(str(self.store_a.id)):
            self.prod_a.reload()
            stock_before = self.prod_a.stock_qty

        with patch("sales.views.InvoicePayment.save", side_effect=RuntimeError("payment db fail")):
            resp = self._create_invoice(client, qty=4, amount_received="2000.00")

        self.assertEqual(resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        with tenant_scope(str(self.store_a.id)):
            self.prod_a.reload()
            self.assertEqual(self.prod_a.stock_qty, stock_before)
            self.assertEqual(Invoice.objects.count(), 0)
            self.assertEqual(InvoicePayment.objects.count(), 0)

    def test_concurrent_payment_and_return_and_cancellation_are_serialized(self):
        client = self._client_for(self.owner_a, self.store_a)

        # 1. Concurrent payment + return on partial invoice (2500 total, 1500 paid -> 1000 due)
        inv1 = self._create_invoice(client, qty=5, amount_received="1500.00").data["id"]

        def do_pay():
            connections.close_all()
            return self._client_for(self.owner_a, self.store_a).post(
                f"/api/invoices/{inv1}/payments/",
                {"amount_received": "1000.00", "payment_method": "UPI"},
                format="json",
            )

        def do_return():
            connections.close_all()
            return self._client_for(self.owner_a, self.store_a).post(
                f"/api/invoices/{inv1}/returns/",
                {
                    "reason": "Concurrent return",
                    "refund_method": "CASH",
                    "items": [{"product_id": str(self.prod_a.id), "qty": 2, "restock": True}],
                },
                format="json",
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            f_pay = pool.submit(do_pay)
            f_ret = pool.submit(do_return)
            r_pay = f_pay.result()
            r_ret = f_ret.result()

        # Accounting must reconcile consistently regardless of which acquired lock first
        detail1 = client.get(f"/api/invoices/{inv1}/").data
        net_payable = Decimal(detail1["net_bill_payable"])
        net_collected = Decimal(detail1["net_collected"])
        balance_due = Decimal(detail1["balance_due"])
        self.assertEqual(balance_due, max(Decimal("0.00"), net_payable - net_collected))
        self.assertIn(r_pay.status_code, (201, 400, 409))
        self.assertIn(r_ret.status_code, (201, 409))

        # 2. Concurrent payment + cancellation on unpaid invoice
        inv2 = self._create_invoice(client, qty=2, amount_received="0.00").data["id"]

        def do_pay2():
            connections.close_all()
            return self._client_for(self.owner_a, self.store_a).post(
                f"/api/invoices/{inv2}/payments/",
                {"amount_received": "1000.00", "payment_method": "CASH"},
                format="json",
            )

        def do_cancel2():
            connections.close_all()
            return self._client_for(self.owner_a, self.store_a).post(
                f"/api/invoices/{inv2}/cancel/",
                {"reason": "Concurrent cancel", "restock": True},
                format="json",
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            fp2 = pool.submit(do_pay2)
            fc2 = pool.submit(do_cancel2)
            rp2 = fp2.result()
            rc2 = fc2.result()

        detail2 = client.get(f"/api/invoices/{inv2}/").data
        self.assertIn(rp2.status_code, (201, 400, 409))
        self.assertIn(rc2.status_code, (200, 409))
        if detail2["status"] == "CANCELLED":
            self.assertEqual(detail2["balance_due"], "0.00")
            self.assertEqual(detail2["net_collected"], "0.00")
