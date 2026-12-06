import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Save, ShieldAlert } from "lucide-react";
import adminApi from "../../services/adminApi";

const PlatformSettings = () => {
  const [form, setForm] = useState({
    platform_name: "Billing SaaS",
    support_email: "",
    support_phone: "",
    maintenance_mode: false,
    maintenance_message: "",
    allow_new_registrations: false,
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");
  const [confirmMaintOpen, setConfirmMaintOpen] = useState(false);

  const fetchSettings = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await adminApi.get("/api/admin/settings/platform/");
      setForm(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load platform settings.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchSettings();
  }, [fetchSettings]);

  const saveSettings = async (payload) => {
    setSaving(true);
    setError("");
    setToast("");
    try {
      const res = await adminApi.put("/api/admin/settings/platform/", payload);
      setForm(res.data);
      setToast("Platform configuration saved successfully.");
      setTimeout(() => setToast(""), 3500);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to save platform settings.");
    } finally {
      setSaving(false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    saveSettings(form);
  };

  const handleToggleMaintenance = () => {
    if (!form.maintenance_mode) {
      setConfirmMaintOpen(true);
    } else {
      const next = { ...form, maintenance_mode: false };
      setForm(next);
      saveSettings(next);
    }
  };

  if (loading) {
    return <div className="sa-loading">Loading platform configuration...</div>;
  }

  return (
    <div>
      <div className="sa-page-header">
        <div>
          <h1 className="sa-page-title">Platform Settings & Maintenance</h1>
          <p className="sa-page-subtitle">
            Manage global SaaS identity, support contacts, and emergency maintenance lockdown
          </p>
        </div>
      </div>

      {error && <div className="sa-alert sa-alert-error">{error}</div>}
      {toast && (
        <div className="sa-alert sa-alert-success">
          <CheckCircle2 size={16} />
          <span>{toast}</span>
        </div>
      )}

      <div className="sa-grid-2">
        <form className="sa-card" onSubmit={handleSubmit}>
          <div className="sa-card-header">
            <h2 className="sa-card-title">General Platform Configuration</h2>
          </div>

          <div className="sa-form-group">
            <label>Platform Brand Name *</label>
            <input
              type="text"
              value={form.platform_name}
              onChange={(e) => setForm({ ...form, platform_name: e.target.value })}
              required
            />
          </div>

          <div className="sa-form-row">
            <div className="sa-form-group">
              <label>Support Email</label>
              <input
                type="email"
                value={form.support_email || ""}
                onChange={(e) => setForm({ ...form, support_email: e.target.value })}
                placeholder="support@platform.com"
              />
            </div>

            <div className="sa-form-group">
              <label>Support Phone</label>
              <input
                type="text"
                value={form.support_phone || ""}
                onChange={(e) => setForm({ ...form, support_phone: e.target.value })}
                placeholder="+91 98765 43210"
              />
            </div>
          </div>

          <div className="sa-form-group">
            <label className="sa-toggle-row" style={{ cursor: "pointer" }}>
              <span>Allow Public Self-Serve Shop Registrations</span>
              <input
                type="checkbox"
                checked={Boolean(form.allow_new_registrations)}
                onChange={(e) =>
                  setForm({ ...form, allow_new_registrations: e.target.checked })
                }
              />
            </label>
            {form.onboarding_channels && (
              <div style={{ marginTop: "0.65rem", fontSize: "0.82rem", color: "#94a3b8", display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                <span className={`sa-badge ${form.onboarding_channels.email_otp ? "sa-badge-active" : "sa-badge-suspended"}`}>
                  Email OTP: {form.onboarding_channels.email_otp ? "Configured" : "SMTP Missing"}
                </span>
                <span className={`sa-badge ${form.onboarding_channels.google_oauth ? "sa-badge-active" : "sa-badge-suspended"}`}>
                  Google OAuth: {form.onboarding_channels.google_oauth ? "Configured" : "Not Set"}
                </span>
              </div>
            )}
            {form.allow_new_registrations && form.onboarding_channels && !form.onboarding_channels.email_otp && (
              <div className="sa-alert sa-alert-error" style={{ marginTop: "0.65rem", marginBottom: 0 }}>
                <AlertTriangle size={16} style={{ flexShrink: 0 }} />
                <span>
                  Public registration is enabled, but <code>EMAIL_HOST_USER</code> / <code>EMAIL_HOST_PASSWORD</code> are not configured on the backend. Email OTP signups will fail with HTTP 503 until SMTP environment variables are set.
                </span>
              </div>
            )}
          </div>

          <div className="sa-form-group">
            <label>Maintenance Banner / 503 Message</label>
            <textarea
              rows={3}
              value={form.maintenance_message || ""}
              onChange={(e) =>
                setForm({ ...form, maintenance_message: e.target.value })
              }
              placeholder="Platform is undergoing scheduled maintenance. Please try again shortly."
            />
          </div>

          <button
            type="submit"
            className="sa-btn sa-btn-primary"
            disabled={saving}
          >
            <Save size={16} />
            <span>{saving ? "Saving..." : "Save Configuration"}</span>
          </button>
        </form>

        <div className="sa-card">
          <div className="sa-card-header">
            <h2 className="sa-card-title">
              <ShieldAlert size={16} color="#f59e0b" />
              <span>Emergency Maintenance Mode</span>
            </h2>
            <span
              className={
                form.maintenance_mode
                  ? "sa-badge sa-badge-suspended"
                  : "sa-badge sa-badge-active"
              }
            >
              {form.maintenance_mode ? "MAINTENANCE ACTIVE" : "NORMAL OPERATION"}
            </span>
          </div>

          <p style={{ fontSize: "0.86rem", color: "#94a3b8", lineHeight: 1.6, marginBottom: "1.25rem" }}>
            Enabling maintenance mode immediately blocks all Store Owner & POS API requests (<code>/api/*</code>) with a clean <code>503 Service Unavailable</code> response while preserving full Super Admin access on <code>/api/admin/*</code>.
          </p>

          {form.maintenance_mode ? (
            <div className="sa-alert sa-alert-error">
              <AlertTriangle size={18} style={{ flexShrink: 0 }} />
              <span>
                All retail store APIs are currently paused in maintenance mode.
              </span>
            </div>
          ) : (
            <div className="sa-alert sa-alert-success">
              <CheckCircle2 size={18} style={{ flexShrink: 0 }} />
              <span>All retail stores are operating normally.</span>
            </div>
          )}

          <button
            type="button"
            className={`sa-btn ${
              form.maintenance_mode ? "sa-btn-success" : "sa-btn-danger"
            }`}
            onClick={handleToggleMaintenance}
            disabled={saving}
          >
            {form.maintenance_mode
              ? "Disable Maintenance Mode (Restore Stores)"
              : "Enable Maintenance Mode"}
          </button>
        </div>
      </div>

      {confirmMaintOpen && (
        <div
          className="sa-modal-backdrop"
          onClick={() => setConfirmMaintOpen(false)}
        >
          <div className="sa-modal" onClick={(e) => e.stopPropagation()}>
            <div className="sa-modal-header">
              <h2 style={{ fontSize: "1.1rem", fontWeight: 700, color: "#fca5a5" }}>
                Confirm Emergency Maintenance Lockdown
              </h2>
            </div>
            <p style={{ fontSize: "0.88rem", color: "#cbd5e1", lineHeight: 1.55 }}>
              Enabling maintenance mode will return HTTP <strong>503 Service Unavailable</strong> to every active shop owner and POS terminal across the platform until you disable it. Super Admin routes remain accessible.
            </p>
            <div className="sa-modal-footer">
              <button
                type="button"
                className="sa-btn sa-btn-secondary"
                onClick={() => setConfirmMaintOpen(false)}
              >
                Cancel
              </button>
              <button
                type="button"
                className="sa-btn sa-btn-danger"
                onClick={() => {
                  setConfirmMaintOpen(false);
                  const next = { ...form, maintenance_mode: true };
                  setForm(next);
                  saveSettings(next);
                }}
              >
                Yes, Enable Maintenance Mode
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default PlatformSettings;
