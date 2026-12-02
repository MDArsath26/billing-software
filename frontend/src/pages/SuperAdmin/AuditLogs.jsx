import React, { useCallback, useEffect, useState } from "react";
import { Download, FileClock, Search, X } from "lucide-react";
import adminApi from "../../services/adminApi";

const AuditLogs = () => {
  const [logs, setLogs] = useState([]);
  const [availableActions, setAvailableActions] = useState([]);
  const [pagination, setPagination] = useState({ page: 1, total_pages: 1, total: 0 });
  const [actionFilter, setActionFilter] = useState("");
  const [actorFilter, setActorFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState("");
  const [selectedLog, setSelectedLog] = useState(null);

  const fetchLogs = useCallback(
    async (page = 1) => {
      setLoading(true);
      setError("");
      try {
        const res = await adminApi.get("/api/admin/audit-logs/", {
          params: {
            action: actionFilter,
            actor: actorFilter,
            date_from: dateFrom,
            date_to: dateTo,
            page,
            page_size: 20,
          },
        });
        setLogs(res.data.results || []);
        setPagination(res.data.pagination || { page: 1, total_pages: 1, total: 0 });
        if (res.data.available_actions) {
          setAvailableActions(res.data.available_actions);
        }
      } catch (err) {
        setError(err.response?.data?.detail || "Failed to load audit logs.");
      } finally {
        setLoading(false);
      }
    },
    [actionFilter, actorFilter, dateFrom, dateTo]
  );

  useEffect(() => {
    const timer = setTimeout(() => {
      fetchLogs(1);
    }, 200);
    return () => clearTimeout(timer);
  }, [fetchLogs]);

  const handleExportCsv = async () => {
    setExporting(true);
    try {
      const res = await adminApi.get("/api/admin/audit-logs/export/", {
        params: {
          action: actionFilter,
          actor: actorFilter,
          date_from: dateFrom,
          date_to: dateTo,
        },
        responseType: "blob",
      });
      const blob = new Blob([res.data], { type: "text/csv;charset=utf-8;" });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `platform_audit_logs_${new Date().toISOString().slice(0, 10)}.csv`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch {
      setError("Failed to export audit logs CSV.");
    } finally {
      setExporting(false);
    }
  };

  return (
    <div>
      <div className="sa-page-header">
        <div>
          <h1 className="sa-page-title">Platform Audit Trail</h1>
          <p className="sa-page-subtitle">
            Immutable compliance log of all Super Admin actions across tenants, plans, and settings
          </p>
        </div>

        <button
          type="button"
          className="sa-btn sa-btn-secondary"
          onClick={handleExportCsv}
          disabled={exporting}
        >
          <Download size={16} />
          <span>{exporting ? "Exporting..." : "Export CSV"}</span>
        </button>
      </div>

      {error && <div className="sa-alert sa-alert-error">{error}</div>}

      <div className="sa-card">
        <div className="sa-filters">
          <div className="sa-search-box">
            <Search size={16} />
            <input
              type="text"
              placeholder="Filter by actor email..."
              value={actorFilter}
              onChange={(e) => setActorFilter(e.target.value)}
            />
          </div>

          <select
            className="sa-filter-select"
            value={actionFilter}
            onChange={(e) => setActionFilter(e.target.value)}
          >
            <option value="">All Actions</option>
            {availableActions.map((act) => (
              <option key={act} value={act}>
                {act}
              </option>
            ))}
          </select>

          <input
            type="date"
            className="sa-filter-select"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            title="From date"
          />
          <input
            type="date"
            className="sa-filter-select"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            title="To date"
          />
        </div>

        {loading ? (
          <div className="sa-loading">Loading audit trail...</div>
        ) : logs.length === 0 ? (
          <div className="sa-loading">
            <FileClock size={32} style={{ marginBottom: "0.5rem", opacity: 0.5 }} />
            <div>No audit records match the selected filters.</div>
          </div>
        ) : (
          <>
            <div className="sa-table-wrap">
              <table className="sa-table">
                <thead>
                  <tr>
                    <th>Timestamp</th>
                    <th>Actor</th>
                    <th>Action</th>
                    <th>Entity</th>
                    <th>Details / Reason</th>
                  </tr>
                </thead>
                <tbody>
                  {logs.map((entry) => (
                    <tr
                      key={entry.id}
                      className="clickable"
                      onClick={() => setSelectedLog(entry)}
                    >
                      <td style={{ color: "#94a3b8", fontSize: "0.8rem", whiteSpace: "nowrap" }}>
                        {entry.created_at
                          ? new Date(entry.created_at).toLocaleString()
                          : "-"}
                      </td>
                      <td>
                        <div style={{ fontWeight: 500 }}>{entry.actor_email}</div>
                        <div style={{ fontSize: "0.73rem", color: "#64748b" }}>
                          {entry.ip_address || "internal"}
                        </div>
                      </td>
                      <td>
                        <span className="sa-badge sa-badge-trial">{entry.action}</span>
                      </td>
                      <td>
                        <span>{entry.entity_type}</span>
                        {entry.entity_id && (
                          <div style={{ fontSize: "0.74rem", color: "#94a3b8" }}>
                            {entry.entity_id}
                          </div>
                        )}
                      </td>
                      <td style={{ color: "#cbd5e1", fontSize: "0.82rem" }}>
                        {entry.reason ||
                          entry.after_state?.name ||
                          entry.after_state?.plan_name ||
                          entry.after_state?.status ||
                          "Click to inspect diff"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="sa-pagination">
              <span>
                Page {pagination.page} of {pagination.total_pages} ({pagination.total} events)
              </span>
              <div style={{ display: "flex", gap: "0.5rem" }}>
                <button
                  type="button"
                  className="sa-btn sa-btn-secondary sa-btn-sm"
                  disabled={pagination.page <= 1}
                  onClick={() => fetchLogs(pagination.page - 1)}
                >
                  Previous
                </button>
                <button
                  type="button"
                  className="sa-btn sa-btn-secondary sa-btn-sm"
                  disabled={pagination.page >= pagination.total_pages}
                  onClick={() => fetchLogs(pagination.page + 1)}
                >
                  Next
                </button>
              </div>
            </div>
          </>
        )}
      </div>

      {/* Slide-Over State Diff Inspector Drawer */}
      {selectedLog && (
        <div
          className="sa-drawer-backdrop"
          onClick={() => setSelectedLog(null)}
        >
          <div className="sa-drawer" onClick={(e) => e.stopPropagation()}>
            <div className="sa-modal-header">
              <div>
                <h2 style={{ fontSize: "1.05rem", fontWeight: 700 }}>
                  Audit Event Inspector
                </h2>
                <span className="sa-badge sa-badge-trial" style={{ marginTop: "0.35rem" }}>
                  {selectedLog.action}
                </span>
              </div>
              <button
                type="button"
                className="sa-btn sa-btn-secondary sa-btn-sm"
                onClick={() => setSelectedLog(null)}
              >
                <X size={16} />
              </button>
            </div>

            <div
              style={{
                display: "flex",
                flexDirection: "column",
                gap: "0.5rem",
                fontSize: "0.84rem",
                marginBottom: "1.25rem",
              }}
            >
              <div>
                <strong>Timestamp:</strong>{" "}
                {selectedLog.created_at
                  ? new Date(selectedLog.created_at).toLocaleString()
                  : "-"}
              </div>
              <div>
                <strong>Actor:</strong> {selectedLog.actor_email} ({selectedLog.actor_role})
              </div>
              <div>
                <strong>Entity:</strong> {selectedLog.entity_type} ·{" "}
                <code>{selectedLog.entity_id || "-"}</code>
              </div>
              <div>
                <strong>IP Address:</strong> {selectedLog.ip_address || "-"}
              </div>
              {selectedLog.reason && (
                <div>
                  <strong>Reason:</strong> {selectedLog.reason}
                </div>
              )}
            </div>

            <div className="sa-form-group">
              <label>Before State</label>
              <pre className="sa-json-pre">
                {JSON.stringify(selectedLog.before_state || {}, null, 2)}
              </pre>
            </div>

            <div className="sa-form-group">
              <label>After State</label>
              <pre className="sa-json-pre">
                {JSON.stringify(selectedLog.after_state || {}, null, 2)}
              </pre>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default AuditLogs;
