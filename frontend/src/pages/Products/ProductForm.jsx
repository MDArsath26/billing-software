import React, { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Layers, Plus, Save, Trash2 } from "lucide-react";
import api from "../../services/api";
import "./Products.css";

const EMPTY_VARIANT = {
  size: "M",
  colour: "",
  sku: "",
  barcode: "",
  cost_price: 0,
  selling_price: 0,
  stock_qty: 0,
};

const ProductForm = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const isEditMode = Boolean(id);

  const [formData, setFormData] = useState({
    name: "",
    sku: "",
    barcode: "",
    hsn_code: "",
    category_id: "",
    subcategory_id: "",
    cost_price: 0,
    selling_price: 0,
    gst_rate: 0,
    stock_qty: 0,
    low_stock_threshold: 5,
    has_variants: false,
  });

  const [variants, setVariants] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [categories, setCategories] = useState([]);
  const [subcategories, setSubcategories] = useState([]);

  const [showCatModal, setShowCatModal] = useState(false);
  const [showSubModal, setShowSubModal] = useState(false);
  const [newCategoryName, setNewCategoryName] = useState("");
  const [newSubCategoryName, setNewSubCategoryName] = useState("");

  const fetchCategories = useCallback(async () => {
    try {
      const response = await api.get("/api/products/categories/");
      setCategories(response.data);
    } catch {
      // Non-fatal
    }
  }, []);

  const fetchProduct = useCallback(async () => {
    if (!id) return;
    try {
      setLoading(true);
      const response = await api.get(`/api/products/${id}/`);
      const p = response.data;
      setFormData({
        name: p.name || "",
        sku: p.sku || "",
        barcode: p.barcode || "",
        hsn_code: p.hsn_code || "",
        category_id: p.category_id || "",
        subcategory_id: p.subcategory_id || "",
        cost_price: p.cost_price ?? 0,
        selling_price: p.selling_price ?? 0,
        gst_rate: p.gst_rate ?? 0,
        stock_qty: p.stock_qty ?? 0,
        low_stock_threshold: p.low_stock_threshold ?? 5,
        has_variants: Boolean(p.has_variants),
      });
      setVariants(p.variants || []);
    } catch {
      setError("Failed to fetch product details");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    fetchCategories();
  }, [fetchCategories]);

  useEffect(() => {
    if (isEditMode) fetchProduct();
  }, [isEditMode, fetchProduct]);

  useEffect(() => {
    if (!formData.category_id) {
      setSubcategories([]);
      return;
    }
    api
      .get(`/api/products/subcategories/?category_id=${formData.category_id}`)
      .then((res) => setSubcategories(res.data))
      .catch(() => setSubcategories([]));
  }, [formData.category_id]);

  const handleAddCategory = async (e) => {
    e.preventDefault();
    if (!newCategoryName.trim()) return;
    try {
      const res = await api.post("/api/products/categories/", { name: newCategoryName.trim() });
      const newCat = res.data;
      setCategories((prev) => [newCat, ...prev]);
      setFormData((prev) => ({ ...prev, category_id: newCat.id, subcategory_id: "" }));
      setNewCategoryName("");
      setShowCatModal(false);
    } catch (err) {
      setError(err.response?.data?.name?.[0] || "Failed to create category");
    }
  };

  const handleAddSubCategory = async (e) => {
    e.preventDefault();
    if (!newSubCategoryName.trim() || !formData.category_id) return;
    try {
      const res = await api.post("/api/products/subcategories/", {
        name: newSubCategoryName.trim(),
        category_id: formData.category_id,
      });
      const newSub = res.data;
      setSubcategories((prev) => [...prev, newSub]);
      setFormData((prev) => ({ ...prev, subcategory_id: newSub.id }));
      setNewSubCategoryName("");
      setShowSubModal(false);
    } catch (err) {
      setError(err.response?.data?.name?.[0] || "Failed to create subcategory");
    }
  };

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    setFormData((prev) => ({
      ...prev,
      [name]:
        type === "checkbox"
          ? checked
          : type === "number"
          ? value === ""
            ? ""
            : parseFloat(value)
          : value,
    }));
  };

  const addVariantRow = () => {
    const suffix = variants.length + 1;
    setVariants((prev) => [
      ...prev,
      {
        ...EMPTY_VARIANT,
        sku: formData.sku ? `${formData.sku}-V${suffix}` : "",
        cost_price: formData.cost_price || 0,
        selling_price: formData.selling_price || 0,
      },
    ]);
  };

  const updateVariantField = (idx, field, val) => {
    setVariants((prev) =>
      prev.map((row, i) => (i === idx ? { ...row, [field]: val } : row))
    );
  };

  const removeVariantRow = async (idx) => {
    const target = variants[idx];
    if (isEditMode && target.id) {
      try {
        await api.delete(`/api/products/variants/${target.id}/`);
      } catch {
        setError("Failed to delete variant.");
        return;
      }
    }
    setVariants((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");

    try {
      if (isEditMode) {
        await api.put(`/api/products/${id}/`, formData);
        if (formData.has_variants) {
          for (const v of variants) {
            if (v.id) {
              await api.put(`/api/products/variants/${v.id}/`, v);
            } else {
              await api.post(`/api/products/${id}/variants/`, v);
            }
          }
        }
      } else {
        const payload = {
          ...formData,
          variants: formData.has_variants ? variants : [],
        };
        await api.post("/api/products/", payload);
      }
      navigate("/products");
    } catch (err) {
      const data = err?.response?.data;
      setError(
        data?.sku?.[0] ||
          data?.detail ||
          "Failed to save product. Please verify all inputs and unique SKUs."
      );
    } finally {
      setLoading(false);
    }
  };

  if (loading && isEditMode && !formData.name) {
    return <div className="page-container">Loading product...</div>;
  }

  return (
    <div className="page-container">
      <div className="page-header">
        <div className="flex-row gap-4">
          <Link to="/products" className="btn btn-secondary">
            <ArrowLeft size={18} />
            <span>Back</span>
          </Link>
          <h1>{isEditMode ? "Edit Product" : "Add New Product"}</h1>
        </div>
      </div>

      <div className="card">
        {error && <div className="kn-alert kn-alert--error m-4">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="form-grid">
            <div className="form-group">
              <label>Product Name *</label>
              <input
                type="text"
                name="name"
                value={formData.name}
                onChange={handleChange}
                required
              />
            </div>

            <div className="form-group">
              <label>Base SKU (Unique) *</label>
              <input
                type="text"
                name="sku"
                value={formData.sku}
                onChange={handleChange}
                required
              />
            </div>

            <div className="form-group">
              <label>Barcode</label>
              <input
                type="text"
                name="barcode"
                value={formData.barcode}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <label>HSN Code</label>
              <input
                type="text"
                name="hsn_code"
                value={formData.hsn_code}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <div className="flex justify-between items-center mb-1">
                <label className="mb-0">Category *</label>
                <button
                  type="button"
                  onClick={() => setShowCatModal(true)}
                  className="btn btn-secondary btn-sm"
                >
                  <Plus size={12} /> Add
                </button>
              </div>
              <select
                name="category_id"
                value={formData.category_id || ""}
                onChange={handleChange}
                required
              >
                <option value="">Select Category</option>
                {categories.map((cat) => (
                  <option key={cat.id} value={cat.id}>
                    {cat.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <div className="flex justify-between items-center mb-1">
                <label className="mb-0">Subcategory</label>
                <button
                  type="button"
                  onClick={() => setShowSubModal(true)}
                  disabled={!formData.category_id}
                  className="btn btn-secondary btn-sm"
                >
                  <Plus size={12} /> Add
                </button>
              </div>
              <select
                name="subcategory_id"
                value={formData.subcategory_id || ""}
                onChange={handleChange}
                disabled={!formData.category_id}
              >
                <option value="">Select Subcategory</option>
                {subcategories.map((sub) => (
                  <option key={sub.id} value={sub.id}>
                    {sub.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label>Cost Price (₹) *</label>
              <input
                type="number"
                name="cost_price"
                min="0"
                step="0.01"
                value={formData.cost_price}
                onChange={handleChange}
                required
              />
            </div>

            <div className="form-group">
              <label>Selling Price (₹) *</label>
              <input
                type="number"
                name="selling_price"
                min="0"
                step="0.01"
                value={formData.selling_price}
                onChange={handleChange}
                required
              />
            </div>

            <div className="form-group">
              <label>GST Rate (%)</label>
              <input
                type="number"
                name="gst_rate"
                min="0"
                step="0.01"
                value={formData.gst_rate}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <label>Low Stock Threshold</label>
              <input
                type="number"
                name="low_stock_threshold"
                min="0"
                value={formData.low_stock_threshold}
                onChange={handleChange}
              />
            </div>

            {!formData.has_variants && (
              <div className="form-group">
                <label>Opening / Current Stock Quantity</label>
                <input
                  type="number"
                  name="stock_qty"
                  min="0"
                  value={formData.stock_qty}
                  onChange={handleChange}
                />
              </div>
            )}
          </div>

          {/* Clothing Variants Section (OWN-M5) */}
          <div className="p-6 border-t bg-gray-50">
            <div className="flex justify-between items-center flex-wrap gap-3 mb-4">
              <label className="flex items-center gap-2 cursor-pointer font-semibold">
                <input
                  type="checkbox"
                  name="has_variants"
                  checked={formData.has_variants}
                  onChange={(e) => {
                    const checked = e.target.checked;
                    setFormData((prev) => ({ ...prev, has_variants: checked }));
                    if (checked && variants.length === 0) {
                      addVariantRow();
                    }
                  }}
                />
                <Layers size={18} color="#0ea5e9" />
                <span>Enable Clothing Variants (Size / Colour / Variant SKU)</span>
              </label>

              {formData.has_variants && (
                <button type="button" onClick={addVariantRow} className="btn btn-secondary btn-sm">
                  <Plus size={14} />
                  <span>Add Size/Colour Variant</span>
                </button>
              )}
            </div>

            {formData.has_variants && (
              <div className="table-responsive bg-white border rounded">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Size</th>
                      <th>Colour</th>
                      <th>Variant SKU *</th>
                      <th>Barcode</th>
                      <th>Cost (₹)</th>
                      <th>Selling (₹)</th>
                      <th>Stock</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {variants.map((v, idx) => (
                      <tr key={v.id || idx}>
                        <td>
                          <input
                            type="text"
                            placeholder="M / XL / 32"
                            value={v.size}
                            onChange={(e) => updateVariantField(idx, "size", e.target.value)}
                          />
                        </td>
                        <td>
                          <input
                            type="text"
                            placeholder="Navy Blue"
                            value={v.colour}
                            onChange={(e) => updateVariantField(idx, "colour", e.target.value)}
                          />
                        </td>
                        <td>
                          <input
                            type="text"
                            value={v.sku}
                            onChange={(e) => updateVariantField(idx, "sku", e.target.value)}
                            required
                          />
                        </td>
                        <td>
                          <input
                            type="text"
                            value={v.barcode || ""}
                            onChange={(e) => updateVariantField(idx, "barcode", e.target.value)}
                          />
                        </td>
                        <td>
                          <input
                            type="number"
                            min="0"
                            step="0.01"
                            value={v.cost_price}
                            onChange={(e) =>
                              updateVariantField(idx, "cost_price", parseFloat(e.target.value) || 0)
                            }
                          />
                        </td>
                        <td>
                          <input
                            type="number"
                            min="0"
                            step="0.01"
                            value={v.selling_price}
                            onChange={(e) =>
                              updateVariantField(
                                idx,
                                "selling_price",
                                parseFloat(e.target.value) || 0
                              )
                            }
                          />
                        </td>
                        <td>
                          <input
                            type="number"
                            min="0"
                            value={v.stock_qty}
                            onChange={(e) =>
                              updateVariantField(idx, "stock_qty", parseInt(e.target.value, 10) || 0)
                            }
                          />
                        </td>
                        <td>
                          <button
                            type="button"
                            onClick={() => removeVariantRow(idx)}
                            className="btn-icon btn-icon-danger"
                          >
                            <Trash2 size={15} />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="form-footer">
            <Link to="/products" className="btn btn-secondary">
              Cancel
            </Link>
            <button type="submit" className="btn btn-primary" disabled={loading}>
              <Save size={18} />
              <span>{loading ? "Saving..." : "Save Product"}</span>
            </button>
          </div>
        </form>
      </div>

      {showCatModal && (
        <div className="kn-modal-backdrop" onClick={() => setShowCatModal(false)}>
          <div className="kn-modal" style={{ maxWidth: "380px" }} onClick={(e) => e.stopPropagation()}>
            <div className="kn-modal-header">
              <h3>Add Category</h3>
            </div>
            <form onSubmit={handleAddCategory}>
              <input
                type="text"
                placeholder="Category Name"
                value={newCategoryName}
                onChange={(e) => setNewCategoryName(e.target.value)}
                autoFocus
              />
              <div className="flex justify-end gap-2 mt-4">
                <button
                  type="button"
                  onClick={() => setShowCatModal(false)}
                  className="btn btn-secondary btn-sm"
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary btn-sm">
                  Add Category
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {showSubModal && (
        <div className="kn-modal-backdrop" onClick={() => setShowSubModal(false)}>
          <div className="kn-modal" style={{ maxWidth: "380px" }} onClick={(e) => e.stopPropagation()}>
            <div className="kn-modal-header">
              <h3>Add Subcategory</h3>
            </div>
            <p className="text-sm text-gray-500 mb-3">
              Under: {categories.find((c) => c.id === formData.category_id)?.name}
            </p>
            <form onSubmit={handleAddSubCategory}>
              <input
                type="text"
                placeholder="Subcategory Name"
                value={newSubCategoryName}
                onChange={(e) => setNewSubCategoryName(e.target.value)}
                autoFocus
              />
              <div className="flex justify-end gap-2 mt-4">
                <button
                  type="button"
                  onClick={() => setShowSubModal(false)}
                  className="btn btn-secondary btn-sm"
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary btn-sm">
                  Add Subcategory
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default ProductForm;
