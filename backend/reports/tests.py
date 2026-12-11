from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from bson import ObjectId
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from config.middleware import MAINTENANCE_CACHE_KEY

User = get_user_model()


class ReportsRBACAndExportTests(APITestCase):
    def setUp(self):
        cache.clear()
        cache.set(MAINTENANCE_CACHE_KEY, {"maintenance_mode": False, "maintenance_message": ""}, 60)
        self.client = APIClient()
        self.store_oid = ObjectId()
        self.owner = User.objects.create_user(username="rep_owner", password="Password!123")
        self.cashier = User.objects.create_user(username="rep_cashier", password="Password!123")

    def _auth_as(self, user, role: str):
        token = str(RefreshToken.for_user(user).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        return (
            patch(
                "config.middleware.StoreMembership.objects",
                return_value=SimpleNamespace(
                    first=lambda: SimpleNamespace(
                        user_id=str(user.id),
                        store_id=str(self.store_oid),
                        role=role,
                        is_active=True,
                    )
                ),
            ),
            patch(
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
            ),
        )

    def test_cashier_blocked_from_profit_report_and_csv_exports(self):
        p1, p2 = self._auth_as(self.cashier, "CASHIER")
        with p1, p2:
            profit_resp = self.client.get("/api/reports/profit/")
            self.assertEqual(profit_resp.status_code, status.HTTP_403_FORBIDDEN)

            export_resp = self.client.get("/api/reports/sales/export/")
            self.assertEqual(export_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_owner_profit_report_uses_historical_cost_snapshot(self):
        p1, p2 = self._auth_as(self.owner, "OWNER")
        prod_id = str(ObjectId())
        fake_invoice = SimpleNamespace(
            subtotal=Decimal("1000.00"),
            tax_amount=Decimal("120.00"),
            created_at=datetime.utcnow(),
            items=[
                SimpleNamespace(
                    product_id=prod_id,
                    qty=2,
                    returned_qty=0,
                    cost_price=Decimal("300.00"),  # Historical cost was 300 (600 total)
                )
            ],
        )
        # Even if current Product cost_price changed to 450, historical profit stays 1000 - 600 = 400
        fake_product = SimpleNamespace(id=ObjectId(prod_id), cost_price=Decimal("450.00"))

        with p1, p2, patch("reports.views.Invoice") as mock_inv, patch(
            "reports.views.Product"
        ) as mock_prod:
            mock_inv.objects.filter.return_value = [fake_invoice]
            mock_prod.objects.all.return_value = [fake_product]

            resp = self.client.get("/api/reports/profit/")
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertEqual(resp.data["total_cost"], 600.0)
            self.assertEqual(resp.data["gross_profit"], 400.0)


    def test_dashboard_returns_today_sales_and_today_invoices(self):
        p1, p2 = self._auth_as(self.owner, "OWNER")
        now_utc = datetime.utcnow()
        today_invs = [
            SimpleNamespace(total=Decimal("500.00"), created_at=now_utc),
            SimpleNamespace(total=Decimal("250.00"), created_at=now_utc),
        ]
        today_returns = [SimpleNamespace(total_refund=Decimal("100.00"))]

        with p1, p2, patch("reports.views.StoreProfile") as mock_profile, patch(
            "reports.views.Product"
        ) as mock_prod, patch("reports.views.Customer") as mock_cust, patch(
            "reports.views.Invoice"
        ) as mock_inv, patch(
            "reports.views.InvoiceReturn"
        ) as mock_ret:
            mock_profile.objects.return_value.first.return_value = SimpleNamespace(
                low_stock_threshold=5
            )
            mock_prod.objects.return_value.count.return_value = 3
            mock_prod.objects.filter.return_value.only.return_value = []
            mock_cust.objects.count.return_value = 2

            active_qs = SimpleNamespace(
                count=lambda: 2,
                only=lambda *args: today_invs,
                filter=lambda **kwargs: SimpleNamespace(only=lambda *args: today_invs),
            )
            mock_inv.objects.filter.return_value = active_qs
            mock_inv.objects.order_by.return_value.__getitem__.return_value = []
            mock_ret.objects.filter.return_value.only.return_value = today_returns

            resp = self.client.get("/api/reports/dashboard/")
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertEqual(resp.data["today_sales"], 650.0)
            self.assertEqual(resp.data["today_invoices"], 2)
            self.assertIn("today_date", resp.data)
