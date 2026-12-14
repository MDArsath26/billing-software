import React, { useEffect, useState } from "react";
import { Check, Edit2, Folder, Plus, Trash2, X } from "lucide-react";
import { ConfirmDialog, EmptyState, LoadingSkeleton, useToast } from "../../components/ui";
import api from "../../services/api";

const CategoryManagement = () => {
  const toast = useToast();
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [newCategory, setNewCategory] = useState("");
  const [editingId, setEditingId] = useState(null);
  const [editingName, setEditingName] = useState("");
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    api
      .get("/api/products/categories/")
      .then((res) => {
        if (active) setCategories(res.data || []);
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

  const handleAddCategory = async (e) => {
    e.preventDefault();
    const trimmed = newCategory.trim();
    if (!trimmed) return;
    setError("");
    try {
      const response = await api.post("/api/products/categories/", { name: trimmed });
      setCategories((prev) => [response.data, ...prev]);
      setNewCategory("");
      toast?.success?.(`Category "${trimmed}" added.`);
    } catch (err) {
      setError(err.response?.data?.name?.[0] || "Failed to add category.");
    }
  };

  const startEdit = (category) => {
    setError("");
    setEditingId(category.id);
    setEditingName(category.name);
  };

  const cancelEdit = () => {
    setEditingId(null);
    setEditingName("");
  };

  const handleSaveEdit = async (e, id) => {
    e.preventDefault();
    const trimmed = editingName.trim();
    if (!trimmed) {
      setError("Category name cannot be empty.");
      return;
    }
    setError("");
    try {
      const response = await api.put(`/api/products/categories/${id}/`, { name: trimmed });
      setCategories((prev) => prev.map((c) => (c.id === id ? response.data : c)));
      cancelEdit();
      toast?.success?.("Category renamed.");
    } catch (err) {
      setError(err.response?.data?.name?.[0] || "Failed to rename category.");
    }
  };

  const handleConfirmDeleteCategory = async () => {
    if (!deleteTarget) return;
    setError("");
    setDeleting(true);
    try {
      await api.delete(`/api/products/categories/${deleteTarget.id}/`);
      setCategories((prev) => prev.filter((c) => c.id !== deleteTarget.id));
      toast?.success?.(`Category "${deleteTarget.name}" removed.`);
      setDeleteTarget(null);
    } catch (err) {
      const msg =
        err.response?.data?.detail ||
        "Cannot delete this category because items still reference it. Reassign those items first.";
      setError(msg);
      toast?.error?.(msg);
      setDeleteTarget(null);
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="category-manager">
      <div className="mb-4">
        <h2 className="text-xl font-semibold">Categories</h2>
        <p className="text-sm text-gray-500">
          Add, rename, or remove categories used directly when adding items (e.g. Western, Umbrella).
        </p>
      </div>
      {error && <div className="kn-alert kn-alert--error">{error}</div>}

      <form onSubmit={handleAddCategory} className="flex gap-2 mb-6 flex-wrap">
        <input
          type="text"
          placeholder="New Category Name (e.g. Western)"
          value={newCategory}
          onChange={(e) => setNewCategory(e.target.value)}
          style={{ flex: 1, minWidth: "200px" }}
        />
        <button type="submit" className="btn btn-gold whitespace-nowrap">
          <Plus size={18} />
          <span>Add Category</span>
        </button>
      </form>

      <div className="space-y-2">
        {categories.map((category) => (
          <div
            key={category.id}
            className="flex items-center justify-between gap-2 p-3 border rounded bg-white"
          >
            {editingId === category.id ? (
              <form
                onSubmit={(e) => handleSaveEdit(e, category.id)}
                className="flex items-center gap-2 flex-1"
              >
                <input
                  type="text"
                  value={editingName}
                  onChange={(e) => setEditingName(e.target.value)}
                  autoFocus
                />
                <button type="submit" className="btn btn-primary btn-sm" title="Save">
                  <Check size={15} />
                </button>
                <button
                  type="button"
                  onClick={cancelEdit}
                  className="btn btn-secondary btn-sm"
                  title="Cancel"
                >
                  <X size={15} />
                </button>
              </form>
            ) : (
              <>
                <div className="flex items-center gap-2 min-w-0">
                  <Folder size={18} style={{ color: "#b45309" }} />
                  <span className="font-medium">{category.name}</span>
                </div>
                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => startEdit(category)}
                    className="btn-icon"
                    title="Rename category"
                    aria-label={`Rename ${category.name}`}
                  >
                    <Edit2 size={15} />
                  </button>
                  <button
                    type="button"
                    onClick={() => setDeleteTarget(category)}
                    className="btn-icon btn-icon-danger"
                    title="Delete category"
                    aria-label={`Delete ${category.name}`}
                  >
                    <Trash2 size={15} />
                  </button>
                </div>
              </>
            )}
          </div>
        ))}

        {loading && <LoadingSkeleton variant="lines" count={3} />}
        {!loading && categories.length === 0 && (
          <EmptyState
            icon={Folder}
            title="No categories yet"
            description="Create a category above to organize products and speed up POS filtering."
          />
        )}
      </div>

      <ConfirmDialog
        isOpen={Boolean(deleteTarget)}
        onClose={() => !deleting && setDeleteTarget(null)}
        onConfirm={handleConfirmDeleteCategory}
        title="Delete Category"
        message={`Delete category "${deleteTarget?.name || ""}"? Categories containing items cannot be deleted.`}
        confirmLabel={deleting ? "Deleting..." : "Delete"}
        variant="danger"
        loading={deleting}
      />
    </div>
  );
};

export default CategoryManagement;
