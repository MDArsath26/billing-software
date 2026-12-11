import React, { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Check,
  CreditCard,
  Mail,
  MapPin,
  Phone,
  ShieldAlert,
  ShieldCheck,
  Sliders,
  User,
  X,
} from "lucide-react";
import adminApi from "../../services/adminApi";
import { FEATURE_DEFINITIONS } from "./planConstants";
import ShopPlanModal from "./components/ShopPlanModal";

const QuotaGauge = ({ label, used, limit }) => {
  const unlimited = limit === -1;
  const pct = !unlimited && limit > 0 ? Math.min(Math.round((used / limit) * 100), 100) : 0;
  const warn = !unlimited && limit > 0 && pct >= 85;

  return (
    <div className="sa-bar-row">
      <div className="sa-bar-header">
        <span style={{ fontWeight: 500 }}>{label}</span>
        <span style={{ color: warn ? "#fca5a5" : "#cbd5e1", fontWeight: 600 }}>
          {used} / {unlimited ? "Unlimited" : limit} used
        </span>
      </div>
      <div className="sa-bar-track">
        <div
          className={`sa-bar-fill ${warn ? "warn" : ""}`}
          style={{ width: unlimited ? "18%" : `${pct}%` }}
        />
      </div>
    </div>
  );
};

const ShopDetail = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const [shop, setShop] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [planModalOpen, setPlanModalOpen] = useState(false);

  const [statusModalOpen, setStatusModalOpen] = useState(false);
  const [targetStatus, setTargetStatus] = useState("SUSPENDED");
  const [statusReason, setStatusReason] = useState("");
  const [updatingStatus, setUpdatingStatus] = useState(false);
  const [statusError, setStatusError] = useState("");
  const [verifyModalOpen, setVerifyModalOpen] = useState(false);
  const [verifyReason, setVerifyReason] = useState("");
  const [verifyingOwner, setVerifyingOwner] = useState(false);
  const [verifyError, setVerifyError] = useState("");

  const fetchDetail = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await adminApi.get(`/api/admin/shops/${id}/`);
      setShop(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load shop detail.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    fetchDetail();
  }, [fetchDetail]);

  const openStatusModal = (nextStatus) => {
    setTargetStatus(nextStatus);
    setStatusReason("");
    setStatusError("");
    setStatusModalOpen(true);
  };

  const handleStatusUpdate = async (e) => {
    e.preventDefault();
    setStatusError("");
    setUpdatingStatus(true);
    try {
      await adminApi.put(`/api/admin/shops/${id}/status/`, {
        status: targetStatus,
        reason: statusReason,
      });
      setStatusModalOpen(false);
      await fetchDetail();
    } catch (err) {
      const data = err.response?.data;
      setStatusError(
        data?.reason?.[0] || data?.detail || "Failed to update shop status."
      );
    } finally {
      setUpdatingStatus(false);
    }
  };

  const handleVerifyOwner = async (e) => {
    e.preventDefault();
    setVerifyError("");
    setVerifyingOwner(true);
    try {
      await adminApi.post(`/api/admin/shops/${id}/verify-owner/`, {
        verified: true,
        reason: verifyReason,
      });
      setVerifyModalOpen(false);
      setVerifyReason("");
      await fetchDetail();
    } catch (err) {
      setVerifyError(
        err.response?.data?.detail || "Failed to verify shop owner."
      );
    } finally {
      setVerifyingOwner(false);
    }
  };

  if (loading && !shop) {
    return <div className="sa-loading">Loading shop diagnostics...</div>;
  }

  if (error && !shop) {
    return (
      <div>
        <button
          type="button"
          className="sa-btn sa-btn-secondary"
          onClick={() => navigate("/super-admin/shops")}
          style={{ marginBottom: "1rem" }}
        >
          <ArrowLeft size={16} />
          <span>Back to Shops</span>
        </button>
        <div className="sa-alert sa-alert-error">{error}</div>
      </div>
    );
  }

  const statusClass =
    shop.status === "ACTIVE"
      ? "sa-badge sa-badge-active"
      : shop.status === "TRIAL"
      ? "sa-badge sa-badge-trial"
      : shop.status === "GRACE" || shop.status === "EXPIRED"
      ? "sa-badge sa-badge-expired"
      : "sa-badge sa-badge-suspended";
  const isBlocked = ["SUSPENDED", "PENDING_DELETION", "DELETED"].includes(shop.status);
  const features = shop.effective_entitlements?.features || {};
  const usage = shop.usage || {};

  return (
    <div>
      <div className="sa-page-header">
        <div>
          <button
            type="button"
            className="sa-btn sa-btn-secondary sa-btn-sm"
            onClick={() => navigate("/super-admin/shops")}
            style={{ marginBottom: "0.75rem" }}
          >
            <ArrowLeft size={14} />
            <span>Back to Shops</span>
          </button>
          <div style={{ display: "flex", alignItems: "center", flexWrap: "wrap", gap: "0.75rem" }}>
            <h1 className="sa-page-title">{shop.name}</h1>
            <span className={statusClass}>{shop.status}</span>
          </div>
          <p className="sa-page-subtitle">
            Slug: <code>/{shop.slug}</code> · Currency: {shop.currency} · Timezone: {shop.time_zone}
          </p>
        </div>

        <div style={{ display: "flex", flexWrap: "wrap", gap: "0.75rem" }}>
          <button
            type="button"
            className="sa-btn sa-btn-secondary"
            onClick={() => setPlanModalOpen(true)}
          >
            <Sliders size={16} />
            <span>Change Plan & Overrides</span>
          </button>

          {isBlocked ? (
            <button
              type="button"
              className="sa-btn sa-btn-success"
              onClick={() => openStatusModal("ACTIVE")}
            >
              <ShieldCheck size={16} />
              <span>Reinstate Shop</span>
            </button>
          ) : (
            <button
              type="button"
              className="sa-btn sa-btn-danger"
              onClick={() => openStatusModal("SUSPENDED")}
            >
              <ShieldAlert size={16} />
              <span>Suspend Shop</span>
            </button>
          )}
        </div>
      </div>

      {isBlocked && (
        <div className="sa-alert sa-alert-error">
          <ShieldAlert size={18} style={{ flexShrink: 0 }} />
          <div>
            <strong>Shop Access Blocked ({shop.status}):</strong>{" "}
            {shop.status_reason || "Access restricted by platform administrator."}
          </div>
        </div>
      )}

      <div className="sa-grid-2">
        {/* Store Profile & Owner */}
        <div className="sa-card">
          <div className="sa-card-header">
            <h2 className="sa-card-title">Store Profile & Owner Contacts</h2>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem", fontSize: "0.86rem" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
              <User size={15} color="#818cf8" />
              <span>
                <strong>Owner:</strong> {shop.owner?.name || "-"}{" "}
                <span style={{ color: "#94a3b8" }}>({shop.owner?.username || "-"})</span>
              </span>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
              <Mail size={15} color="#818cf8" />
              <span>
                <strong>Email:</strong> {shop.owner?.email || shop.profile?.email || "-"}{" "}
                <span
                  className={`sa-badge ${
                    shop.owner?.email_verified ? "sa-badge-active" : "sa-badge-suspended"
                  }`}
                  style={{ marginLeft: "0.4rem" }}
                >
                  {shop.owner?.email_verified ? "Email Verified" : "Unverified Email"}
                </span>
                {!shop.owner?.email_verified && (
                  <button
                    type="button"
                    className="sa-btn sa-btn-success sa-btn-sm"
                    style={{ marginLeft: "0.5rem" }}
                    onClick={() => {
                      setVerifyReason("");
                      setVerifyError("");
                      setVerifyModalOpen(true);
                    }}
                  >
                    <ShieldCheck size={13} />
                    <span>Verify Owner</span>
                  </button>
                )}
              </span>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
              <Phone size={15} color="#818cf8" />
              <span>
                <strong>Phone:</strong> {shop.owner?.phone || shop.profile?.phone || "-"}
              </span>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
              <MapPin size={15} color="#818cf8" />
              <span>
                <strong>Location:</strong>{" "}
                {[shop.profile?.city, shop.profile?.state, shop.profile?.pincode]
                  .filter(Boolean)
                  .join(", ") || "Not specified"}
              </span>
            </div>
            <div style={{ paddingTop: "0.5rem", borderTop: "1px solid var(--sa-border-soft)", color: "#94a3b8", fontSize: "0.8rem" }}>
              Legal Name: {shop.profile?.legal_name || shop.name} · GSTIN:{" "}
              {shop.profile?.gstin || "Unregistered"}
            </div>
          </div>
        </div>

        {/* Plan Utilization Gauges */}
        <div className="sa-card">
          <div className="sa-card-header">
            <h2 className="sa-card-title">
              <CreditCard size={16} color="#D5A642" />
              <span>Plan Utilization & Quotas</span>
            </h2>
            <span className="sa-badge sa-badge-trial">
              {shop.plan?.name || "Unassigned"}
            </span>
          </div>

          <QuotaGauge
            label="Active Products"
            used={usage.products?.used ?? 0}
            limit={usage.products?.limit ?? -1}
          />
          <QuotaGauge
            label="Staff Accounts"
            used={usage.staff?.used ?? 0}
            limit={usage.staff?.limit ?? -1}
          />
          <QuotaGauge
            label="Invoices (Current Month)"
            used={usage.monthly_invoices?.used ?? 0}
            limit={usage.monthly_invoices?.limit ?? -1}
          />

          <div style={{ fontSize: "0.78rem", color: "#94a3b8", marginTop: "0.5rem" }}>
            Customers in store: <strong>{usage.customers_count ?? 0}</strong> · Plan expires:{" "}
            <strong>
              {shop.plan_expires_at
                ? new Date(shop.plan_expires_at).toLocaleDateString()
                : "No expiry"}
            </strong>
          </div>
        </div>
      </div>

      {/* Effective Feature Matrix */}
      <div className="sa-card">
        <div className="sa-card-header">
          <h2 className="sa-card-title">Effective Feature Entitlements</h2>
          <button
            type="button"
            className="sa-btn sa-btn-secondary sa-btn-sm"
            onClick={() => setPlanModalOpen(true)}
          >
            Configure Overrides
          </button>
        </div>

        <div className="sa-grid-3">
          {FEATURE_DEFINITIONS.map((feat) => {
            const enabled = Boolean(features[feat.key]);
            const isOverridden = feat.key in (shop.overrides?.features || {});
            return (
              <div className="sa-toggle-row" key={feat.key}>
                <span style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                  {enabled ? (
                    <Check size={15} color="#10b981" />
                  ) : (
                    <X size={15} color="#64748b" />
                  )}
                  <span>{feat.label}</span>
                </span>
                {isOverridden && (
                  <span className="sa-badge sa-badge-trial">Override</span>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Suspend / Reinstate Modal */}
      {statusModalOpen && (
        <div
          className="sa-modal-backdrop"
          onClick={() => setStatusModalOpen(false)}
        >
          <div className="sa-modal" onClick={(e) => e.stopPropagation()}>
            <div className="sa-modal-header">
              <h2 style={{ fontSize: "1.05rem", fontWeight: 700 }}>
                {targetStatus === "SUSPENDED"
                  ? `Suspend ${shop.name}`
                  : `Reinstate ${shop.name}`}
              </h2>
              <button
                type="button"
                className="sa-btn sa-btn-secondary sa-btn-sm"
                onClick={() => setStatusModalOpen(false)}
              >
                <X size={16} />
              </button>
            </div>

            {statusError && (
              <div className="sa-alert sa-alert-error">{statusError}</div>
            )}

            <form onSubmit={handleStatusUpdate}>
              <div className="sa-form-group">
                <label>Target Lifecycle Status</label>
                <select
                  value={targetStatus}
                  onChange={(e) => setTargetStatus(e.target.value)}
                >
                  <option value="ACTIVE">ACTIVE — Full entitlement access</option>
                  <option value="TRIAL">TRIAL — Trial period active</option>
                  <option value="GRACE">GRACE — Payment recovery window</option>
                  <option value="EXPIRED">EXPIRED — Downgraded to Free experience</option>
                  <option value="SUSPENDED">SUSPENDED — Access blocked, data preserved</option>
                  <option value="PENDING_DELETION">PENDING_DELETION — Recovery / retention window</option>
                  <option value="DELETED">DELETED — Terminal state</option>
                </select>
              </div>

              {["SUSPENDED", "PENDING_DELETION", "DELETED"].includes(targetStatus) ? (
                <div className="sa-alert sa-alert-warning">
                  Transitioning to <strong>{targetStatus}</strong> blocks store POS and API access while preserving financial records per policy.
                </div>
              ) : (
                <div className="sa-alert sa-alert-success">
                  Shop POS and API access remain enabled under <strong>{targetStatus}</strong> status.
                </div>
              )}

              <div className="sa-form-group">
                <label>
                  {["SUSPENDED", "PENDING_DELETION", "DELETED"].includes(targetStatus)
                    ? "Reason *"
                    : "Audit Note (optional)"}
                </label>
                <textarea
                  rows={3}
                  value={statusReason}
                  onChange={(e) => setStatusReason(e.target.value)}
                  placeholder={
                    ["SUSPENDED", "PENDING_DELETION", "DELETED"].includes(targetStatus)
                      ? "e.g., Non-payment of onboarding / subscription invoice"
                      : "e.g., Payment confirmed and verified"
                  }
                  required={["SUSPENDED", "PENDING_DELETION", "DELETED"].includes(targetStatus)}
                />
              </div>

              <div className="sa-modal-footer">
                <button
                  type="button"
                  className="sa-btn sa-btn-secondary"
                  onClick={() => setStatusModalOpen(false)}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className={`sa-btn ${
                    ["SUSPENDED", "PENDING_DELETION", "DELETED"].includes(targetStatus)
                      ? "sa-btn-danger"
                      : "sa-btn-success"
                  }`}
                  disabled={updatingStatus}
                >
                  {updatingStatus ? "Updating..." : `Update to ${targetStatus}`}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {verifyModalOpen && (
        <div
          className="sa-modal-backdrop"
          onClick={() => setVerifyModalOpen(false)}
        >
          <div className="sa-modal" onClick={(e) => e.stopPropagation()}>
            <div className="sa-modal-header">
              <h2>Verify Shop Owner</h2>
              <button
                type="button"
                className="sa-btn sa-btn-secondary sa-btn-sm"
                onClick={() => setVerifyModalOpen(false)}
              >
                <X size={16} />
              </button>
            </div>

            {verifyError && (
              <div className="sa-alert sa-alert-error">{verifyError}</div>
            )}

            <form onSubmit={handleVerifyOwner}>
              <div className="sa-alert sa-alert-success">
                Mark <strong>{shop.owner?.name || shop.owner?.username}</strong> (
                {shop.owner?.email || "no email"}) as <strong>Email Verified</strong>.
              </div>

              <div className="sa-form-group">
                <label>Verification Note (optional)</label>
                <textarea
                  rows={3}
                  value={verifyReason}
                  onChange={(e) => setVerifyReason(e.target.value)}
                  placeholder="e.g., Confirmed shop ownership via phone / WhatsApp support"
                />
              </div>

              <div className="sa-modal-footer">
                <button
                  type="button"
                  className="sa-btn sa-btn-secondary"
                  onClick={() => setVerifyModalOpen(false)}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="sa-btn sa-btn-success"
                  disabled={verifyingOwner}
                >
                  {verifyingOwner ? "Verifying..." : "Confirm Verify Owner"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <ShopPlanModal
        isOpen={planModalOpen}
        onClose={() => setPlanModalOpen(false)}
        shop={shop}
        onUpdated={fetchDetail}
      />
    </div>
  );
};

export default ShopDetail;
