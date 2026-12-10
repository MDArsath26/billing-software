import React, { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, ImagePlus, Plus, Save, Trash2, X } from "lucide-react";
import QuantityStepper from "../../components/QuantityStepper/QuantityStepper";
import api from "../../services/api";
import "./Products.css";

const MAX_IMAGE_FILE_BYTES = 5 * 1024 * 1024;
const MAX_STORED_DATA_URL_LEN = 650000;

function readFileAsCompressedDataUrl(file) {
  return new Promise((resolve, reject) => {
    if (!file || !/^image\/(png|jpeg|jpg|webp|gif)$/i.test(file.type)) {
      reject(new Error("Please upload a PNG, JPEG, WEBP, or GIF image."));
      return;
    }
    if (file.size > MAX_IMAGE_FILE_BYTES) {
      reject(new Error("Image file is too large (max 5 MB)."));
      return;
    }

    const reader = new FileReader();
    reader.onerror = () => reject(new Error("Failed to read selected image."));
    reader.onload = () => {
      const result = String(reader.result || "");
      const img = new Image();
      img.onerror = () => reject(new Error("Invalid image file."));
      img.onload = () => {
        const maxDim = 640;
        let width = img.width;
        let height = img.height;
        if (width > maxDim || height > maxDim) {
          if (width >= height) {
            height = Math.round((height * maxDim) / width);
            width = maxDim;
          } else {
            width = Math.round((width * maxDim) / height);
            height = maxDim;
          }
        }
        const canvas = document.createElement("canvas");
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext("2d");
        if (!ctx) {
          resolve(result);
          return;
        }
        ctx.drawImage(img, 0, 0, width, height);
        let compressed = canvas.toDataURL("image/jpeg", 0.82);
        if (compressed.length > MAX_STORED_DATA_URL_LEN) {
          compressed = canvas.toDataURL("image/jpeg", 0.65);
        }
        if (compressed.length > MAX_STORED_DATA_URL_LEN) {
          reject(new Error("Compressed image is still too large. Please choose a smaller photo."));
          return;
        }
        resolve(compressed);
      };
      img.src = result;
    };
    reader.readAsDataURL(file);
  });
}

