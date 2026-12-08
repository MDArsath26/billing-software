import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Edit, Layers, Plus, Search, Trash2 } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import api from "../../services/api";
import "./Products.css";

const ProductList = () => {
  const { hasPermission } = useAuth();
  const canEdit = hasPermission("products.write");

  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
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

  const handleDelete = async (id) => {
    if (!window.confirm("Are you sure you want to delete this product?")) return;
    try {
      await api.delete(`/api/products/${id}/`);
      setProducts((prev) => prev.filter((p) => p.id !== id));
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to delete product");
    }
  };

  const filteredProducts = products.filter((product) => {
    const q = searchTerm.toLowerCase();
    return (
      product.name.toLowerCase().includes(q) ||
      product.sku.toLowerCase().includes(q) ||
      (product.barcode && product.barcode.toLowerCase().includes(q))
    );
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
        {canEdit && (
          <Link to="/products/new" className="btn btn-gold">
            <Plus size={18} />
            <span>Add Item</span>
          </Link>
        )}
      </div>

      {error && <div className="kn-alert kn-alert--error">{error}</div>}

      <div className="table-controls flex-wrap gap-3">
        <div className="search-wrapper">
          <Search size={18} className="search-icon" />
          <input
            type="text"
            placeholder="Search by name, SKU, or barcode..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
          />
        </div>

        <select
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          style={{ width: "auto", minWidth: "180px" }}
        >
          <option value="">All Categories</option>
          {categories.map((cat) => (
            <option key={cat.id} value={cat.id}>
              {cat.name}
            </option>
          ))}
        </select>
      </div>

      <div className="card">
        {loading ? (
          <div className="p-6 text-center text-gray-500">Loading products...</div>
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
                {filteredProducts.length > 0 ? (
                  filteredProducts.map((product) => (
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
                          <span className="kn-pill kn-pill--info">
                            <Layers size={12} />
                            {product.variants.length} Variants
                          </span>
                        ) : (
                          <span className="text-xs text-gray-400">Standard</span>
                        )}
                      </td>
                      <td className="font-semibold tabular-nums">₹{product.selling_price}</td>
                      <td className="tabular-nums">{product.gst_rate || 0}%</td>
                      <td>
                        <span
                          className={`badge ${
                            product.stock_qty > 0 ? "badge-success" : "badge-danger"
                          }`}
                        >
                          {product.stock_qty}
                        </span>
                      </td>
                      {canEdit && (
                        <td>
                          <div className="action-buttons">
                            <Link to={`/products/${product.id}`} className="btn-icon" title="Edit">
                              <Edit size={16} />
                            </Link>
                            <button
                              type="button"
                              onClick={() => handleDelete(product.id)}
                              className="btn-icon btn-icon-danger"
                              title="Delete"
                            >
                              <Trash2 size={16} />
                            </button>
                          </div>
                        </td>
                      )}
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={canEdit ? 7 : 6} className="text-center p-6 text-gray-500">
                      No products found
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};

export default ProductList;
