import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  Building2,
  CheckCircle2,
  Database,
  FileText,
  HardDrive,
  IndianRupee,
  Plus,
  RefreshCw,
  Server,
} from "lucide-react";
import adminApi from "../../services/adminApi";

const formatINR = (val) => {
  const num = Number(val || 0);
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number.isNaN(num) ? 0 : num);
};

const statusBadgeClass = (status) => {
  switch (status) {
    case "ACTIVE":
      return "sa-badge sa-badge-active";
    case "SUSPENDED":
      return "sa-badge sa-badge-suspended";
    case "TRIAL":
      return "sa-badge sa-badge-trial";
    case "EXPIRED":
      return "sa-badge sa-badge-expired";
    default:
      return "sa-badge sa-badge-neutral";
  }
};

const AdminDashboard = () => {
  const [stats, setStats] = useState(null);
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const navigate = useNavigate();

  const fetchData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [statsRes, healthRes] = await Promise.all([
        adminApi.get("/api/admin/dashboard/stats/"),
        adminApi.get("/api/admin/system/health/"),
      ]);
      setStats(statsRes.data);
      setHealth(healthRes.data);
    } catch (err) {
      setError(
        err.response?.data?.detail || "Failed to load platform dashboard metrics."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  if (loading && !stats) {
    return <div className="sa-loading">Loading platform analytics...</div>;
  }

  const totalShops = stats?.total_shops || 0;
  const planDist = stats?.plan_distribution || [];
  const recentShops = stats?.recent_shops || [];
  const atRiskShops = stats?.at_risk_shops || [];

  return (
    <div>
      <div className="sa-page-header">
        <div>
          <h1 className="sa-page-title">Platform Dashboard</h1>
          <p className="sa-page-subtitle">
            Cross-tenant retail SaaS overview, plan distribution, and system diagnostics
          </p>
        </div>

        <div style={{ display: "flex", gap: "0.75rem" }}>
          <button
            type="button"
            className="sa-btn sa-btn-secondary"
            onClick={fetchData}
            disabled={loading}
          >
            <RefreshCw size={16} />
            <span>Refresh</span>
          </button>
          <button
            type="button"
            className="sa-btn sa-btn-primary"
            onClick={() => navigate("/super-admin/shops?create=1")}
          >
            <Plus size={16} />
            <span>New Shop</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="sa-alert sa-alert-error">
          <AlertTriangle size={16} />
          <span>{error}</span>
        </div>
      )}

      {/* KPI Grid */}
      <div className="sa-kpi-grid">
        <div className="sa-kpi-card">
          <div className="sa-kpi-label">
            <span>Total Shops</span>
            <Building2 size={16} color="#818cf8" />
          </div>
          <div className="sa-kpi-value">{totalShops}</div>
          <div className="sa-kpi-meta">
            +{stats?.new_shops_this_month ?? 0} onboarded this month
          </div>
        </div>

        <div className="sa-kpi-card">
          <div className="sa-kpi-label">
            <span>Active Shops</span>
            <CheckCircle2 size={16} color="#10b981" />
          </div>
          <div className="sa-kpi-value">{stats?.active_shops ?? 0}</div>
          <div className="sa-kpi-meta">
            {stats?.suspended_shops ?? 0} Suspended · {stats?.expired_shops ?? 0} Expired
          </div>
        </div>

        <div className="sa-kpi-card">
          <div className="sa-kpi-label">
            <span>Invoices (All Tenants)</span>
            <FileText size={16} color="#22d3ee" />
          </div>
          <div className="sa-kpi-value">
            {(stats?.total_invoices_across_platform ?? 0).toLocaleString("en-IN")}
          </div>
          <div className="sa-kpi-meta">
            {(stats?.total_products_across_platform ?? 0).toLocaleString("en-IN")} active SKUs across platform
          </div>
        </div>

        <div className="sa-kpi-card">
          <div className="sa-kpi-label">
            <span>Platform GMV</span>
            <IndianRupee size={16} color="#f59e0b" />
          </div>
          <div className="sa-kpi-value">{formatINR(stats?.total_platform_gmv)}</div>
          <div className="sa-kpi-meta">Aggregate processed invoice volume</div>
        </div>
      </div>

      {/* Plan Distribution & Recently Onboarded */}
      <div className="sa-grid-2">
        <div className="sa-card">
          <div className="sa-card-header">
            <h2 className="sa-card-title">Plan Distribution</h2>
            <span className="sa-badge sa-badge-neutral">{totalShops} Total</span>
          </div>
          {planDist.length === 0 ? (
            <p style={{ color: "#94a3b8", fontSize: "0.85rem" }}>
              No shops provisioned yet.
            </p>
          ) : (
            planDist.map((item) => {
              const pct = totalShops > 0 ? Math.round((item.count / totalShops) * 100) : 0;
              return (
                <div className="sa-bar-row" key={item.plan_id || item.plan_name}>
                  <div className="sa-bar-header">
                    <span>{item.plan_name}</span>
                    <span style={{ color: "#94a3b8" }}>
                      {item.count} ({pct}%)
                    </span>
                  </div>
                  <div className="sa-bar-track">
                    <div className="sa-bar-fill" style={{ width: `${pct}%` }} />
                  </div>
                </div>
              );
            })
          )}
        </div>

        <div className="sa-card">
          <div className="sa-card-header">
            <h2 className="sa-card-title">Recently Onboarded Shops</h2>
            <button
              type="button"
              className="sa-btn sa-btn-secondary sa-btn-sm"
              onClick={() => navigate("/super-admin/shops")}
            >
              View All
            </button>
          </div>
          {recentShops.length === 0 ? (
            <p style={{ color: "#94a3b8", fontSize: "0.85rem" }}>
              No recent shop activity.
            </p>
          ) : (
            <div className="sa-table-wrap">
              <table className="sa-table">
                <thead>
                  <tr>
                    <th>Shop</th>
                    <th>Plan</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {recentShops.map((shop) => (
                    <tr
                      key={shop.id}
                      className="clickable"
                      onClick={() => navigate(`/super-admin/shops/${shop.id}`)}
                    >
                      <td>
                        <div style={{ fontWeight: 600 }}>{shop.name}</div>
                        <div style={{ fontSize: "0.76rem", color: "#94a3b8" }}>
                          {shop.owner_email || shop.slug}
                        </div>
                      </td>
                      <td>{shop.plan}</td>
                      <td>
                        <span className={statusBadgeClass(shop.status)}>
                          {shop.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      {/* At-Risk / Suspended Alert Box & System Health */}
      <div className="sa-grid-2">
        <div className="sa-card">
          <div className="sa-card-header">
            <h2 className="sa-card-title">
              <AlertTriangle size={16} color="#f59e0b" />
              <span>At-Risk & Suspended Shops</span>
            </h2>
            <span className="sa-badge sa-badge-suspended">
              {atRiskShops.length} Flagged
            </span>
          </div>
          {atRiskShops.length === 0 ? (
            <div className="sa-alert sa-alert-success" style={{ marginBottom: 0 }}>
              <CheckCircle2 size={16} />
              <span>All provisioned shops are currently healthy and active.</span>
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "0.65rem" }}>
              {atRiskShops.map((shop) => (
                <div
                  key={shop.id}
                  onClick={() => navigate(`/super-admin/shops/${shop.id}`)}
                  style={{
                    padding: "0.75rem",
                    borderRadius: "0.5rem",
                    background: "rgba(239, 68, 68, 0.07)",
                    border: "1px solid rgba(239, 68, 68, 0.25)",
                    cursor: "pointer",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: "0.75rem",
                  }}
                >
                  <div>
                    <div style={{ fontWeight: 600, fontSize: "0.88rem" }}>
                      {shop.name}
                    </div>
                    <div style={{ fontSize: "0.77rem", color: "#fca5a5" }}>
                      {shop.status_reason || "No reason recorded"}
                    </div>
                  </div>
                  <span className={statusBadgeClass(shop.status)}>
                    {shop.status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="sa-card">
          <div className="sa-card-header">
            <h2 className="sa-card-title">
              <Activity size={16} color="#10b981" />
              <span>System Health & Diagnostics</span>
            </h2>
            <span
              className={
                health?.status === "HEALTHY"
                  ? "sa-badge sa-badge-active"
                  : "sa-badge sa-badge-suspended"
              }
            >
              {health?.status || "UNKNOWN"}
            </span>
          </div>

          {health && (
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem" }}>
              <div className="sa-toggle-row">
                <span style={{ display: "flex", alignItems: "center", gap: "0.45rem" }}>
                  <Database size={15} color="#818cf8" />
                  MongoDB
                </span>
                <span style={{ fontSize: "0.78rem", color: "#6ee7b7" }}>
                  {health.components?.mongodb?.status} ({health.components?.mongodb?.latency_ms ?? "-"} ms)
                </span>
              </div>

              <div className="sa-toggle-row">
                <span style={{ display: "flex", alignItems: "center", gap: "0.45rem" }}>
                  <Database size={15} color="#22d3ee" />
                  SQLite Auth
                </span>
                <span style={{ fontSize: "0.78rem", color: "#6ee7b7" }}>
                  {health.components?.sqlite?.status} ({health.components?.sqlite?.latency_ms ?? "-"} ms)
                </span>
              </div>

              <div className="sa-toggle-row">
                <span style={{ display: "flex", alignItems: "center", gap: "0.45rem" }}>
                  <HardDrive size={15} color="#f59e0b" />
                  Disk Usage
                </span>
                <span style={{ fontSize: "0.78rem", color: "#cbd5e1" }}>
                  {health.components?.disk?.used_percent ?? "-"}% ({health.components?.disk?.free_gb ?? "-"} GB free)
                </span>
              </div>

              <div className="sa-toggle-row">
                <span style={{ display: "flex", alignItems: "center", gap: "0.45rem" }}>
                  <Server size={15} color="#10b981" />
                  Runtime
                </span>
                <span style={{ fontSize: "0.78rem", color: "#cbd5e1" }}>
                  Py {health.components?.worker?.python_version} · Django {health.components?.worker?.django_version}
                </span>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default AdminDashboard;
