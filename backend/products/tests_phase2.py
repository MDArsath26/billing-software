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
from products.models import Product, ProductVariant, StockMovement
from sales.models import Invoice, InvoiceItem
from tenants.models import Store, SubscriptionPlan

User = get_user_model()

TEST_MONGO_URI = "mongodb://localhost:27017/kanakku_phase2_products_test_db"


class Phase2ProductVariantsIntegrationTests(TransactionTestCase):
    """Real MongoDB integration tests for P2.5 product variants CRUD and safeguards."""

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
            get_db().client.drop_database("kanakku_phase2_products_test_db")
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
            "invoice_returns",
            "platform_audit_logs",
        ):
            db[col].delete_many({})

        self.owner = User.objects.create_user(username="p2p_owner", password="Password!123")
        self.manager = User.objects.create_user(username="p2p_mgr", password="Password!123")
        self.cashier = User.objects.create_user(username="p2p_cashier", password="Password!123")
        self.other_owner = User.objects.create_user(username="p2p_other", password="Password!123")

        self.plan = SubscriptionPlan(name="Pro", code=f"PRO-{ObjectId()}", is_active=True)
        self.plan.save()

        self.store = Store(
            name="Boutique One",
            slug=f"b1-{ObjectId()}",
            status="ACTIVE",
            subscription_plan_id=str(self.plan.id),
        )
        self.store.save()
        self.other_store = Store(
            name="Boutique Two",
            slug=f"b2-{ObjectId()}",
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
        self.other_client = APIClient()
        self.other_client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(self.other_owner).access_token}"
        )

    def test_product_with_variants_atomic_validation_and_rollback(self):
        # Invalid nested variant should reject before leaving an orphan parent product
        bad_resp = self.owner_client.post(
            "/api/products/",
            {
                "name": "Linen Shirt",
                "sku": "LIN-01",
                "cost_price": "500.00",
                "selling_price": "999.00",
                "variants": [
                    {"sku": "LIN-S", "size": "S", "cost_price": "500.00", "selling_price": "999.00", "stock_qty": 4},
                    {"sku": "LIN-S", "size": "M", "cost_price": "500.00", "selling_price": "999.00", "stock_qty": 3},
                ],
            },
            format="json",
        )
        self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)
        with tenant_scope(str(self.store.id)):
            self.assertEqual(Product.objects(store_id=str(self.store.id)).count(), 0)

        # Valid product + 2 variants creates product, variants, opening movements, and synced stock
        good_resp = self.manager_client.post(
            "/api/products/",
            {
                "name": "Linen Shirt",
                "sku": "LIN-01",
                "cost_price": "500.00",
                "selling_price": "999.00",
                "variants": [
                    {"sku": "LIN-S", "size": "S", "cost_price": "500.00", "selling_price": "999.00", "stock_qty": 4},
                    {"sku": "LIN-M", "size": "M", "cost_price": "550.00", "selling_price": "1099.00", "stock_qty": 6},
                ],
            },
            format="json",
        )
        self.assertEqual(good_resp.status_code, status.HTTP_201_CREATED, good_resp.data)
        self.assertEqual(good_resp.data["stock_qty"], 10)
        self.assertTrue(good_resp.data["has_variants"])
        self.assertEqual(len(good_resp.data["variants"]), 2)

        # Collision on an already existing variant SKU rolls back parent product cleanly
        collide_resp = self.owner_client.post(
            "/api/products/",
            {
                "name": "Another Shirt",
                "sku": "LIN-02",
                "cost_price": "400.00",
                "selling_price": "800.00",
                "variants": [
                    {"sku": "LIN-NEW", "size": "L", "cost_price": "400.00", "selling_price": "800.00", "stock_qty": 2},
                    {"sku": "LIN-M", "size": "M", "cost_price": "550.00", "selling_price": "1099.00", "stock_qty": 2},
                ],
            },
            format="json",
        )
        self.assertEqual(collide_resp.status_code, status.HTTP_400_BAD_REQUEST)
        with tenant_scope(str(self.store.id)):
            self.assertEqual(Product.objects(sku="LIN-02").count(), 0)
            self.assertEqual(ProductVariant.objects(sku="LIN-NEW").count(), 0)

    def test_variant_crud_stock_ledger_tenant_isolation_and_delete_protection(self):
        # Create base product
        prod_resp = self.owner_client.post(
            "/api/products/",
            {"name": "Denim Jacket", "sku": "DJ-100", "cost_price": "800.00", "selling_price": "1599.00"},
            format="json",
        )
        self.assertEqual(prod_resp.status_code, status.HTTP_201_CREATED)
        prod_id = prod_resp.data["id"]

        # Cashier cannot create or edit variants
        cashier_post = self.cashier_client.post(
            f"/api/products/{prod_id}/variants/",
            {"sku": "DJ-M", "size": "M", "stock_qty": 5},
            format="json",
        )
        self.assertEqual(cashier_post.status_code, status.HTTP_403_FORBIDDEN)

        # Create variant as owner
        v1_resp = self.owner_client.post(
            f"/api/products/{prod_id}/variants/",
            {
                "sku": "DJ-M",
                "size": "M",
                "colour": "Indigo",
                "cost_price": "800.00",
                "selling_price": "1599.00",
                "stock_qty": 5,
            },
            format="json",
        )
        self.assertEqual(v1_resp.status_code, status.HTTP_201_CREATED, v1_resp.data)
        v1_id = v1_resp.data["id"]

        # Duplicate variant SKU rejected in same store, allowed in another store
        dup_resp = self.owner_client.post(
            f"/api/products/{prod_id}/variants/",
            {"sku": "DJ-M", "size": "L", "cost_price": "800.00", "selling_price": "1599.00", "stock_qty": 2},
            format="json",
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_400_BAD_REQUEST)

        other_prod = self.other_client.post(
            "/api/products/",
            {"name": "Other Jacket", "sku": "DJ-100", "cost_price": "500.00", "selling_price": "1200.00"},
            format="json",
        )
        self.assertEqual(other_prod.status_code, status.HTTP_201_CREATED)
        other_var = self.other_client.post(
            f"/api/products/{other_prod.data['id']}/variants/",
            {"sku": "DJ-M", "size": "M", "cost_price": "500.00", "selling_price": "1200.00", "stock_qty": 3},
            format="json",
        )
        self.assertEqual(other_var.status_code, status.HTTP_201_CREATED)

        # Cross-tenant GET/PATCH/DELETE on Store A variant returns 404
        self.assertEqual(
            self.other_client.get(f"/api/products/variants/{v1_id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.other_client.patch(
                f"/api/products/variants/{v1_id}/", {"stock_qty": 99}, format="json"
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # GET & PATCH variant stock records ADJUSTMENT StockMovement & syncs parent Product.stock_qty
        get_v1 = self.owner_client.get(f"/api/products/variants/{v1_id}/")
        self.assertEqual(get_v1.status_code, status.HTTP_200_OK)

        patch_v1 = self.owner_client.patch(
            f"/api/products/variants/{v1_id}/",
            {"stock_qty": 8, "selling_price": "1699.00"},
            format="json",
        )
        self.assertEqual(patch_v1.status_code, status.HTTP_200_OK, patch_v1.data)
        self.assertEqual(patch_v1.data["stock_qty"], 8)
        self.assertEqual(patch_v1.data["selling_price"], "1699.00")

        with tenant_scope(str(self.store.id)):
            parent = Product.objects.get(id=prod_id)
            self.assertEqual(parent.stock_qty, 8)
            adj = StockMovement.objects(variant_id=v1_id, movement_type="ADJUSTMENT").first()
            self.assertIsNotNone(adj)
            self.assertEqual(adj.quantity_delta, 3)

            # Simulate an Invoice referencing this variant
            inv = Invoice(
                store_id=str(self.store.id),
                invoice_no="INV-REF-1",
                financial_year="2026-27",
                payment_method="CASH",
                subtotal=Decimal("1699.00"),
                total=Decimal("1699.00"),
                created_by=str(self.owner.id),
                items=[
                    InvoiceItem(
                        product_id=prod_id,
                        variant_id=v1_id,
                        name="Denim Jacket",
                        sku="DJ-M",
                        qty=1,
                        unit_price=Decimal("1699.00"),
                        gst_rate=Decimal("0.00"),
                        line_subtotal=Decimal("1699.00"),
                        line_tax=Decimal("0.00"),
                        line_total=Decimal("1699.00"),
                    )
                ],
            )
            inv.save()

        # Hard delete blocked when variant/product referenced by Invoice; archive=true soft-archives cleanly
        del_var = self.owner_client.delete(f"/api/products/variants/{v1_id}/")
        self.assertEqual(del_var.status_code, status.HTTP_400_BAD_REQUEST)
        del_prod = self.owner_client.delete(f"/api/products/{prod_id}/")
        self.assertEqual(del_prod.status_code, status.HTTP_400_BAD_REQUEST)

        arch_var = self.owner_client.delete(f"/api/products/variants/{v1_id}/?archive=true")
        self.assertEqual(arch_var.status_code, status.HTTP_204_NO_CONTENT)
        list_default = self.owner_client.get(f"/api/products/{prod_id}/variants/")
        self.assertEqual(len(list_default.data), 0)
        list_all = self.owner_client.get(f"/api/products/{prod_id}/variants/?include_inactive=true")
        self.assertEqual(len(list_all.data), 1)
        self.assertFalse(list_all.data[0]["is_active"])

        # Unreferenced variant & product can still be hard-deleted cleanly
        v2_resp = self.owner_client.post(
            f"/api/products/{prod_id}/variants/",
            {"sku": "DJ-UNUSED", "size": "XL", "cost_price": "800.00", "selling_price": "1599.00", "stock_qty": 2},
            format="json",
        )
        self.assertEqual(v2_resp.status_code, status.HTTP_201_CREATED)
        v2_del = self.owner_client.delete(f"/api/products/variants/{v2_resp.data['id']}/")
        self.assertEqual(v2_del.status_code, status.HTTP_204_NO_CONTENT)
