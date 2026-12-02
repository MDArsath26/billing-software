import React, { useEffect, useState } from "react";
import { X } from "lucide-react";
import { FEATURE_DEFINITIONS, LIMIT_DEFINITIONS } from "../planConstants";

const DEFAULT_FORM = {
  name: "",
  code: "",
  description: "",
  price: "0.00",
  billing_interval: "MONTHLY",
  features: {
    custom_logo: false,
    clothing_variants: true,
    thermal_printing: true,
    advanced_reports: false,
    export_excel: false,
    multi_user: false,
    barcode_scanner_mode: true,
  },
  limits: {
    product_limit: 100,
    staff_limit: 1,
    monthly_invoices: 300,
  },
};

const PlanModal = ({ isOpen, onClose, onSave, initialPlan }) => {
  const [form, setForm] = useState(DEFAULT_FORM);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (initialPlan) {
      setForm({
        name: initialPlan.name || "",
        code: initialPlan.code || "",
        description: initialPlan.description || "",
        price: String(initialPlan.price ?? "0.00"),
        billing_interval: initialPlan.billing_interval || "MONTHLY",
        features: { ...DEFAULT_FORM.features, ...(initialPlan.features || {}) },
        limits: { ...DEFAULT_FORM.limits, ...(initialPlan.limits || {}) },
      });
    } else {
      setForm(DEFAULT_FORM);
    }
    setError("");
  }, [initialPlan, isOpen]);

  if (!isOpen) return null;

  const toggleFeature = (key) => {
    setForm((prev) => ({
      ...prev,
      features: { ...prev.features, [key]: !prev.features[key] },
    }));
  };

  const updateLimit = (key, value) => {
    setForm((prev) => ({
      ...prev,
      limits: { ...prev.limits, [key]: value === "" ? "" : Number(value) },
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSaving(true);
    try {
      await onSave(form, initialPlan?.id);
      onClose();
    } catch (err) {
      const data = err.response?.data;
      if (typeof data === "string") {
        setError(data);
      } else if (data?.detail) {
        setError(data.detail);
      } else if (data && typeof data === "object") {
        const firstMsg = Object.values(data).flat()[0];
        setError(firstMsg || "Failed to save subscription plan.");
      } else {
        setError("Failed to save subscription plan.");
      }
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="sa-modal-backdrop" onClick={onClose}>
      <div className="sa-modal" onClick={(e) => e.stopPropagation()}>
        <div className="sa-modal-header">
          <h2 style={{ fontSize: "1.1rem", fontWeight: 700 }}>
            {initialPlan ? `Edit Plan: ${initialPlan.name}` : "Create Subscription Plan"}
          </h2>
          <button
            type="button"
            className="sa-btn sa-btn-secondary sa-btn-sm"
            onClick={onClose}
            aria-label="Close modal"
          >
            <X size={16} />
          </button>
        </div>

        {error && <div className="sa-alert sa-alert-error">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="sa-form-row">
            <div className="sa-form-group">
              <label>Plan Name *</label>
              <input
                type="text"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="Growth"
                required
              />
            </div>

            <div className="sa-form-group">
              <label>Plan Code *</label>
              <input
                type="text"
                value={form.code}
                onChange={(e) =>
                  setForm({ ...form, code: e.target.value.toUpperCase() })
                }
                placeholder="GROWTH"
                disabled={Boolean(initialPlan)}
                required
              />
            </div>
          </div>

          <div className="sa-form-row">
            <div className="sa-form-group">
              <label>Price (INR) *</label>
              <input
                type="number"
                step="0.01"
                min="0"
                value={form.price}
                onChange={(e) => setForm({ ...form, price: e.target.value })}
                required
              />
            </div>

            <div className="sa-form-group">
              <label>Billing Interval</label>
              <select
                value={form.billing_interval}
                onChange={(e) =>
                  setForm({ ...form, billing_interval: e.target.value })
                }
              >
                <option value="MONTHLY">MONTHLY</option>
                <option value="YEARLY">YEARLY</option>
                <option value="LIFETIME">LIFETIME</option>
              </select>
            </div>
          </div>

          <div className="sa-form-group">
            <label>Description</label>
            <input
              type="text"
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              placeholder="Short summary of target retail shop profile"
            />
          </div>

          <div className="sa-form-group">
            <label>Feature Entitlements</label>
            <div style={{ display: "flex", flexDirection: "column", gap: "0.45rem" }}>
              {FEATURE_DEFINITIONS.map((feat) => (
                <label className="sa-toggle-row" key={feat.key} style={{ cursor: "pointer" }}>
                  <span>{feat.label}</span>
                  <input
                    type="checkbox"
                    checked={Boolean(form.features[feat.key])}
                    onChange={() => toggleFeature(feat.key)}
                  />
                </label>
              ))}
            </div>
          </div>

          <div className="sa-form-group">
            <label>Numeric Quotas (-1 = Unlimited)</label>
            <div className="sa-form-row">
              {LIMIT_DEFINITIONS.map((lim) => (
                <div key={lim.key}>
                  <label style={{ fontSize: "0.75rem", color: "#94a3b8" }}>
                    {lim.label}
                  </label>
                  <input
                    type="number"
                    min="-1"
                    value={form.limits[lim.key] ?? 0}
                    onChange={(e) => updateLimit(lim.key, e.target.value)}
                    required
                  />
                </div>
              ))}
            </div>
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
              {saving ? "Saving..." : initialPlan ? "Save Plan Changes" : "Create Plan"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default PlanModal;
