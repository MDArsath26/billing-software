import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, LifeBuoy, X } from "lucide-react";
import adminApi from "../../services/adminApi";

const SupportTickets = () => {
  const [tickets, setTickets] = useState([]);
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(null);
  const [form, setForm] = useState({ status: "IN_PROGRESS", resolution_note: "" });

  const loadTickets = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await adminApi.get("/api/admin/support-tickets/", {
        params: statusFilter !== "ALL" ? { status: statusFilter } : {},
      });
      setTickets(res.data?.results || []);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to load support tickets.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    loadTickets();
  }, [loadTickets]);

  const handleResolve = async (e) => {
    e.preventDefault();
    if (!selected) return;
    try {
      await adminApi.put(`/api/admin/support-tickets/${selected.id}/`, form);
      setSelected(null);
      await loadTickets();
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to update support ticket.");
    }
  };

  return (
    <div>
      <div className="sa-page-header">
        <div>
          <h1 className="sa-page-title">Support &amp; Account Requests</h1>
          <p className="sa-page-subtitle">
            Review and resolve shop owner support tickets, data export requests, and deletion workflows
          </p>
        </div>

        <select
          className="sa-filter-select"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          <option value="ALL">All Statuses</option>
          <option value="OPEN">Open</option>
          <option value="IN_PROGRESS">In Progress</option>
          <option value="RESOLVED">Resolved</option>
          <option value="CANCELLED">Cancelled</option>
        </select>
      </div>

      {error && <div className="sa-alert sa-alert-error">{error}</div>}

      <div className="sa-card">
        {loading ? (
          <div className="sa-loading">Loading support queue...</div>
        ) : tickets.length === 0 ? (
          <div className="sa-loading">
            <LifeBuoy size={30} style={{ opacity: 0.5, marginBottom: "0.5rem" }} />
            <div>No support tickets in queue.</div>
          </div>
        ) : (
          <div className="sa-table-wrap">
            <table className="sa-table">
              <thead>
                <tr>
                  <th>Shop</th>
                  <th>Type</th>
                  <th>Subject &amp; Details</th>
                  <th>Status</th>
                  <th>Submitted</th>
                  <th style={{ textAlign: "right" }}>Action</th>
                </tr>
              </thead>
              <tbody>
                {tickets.map((t) => (
                  <tr key={t.id}>
                    <td>
                      <div style={{ fontWeight: 600 }}>{t.store_name}</div>
                      <div style={{ fontSize: "0.75rem", color: "#94a3b8" }}>{t.requester_email}</div>
                    </td>
                    <td>
                      <span className="sa-badge sa-badge-neutral">{t.request_type}</span>
                    </td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{t.subject}</div>
                      <div style={{ fontSize: "0.78rem", color: "#94a3b8" }}>{t.message}</div>
                    </td>
                    <td>
                      <span
                        className={`sa-badge ${
                          t.status === "RESOLVED"
                            ? "sa-badge-active"
                            : t.status === "OPEN"
                            ? "sa-badge-trial"
                            : "sa-badge-neutral"
                        }`}
                      >
                        {t.status}
                      </span>
                    </td>
                    <td style={{ fontSize: "0.8rem", color: "#94a3b8" }}>
                      {t.created_at ? new Date(t.created_at).toLocaleDateString() : "-"}
                    </td>
                    <td style={{ textAlign: "right" }}>
                      <button
                        type="button"
                        className="sa-btn sa-btn-secondary sa-btn-sm"
                        onClick={() => {
                          setSelected(t);
                          setForm({
                            status: t.status === "OPEN" ? "RESOLVED" : t.status,
                            resolution_note: t.resolution_note || "",
                          });
                        }}
                      >
                        <CheckCircle2 size={14} />
                        <span>Update</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {selected && (
        <div className="sa-modal-backdrop" onClick={() => setSelected(null)}>
          <div className="sa-modal" onClick={(e) => e.stopPropagation()}>
            <div className="sa-modal-header">
              <h2 style={{ fontSize: "1.05rem", fontWeight: 700 }}>
                Update Ticket — {selected.store_name}
              </h2>
              <button
                type="button"
                className="sa-btn sa-btn-secondary sa-btn-sm"
                onClick={() => setSelected(null)}
              >
                <X size={16} />
              </button>
            </div>
            <form onSubmit={handleResolve}>
              <div className="sa-form-group">
                <label>Status</label>
                <select
                  value={form.status}
                  onChange={(e) => setForm({ ...form, status: e.target.value })}
                >
                  <option value="OPEN">OPEN</option>
                  <option value="IN_PROGRESS">IN_PROGRESS</option>
                  <option value="RESOLVED">RESOLVED</option>
                  <option value="CANCELLED">CANCELLED</option>
                </select>
              </div>
              <div className="sa-form-group">
                <label>Resolution Note</label>
                <textarea
                  rows={3}
                  value={form.resolution_note}
                  onChange={(e) => setForm({ ...form, resolution_note: e.target.value })}
                />
              </div>
              <div className="sa-modal-footer">
                <button
                  type="button"
                  className="sa-btn sa-btn-secondary"
                  onClick={() => setSelected(null)}
                >
                  Cancel
                </button>
                <button type="submit" className="sa-btn sa-btn-primary">
                  Save Update
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default SupportTickets;
