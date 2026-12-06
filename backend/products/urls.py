from django.urls import path
from .views import (
    CategoryDetailAPIView,
    CategoryListCreateAPIView,
    InventoryAdjustAPIView,
    InventoryBalanceAPIView,
    ProductDetailAPIView,
    ProductListCreateAPIView,
    ProductVariantDetailAPIView,
    ProductVariantListCreateAPIView,
    StockMovementListAPIView,
    SubCategoryDetailAPIView,
    SubCategoryListCreateAPIView,
)

urlpatterns = [
    path("", ProductListCreateAPIView.as_view(), name="product_list_create"),
    # Categories
    path("categories/", CategoryListCreateAPIView.as_view(), name="category_list_create"),
    path("categories/<str:category_id>/", CategoryDetailAPIView.as_view(), name="category_detail"),
    # SubCategories
    path("subcategories/", SubCategoryListCreateAPIView.as_view(), name="subcategory_list_create"),
    path("subcategories/<str:subcategory_id>/", SubCategoryDetailAPIView.as_view(), name="subcategory_detail"),
    # Inventory & Stock Ledger
    path("inventory/", InventoryBalanceAPIView.as_view(), name="inventory_balance"),
    path("inventory/adjust/", InventoryAdjustAPIView.as_view(), name="inventory_adjust"),
    path("inventory/movements/", StockMovementListAPIView.as_view(), name="stock_movements"),
    # Variants
    path("variants/<str:variant_id>/", ProductVariantDetailAPIView.as_view(), name="variant_detail"),
    path("<str:product_id>/variants/", ProductVariantListCreateAPIView.as_view(), name="product_variant_list_create"),
    path("<str:product_id>/", ProductDetailAPIView.as_view(), name="product_detail"),
]
