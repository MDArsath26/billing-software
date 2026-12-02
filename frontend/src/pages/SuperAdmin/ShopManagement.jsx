import React, { useCallback, useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  CheckCircle2,
  Copy,
  Eye,
  Plus,
  Search,
  Store as StoreIcon,
  X,
} from "lucide-react";
import adminApi from "../../services/adminApi";

const slugify = (val) =>
  val
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9\s-]/g, "")
    .replace(/\s+/g, "-")
    .replace(/-+/g, "-");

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

const INITIAL_FORM = {
  name: "",
  slug: "",
  owner_name: "",
  owner_email: "",
  owner_phone: "",
  city: "",
  plan_id: "",
  initial_password: "",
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

  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState(INITIAL_FORM);
  const [slugTouched, setSlugTouched] = useState(false);
  const [slugStatus, setSlugStatus] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");
  const [provisionResult, setProvisionResult] = useState(null);

  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  useEffect(() => {
    if (searchParams.get("create") === "1") {
      setCreateOpen(true);
      searchParams.delete("create");
      setSearchParams(searchParams, { replace: true });
    }
  }, [searchParams, setSearchParams]);

  const fetchPlans = useCallback(async () => {
    try {
      const res = await adminApi.get("/api/admin/plans/?include_archived=false");
      setPlans(res.data);
      if (res.data.length > 0) {
        setForm((prev) => ({ ...prev, plan_id: prev.plan_id || res.data[0].id }));
      }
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

  useEffect(() => {
    if (!createOpen || !form.slug) {
      setSlugStatus(null);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const res = await adminApi.get("/api/admin/shops/check-slug/", {
          params: { slug: form.slug },
        });
        setSlugStatus(res.data);
      } catch {
        setSlugStatus(null);
      }
    }, 300);
    return () => clearTimeout(timer);
  }, [createOpen, form.slug]);

  const handleNameChange = (val) => {
    setForm((prev) => ({
      ...prev,
      name: val,
      slug: slugTouched ? prev.slug : slugify(val),
    }));
  };

  const openCreateModal = () => {
    setForm({
      ...INITIAL_FORM,
      plan_id: plans[0]?.id || "",
    });
    setSlugTouched(false);
    setSlugStatus(null);
    setFormError("");
    setCreateOpen(true);
  };

  const handleProvision = async (e) => {
    e.preventDefault();
    setFormError("");
    setSubmitting(true);
    try {
      const res = await adminApi.post("/api/admin/shops/", form);
      setCreateOpen(false);
      setProvisionResult(res.data);
      await fetchShops(1);
    } catch (err) {
      const data = err.response?.data;
      if (data?.detail) {
        setFormError(data.detail);
      } else if (data && typeof data === "object") {
        const firstMsg = Object.entries(data)
          .map(([k, v]) => `${k}: ${Array.isArray(v) ? v[0] : v}`)
          .join(" | ");
        setFormError(firstMsg || "Failed to provision shop.");
      } else {
        setFormError("Failed to provision shop.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div>
      <div className="sa-page-header">
        <div>
          <h1 className="sa-page-title">Shop Provisioning & Tenants</h1>
          <p className="sa-page-subtitle">
            Onboard retail stores, inspect tenant usage, and control store lifecycles
          </p>
        </div>

        <button
          type="button"
          className="sa-btn sa-btn-primary"
          onClick={openCreateModal}
        >
          <Plus size={16} />
          <span>Create New Shop</span>
        </button>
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
                    <th>Shop Name & Slug</th>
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
                        <div style={{ fontSize: "0.76rem", color: "#94a3b8" }}>
                          {shop.owner_phone || "-"}
                        </div>
                      </td>
                      <td>
                        <span className="sa-badge sa-badge-neutral">
                          {shop.plan_name}
                        </span>
                      </td>
                      <td>
                        <span className={statusBadgeClass(shop.status)}>
                          {shop.status}
                        </span>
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

      {/* Provision New Shop Modal */}
      {createOpen && (
        <div className="sa-modal-backdrop" onClick={() => setCreateOpen(false)}>
          <div className="sa-modal" onClick={(e) => e.stopPropagation()}>
            <div className="sa-modal-header">
              <h2 style={{ fontSize: "1.1rem", fontWeight: 700 }}>
                Provision New Shop
              </h2>
              <button
                type="button"
                className="sa-btn sa-btn-secondary sa-btn-sm"
                onClick={() => setCreateOpen(false)}
              >
                <X size={16} />
              </button>
            </div>

            {formError && <div className="sa-alert sa-alert-error">{formError}</div>}

            <form onSubmit={handleProvision}>
              <div className="sa-form-row">
                <div className="sa-form-group">
                  <label>Shop Name *</label>
                  <input
                    type="text"
                    value={form.name}
                    onChange={(e) => handleNameChange(e.target.value)}
                    placeholder="Arshad Menswear"
                    required
                  />
                </div>

                <div className="sa-form-group">
                  <label>Store Slug *</label>
                  <input
                    type="text"
                    value={form.slug}
                    onChange={(e) => {
                      setSlugTouched(true);
                      setForm({ ...form, slug: slugify(e.target.value) });
                    }}
                    placeholder="arshad-menswear"
                    required
                  />
                  {slugStatus && (
                    <span
                      style={{
                        fontSize: "0.73rem",
                        color:
                          slugStatus.valid && slugStatus.available
                            ? "#6ee7b7"
                            : "#fca5a5",
                      }}
                    >
                      {slugStatus.valid
                        ? slugStatus.available
                          ? "Slug is available"
                          : "Slug is already taken"
                        : slugStatus.detail}
                    </span>
                  )}
                </div>
              </div>

              <div className="sa-form-row">
                <div className="sa-form-group">
                  <label>Owner Full Name *</label>
                  <input
                    type="text"
                    value={form.owner_name}
                    onChange={(e) =>
                      setForm({ ...form, owner_name: e.target.value })
                    }
                    placeholder="Arshad"
                    required
                  />
                </div>

                <div className="sa-form-group">
                  <label>Owner Phone *</label>
                  <input
                    type="text"
                    value={form.owner_phone}
                    onChange={(e) =>
                      setForm({ ...form, owner_phone: e.target.value })
                    }
                    placeholder="9876543210"
                    required
                  />
                </div>
              </div>

              <div className="sa-form-row">
                <div className="sa-form-group">
                  <label>Owner Email *</label>
                  <input
                    type="email"
                    value={form.owner_email}
                    onChange={(e) =>
                      setForm({ ...form, owner_email: e.target.value })
                    }
                    placeholder="arshad@example.com"
                    required
                  />
                </div>

                <div className="sa-form-group">
                  <label>City</label>
                  <input
                    type="text"
                    value={form.city}
                    onChange={(e) => setForm({ ...form, city: e.target.value })}
                    placeholder="Pondicherry"
                  />
                </div>
              </div>

              <div className="sa-form-row">
                <div className="sa-form-group">
                  <label>Initial Plan *</label>
                  <select
                    value={form.plan_id}
                    onChange={(e) => setForm({ ...form, plan_id: e.target.value })}
                    required
                  >
                    <option value="">-- Select Plan --</option>
                    {plans.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} (₹{Number(p.price || 0).toLocaleString("en-IN")}/
                        {p.billing_interval?.toLowerCase()})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="sa-form-group">
                  <label>Temp Password (optional — auto-generates if blank)</label>
                  <input
                    type="text"
                    value={form.initial_password}
                    onChange={(e) =>
                      setForm({ ...form, initial_password: e.target.value })
                    }
                    placeholder="Auto-generate secure password"
                  />
                </div>
              </div>

              <div className="sa-modal-footer">
                <button
                  type="button"
                  className="sa-btn sa-btn-secondary"
                  onClick={() => setCreateOpen(false)}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="sa-btn sa-btn-primary"
                  disabled={submitting}
                >
                  {submitting ? "Provisioning..." : "Create & Activate"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Provisioning Credentials Summary Modal */}
      {provisionResult && (
        <div
          className="sa-modal-backdrop"
          onClick={() => setProvisionResult(null)}
        >
          <div className="sa-modal" onClick={(e) => e.stopPropagation()}>
            <div className="sa-modal-header">
              <h2
                style={{
                  fontSize: "1.1rem",
                  fontWeight: 700,
                  display: "flex",
                  alignItems: "center",
                  gap: "0.5rem",
                }}
              >
                <CheckCircle2 size={20} color="#10b981" />
                <span>Shop Provisioned Successfully</span>
              </h2>
              <button
                type="button"
                className="sa-btn sa-btn-secondary sa-btn-sm"
                onClick={() => setProvisionResult(null)}
              >
                <X size={16} />
              </button>
            </div>

            <div className="sa-alert sa-alert-success">
              <span>
                <strong>{provisionResult.shop?.name}</strong> is now active on the{" "}
                <strong>{provisionResult.shop?.plan_name}</strong> plan.
              </span>
            </div>

            <div
              style={{
                background: "#0b1120",
                border: "1px solid var(--sa-border)",
                borderRadius: "0.6rem",
                padding: "1rem",
                display: "flex",
                flexDirection: "column",
                gap: "0.5rem",
                fontSize: "0.86rem",
              }}
            >
              <div>
                <strong>Owner Username:</strong>{" "}
                <code>{provisionResult.credentials?.username}</code>
              </div>
              <div>
                <strong>Owner Email:</strong>{" "}
                <code>{provisionResult.credentials?.email}</code>
              </div>
              {provisionResult.credentials?.initial_password ? (
                <div>
                  <strong>Temporary Password:</strong>{" "}
                  <code>{provisionResult.credentials.initial_password}</code>
                </div>
              ) : (
                <div style={{ color: "#94a3b8" }}>
                  Linked to existing owner account (existing password preserved).
                </div>
              )}
            </div>

            <div className="sa-modal-footer">
              {provisionResult.credentials?.initial_password && (
                <button
                  type="button"
                  className="sa-btn sa-btn-secondary"
                  onClick={() => {
                    const text = `Shop: ${provisionResult.shop?.name}\nUsername: ${provisionResult.credentials?.username}\nPassword: ${provisionResult.credentials?.initial_password}`;
                    navigator.clipboard?.writeText(text);
                  }}
                >
                  <Copy size={14} />
                  <span>Copy Credentials</span>
                </button>
              )}
              <button
                type="button"
                className="sa-btn sa-btn-primary"
                onClick={() => {
                  const id = provisionResult.shop?.id;
                  setProvisionResult(null);
                  if (id) navigate(`/super-admin/shops/${id}`);
                }}
              >
                Open Shop Detail
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ShopManagement;
