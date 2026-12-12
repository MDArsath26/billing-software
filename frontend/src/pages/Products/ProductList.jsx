import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Edit, Layers, Package, Plus, Settings, Trash2 } from "lucide-react";
import {
  ConfirmDialog,
  EmptyState,
  LoadingSkeleton,
  SearchInput,
  StatusBadge,
  useToast,
} from "../../components/ui";
import { useAuth } from "../../context/AuthContext";
import api from "../../services/api";
import "./Products.css";

const ProductList = () => {
  const { hasPermission } = useAuth();
  const toast = useToast();
  const canEdit = hasPermission("products.write");
  const canManageSettings = hasPermission("settings.read");

  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [lowStockOnly, setLowStockOnly] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState("");

  const fetchAll = useCallback(async () => {
    setLoading(true);
    try {
      const [prodRes, catRes] = await Promise.all([
        api.get("/api/products/", {
          params: categoryFilter ? { category_id: categoryFilter } : {},
        }),
        api.get("/api/products/categories/"),
      ]);
      setProducts(prodRes.data);
      setCategories(catRes.data);
    } catch {
      setError("Failed to load products.");
    } finally {
      setLoading(false);
    }
  }, [categoryFilter]);

  useEffect(() => {
    fetchAll();
  }, [fetchAll]);

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    setError("");
    try {
      await api.delete(`/api/products/${deleteTarget.id}/`);
      setProducts((prev) => prev.filter((p) => p.id !== deleteTarget.id));
      toast?.success?.(`"${deleteTarget.name}" removed.`);
      setDeleteTarget(null);
    } catch (err) {
      const msg = err?.response?.data?.detail || "Failed to delete product.";
      setError(msg);
      toast?.error?.(msg);
    } finally {
      setDeleting(false);
    }
  };

  const filteredProducts = products.filter((product) => {
    const q = searchTerm.toLowerCase();
    const matchesSearch =
      product.name.toLowerCase().includes(q) ||
      product.sku.toLowerCase().includes(q) ||
      (product.barcode && product.barcode.toLowerCase().includes(q));
    if (!matchesSearch) return false;
    if (lowStockOnly) {
      const threshold = Number(product.low_stock_threshold ?? 5);
      return Number(product.stock_qty || 0) <= threshold;
    }
    return true;
  });

  return (
    <div className="page-container">
      <div className="page-header flex-wrap gap-3">
        <div>
          <h1>Items &amp; Products</h1>
          <p className="text-sm text-gray-500">
            Organize items by category, manage stock, and sell fast at POS
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {canManageSettings && (
            <Link to="/settings" className="btn btn-secondary">
              <Settings size={16} />
              <span>Manage Categories</span>
            </Link>
          )}
          {canEdit && (
            <Link to="/products/new" className="btn btn-gold">
              <Plus size={18} />
              <span>Add Item</span>
            </Link>
          )}
        </div>
      </div>

      {error && <div className="kn-alert kn-alert--error">{error}</div>}

      <div className="table-controls flex-wrap gap-3">
        <SearchInput
          placeholder="Search by name, SKU, or barcode..."
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
        />

        <select
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          className="kn-filter-select"
          aria-label="Filter by category"
        >
          <option value="">All Categories</option>
          {categories.map((cat) => (
            <option key={cat.id} value={cat.id}>
              {cat.name}
            </option>
          ))}
        </select>

        <label className="flex items-center gap-2 text-sm font-semibold cursor-pointer">
          <input
            type="checkbox"
            checked={lowStockOnly}
            onChange={(e) => setLowStockOnly(e.target.checked)}
          />
          <span>Low Stock Only</span>
        </label>
      </div>

      <div className="card">
        {loading ? (
          <div className="p-4">
            <LoadingSkeleton variant="table" rows={6} />
          </div>
        ) : filteredProducts.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={Package}
              title="No products found"
              description="Try adjusting your search or category filter, or add a new item."
              action={
                canEdit ? (
                  <Link to="/products/new" className="btn btn-gold">
                    <Plus size={16} />
                    <span>Add Item</span>
                  </Link>
                ) : null
              }
            />
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Name &amp; Category</th>
                  <th>SKU</th>
                  <th>Variants</th>
                  <th>Selling Price</th>
                  <th>GST %</th>
                  <th>Stock</th>
                  {canEdit && <th>Actions</th>}
                </tr>
              </thead>
              <tbody>
                {filteredProducts.map((product) => {
                  const stockNum = Number(product.stock_qty || 0);
                  const threshold = Number(product.low_stock_threshold ?? 5);
                  const stockVariant =
                    stockNum <= 0 ? "danger" : stockNum <= threshold ? "warning" : "neutral";
                  return (
                    <tr key={product.id}>
                      <td>
                        <div className="flex items-center gap-3">
                          {product.image_url ? (
                            <img
                              src={product.image_url}
                              alt={product.name}
                              className="kn-product-thumb"
                            />
                          ) : (
                            <div className="kn-product-thumb kn-product-thumb--placeholder">
                              {product.name?.slice(0, 2).toUpperCase() || "IT"}
                            </div>
                          )}
                          <div>
                            <div className="font-medium">{product.name}</div>
                            <div className="text-xs text-gray-500">
                              {[product.category_name, product.subcategory_name]
                                .filter(Boolean)
                                .join(" › ") || "Uncategorized"}
                            </div>
                          </div>
                        </div>
                      </td>
                      <td className="tabular-nums">{product.sku}</td>
                      <td>
                        {product.has_variants && product.variants?.length > 0 ? (
                          <StatusBadge variant="info">
                            <Layers size={12} />
                            <span>{product.variants.length} Variants</span>
                          </StatusBadge>
                        ) : (
                          <span className="text-xs text-gray-400">Standard</span>
                        )}
                      </td>
                      <td className="font-semibold tabular-nums">₹{product.selling_price}</td>
                      <td className="tabular-nums">{product.gst_rate || 0}%</td>
                      <td>
                        <StatusBadge variant={stockVariant}>{stockNum}</StatusBadge>
                      </td>
                      {canEdit && (
                        <td>
                          <div className="action-buttons">
                            <Link to={`/products/${product.id}`} className="btn-icon" title="Edit">
                              <Edit size={16} />
                            </Link>
                            <button
                              type="button"
                              onClick={() => setDeleteTarget(product)}
                              className="btn-icon btn-icon-danger"
                              title="Delete"
                              aria-label={`Delete ${product.name}`}
                            >
                              <Trash2 size={16} />
                            </button>
                          </div>
                        </td>
                      )}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <ConfirmDialog
        isOpen={Boolean(deleteTarget)}
        onClose={() => !deleting && setDeleteTarget(null)}
        onConfirm={handleConfirmDelete}
        title="Delete Product"
        message={`Are you sure you want to delete "${deleteTarget?.name || ""}"? This action cannot be undone if unused.`}
        confirmLabel={deleting ? "Deleting..." : "Delete"}
        variant="danger"
        loading={deleting}
      />
    </div>
  );
};

export default ProductList;
