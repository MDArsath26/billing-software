import React, { useEffect, useState } from "react";
import { ChevronDown, ChevronRight, X } from "lucide-react";
import adminApi from "../../../services/adminApi";
import { FEATURE_DEFINITIONS, LIMIT_DEFINITIONS } from "../planConstants";

const ShopPlanModal = ({ isOpen, onClose, shop, onUpdated }) => {
  const [plans, setPlans] = useState([]);
  const [selectedPlanId, setSelectedPlanId] = useState("");
  const [showOverrides, setShowOverrides] = useState(false);
  const [overrideFeatures, setOverrideFeatures] = useState({});
  const [overrideLimits, setOverrideLimits] = useState({});
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!isOpen || !shop) return;
    setError("");
    setSelectedPlanId(shop.plan?.id || "");
    setOverrideFeatures({ ...(shop.overrides?.features || {}) });
    setOverrideLimits({ ...(shop.overrides?.limits || {}) });
    const hasExistingOverrides =
      Object.keys(shop.overrides?.features || {}).length > 0 ||
      Object.keys(shop.overrides?.limits || {}).length > 0;
    setShowOverrides(hasExistingOverrides);

    adminApi
      .get("/api/admin/plans/?include_archived=false")
      .then((res) => setPlans(res.data))
      .catch(() => setPlans([]));
  }, [isOpen, shop]);

  if (!isOpen || !shop) return null;

  const cycleFeatureOverride = (key) => {
    setOverrideFeatures((prev) => {
      const next = { ...prev };
      if (!(key in next)) {
        next[key] = true;
      } else if (next[key] === true) {
        next[key] = false;
      } else {
        delete next[key];
      }
      return next;
    });
  };

  const handleLimitChange = (key, rawVal) => {
    setOverrideLimits((prev) => {
      const next = { ...prev };
      if (rawVal === "" || rawVal === null) {
        delete next[key];
      } else {
        next[key] = Number(rawVal);
      }
      return next;
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSaving(true);
    try {
      if (selectedPlanId && selectedPlanId !== shop.plan?.id) {
        await adminApi.post(`/api/admin/shops/${shop.id}/assign-plan/`, {
          plan_id: selectedPlanId,
          effective_immediately: true,
        });
      }
      await adminApi.put(`/api/admin/shops/${shop.id}/overrides/`, {
        features: overrideFeatures,
        limits: overrideLimits,
      });
      await onUpdated();
      onClose();
    } catch (err) {
      setError(
        err.response?.data?.detail || "Failed to update shop plan & overrides."
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="sa-modal-backdrop" onClick={onClose}>
      <div className="sa-modal" onClick={(e) => e.stopPropagation()}>
        <div className="sa-modal-header">
          <div>
            <h2 style={{ fontSize: "1.1rem", fontWeight: 700 }}>
              Plan & Entitlements — {shop.name}
            </h2>
            <p style={{ fontSize: "0.78rem", color: "#94a3b8", marginTop: "0.15rem" }}>
              Assign a subscription tier and configure store-specific exceptions
            </p>
          </div>
          <button
            type="button"
            className="sa-btn sa-btn-secondary sa-btn-sm"
            onClick={onClose}
          >
            <X size={16} />
          </button>
        </div>

        {error && <div className="sa-alert sa-alert-error">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="sa-form-group">
            <label>Assigned Subscription Plan</label>
            <select
              value={selectedPlanId}
              onChange={(e) => setSelectedPlanId(e.target.value)}
              required
            >
              <option value="">-- Select Plan --</option>
              {plans.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} (₹{Number(p.price || 0).toLocaleString("en-IN")} /{" "}
                  {p.billing_interval?.toLowerCase()})
                </option>
              ))}
            </select>
          </div>

          <div
            style={{
              border: "1px solid var(--sa-border)",
              borderRadius: "0.6rem",
              overflow: "hidden",
            }}
          >
            <button
              type="button"
              onClick={() => setShowOverrides((prev) => !prev)}
              style={{
                width: "100%",
                padding: "0.8rem 1rem",
                background: "#0b1120",
                border: "none",
                color: "#e2e8f0",
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                fontWeight: 600,
                fontSize: "0.86rem",
              }}
            >
              <span>Shop-Specific Feature & Limit Overrides</span>
              {showOverrides ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
            </button>

            {showOverrides && (
              <div style={{ padding: "1rem", display: "flex", flexDirection: "column", gap: "0.85rem" }}>
                <p style={{ fontSize: "0.77rem", color: "#94a3b8" }}>
                  Click a feature button to cycle: <strong>Inherit Plan</strong> →{" "}
                  <strong style={{ color: "#6ee7b7" }}>Force Enable</strong> →{" "}
                  <strong style={{ color: "#fca5a5" }}>Force Disable</strong>.
                </p>

                <div style={{ display: "flex", flexDirection: "column", gap: "0.45rem" }}>
                  {FEATURE_DEFINITIONS.map((feat) => {
                    const hasOverride = feat.key in overrideFeatures;
                    const val = overrideFeatures[feat.key];
                    let badgeText = "Inherit Plan";
                    let badgeClass = "sa-badge sa-badge-neutral";
                    if (hasOverride && val === true) {
                      badgeText = "Force ON";
                      badgeClass = "sa-badge sa-badge-active";
                    } else if (hasOverride && val === false) {
                      badgeText = "Force OFF";
                      badgeClass = "sa-badge sa-badge-suspended";
                    }
                    return (
                      <div className="sa-toggle-row" key={feat.key}>
                        <span>{feat.label}</span>
                        <button
                          type="button"
                          className={badgeClass}
                          style={{ cursor: "pointer" }}
                          onClick={() => cycleFeatureOverride(feat.key)}
                        >
                          {badgeText}
                        </button>
                      </div>
                    );
                  })}
                </div>

                <div>
                  <label
                    style={{
                      display: "block",
                      fontSize: "0.8rem",
                      fontWeight: 600,
                      color: "#94a3b8",
                      marginBottom: "0.5rem",
                    }}
                  >
                    Custom Limit Overrides (leave blank to inherit plan limit)
                  </label>
                  <div className="sa-form-row">
                    {LIMIT_DEFINITIONS.map((lim) => (
                      <div key={lim.key}>
                        <label style={{ fontSize: "0.74rem", color: "#94a3b8" }}>
                          {lim.label}
                        </label>
                        <input
                          type="number"
                          min="-1"
                          placeholder="Inherit plan"
                          value={
                            lim.key in overrideLimits ? overrideLimits[lim.key] : ""
                          }
                          onChange={(e) => handleLimitChange(lim.key, e.target.value)}
                        />
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>

          <div className="sa-modal-footer">
            <button
              type="button"
              className="sa-btn sa-btn-secondary"
              onClick={onClose}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="sa-btn sa-btn-primary"
              disabled={saving}
            >
              {saving ? "Saving..." : "Apply Plan & Overrides"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default ShopPlanModal;
