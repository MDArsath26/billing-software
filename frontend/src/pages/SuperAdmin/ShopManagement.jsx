import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Eye,
  Search,
  Store as StoreIcon,
} from "lucide-react";
import adminApi from "../../services/adminApi";

const statusBadgeClass = (status) => {
  switch (status) {
    case "ACTIVE":
      return "sa-badge sa-badge-active";
    case "SUSPENDED":
    case "PENDING_DELETION":
    case "DELETED":
      return "sa-badge sa-badge-suspended";
    case "TRIAL":
      return "sa-badge sa-badge-trial";
    case "GRACE":
    case "EXPIRED":
      return "sa-badge sa-badge-expired";
    default:
      return "sa-badge sa-badge-neutral";
  }
};

const ShopManagement = () => {
  const [shops, setShops] = useState([]);
  const [plans, setPlans] = useState([]);
  const [pagination, setPagination] = useState({ page: 1, total_pages: 1, total: 0 });
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [planFilter, setPlanFilter] = useState("ALL");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const navigate = useNavigate();

  const fetchPlans = useCallback(async () => {
    try {
      const res = await adminApi.get("/api/admin/plans/?include_archived=false");
      setPlans(res.data);
    } catch {
      setPlans([]);
    }
  }, []);

  const fetchShops = useCallback(
    async (page = 1) => {
      setLoading(true);
      setError("");
      try {
        const res = await adminApi.get("/api/admin/shops/", {
          params: {
            search,
            status: statusFilter,
            plan: planFilter,
            page,
            page_size: 15,
          },
        });
        setShops(res.data.results || []);
        setPagination(res.data.pagination || { page: 1, total_pages: 1, total: 0 });
      } catch (err) {
        setError(err.response?.data?.detail || "Failed to load shops.");
      } finally {
        setLoading(false);
      }
    },
    [search, statusFilter, planFilter]
  );

  useEffect(() => {
    fetchPlans();
  }, [fetchPlans]);

  useEffect(() => {
    const timer = setTimeout(() => {
      fetchShops(1);
    }, 250);
    return () => clearTimeout(timer);
  }, [fetchShops]);

  return (
    <div>
      <div className="sa-page-header">
        <div>
          <h1 className="sa-page-title">Shop Directory &amp; Oversight</h1>
          <p className="sa-page-subtitle">
            Monitor self-registered retail stores, trial statuses, entitlements, and lifecycles
          </p>
        </div>
      </div>

      {error && <div className="sa-alert sa-alert-error">{error}</div>}

      <div className="sa-card">
        <div className="sa-filters">
          <div className="sa-search-box">
            <Search size={16} />
            <input
              type="text"
              placeholder="Search by shop name, slug, phone, or owner email..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>

          <select
            className="sa-filter-select"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="ALL">All Statuses</option>
            <option value="ACTIVE">Active</option>
            <option value="TRIAL">Trial</option>
            <option value="GRACE">Grace</option>
            <option value="SUSPENDED">Suspended</option>
            <option value="EXPIRED">Expired</option>
            <option value="PENDING_DELETION">Pending Deletion</option>
            <option value="DELETED">Deleted</option>
          </select>

          <select
            className="sa-filter-select"
            value={planFilter}
            onChange={(e) => setPlanFilter(e.target.value)}
          >
            <option value="ALL">All Plans</option>
            {plans.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>

        {loading ? (
          <div className="sa-loading">Loading shops...</div>
        ) : shops.length === 0 ? (
          <div className="sa-loading">
            <StoreIcon size={32} style={{ marginBottom: "0.5rem", opacity: 0.5 }} />
            <div>No shops match the current filters.</div>
          </div>
        ) : (
          <>
            <div className="sa-table-wrap">
              <table className="sa-table">
                <thead>
                  <tr>
                    <th>Shop Name &amp; Slug</th>
                    <th>Owner Contact</th>
                    <th>Plan</th>
                    <th>Status</th>
                    <th>Created</th>
                    <th style={{ textAlign: "right" }}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {shops.map((shop) => (
                    <tr
                      key={shop.id}
                      className="clickable"
                      onClick={() => navigate(`/super-admin/shops/${shop.id}`)}
                    >
                      <td>
                        <div style={{ fontWeight: 600 }}>{shop.name}</div>
                        <div style={{ fontSize: "0.76rem", color: "#94a3b8" }}>
                          /{shop.slug}
                        </div>
                      </td>
                      <td>
                        <div>{shop.owner_email || "-"}</div>
                        <div style={{ fontSize: "0.76rem", color: "#94a3b8", display: "flex", gap: "0.4rem", alignItems: "center", flexWrap: "wrap" }}>
                          <span>{shop.owner_phone || "-"}</span>
                          <span
                            className={`sa-badge ${
                              shop.owner_email_verified ? "sa-badge-active" : "sa-badge-suspended"
                            }`}
                          >
                            {shop.owner_email_verified ? "Verified" : "Unverified"}
                          </span>
                        </div>
                      </td>
                      <td>
                        <span className="sa-badge sa-badge-neutral">{shop.plan_name}</span>
                      </td>
                      <td>
                        <span className={statusBadgeClass(shop.status)}>{shop.status}</span>
                      </td>
                      <td style={{ color: "#94a3b8", fontSize: "0.8rem" }}>
                        {shop.created_at
                          ? new Date(shop.created_at).toLocaleDateString()
                          : "-"}
                      </td>
                      <td style={{ textAlign: "right" }}>
                        <button
                          type="button"
                          className="sa-btn sa-btn-secondary sa-btn-sm"
                          onClick={(e) => {
                            e.stopPropagation();
                            navigate(`/super-admin/shops/${shop.id}`);
                          }}
                        >
                          <Eye size={14} />
                          <span>Inspect</span>
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="sa-pagination">
              <span>
                Showing page {pagination.page} of {pagination.total_pages} ({pagination.total} total)
              </span>
              <div style={{ display: "flex", gap: "0.5rem" }}>
                <button
                  type="button"
                  className="sa-btn sa-btn-secondary sa-btn-sm"
                  disabled={pagination.page <= 1}
                  onClick={() => fetchShops(pagination.page - 1)}
                >
                  Previous
                </button>
                <button
                  type="button"
                  className="sa-btn sa-btn-secondary sa-btn-sm"
                  disabled={pagination.page >= pagination.total_pages}
                  onClick={() => fetchShops(pagination.page + 1)}
                >
                  Next
                </button>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
};

export default ShopManagement;