const ProductForm = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const isEditMode = Boolean(id);
  const fileInputRef = useRef(null);

  const [formData, setFormData] = useState({
    name: "",
    category_id: "",
    stock_qty: 0,
    selling_price: "",
    image_url: "",
    has_variants: false,
  });
  const [initialStockQty, setInitialStockQty] = useState(0);

  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [imageError, setImageError] = useState("");

  const [showCatModal, setShowCatModal] = useState(false);
  const [newCategoryName, setNewCategoryName] = useState("");
  const [catSaving, setCatSaving] = useState(false);

  const fetchCategories = useCallback(async () => {
    try {
      const response = await api.get("/api/products/categories/");
      setCategories(response.data || []);
    } catch {
      // Non-fatal; user sees empty dropdown + Add Category button
    }
  }, []);

  const fetchProduct = useCallback(async () => {
    if (!id) return;
    try {
      setLoading(true);
      const response = await api.get(`/api/products/${id}/`);
      const p = response.data;
      const loadedStock = Number.isFinite(Number(p.stock_qty)) ? Math.max(0, Math.trunc(Number(p.stock_qty))) : 0;
      setFormData({
        name: p.name || "",
        category_id: p.category_id || "",
        stock_qty: loadedStock,
        selling_price: p.selling_price ?? "",
        image_url: p.image_url || "",
        has_variants: Boolean(p.has_variants),
      });
      setInitialStockQty(loadedStock);
    } catch {
      setError("Failed to fetch item details.");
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

  const handleAddCategory = async (e) => {
    e.preventDefault();
    const cleaned = newCategoryName.trim();
    if (!cleaned) return;
    setCatSaving(true);
    setError("");
    try {
      const res = await api.post("/api/products/categories/", { name: cleaned });
      const newCat = res.data;
      setCategories((prev) => [newCat, ...prev]);
      setFormData((prev) => ({ ...prev, category_id: newCat.id }));
      setNewCategoryName("");
      setShowCatModal(false);
    } catch (err) {
      setError(err.response?.data?.name?.[0] || "Failed to create category.");
    } finally {
      setCatSaving(false);
    }
  };

  const handleImagePick = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setImageError("");
    try {
      const dataUrl = await readFileAsCompressedDataUrl(file);
      setFormData((prev) => ({ ...prev, image_url: dataUrl }));
    } catch (err) {
      setImageError(err.message || "Failed to process image.");
    } finally {
      e.target.value = "";
    }
  };

  const handleRemoveImage = () => {
    setImageError("");
    setFormData((prev) => ({ ...prev, image_url: "" }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");

    const trimmedName = formData.name.trim();
    if (!trimmedName) {
      setError("Item name is required.");
      return;
    }
    if (!formData.category_id) {
      setError("Please select a category.");
      return;
    }
    const priceNum = Number(formData.selling_price);
    if (formData.selling_price === "" || !Number.isFinite(priceNum) || priceNum < 0) {
      setError("Please enter a valid selling price (0 or greater).");
      return;
    }

    setSaving(true);
    try {
      if (isEditMode) {
        const patchPayload = {
          name: trimmedName,
          category_id: formData.category_id,
          selling_price: formData.selling_price,
          image_url: formData.image_url || "",
        };
        if (!formData.has_variants && formData.stock_qty !== initialStockQty) {
          patchPayload.stock_qty = formData.stock_qty;
        }
        await api.patch(`/api/products/${id}/`, patchPayload);
      } else {
        const createPayload = {
          name: trimmedName,
          category_id: formData.category_id,
          stock_qty: formData.stock_qty,
          selling_price: formData.selling_price,
          image_url: formData.image_url || "",
        };
        await api.post("/api/products/", createPayload);
      }
      navigate("/products");
    } catch (err) {
      const data = err?.response?.data;
      const firstFieldMsg =
        data?.name?.[0] ||
        data?.selling_price?.[0] ||
        data?.stock_qty?.[0] ||
        data?.image_url?.[0] ||
        data?.sku?.[0] ||
        data?.detail;
      setError(firstFieldMsg || "Failed to save item. Please verify your inputs.");
    } finally {
      setSaving(false);
    }
  };

  if (loading && isEditMode && !formData.name) {
    return <div className="page-container">Loading item...</div>;
  }

  return (
    <div className="page-container kn-simple-product-shell">
      <div className="page-header flex-wrap gap-3">
        <div className="flex-row gap-3">
          <Link to="/products" className="btn btn-secondary">
            <ArrowLeft size={18} />
            <span>Back</span>
          </Link>
          <div>
            <h1>{isEditMode ? "Edit Item" : "Add Item"}</h1>
            <p className="text-sm text-gray-500">
              Add items directly under a category for fast POS billing
            </p>
          </div>
        </div>
      </div>

      <div className="card kn-simple-product-card">
        {error && <div className="kn-alert kn-alert--error">{error}</div>}

        <form id="kn-product-form" onSubmit={handleSubmit} className="kn-simple-form">
          <div className="form-group">
            <label htmlFor="item-name">Item Name *</label>
            <input
              id="item-name"
              type="text"
              name="name"
              placeholder="e.g. T-shirt, Side Open"
              value={formData.name}
              onChange={(e) => setFormData((prev) => ({ ...prev, name: e.target.value }))}
              required
              autoFocus={!isEditMode}
            />
          </div>

          <div className="form-group">
            <div className="flex justify-between items-center">
              <label htmlFor="item-category" className="mb-0">
                Category *
              </label>
              <button
                type="button"
                onClick={() => setShowCatModal(true)}
                className="btn btn-secondary btn-sm"
              >
                <Plus size={14} />
                <span>Add Category</span>
              </button>
            </div>
            <select
              id="item-category"
              name="category_id"
              value={formData.category_id || ""}
              onChange={(e) => setFormData((prev) => ({ ...prev, category_id: e.target.value }))}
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

          <div className="kn-simple-two-col">
            <div className="form-group">
              <label htmlFor="item-qty">
                {isEditMode ? "Current Stock Quantity" : "Quantity"}
              </label>
              <QuantityStepper
                id="item-qty"
                size="lg"
                label={isEditMode ? "Current stock quantity" : "Opening quantity"}
                min={0}
                value={formData.stock_qty}
                disabled={isEditMode && formData.has_variants}
                onChange={(nextQty) =>
                  setFormData((prev) => ({ ...prev, stock_qty: nextQty }))
                }
              />
              {isEditMode && formData.has_variants ? (
                <small className="text-xs text-gray-500">
                  Total stock summed across variants; manage per-variant stock in Inventory.
                </small>
              ) : (
                <small className="text-xs text-gray-500">
                  {isEditMode
                    ? "Adjusting quantity creates a tracked inventory ledger adjustment."
                    : "Defaults to 0 if you want to add stock later."}
                </small>
              )}
            </div>

            <div className="form-group">
              <label htmlFor="item-selling-price">Selling Price (₹) *</label>
              <input
                id="item-selling-price"
                type="number"
                name="selling_price"
                min="0"
                step="0.01"
                placeholder="0.00"
                className="tabular-nums kn-price-input"
                value={formData.selling_price}
                onChange={(e) =>
                  setFormData((prev) => ({ ...prev, selling_price: e.target.value }))
                }
                required
              />
            </div>
          </div>

          <div className="form-group">
            <label>Product Image (Optional)</label>
            <div className="kn-image-picker">
              {formData.image_url ? (
                <div className="kn-image-picker__preview-wrap">
                  <img
                    src={formData.image_url}
                    alt={formData.name || "Product preview"}
                    className="kn-image-picker__preview"
                  />
                  <div className="kn-image-picker__actions">
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => fileInputRef.current?.click()}
                    >
                      <ImagePlus size={15} />
                      <span>Change Image</span>
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm text-red-700"
                      onClick={handleRemoveImage}
                    >
                      <Trash2 size={15} />
                      <span>Remove</span>
                    </button>
                  </div>
                </div>
              ) : (
                <button
                  type="button"
                  className="kn-image-picker__dropzone"
                  onClick={() => fileInputRef.current?.click()}
                >
                  <div className="kn-image-picker__icon">
                    <ImagePlus size={22} />
                  </div>
                  <div className="font-semibold text-sm">Add Image (Optional)</div>
                  <div className="text-xs text-gray-500">PNG, JPG, WEBP, or GIF</div>
                </button>
              )}
              <input
                ref={fileInputRef}
                type="file"
                accept="image/png,image/jpeg,image/webp,image/gif"
                onChange={handleImagePick}
                style={{ display: "none" }}
              />
            </div>
            {imageError && <div className="text-xs text-red-500">{imageError}</div>}
          </div>

          <div className="kn-simple-form__footer">
            <Link to="/products" className="btn btn-secondary">
              Cancel
            </Link>
            <button type="submit" className="btn btn-gold kn-save-btn" disabled={saving}>
              <Save size={18} />
              <span>{saving ? "Saving..." : isEditMode ? "Update Item" : "Save"}</span>
            </button>
          </div>
        </form>
      </div>

      <div className="kn-sticky-mobile-bar kn-product-sticky-bar">
        <Link to="/products" className="btn btn-secondary btn-sm">
          Cancel
        </Link>
        <button
          type="submit"
          form="kn-product-form"
          className="btn btn-gold"
          disabled={saving}
        >
          <Save size={16} />
          <span>{saving ? "Saving..." : isEditMode ? "Update Item" : "Save"}</span>
        </button>
      </div>

      {showCatModal && (
        <div className="kn-modal-backdrop" onClick={() => setShowCatModal(false)}>
          <div className="kn-modal" style={{ maxWidth: "380px" }} onClick={(e) => e.stopPropagation()}>
            <div className="kn-modal-header">
              <h3>Add Category</h3>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setShowCatModal(false)}
                aria-label="Close"
              >
                <X size={15} />
              </button>
            </div>
            <form onSubmit={handleAddCategory} className="flex flex-col gap-3">
              <div className="form-group">
                <label htmlFor="new-category-name">Category Name *</label>
                <input
                  id="new-category-name"
                  type="text"
                  placeholder="e.g. Western, Umbrella"
                  value={newCategoryName}
                  onChange={(e) => setNewCategoryName(e.target.value)}
                  autoFocus
                  required
                />
              </div>
              <div className="flex justify-end gap-2 mt-2">
                <button
                  type="button"
                  onClick={() => setShowCatModal(false)}
                  className="btn btn-secondary btn-sm"
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-gold btn-sm" disabled={catSaving}>
                  {catSaving ? "Adding..." : "Add Category"}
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
