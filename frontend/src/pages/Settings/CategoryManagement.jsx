import React, { useEffect, useState } from "react";
import { ChevronDown, ChevronRight, FileText, Folder, Plus, Trash2 } from "lucide-react";
import api from "../../services/api";

const CategoryManagement = () => {
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [newCategory, setNewCategory] = useState("");
  const [expandedCategories, setExpandedCategories] = useState({});
  const [subcategories, setSubcategories] = useState({});
  const [newSubCategory, setNewSubCategory] = useState({});
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    api
      .get("/api/products/categories/")
      .then((res) => {
        if (active) setCategories(res.data);
      })
      .catch(() => {
        if (active) setError("Failed to load categories.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const fetchSubCategories = async (categoryId) => {
    try {
      const response = await api.get(`/api/products/subcategories/?category_id=${categoryId}`);
      setSubcategories((prev) => ({ ...prev, [categoryId]: response.data }));
    } catch {
      setError("Failed to load subcategories.");
    }
  };

  const toggleCategory = (categoryId) => {
    setExpandedCategories((prev) => {
      const isExpanded = !prev[categoryId];
      if (isExpanded && !subcategories[categoryId]) {
        fetchSubCategories(categoryId);
      }
      return { ...prev, [categoryId]: isExpanded };
    });
  };

  const handleAddCategory = async (e) => {
    e.preventDefault();
    if (!newCategory.trim()) return;
    setError("");
    try {
      const response = await api.post("/api/products/categories/", { name: newCategory.trim() });
      setCategories((prev) => [response.data, ...prev]);
      setNewCategory("");
    } catch (err) {
      setError(err.response?.data?.name?.[0] || "Failed to add category.");
    }
  };

  const handleDeleteCategory = async (id) => {
    if (!window.confirm("Are you sure? This will delete the category.")) return;
    setError("");
    try {
      await api.delete(`/api/products/categories/${id}/`);
      setCategories((prev) => prev.filter((c) => c.id !== id));
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Failed to delete category. It may contain products or subcategories."
      );
    }
  };

  const handleAddSubCategory = async (e, categoryId) => {
    e.preventDefault();
    const name = newSubCategory[categoryId];
    if (!name?.trim()) return;
    setError("");
    try {
      const response = await api.post("/api/products/subcategories/", {
        name: name.trim(),
        category_id: categoryId,
      });
      setSubcategories((prev) => ({
        ...prev,
        [categoryId]: [...(prev[categoryId] || []), response.data],
      }));
      setNewSubCategory((prev) => ({ ...prev, [categoryId]: "" }));
    } catch (err) {
      setError(err.response?.data?.name?.[0] || "Failed to add subcategory.");
    }
  };

  const handleDeleteSubCategory = async (subId, categoryId) => {
    if (!window.confirm("Are you sure?")) return;
    setError("");
    try {
      await api.delete(`/api/products/subcategories/${subId}/`);
      setSubcategories((prev) => ({
        ...prev,
        [categoryId]: (prev[categoryId] || []).filter((s) => s.id !== subId),
      }));
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to delete subcategory.");
    }
  };

  return (
    <div className="category-manager">
      <h2 className="text-xl font-semibold mb-4">Categories &amp; Subcategories</h2>
      {error && <div className="kn-alert kn-alert--error">{error}</div>}

      <form onSubmit={handleAddCategory} className="flex gap-2 mb-6">
        <input
          type="text"
          placeholder="New Category Name"
          value={newCategory}
          onChange={(e) => setNewCategory(e.target.value)}
        />
        <button type="submit" className="btn btn-primary whitespace-nowrap">
          <Plus size={18} />
          <span>Add Category</span>
        </button>
      </form>

      <div className="space-y-2">
        {categories.map((category) => (
          <div key={category.id} className="border rounded bg-white">
            <div className="flex items-center justify-between p-3 bg-gray-50">
              <div
                className="flex items-center gap-2 cursor-pointer select-none"
                onClick={() => toggleCategory(category.id)}
              >
                {expandedCategories[category.id] ? (
                  <ChevronDown size={18} />
                ) : (
                  <ChevronRight size={18} />
                )}
                <Folder size={18} className="text-blue-600" />
                <span className="font-medium">{category.name}</span>
              </div>
              <button
                type="button"
                onClick={() => handleDeleteCategory(category.id)}
                className="btn-icon btn-icon-danger"
              >
                <Trash2 size={16} />
              </button>
            </div>

            {expandedCategories[category.id] && (
              <div className="p-3 pl-8 border-t">
                <ul className="space-y-2 mb-3">
                  {subcategories[category.id]?.map((sub) => (
                    <li key={sub.id} className="flex items-center justify-between text-sm">
                      <div className="flex items-center gap-2">
                        <FileText size={16} className="text-gray-400" />
                        <span>{sub.name}</span>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleDeleteSubCategory(sub.id, category.id)}
                        className="btn-icon btn-icon-danger"
                      >
                        <Trash2 size={14} />
                      </button>
                    </li>
                  ))}
                  {subcategories[category.id]?.length === 0 && (
                    <li className="text-gray-400 text-sm">No subcategories</li>
                  )}
                </ul>

                <form
                  onSubmit={(e) => handleAddSubCategory(e, category.id)}
                  className="flex gap-2"
                >
                  <input
                    type="text"
                    placeholder="Add subcategory..."
                    value={newSubCategory[category.id] || ""}
                    onChange={(e) =>
                      setNewSubCategory({ ...newSubCategory, [category.id]: e.target.value })
                    }
                  />
                  <button type="submit" className="btn btn-sm btn-secondary">
                    <Plus size={14} />
                  </button>
                </form>
              </div>
            )}
          </div>
        ))}

        {loading && <div>Loading...</div>}
        {!loading && categories.length === 0 && (
          <div className="text-gray-500 text-center py-4">No categories found.</div>
        )}
      </div>
    </div>
  );
};

export default CategoryManagement;
