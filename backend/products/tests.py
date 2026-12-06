from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from bson import ObjectId
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from config.middleware import MAINTENANCE_CACHE_KEY

User = get_user_model()


class ProductAndInventoryRBACTests(APITestCase):
    def setUp(self):
        cache.clear()
        cache.set(MAINTENANCE_CACHE_KEY, {"maintenance_mode": False, "maintenance_message": ""}, 60)
        self.client = APIClient()
        self.store_oid = ObjectId()
        self.owner = User.objects.create_user(username="owner1", password="Password!123")
        self.cashier = User.objects.create_user(username="cashier1", password="Password!123")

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
                        name="Kanakku Boutique",
                        slug="kanakku-boutique",
                        status="ACTIVE",
                        status_reason="",
                    )
                ),
            ),
        )

    def test_cashier_cannot_create_products_or_adjust_inventory(self):
        p1, p2 = self._auth_as(self.cashier, "CASHIER")
        with p1, p2:
            prod_resp = self.client.post(
                "/api/products/",
                {"name": "Silk Kurta", "sku": "SK-01", "cost_price": 400, "selling_price": 899},
                format="json",
            )
            self.assertEqual(prod_resp.status_code, status.HTTP_403_FORBIDDEN)

            adj_resp = self.client.post(
                "/api/products/inventory/adjust/",
                {"product_id": str(ObjectId()), "quantity_delta": 5, "reason": "test"},
                format="json",
            )
            self.assertEqual(adj_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_category_delete_blocked_when_products_depend_on_it(self):
        p1, p2 = self._auth_as(self.owner, "OWNER")
        cat_oid = ObjectId()
        with p1, p2, patch("products.views.Category") as mock_cat, patch(
            "products.views.SubCategory"
        ) as mock_sub, patch("products.views.Product") as mock_prod:
            mock_cat.objects.get.return_value = MagicMock(id=cat_oid)
            mock_sub.objects.return_value.first.return_value = None
            mock_prod.objects.return_value.first.return_value = MagicMock()

            resp = self.client.delete(f"/api/products/categories/{cat_oid}/")
            self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("products reference it", resp.data["detail"])
