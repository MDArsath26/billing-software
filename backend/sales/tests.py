from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from bson import ObjectId
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from config.middleware import MAINTENANCE_CACHE_KEY
from sales.services import compute_line_tax_and_totals, get_financial_year

User = get_user_model()


class GstAndSalesInvariantsTests(APITestCase):
    def setUp(self):
        cache.clear()
        cache.set(MAINTENANCE_CACHE_KEY, {"maintenance_mode": False, "maintenance_message": ""}, 60)
        self.client = APIClient()
        self.store_oid = ObjectId()
        self.cashier = User.objects.create_user(username="cashier_s", password="Password!123")

    def test_gst_off_exclusive_and_inclusive_calculations(self):
        # 1. GST Off -> 0 tax
        off = compute_line_tax_and_totals(
            unit_price=Decimal("1000.00"),
            qty=2,
            gst_rate=Decimal("12.00"),
            gst_enabled=False,
            tax_inclusive=False,
            gst_type="INTRA_STATE",
        )
        self.assertEqual(off["line_tax"], Decimal("0.00"))
        self.assertEqual(off["line_total"], Decimal("2000.00"))

        # 2. GST Exclusive Intra-State (CGST + SGST)
        excl = compute_line_tax_and_totals(
            unit_price=Decimal("1000.00"),
            qty=1,
            gst_rate=Decimal("12.00"),
            gst_enabled=True,
            tax_inclusive=False,
            gst_type="INTRA_STATE",
        )
        self.assertEqual(excl["line_subtotal"], Decimal("1000.00"))
        self.assertEqual(excl["line_tax"], Decimal("120.00"))
        self.assertEqual(excl["line_cgst"], Decimal("60.00"))
        self.assertEqual(excl["line_sgst"], Decimal("60.00"))
        self.assertEqual(excl["line_igst"], Decimal("0.00"))
        self.assertEqual(excl["line_total"], Decimal("1120.00"))

        # 3. GST Inclusive Inter-State (IGST)
        incl = compute_line_tax_and_totals(
            unit_price=Decimal("1120.00"),
            qty=1,
            gst_rate=Decimal("12.00"),
            gst_enabled=True,
            tax_inclusive=True,
            gst_type="INTER_STATE",
        )
        self.assertEqual(incl["line_total"], Decimal("1120.00"))
        self.assertEqual(incl["line_subtotal"], Decimal("1000.00"))
        self.assertEqual(incl["line_igst"], Decimal("120.00"))

    def test_financial_year_formatting(self):
        from datetime import datetime

        self.assertEqual(get_financial_year(datetime(2026, 4, 1)), "2026-27")
        self.assertEqual(get_financial_year(datetime(2027, 3, 31)), "2026-27")

    def test_invoice_hard_delete_disallowed_and_cashier_cannot_return(self):
        token = str(RefreshToken.for_user(self.cashier).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        inv_oid = ObjectId()
        with patch(
            "config.middleware.StoreMembership.objects",
            return_value=SimpleNamespace(
                first=lambda: SimpleNamespace(
                    user_id=str(self.cashier.id),
                    store_id=str(self.store_oid),
                    role="CASHIER",
                    is_active=True,
                )
            ),
        ), patch(
            "config.middleware.Store.objects",
            return_value=SimpleNamespace(
                first=lambda: SimpleNamespace(
                    id=self.store_oid,
                    name="Shop",
                    slug="shop",
                    status="ACTIVE",
                    status_reason="",
                )
            ),
        ):
            del_resp = self.client.delete(f"/api/invoices/{inv_oid}/")
            self.assertEqual(del_resp.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

            ret_resp = self.client.post(
                f"/api/invoices/{inv_oid}/returns/",
                {"reason": "Size issue", "items": [{"product_id": str(ObjectId()), "qty": 1}]},
                format="json",
            )
            self.assertEqual(ret_resp.status_code, status.HTTP_403_FORBIDDEN)
