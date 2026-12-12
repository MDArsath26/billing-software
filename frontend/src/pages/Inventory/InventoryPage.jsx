import React, { useCallback, useEffect, useState } from "react";
import { ArrowDownUp, Boxes, History, Plus } from "lucide-react";
import {
  Button,
  EmptyState,
  LoadingSkeleton,
  Modal,
  SearchInput,
  StatusBadge,
  useToast,
} from "../../components/ui";
import { useAuth } from "../../context/AuthContext";
import api from "../../services/api";

const InventoryPage = () => {
  const { hasPermission } = useAuth();
  const toast = useToast();
  const canAdjust = hasPermission("inventory.adjust");

  const [tab, setTab] = useState("balances"); // balances | movements
  const [balances, setBalances] = useState([]);
  const [movements, setMovements] = useState([]);
  const [search, setSearch] = useState("");
  const [lowStockOnly, setLowStockOnly] = useState(false);
  const [movementSearch, setMovementSearch] = useState("");
  const [movementTypeFilter, setMovementTypeFilter] = useState("ALL");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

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
      toast?.success?.("Stock adjusted and recorded in ledger.");
      await loadData();
    } catch (err) {
      const msg = err?.response?.data?.detail || "Stock adjustment failed.";
      setError(msg);
      toast?.error?.(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const filteredMovements = movements.filter((m) => {
    if (movementTypeFilter !== "ALL" && m.movement_type !== movementTypeFilter) {
      return false;
    }
    const q = movementSearch.trim().toLowerCase();
    if (!q) return true;
    return (
      (m.product_name && m.product_name.toLowerCase().includes(q)) ||
      (m.sku && m.sku.toLowerCase().includes(q)) ||
      (m.reason && m.reason.toLowerCase().includes(q))
    );
  });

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

      {tab === "balances" && (
        <>
          <div className="flex justify-between items-center flex-wrap gap-3 mb-4">
            <SearchInput
              placeholder="Search SKU or product name..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />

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
              <div className="p-4">
                <LoadingSkeleton variant="table" rows={6} />
              </div>
            ) : balances.length === 0 ? (
              <div className="p-6">
                <EmptyState
                  icon={Boxes}
                  title="No stock items found"
                  description="Try clearing your search or low-stock filter."
                />
              </div>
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
                    {balances.map((item) => (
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
                          <StatusBadge variant={item.is_low_stock ? "danger" : "neutral"}>
                            <span className="tabular-nums">{item.stock_qty} units</span>
                          </StatusBadge>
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
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}

      {tab === "movements" && (
        <>
          <div className="flex justify-between items-center flex-wrap gap-3 mb-4">
            <SearchInput
              placeholder="Search ledger by item, SKU, or reason..."
              value={movementSearch}
              onChange={(e) => setMovementSearch(e.target.value)}
            />
            <select
              value={movementTypeFilter}
              onChange={(e) => setMovementTypeFilter(e.target.value)}
              className="kn-filter-select"
              aria-label="Filter by movement type"
            >
              <option value="ALL">All Movements</option>
              <option value="PURCHASE">Purchase</option>
              <option value="SALE">Sale</option>
              <option value="RETURN">Return</option>
              <option value="ADJUSTMENT">Adjustment</option>
              <option value="CORRECTION">Correction</option>
            </select>
          </div>

          <div className="card">
            {loading ? (
              <div className="p-4">
                <LoadingSkeleton variant="table" rows={6} />
              </div>
            ) : filteredMovements.length === 0 ? (
              <div className="p-6">
                <EmptyState
                  icon={History}
                  title="No stock movements found"
                  description="Stock adjustments, sales, and returns appear here automatically."
                />
              </div>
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
                    {filteredMovements.map((m) => (
                      <tr key={m.id}>
                        <td className="text-xs text-gray-500">
                          {m.created_at ? new Date(m.created_at).toLocaleString() : "-"}
                        </td>
                        <td>
                          <StatusBadge variant="info">{m.movement_type}</StatusBadge>
                        </td>
                        <td>
                          <div className="font-medium">{m.product_name}</div>
                          <div className="text-xs text-gray-500">{m.sku}</div>
                        </td>
                        <td
                          className={`font-bold tabular-nums ${
                            m.quantity_delta >= 0 ? "text-amber-700" : "text-red-500"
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
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}

      <Modal
        isOpen={Boolean(adjustItem)}
        onClose={() => !submitting && setAdjustItem(null)}
        title={`Adjust Stock: ${adjustItem?.name || ""}`}
        size="md"
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setAdjustItem(null)} disabled={submitting}>
              Cancel
            </Button>
            <Button type="submit" form="kn-inv-adjust-form" variant="gold" loading={submitting}>
              <Plus size={15} />
              <span>{submitting ? "Updating..." : "Record Adjustment"}</span>
            </Button>
          </div>
        }
      >
        {adjustItem && (
          <form id="kn-inv-adjust-form" onSubmit={handleAdjustSubmit} className="flex flex-col gap-3">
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
              <div className="flex flex-wrap gap-2 mb-2">
                {[1, 5, 10, -1].map((chip) => (
                  <button
                    key={chip}
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() =>
                      setAdjustForm((prev) => ({ ...prev, quantity_delta: chip }))
                    }
                  >
                    {chip > 0 ? `+${chip}` : chip}
                  </button>
                ))}
              </div>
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
          </form>
        )}
      </Modal>
    </div>
  );
};

export default InventoryPage;
