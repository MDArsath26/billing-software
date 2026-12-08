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
from products.models import Category, Product, ProductVariant, StockMovement, SubCategory
from tenants.models import Store, SubscriptionPlan

User = get_user_model()

TEST_MONGO_URI = "mongodb://localhost:27017/kanakku_simple_product_test_db"


class ZobazeSimpleProductWorkflowTests(TransactionTestCase):
    """Real MongoDB integration tests for the Zobaze-style simple product, category, and POS compatibility workflow."""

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
            get_db().client.drop_database("kanakku_simple_product_test_db")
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
            "categories",
            "subcategories",
            "products",
            "product_variants",
            "stock_movements",
            "invoices",
            "invoice_sequences",
            "platform_audit_logs",
        ):
            db[col].delete_many({})

        self.owner = User.objects.create_user(username="zb_owner", password="Password!123")
        self.plan = SubscriptionPlan(name="Free", code=f"FREE-{ObjectId()}", is_active=True)
        self.plan.save()

        self.store = Store(
            name="Zobaze Style Store",
            slug=f"zb-{ObjectId()}",
            status="ACTIVE",
            subscription_plan_id=str(self.plan.id),
        )
        self.store.save()
        StoreMembership(
            store_id=str(self.store.id),
            user_id=str(self.owner.id),
            role="OWNER",
            is_active=True,
        ).save()
        StoreProfile(
            store_id=str(self.store.id),
            gst_enabled=False,
            invoice_prefix="INV",
        ).save()

        self.client = APIClient()
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(self.owner).access_token}"
        )

    def test_simple_product_creation_with_category_image_zero_stock_and_pos_sale(self):
        # Create two direct categories without subcategories
        western = self.client.post(
            "/api/products/categories/", {"name": "Western"}, format="json"
        )
        umbrella = self.client.post(
            "/api/products/categories/", {"name": "Umbrella"}, format="json"
        )
        self.assertEqual(western.status_code, status.HTTP_201_CREATED)
        self.assertEqual(umbrella.status_code, status.HTTP_201_CREATED)

        # Create simple item omitting SKU, cost_price, subcategory, GST; default quantity 0
        tshirt = self.client.post(
            "/api/products/",
            {
                "name": "T-shirt",
                "category_id": western.data["id"],
                "stock_qty": 0,
                "selling_price": "499.00",
                "image_url": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
            },
            format="json",
        )
        self.assertEqual(tshirt.status_code, status.HTTP_201_CREATED, tshirt.data)
        self.assertTrue(tshirt.data["sku"].startswith("ITM-"))
        self.assertEqual(tshirt.data["cost_price"], "0.00")
        self.assertEqual(tshirt.data["stock_qty"], 0)
        self.assertEqual(tshirt.data["category_name"], "Western")
        self.assertIsNone(tshirt.data["subcategory_id"])
        self.assertTrue(tshirt.data["image_url"].startswith("data:image/png;base64,"))

        # Second simple product created with opening qty 4 also works without SKU collision
        side_open = self.client.post(
            "/api/products/",
            {
                "name": "Side Open",
                "category_id": umbrella.data["id"],
                "stock_qty": 4,
                "selling_price": "350.00",
                "image_url": "",
            },
            format="json",
        )
        self.assertEqual(side_open.status_code, status.HTTP_201_CREATED, side_open.data)
        self.assertNotEqual(side_open.data["sku"], tshirt.data["sku"])
        self.assertEqual(side_open.data["stock_qty"], 4)

        with tenant_scope(str(self.store.id)):
            opening_mv = StockMovement.objects(
                product_id=side_open.data["id"], movement_type="OPENING"
            ).first()
            self.assertIsNotNone(opening_mv)
            self.assertEqual(opening_mv.quantity_delta, 4)

        # Unsafe image URI (e.g. SVG / javascript:) rejected
        bad_img = self.client.post(
            "/api/products/",
            {
                "name": "Bad SVG",
                "category_id": umbrella.data["id"],
                "selling_price": "100.00",
                "image_url": "data:image/svg+xml;base64,PHN2Zz4=",
            },
            format="json",
        )
        self.assertEqual(bad_img.status_code, status.HTTP_400_BAD_REQUEST)

        # POS checkout on simple item works cleanly and deducts stock
        sale = self.client.post(
            "/api/invoices/",
            {
                "payment_method": "CASH",
                "items": [{"product_id": side_open.data["id"], "qty": 2}],
            },
            format="json",
        )
        self.assertEqual(sale.status_code, status.HTTP_201_CREATED, sale.data)
        self.assertEqual(sale.data["total"], "700.00")
        reloaded = self.client.get(f"/api/products/{side_open.data['id']}/").data
        self.assertEqual(reloaded["stock_qty"], 2)

    def test_legacy_product_edit_preserves_hidden_fields_and_tracks_stock_adjustment(self):
        with tenant_scope(str(self.store.id)):
            cat = Category(store_id=str(self.store.id), name="Footwear")
            cat.save()
            sub = SubCategory(store_id=str(self.store.id), name="Sneakers", category=cat)
            sub.save()
            legacy = Product(
                store_id=str(self.store.id),
                name="Classic Runner",
                sku="LEG-RUN-01",
                barcode="8901234567890",
                hsn_code="6404",
                category=cat,
                subcategory=sub,
                cost_price=Decimal("850.00"),
                selling_price=Decimal("1499.00"),
                gst_rate=Decimal("12.00"),
                stock_qty=10,
                low_stock_threshold=3,
            )
            legacy.save()

            # Also create a legacy variant parent product
            var_parent = Product(
                store_id=str(self.store.id),
                name="Kurta Set",
                sku="LEG-KUR-01",
                cost_price=Decimal("500.00"),
                selling_price=Decimal("1200.00"),
                stock_qty=5,
                has_variants=True,
                category=cat,
            )
            var_parent.save()
            ProductVariant(
                store_id=str(self.store.id),
                product=var_parent,
                sku="LEG-KUR-M",
                size="M",
                cost_price=Decimal("500.00"),
                selling_price=Decimal("1200.00"),
                stock_qty=5,
            ).save()

        # Edit legacy product using ONLY simple fields (omitting sku, cost_price, barcode, hsn, gst, subcategory)
        patch_resp = self.client.patch(
            f"/api/products/{legacy.id}/",
            {
                "name": "Classic Runner Pro",
                "category_id": str(cat.id),
                "selling_price": "1599.00",
                "stock_qty": 15,
            },
            format="json",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK, patch_resp.data)
        self.assertEqual(patch_resp.data["name"], "Classic Runner Pro")
        self.assertEqual(patch_resp.data["selling_price"], "1599.00")
        self.assertEqual(patch_resp.data["stock_qty"], 15)
        # All hidden legacy fields remain preserved!
        self.assertEqual(patch_resp.data["sku"], "LEG-RUN-01")
        self.assertEqual(patch_resp.data["barcode"], "8901234567890")
        self.assertEqual(patch_resp.data["hsn_code"], "6404")
        self.assertEqual(patch_resp.data["cost_price"], "850.00")
        self.assertEqual(patch_resp.data["gst_rate"], "12.00")
        self.assertEqual(patch_resp.data["low_stock_threshold"], 3)
        self.assertEqual(patch_resp.data["subcategory_id"], str(sub.id))

        with tenant_scope(str(self.store.id)):
            adj = StockMovement.objects(
                product_id=str(legacy.id), movement_type="ADJUSTMENT"
            ).first()
            self.assertIsNotNone(adj)
            self.assertEqual(adj.quantity_delta, 5)
            self.assertEqual(adj.before_qty, 10)
            self.assertEqual(adj.after_qty, 15)

        # Editing variant parent without changing stock_qty succeeds; trying to overwrite variant parent stock rejects 400
        ok_var_edit = self.client.patch(
            f"/api/products/{var_parent.id}/",
            {"name": "Kurta Set Updated", "selling_price": "1250.00"},
            format="json",
        )
        self.assertEqual(ok_var_edit.status_code, status.HTTP_200_OK)
        self.assertEqual(ok_var_edit.data["stock_qty"], 5)

        bad_var_stock = self.client.patch(
            f"/api/products/{var_parent.id}/",
            {"stock_qty": 0},
            format="json",
        )
        self.assertEqual(bad_var_stock.status_code, status.HTTP_400_BAD_REQUEST)

        # Category rename works and delete blocked while referenced
        rename = self.client.put(
            f"/api/products/categories/{cat.id}/", {"name": "Shoes"}, format="json"
        )
        self.assertEqual(rename.status_code, status.HTTP_200_OK)
        self.assertEqual(rename.data["name"], "Shoes")
        del_cat = self.client.delete(f"/api/products/categories/{cat.id}/")
        self.assertEqual(del_cat.status_code, status.HTTP_400_BAD_REQUEST)
