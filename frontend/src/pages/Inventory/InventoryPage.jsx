import React, { useCallback, useEffect, useState } from "react";
import { ArrowDownUp, Boxes, History, Plus, Search, X } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import api from "../../services/api";

const InventoryPage = () => {
  const { hasPermission } = useAuth();
  const canAdjust = hasPermission("inventory.adjust");

  const [tab, setTab] = useState("balances"); // balances | movements
  const [balances, setBalances] = useState([]);
  const [movements, setMovements] = useState([]);
  const [search, setSearch] = useState("");
  const [lowStockOnly, setLowStockOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");

  const [adjustItem, setAdjustItem] = useState(null);
  const [adjustForm, setAdjustForm] = useState({
    movement_type: "PURCHASE",
    quantity_delta: 1,
    reason: "",
  });
  const [submitting, setSubmitting] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      if (tab === "balances") {
        const res = await api.get("/api/products/inventory/", {
          params: { search, low_stock: lowStockOnly ? "true" : "false" },
        });
        setBalances(res.data);
      } else {
        const res = await api.get("/api/products/inventory/movements/");
        setMovements(res.data);
      }
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to load inventory data.");
    } finally {
      setLoading(false);
    }
  }, [tab, search, lowStockOnly]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleAdjustSubmit = async (e) => {
    e.preventDefault();
    if (!adjustItem) return;
    setSubmitting(true);
    setError("");
    try {
      await api.post("/api/products/inventory/adjust/", {
        product_id: adjustItem.product_id,
        variant_id: adjustItem.variant_id,
        movement_type: adjustForm.movement_type,
        quantity_delta: Number(adjustForm.quantity_delta),
        reason: adjustForm.reason.trim(),
      });
      setAdjustItem(null);
      setToast("Stock adjusted and recorded in ledger.");
      window.setTimeout(() => setToast(""), 3500);
      await loadData();
    } catch (err) {
      setError(err?.response?.data?.detail || "Stock adjustment failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="page-container">
      <div className="page-header flex-wrap gap-3">
        <div>
          <h1>Inventory &amp; Stock Ledger</h1>
          <p className="text-sm text-gray-500">
            Atomic stock balances by product/variant and immutable movement audit trail
          </p>
        </div>

        <div className="flex gap-2">
          <button
            type="button"
            className={`btn ${tab === "balances" ? "btn-primary" : "btn-secondary"}`}
            onClick={() => setTab("balances")}
          >
            <Boxes size={16} />
            <span>Stock Balances</span>
          </button>
          <button
            type="button"
            className={`btn ${tab === "movements" ? "btn-primary" : "btn-secondary"}`}
            onClick={() => setTab("movements")}
          >
            <History size={16} />
            <span>Stock Ledger</span>
          </button>
        </div>
      </div>

      {error && <div className="kn-alert kn-alert--error">{error}</div>}
      {toast && <div className="kn-alert kn-alert--success">{toast}</div>}

      {tab === "balances" && (
        <>
          <div className="flex justify-between items-center flex-wrap gap-3">
            <div className="search-wrapper">
              <Search size={18} className="search-icon" />
              <input
                type="text"
                placeholder="Search SKU or product name..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>

            <label className="flex items-center gap-2 text-sm font-semibold cursor-pointer">
              <input
                type="checkbox"
                checked={lowStockOnly}
                onChange={(e) => setLowStockOnly(e.target.checked)}
              />
              <span>Show Low Stock Only</span>
            </label>
          </div>

          <div className="card">
            {loading ? (
              <div className="p-6 text-center text-gray-500">Loading stock balances...</div>
            ) : (
              <div className="table-responsive">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Item / Variant</th>
                      <th>SKU</th>
                      <th>Available Stock</th>
                      <th>Selling Price</th>
                      {canAdjust && <th>Adjust</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {balances.length > 0 ? (
                      balances.map((item) => (
                        <tr key={`${item.product_id}-${item.variant_id || "base"}`}>
                          <td>
                            <div className="font-medium">{item.name}</div>
                            {(item.size || item.colour) && (
                              <div className="text-xs text-gray-500">
                                {[item.size, item.colour].filter(Boolean).join(" • ")}
                              </div>
                            )}
                          </td>
                          <td className="tabular-nums">{item.sku}</td>
                          <td>
                            <span
                              className={`kn-pill ${
                                item.is_low_stock ? "kn-pill--danger" : "kn-pill--success"
                              } tabular-nums`}
                            >
                              {item.stock_qty} units
                            </span>
                          </td>
                          <td className="tabular-nums">₹{item.selling_price}</td>
                          {canAdjust && (
                            <td>
                              <button
                                type="button"
                                className="btn btn-secondary btn-sm"
                                onClick={() => {
                                  setAdjustItem(item);
                                  setAdjustForm({
                                    movement_type: "PURCHASE",
                                    quantity_delta: 1,
                                    reason: "",
                                  });
                                }}
                              >
                                <ArrowDownUp size={14} />
                                <span>Adjust</span>
                              </button>
                            </td>
                          )}
                        </tr>
                      ))
                    ) : (
                      <tr>
                        <td colSpan={canAdjust ? 5 : 4} className="text-center p-6 text-gray-500">
                          No stock items match your filter.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}

      {tab === "movements" && (
        <div className="card">
          {loading ? (
            <div className="p-6 text-center text-gray-500">Loading stock movements...</div>
          ) : (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Timestamp</th>
                    <th>Type</th>
                    <th>Product / SKU</th>
                    <th>Delta</th>
                    <th>Before → After</th>
                    <th>Actor &amp; Reason</th>
                  </tr>
                </thead>
                <tbody>
                  {movements.length > 0 ? (
                    movements.map((m) => (
                      <tr key={m.id}>
                        <td className="text-xs text-gray-500">
                          {m.created_at ? new Date(m.created_at).toLocaleString() : "-"}
                        </td>
                        <td>
                          <span className="kn-pill kn-pill--info">{m.movement_type}</span>
                        </td>
                        <td>
                          <div className="font-medium">{m.product_name}</div>
                          <div className="text-xs text-gray-500">{m.sku}</div>
                        </td>
                        <td
                          className={`font-bold tabular-nums ${
                            m.quantity_delta >= 0 ? "text-green-600" : "text-red-500"
                          }`}
                        >
                          {m.quantity_delta >= 0 ? `+${m.quantity_delta}` : m.quantity_delta}
                        </td>
                        <td className="tabular-nums">
                          {m.before_qty} → <strong>{m.after_qty}</strong>
                        </td>
                        <td>
                          <div className="text-sm">{m.reason || "-"}</div>
                          <div className="text-xs text-gray-500">{m.actor_email}</div>
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan={6} className="text-center p-6 text-gray-500">
                        No stock movements recorded yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {adjustItem && (
        <div className="kn-modal-backdrop" onClick={() => setAdjustItem(null)}>
          <div className="kn-modal" onClick={(e) => e.stopPropagation()}>
            <div className="kn-modal-header">
              <h2>Adjust Stock: {adjustItem.name}</h2>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setAdjustItem(null)}
              >
                <X size={16} />
              </button>
            </div>
            <form onSubmit={handleAdjustSubmit} className="flex flex-col gap-3">
              <div>
                <label className="text-sm font-semibold block mb-1">Movement Type</label>
                <select
                  value={adjustForm.movement_type}
                  onChange={(e) =>
                    setAdjustForm({ ...adjustForm, movement_type: e.target.value })
                  }
                >
                  <option value="PURCHASE">Purchase / Restock (+)</option>
                  <option value="ADJUSTMENT">Damage / Audit Adjustment (+/-)</option>
                  <option value="CORRECTION">Inventory Correction (+/-)</option>
                </select>
              </div>
              <div>
                <label className="text-sm font-semibold block mb-1">
                  Quantity Delta (Current: {adjustItem.stock_qty})
                </label>
                <input
                  type="number"
                  value={adjustForm.quantity_delta}
                  onChange={(e) =>
                    setAdjustForm({ ...adjustForm, quantity_delta: e.target.value })
                  }
                  required
                />
                <small className="text-xs text-gray-500">
                  Use positive numbers to add stock, negative numbers (e.g. -2) to deduct.
                </small>
              </div>
              <div>
                <label className="text-sm font-semibold block mb-1">Reason *</label>
                <input
                  type="text"
                  placeholder="e.g., Supplier invoice #442 restock or damaged piece"
                  value={adjustForm.reason}
                  onChange={(e) => setAdjustForm({ ...adjustForm, reason: e.target.value })}
                  required
                />
              </div>
              <div className="flex justify-end gap-2 mt-2">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setAdjustItem(null)}
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary" disabled={submitting}>
                  <Plus size={15} />
                  <span>{submitting ? "Updating..." : "Record Adjustment"}</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default InventoryPage;
