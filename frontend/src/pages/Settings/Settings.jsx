import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Layers, Lock, Receipt, Save, ShieldCheck, Store } from "lucide-react";
import GoogleSignInButton from "../../components/Auth/GoogleSignInButton";
import { PasswordInput, useToast } from "../../components/ui";
import { useAuth } from "../../context/AuthContext";
import api, {
  confirmSecondaryVerification,
  getIdentityStatus,
  getOnboardingConfig,
  linkGoogleAccount,
  requestSecondaryVerification,
  unlinkGoogleAccount,
} from "../../services/api";
import CategoryManagement from "./CategoryManagement";
import "./Settings.css";

const Settings = () => {
  const { hasPermission } = useAuth();
  const toast = useToast();
  const canEditSettings = hasPermission("settings.write");

  const [activeTab, setActiveTab] = useState("profile");
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState({ type: "", text: "" });

  const [profileData, setProfileData] = useState({
    store_name: "",
    legal_name: "",
    address_line1: "",
    city: "",
    state: "",
    state_code: "",
    pincode: "",
    phone: "",
    email: "",
    gst_enabled: false,
    gstin: "",
    tax_inclusive: false,
    gst_type: "INTRA_STATE",
    invoice_prefix: "INV",
    receipt_format: "A4",
    low_stock_threshold: 5,
    invoice_footer_notes: "",
    invoice_terms: "",
  });

  const [passwordData, setPasswordData] = useState({
    old_password: "",
    new_password: "",
    confirm_password: "",
  });

  const [identity, setIdentity] = useState(null);
  const [onboardingCfg, setOnboardingCfg] = useState(null);
  const [verifyChannel, setVerifyChannel] = useState("EMAIL");
  const [verifyTarget, setVerifyTarget] = useState("");
  const [verifyOtp, setVerifyOtp] = useState("");
  const [otpPending, setOtpPending] = useState(false);

  const fetchAll = useCallback(async () => {
    try {
      const [profRes, idRes, cfgRes] = await Promise.all([
        api.get("/api/auth/settings/"),
        getIdentityStatus().catch(() => ({ data: { identity: null } })),
        getOnboardingConfig().catch(() => ({ data: null })),
      ]);
      setProfileData((prev) => ({ ...prev, ...profRes.data }));
      setIdentity(idRes.data?.identity || null);
      setOnboardingCfg(cfgRes.data || null);
    } catch {
      setMessage({ type: "error", text: "Failed to load store settings." });
    }
  }, []);

  useEffect(() => {
    fetchAll();
  }, [fetchAll]);

  const handleProfileUpdate = async (e) => {
    e.preventDefault();
    if (!canEditSettings) return;
    setLoading(true);
    setMessage({ type: "", text: "" });
    try {
      const res = await api.put("/api/auth/settings/", profileData);
      setProfileData((prev) => ({ ...prev, ...res.data }));
      setMessage({ type: "success", text: "Shop profile, GST, and receipt settings saved!" });
      toast?.success?.("Shop settings saved!");
    } catch (err) {
      const d = err?.response?.data;
      const msg = d?.gstin?.[0] || d?.detail || "Failed to update settings.";
      setMessage({ type: "error", text: msg });
      toast?.error?.(msg);
    } finally {
      setLoading(false);
    }
  };

  const handlePasswordChange = async (e) => {
    e.preventDefault();
    if (passwordData.new_password !== passwordData.confirm_password) {
      setMessage({ type: "error", text: "New passwords do not match." });
      return;
    }
    setLoading(true);
    setMessage({ type: "", text: "" });
    try {
      await api.post("/api/auth/change-password/", {
        old_password: passwordData.old_password,
        new_password: passwordData.new_password,
      });
      setMessage({ type: "success", text: "Password changed successfully!" });
      setPasswordData({ old_password: "", new_password: "", confirm_password: "" });
    } catch (err) {
      setMessage({
        type: "error",
        text: err.response?.data?.old_password?.[0] || "Failed to change password.",
      });
    } finally {
      setLoading(false);
    }
  };

  const handleRequestSecondaryOtp = async (e) => {
    e.preventDefault();
    setLoading(true);
    setMessage({ type: "", text: "" });
    try {
      const res = await requestSecondaryVerification({
        channel: verifyChannel,
        target: verifyTarget.trim(),
      });
      setOtpPending(true);
      setMessage({ type: "success", text: res.data.detail });
    } catch (err) {
      setMessage({
        type: "error",
        text: err?.response?.data?.detail || "Unable to dispatch verification code.",
      });
    } finally {
      setLoading(false);
    }
  };

  const handleConfirmSecondaryOtp = async (e) => {
    e.preventDefault();
    setLoading(true);
    setMessage({ type: "", text: "" });
    try {
      const res = await confirmSecondaryVerification({
        channel: verifyChannel,
        target: verifyTarget.trim(),
        otp: verifyOtp.trim(),
      });
      setIdentity(res.data.identity);
      setOtpPending(false);
      setVerifyOtp("");
      setMessage({ type: "success", text: "Contact verified and linked to your account." });
    } catch (err) {
      setMessage({
        type: "error",
        text: err?.response?.data?.detail || "Invalid or expired OTP.",
      });
    } finally {
      setLoading(false);
    }
  };

  const handleGoogleLink = useCallback(async (idToken, nonce) => {
    setMessage({ type: "", text: "" });
    try {
      const res = await linkGoogleAccount({ id_token: idToken, nonce });
      setIdentity(res.data.identity);
      setMessage({ type: "success", text: "Google account linked successfully." });
    } catch (err) {
      setMessage({
        type: "error",
        text: err?.response?.data?.detail || "Failed to link Google account.",
      });
    }
  }, []);

  const handleGoogleUnlink = async () => {
    setMessage({ type: "", text: "" });
    try {
      const res = await unlinkGoogleAccount();
      setIdentity(res.data.identity);
      setMessage({ type: "success", text: "Google account unlinked." });
    } catch (err) {
      setMessage({
        type: "error",
        text: err?.response?.data?.detail || "Cannot unlink Google account.",
      });
    }
  };

  return (
    <div className="page-container">
      <div className="page-header">
        <div>
          <h1>Shop Settings &amp; Configuration</h1>
          <p className="text-sm text-gray-500">
            Configure shop profile, optional GST treatment, receipts, categories, and account security
          </p>
        </div>
      </div>

      <div className="settings-container">
        <div className="settings-tabs">
          <button
            type="button"
            className={`tab-btn ${activeTab === "profile" ? "active" : ""}`}
            onClick={() => setActiveTab("profile")}
          >
            <Store size={18} />
            <span>Shop &amp; Receipt</span>
          </button>
          <button
            type="button"
            className={`tab-btn ${activeTab === "gst" ? "active" : ""}`}
            onClick={() => setActiveTab("gst")}
          >
            <Receipt size={18} />
            <span>Optional GST</span>
          </button>
          <button
            type="button"
            className={`tab-btn ${activeTab === "products" ? "active" : ""}`}
            onClick={() => setActiveTab("products")}
          >
            <Layers size={18} />
            <span>Categories</span>
          </button>
          <button
            type="button"
            className={`tab-btn ${activeTab === "security" ? "active" : ""}`}
            onClick={() => setActiveTab("security")}
          >
            <Lock size={18} />
            <span>Security &amp; Linked Auth</span>
          </button>
        </div>

        <div className="card p-6 settings-content">
          {message.text && (
            <div
              className={`kn-alert ${
                message.type === "success" ? "kn-alert--success" : "kn-alert--error"
              }`}
            >
              {message.text}
            </div>
          )}

          {activeTab === "profile" && (
            <form onSubmit={handleProfileUpdate} className="flex flex-col gap-4">
              <div className="grid grid-cols-2 gap-4">
                <div className="form-group">
                  <label>Display / Trade Name *</label>
                  <input
                    type="text"
                    value={profileData.store_name || ""}
                    onChange={(e) =>
                      setProfileData({ ...profileData, store_name: e.target.value })
                    }
                    disabled={!canEditSettings}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Legal Business Name</label>
                  <input
                    type="text"
                    value={profileData.legal_name || ""}
                    onChange={(e) =>
                      setProfileData({ ...profileData, legal_name: e.target.value })
                    }
                    disabled={!canEditSettings}
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="form-group">
                  <label>Shop Phone</label>
                  <input
                    type="text"
                    value={profileData.phone || ""}
                    onChange={(e) => setProfileData({ ...profileData, phone: e.target.value })}
                    disabled={!canEditSettings}
                  />
                </div>
                <div className="form-group">
                  <label>Shop Email</label>
                  <input
                    type="email"
                    value={profileData.email || ""}
                    onChange={(e) => setProfileData({ ...profileData, email: e.target.value })}
                    disabled={!canEditSettings}
                  />
                </div>
              </div>

              <div className="form-group">
                <label>Address Line</label>
                <input
                  type="text"
                  value={profileData.address_line1 || ""}
                  onChange={(e) =>
                    setProfileData({ ...profileData, address_line1: e.target.value })
                  }
                  disabled={!canEditSettings}
                />
              </div>

              <div className="grid grid-cols-3 gap-4">
                <div className="form-group">
                  <label>City</label>
                  <input
                    type="text"
                    value={profileData.city || ""}
                    onChange={(e) => setProfileData({ ...profileData, city: e.target.value })}
                    disabled={!canEditSettings}
                  />
                </div>
                <div className="form-group">
                  <label>State</label>
                  <input
                    type="text"
                    value={profileData.state || ""}
                    onChange={(e) => setProfileData({ ...profileData, state: e.target.value })}
                    disabled={!canEditSettings}
                  />
                </div>
                <div className="form-group">
                  <label>Pincode</label>
                  <input
                    type="text"
                    value={profileData.pincode || ""}
                    onChange={(e) => setProfileData({ ...profileData, pincode: e.target.value })}
                    disabled={!canEditSettings}
                  />
                </div>
              </div>

              <div className="grid grid-cols-3 gap-4">
                <div className="form-group">
                  <label>Invoice Prefix</label>
                  <input
                    type="text"
                    maxLength={12}
                    value={profileData.invoice_prefix || "INV"}
                    onChange={(e) =>
                      setProfileData({
                        ...profileData,
                        invoice_prefix: e.target.value.toUpperCase(),
                      })
                    }
                    disabled={!canEditSettings}
                  />
                </div>
                <div className="form-group">
                  <label>Receipt Format</label>
                  <select
                    value={profileData.receipt_format || "A4"}
                    onChange={(e) =>
                      setProfileData({ ...profileData, receipt_format: e.target.value })
                    }
                    disabled={!canEditSettings}
                  >
                    <option value="A4">Standard A4 Invoice</option>
                    <option value="THERMAL_80MM">Thermal Receipt (80mm)</option>
                    <option value="THERMAL_58MM">Thermal Receipt (58mm)</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>Low Stock Threshold</label>
                  <input
                    type="number"
                    min="0"
                    value={profileData.low_stock_threshold ?? 5}
                    onChange={(e) =>
                      setProfileData({
                        ...profileData,
                        low_stock_threshold: parseInt(e.target.value, 10) || 0,
                      })
                    }
                    disabled={!canEditSettings}
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="form-group">
                  <label>Receipt Footer Message</label>
                  <input
                    type="text"
                    value={profileData.invoice_footer_notes || ""}
                    onChange={(e) =>
                      setProfileData({ ...profileData, invoice_footer_notes: e.target.value })
                    }
                    disabled={!canEditSettings}
                  />
                </div>
                <div className="form-group">
                  <label>Invoice Terms</label>
                  <input
                    type="text"
                    value={profileData.invoice_terms || ""}
                    onChange={(e) =>
                      setProfileData({ ...profileData, invoice_terms: e.target.value })
                    }
                    disabled={!canEditSettings}
                  />
                </div>
              </div>

              {canEditSettings && (
                <div>
                  <button type="submit" className="btn btn-primary" disabled={loading}>
                    <Save size={18} />
                    <span>{loading ? "Saving..." : "Save Shop Settings"}</span>
                  </button>
                </div>
              )}
            </form>
          )}

          {activeTab === "gst" && (
            <form onSubmit={handleProfileUpdate} className="flex flex-col gap-4">
              <div className="kn-alert kn-alert--info">
                Shop-level GST is optional. When disabled, POS invoices will not calculate or
                display GST tax lines.
              </div>

              <label className="flex items-center gap-2 font-semibold cursor-pointer">
                <input
                  type="checkbox"
                  checked={Boolean(profileData.gst_enabled)}
                  onChange={(e) =>
                    setProfileData({ ...profileData, gst_enabled: e.target.checked })
                  }
                  disabled={!canEditSettings}
                />
                <span>Enable GST Tax Calculation on Invoices</span>
              </label>

              {profileData.gst_enabled && (
                <div className="grid grid-cols-2 gap-4">
                  <div className="form-group">
                    <label>GSTIN (15 characters) *</label>
                    <input
                      type="text"
                      maxLength={15}
                      value={profileData.gstin || ""}
                      onChange={(e) =>
                        setProfileData({ ...profileData, gstin: e.target.value.toUpperCase() })
                      }
                      placeholder="33ABCDE1234F1Z5"
                      disabled={!canEditSettings}
                      required
                    />
                  </div>
                  <div className="form-group">
                    <label>Default Supply Type</label>
                    <select
                      value={profileData.gst_type || "INTRA_STATE"}
                      onChange={(e) =>
                        setProfileData({ ...profileData, gst_type: e.target.value })
                      }
                      disabled={!canEditSettings}
                    >
                      <option value="INTRA_STATE">Intra-State (CGST + SGST)</option>
                      <option value="INTER_STATE">Inter-State (IGST)</option>
                    </select>
                  </div>
                  <div className="form-group">
                    <label>State Code (2 digits)</label>
                    <input
                      type="text"
                      maxLength={2}
                      value={profileData.state_code || ""}
                      onChange={(e) =>
                        setProfileData({ ...profileData, state_code: e.target.value })
                      }
                      disabled={!canEditSettings}
                    />
                  </div>
                  <div className="form-group flex items-center" style={{ paddingTop: "1.5rem" }}>
                    <label className="flex items-center gap-2 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={Boolean(profileData.tax_inclusive)}
                        onChange={(e) =>
                          setProfileData({ ...profileData, tax_inclusive: e.target.checked })
                        }
                        disabled={!canEditSettings}
                      />
                      <span>Prices are Tax-Inclusive (MRP includes GST)</span>
                    </label>
                  </div>
                </div>
              )}

              {canEditSettings && (
                <div>
                  <button type="submit" className="btn btn-primary" disabled={loading}>
                    <Save size={18} />
                    <span>{loading ? "Saving..." : "Save GST Configuration"}</span>
                  </button>
                </div>
              )}
            </form>
          )}

          {activeTab === "products" && <CategoryManagement />}

          {activeTab === "security" && (
            <div className="flex flex-col gap-6">
              {identity && (
                <div className="p-4 rounded border bg-gray-50">
                  <h3 className="font-bold text-sm mb-3 flex items-center gap-2">
                    <ShieldCheck size={16} color="#f5a623" />
                    <span>Verified Account Identities</span>
                  </h3>
                  <div className="grid grid-cols-3 gap-3 text-sm mb-4">
                    <div>
                      <div className="text-xs text-gray-500">Email</div>
                      <div className="font-semibold flex items-center gap-1">
                        <span>{identity.email || "Not set"}</span>
                        {identity.email_verified && <CheckCircle2 size={14} color="#f5a623" />}
                      </div>
                    </div>
                    <div>
                      <div className="text-xs text-gray-500">Phone</div>
                      <div className="font-semibold flex items-center gap-1">
                        <span>{identity.phone || "Not set"}</span>
                        {identity.phone_verified && <CheckCircle2 size={14} color="#f5a623" />}
                      </div>
                    </div>
                    <div>
                      <div className="text-xs text-gray-500">Google Sign-In</div>
                      <div className="font-semibold">
                        {identity.google_linked ? "Linked" : "Not linked"}
                      </div>
                    </div>
                  </div>

                  {onboardingCfg?.channels?.google_oauth && onboardingCfg?.google_client_id && (
                    <div className="mb-4">
                      {identity.google_linked ? (
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={handleGoogleUnlink}
                        >
                          Unlink Google Account
                        </button>
                      ) : (
                        <div style={{ maxWidth: "280px" }}>
                          <GoogleSignInButton
                            clientId={onboardingCfg.google_client_id}
                            flow="link"
                            label="Link Google Account"
                            onCredential={handleGoogleLink}
                            onError={(err) =>
                              setMessage({
                                type: "error",
                                text: typeof err === "string" ? err : "Google link failed.",
                              })
                            }
                          />
                        </div>
                      )}
                    </div>
                  )}

                  {!otpPending ? (
                    <form
                      onSubmit={handleRequestSecondaryOtp}
                      className="flex flex-wrap gap-2 items-end"
                    >
                      <div style={{ flex: "0 1 130px", minWidth: "110px" }}>
                        <label className="text-xs font-semibold block mb-1">Verify Contact</label>
                        <select
                          value={verifyChannel}
                          onChange={(e) => setVerifyChannel(e.target.value)}
                        >
                          <option value="EMAIL">Email</option>
                          {onboardingCfg?.channels?.phone_otp && <option value="PHONE">Phone</option>}
                        </select>
                      </div>
                      <div style={{ flex: "1 1 180px", minWidth: 0 }}>
                        <label className="text-xs font-semibold block mb-1">New Email / Phone</label>
                        <input
                          type="text"
                          value={verifyTarget}
                          onChange={(e) => setVerifyTarget(e.target.value)}
                          placeholder={
                            verifyChannel === "EMAIL" ? "email@shop.in" : "9876543210"
                          }
                          required
                        />
                      </div>
                      <button type="submit" className="btn btn-secondary" disabled={loading}>
                        Send OTP
                      </button>
                    </form>
                  ) : (
                    <form
                      onSubmit={handleConfirmSecondaryOtp}
                      className="flex flex-wrap gap-2 items-end"
                    >
                      <div style={{ flex: "0 1 160px", minWidth: "120px" }}>
                        <label className="text-xs font-semibold block mb-1">6-Digit OTP</label>
                        <input
                          type="text"
                          maxLength={6}
                          value={verifyOtp}
                          onChange={(e) => setVerifyOtp(e.target.value.replace(/\D/g, ""))}
                          required
                        />
                      </div>
                      <button type="submit" className="btn btn-primary" disabled={loading}>
                        Confirm OTP
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={() => setOtpPending(false)}
                      >
                        Cancel
                      </button>
                    </form>
                  )}
                </div>
              )}

              <form onSubmit={handlePasswordChange} className="flex flex-col gap-3">
                <h3 className="font-bold text-sm">Change Password</h3>
                <div className="form-group">
                  <label>Current Password</label>
                  <PasswordInput
                    value={passwordData.old_password}
                    onChange={(e) =>
                      setPasswordData({ ...passwordData, old_password: e.target.value })
                    }
                    autoComplete="current-password"
                    required
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="form-group">
                    <label>New Password</label>
                    <PasswordInput
                      value={passwordData.new_password}
                      onChange={(e) =>
                        setPasswordData({ ...passwordData, new_password: e.target.value })
                      }
                      autoComplete="new-password"
                      required
                    />
                  </div>
                  <div className="form-group">
                    <label>Confirm New Password</label>
                    <PasswordInput
                      value={passwordData.confirm_password}
                      onChange={(e) =>
                        setPasswordData({ ...passwordData, confirm_password: e.target.value })
                      }
                      autoComplete="new-password"
                      required
                    />
                  </div>
                </div>
                <div>
                  <button type="submit" className="btn btn-primary" disabled={loading}>
                    <Save size={18} />
                    <span>{loading ? "Changing..." : "Change Password"}</span>
                  </button>
                </div>
              </form>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default Settings;
