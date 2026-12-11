import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowLeft,
  ArrowRight,
  LifeBuoy,
  Mail,
  Phone,
  ShieldAlert,
  Store,
  User,
} from "lucide-react";
import CaptchaWidget from "../../components/Auth/CaptchaWidget";
import KanakkuLogo from "../../components/Brand/KanakkuLogo";
import api, { getOnboardingConfig, submitRecoveryRequest } from "../../services/api";
import "../Login/Login.css";

const ForgotPassword = () => {
  const [mode, setMode] = useState("SUPPORT"); // SUPPORT | VERIFIED
  const [config, setConfig] = useState(null);

  // Verified email/phone state
  const [identifier, setIdentifier] = useState("");
  const [verifiedMsg, setVerifiedMsg] = useState("");

  // Unverified support-assisted recovery state
  const [supportForm, setSupportForm] = useState({
    identifier: "",
    claimed_full_name: "",
    claimed_shop_name: "",
    contact_phone: "",
    contact_email: "",
    reason: "",
    captcha_token: "",
  });
  const [supportMsg, setSupportMsg] = useState("");
  const [captchaResetKey, setCaptchaResetKey] = useState(0);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const navigate = useNavigate();

  useEffect(() => {
    let active = true;
    getOnboardingConfig()
      .then((res) => {
        if (active) setConfig(res.data);
      })
      .catch(() => {
        if (active) setConfig(null);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleVerifiedSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    setVerifiedMsg("");
    try {
      const res = await api.post(
        "/api/auth/forgot-password/",
        { identifier: identifier.trim() },
        { skipAuthRedirect: true }
      );
      setVerifiedMsg(res.data.detail);
    } catch (err) {
      setError(err?.response?.data?.detail || "Unable to process recovery request.");
    } finally {
      setLoading(false);
    }
  };

  const supportEmail = config?.support?.support_email;
  const supportPhone = config?.support?.support_phone;
  const captchaEnabled = Boolean(config?.captcha?.enabled);
  const captchaSiteKey = (
    config?.captcha?.site_key ||
    import.meta.env?.VITE_CAPTCHA_SITE_KEY ||
    ""
  ).trim();
  const captchaConfigured = Boolean(captchaEnabled && captchaSiteKey);

  const handleSupportSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSupportMsg("");
    if (captchaEnabled) {
      if (!captchaConfigured) {
        setError("Security verification is not configured yet. Please try again later.");
        return;
      }
      if (!supportForm.captcha_token.trim()) {
        setError("Please complete the security verification challenge.");
        return;
      }
    }
    setLoading(true);
    try {
      const payload = {
        identifier: supportForm.identifier.trim(),
        claimed_full_name: supportForm.claimed_full_name.trim(),
        claimed_shop_name: supportForm.claimed_shop_name.trim(),
        contact_phone: supportForm.contact_phone.trim(),
        contact_email: supportForm.contact_email.trim(),
        reason: supportForm.reason.trim(),
      };
      if (captchaEnabled) {
        payload.captcha_token = supportForm.captcha_token.trim();
      }
      const res = await submitRecoveryRequest(payload);
      setSupportMsg(res.data.detail);
      if (captchaEnabled) {
        setSupportForm((prev) => ({ ...prev, captcha_token: "" }));
        setCaptchaResetKey((k) => k + 1);
      }
    } catch (err) {
      const data = err?.response?.data;
      setError(
        data?.detail ||
          data?.identifier?.[0] ||
          data?.claimed_full_name?.[0] ||
          data?.contact_phone?.[0] ||
          data?.contact_email?.[0] ||
          "Unable to log support recovery request."
      );
      if (captchaEnabled) {
        setSupportForm((prev) => ({ ...prev, captcha_token: "" }));
        setCaptchaResetKey((k) => k + 1);
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="kn-auth-shell">
      <aside className="kn-auth-brand-pane">
        <div className="kn-auth-brand-top">
          <KanakkuLogo dark subtitle="Account Recovery" />
          <Link to="/login" className="kn-auth-back-link">
            <ArrowLeft size={15} />
            <span>Back to Login</span>
          </Link>
        </div>
        <div className="kn-auth-showcase">
          <KanakkuLogo variant="hero" />
          <h1>
            Recover access <span>without compromising security</span>.
          </h1>
          <p>
            Unverified emails cannot receive automated password reset links. Submit an audited
            support recovery request so our team can verify ownership out of band and issue a
            single-use token.
          </p>
        </div>
        <div className="kn-auth-brand-foot">
          <span>© 2026 KANAKKU</span>
          <span>Audited Account Recovery</span>
        </div>
      </aside>

      <main className="kn-auth-form-pane">
        <div className="kn-auth-card kn-auth-card--wide">
          <div className="kn-auth-mobile-bar">
            <KanakkuLogo dark={false} subtitle="" />
            <Link to="/login" className="kn-auth-mobile-home">
              <ArrowLeft size={14} />
              <span>Sign In</span>
            </Link>
          </div>
          <div className="kn-auth-header">
            <h2>Account &amp; Password Recovery</h2>
            <p>Choose support recovery for unverified emails, or automated OTP for verified contacts</p>
          </div>

          <div className="kn-auth-tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={mode === "SUPPORT"}
              className={`kn-auth-tab ${mode === "SUPPORT" ? "active" : ""}`}
              onClick={() => {
                setMode("SUPPORT");
                setError("");
              }}
            >
              <LifeBuoy size={15} />
              <span>Support Recovery (Unverified)</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === "VERIFIED"}
              className={`kn-auth-tab ${mode === "VERIFIED" ? "active" : ""}`}
              onClick={() => {
                setMode("VERIFIED");
                setError("");
              }}
            >
              <Mail size={15} />
              <span>Verified Email / Phone</span>
            </button>
          </div>

          {error && <div className="kn-alert kn-alert--error">{error}</div>}

          {mode === "SUPPORT" ? (
            <>
              <div className="kn-alert kn-alert--info" style={{ fontSize: "0.82rem" }}>
                <ShieldAlert size={16} style={{ flexShrink: 0, marginTop: "2px" }} />
                <span>
                  Because initial open-registration emails are marked <strong>unverified</strong>,
                  automated reset emails are disabled. After manual identity checks, Support will
                  issue a short-lived one-time token out of band.
                </span>
              </div>

              {(supportEmail || supportPhone) && (
                <div className="kn-alert kn-alert--warning" style={{ fontSize: "0.82rem" }}>
                  <span>
                    Direct Support Desk: {supportEmail ? `Email: ${supportEmail}` : ""}
                    {supportEmail && supportPhone ? " · " : ""}
                    {supportPhone ? `Phone: ${supportPhone}` : ""}
                  </span>
                </div>
              )}

              {supportMsg && (
                <div className="kn-alert kn-alert--info">
                  <span>{supportMsg}</span>
                </div>
              )}

              <form onSubmit={handleSupportSubmit} className="kn-auth-form">
                <div className="kn-field">
                  <label htmlFor="rec-id">Registered Account Email or Username *</label>
                  <div className="kn-input-wrap">
                    <Mail className="kn-input-icon" size={18} />
                    <input
                      id="rec-id"
                      type="text"
                      placeholder="owner@yourshop.in"
                      value={supportForm.identifier}
                      onChange={(e) =>
                        setSupportForm({ ...supportForm, identifier: e.target.value })
                      }
                      required
                    />
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div className="kn-field">
                    <label htmlFor="rec-name">Owner Full Name *</label>
                    <div className="kn-input-wrap">
                      <User className="kn-input-icon" size={18} />
                      <input
                        id="rec-name"
                        type="text"
                        placeholder="Aravind Kumar"
                        value={supportForm.claimed_full_name}
                        onChange={(e) =>
                          setSupportForm({ ...supportForm, claimed_full_name: e.target.value })
                        }
                        required
                      />
                    </div>
                  </div>
                  <div className="kn-field">
                    <label htmlFor="rec-shop">Shop Name</label>
                    <div className="kn-input-wrap">
                      <Store className="kn-input-icon" size={18} />
                      <input
                        id="rec-shop"
                        type="text"
                        placeholder="Aravind Silks"
                        value={supportForm.claimed_shop_name}
                        onChange={(e) =>
                          setSupportForm({ ...supportForm, claimed_shop_name: e.target.value })
                        }
                      />
                    </div>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div className="kn-field">
                    <label htmlFor="rec-phone">Callback Phone Number *</label>
                    <div className="kn-input-wrap">
                      <Phone className="kn-input-icon" size={18} />
                      <input
                        id="rec-phone"
                        type="tel"
                        placeholder="+919876543210"
                        value={supportForm.contact_phone}
                        onChange={(e) =>
                          setSupportForm({ ...supportForm, contact_phone: e.target.value })
                        }
                        required
                      />
                    </div>
                  </div>
                  <div className="kn-field">
                    <label htmlFor="rec-cemail">Alternate Contact Email</label>
                    <div className="kn-input-wrap">
                      <Mail className="kn-input-icon" size={18} />
                      <input
                        id="rec-cemail"
                        type="email"
                        placeholder="contact@yourshop.in"
                        value={supportForm.contact_email}
                        onChange={(e) =>
                          setSupportForm({ ...supportForm, contact_email: e.target.value })
                        }
                      />
                    </div>
                  </div>
                </div>

                <div className="kn-field">
                  <label htmlFor="rec-reason">Ownership Verification Notes / Context</label>
                  <textarea
                    id="rec-reason"
                    rows={2}
                    placeholder="City/address details or approximate registration date..."
                    value={supportForm.reason}
                    onChange={(e) => setSupportForm({ ...supportForm, reason: e.target.value })}
                  />
                </div>

                {captchaEnabled && (
                  <CaptchaWidget
                    enabled={captchaEnabled}
                    provider={config?.captcha?.provider}
                    siteKey={captchaSiteKey}
                    resetTrigger={captchaResetKey}
                    onTokenChange={(tok) =>
                      setSupportForm((prev) => ({ ...prev, captcha_token: tok }))
                    }
                  />
                )}

                <button
                  type="submit"
                  className="kn-auth-submit"
                  disabled={loading || (captchaEnabled && !captchaConfigured)}
                >
                  <span>{loading ? "Submitting Request..." : "Submit Support Recovery Request"}</span>
                  <ArrowRight size={17} />
                </button>

                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() =>
                    navigate("/reset-password?mode=support", {
                      state: { identifier: supportForm.identifier, mode: "SUPPORT" },
                    })
                  }
                >
                  Already received a Support Recovery Token? Reset Password
                </button>
              </form>
            </>
          ) : (
            <>
              <div className="kn-alert kn-alert--info" style={{ fontSize: "0.82rem" }}>
                Automated reset codes are sent only when the account&apos;s email or phone is already
                marked <strong>verified</strong>.
              </div>

              {verifiedMsg && (
                <div className="kn-alert kn-alert--info">
                  <span>{verifiedMsg}</span>
                </div>
              )}

              <form onSubmit={handleVerifiedSubmit} className="kn-auth-form">
                <div className="kn-field">
                  <label htmlFor="fp-identifier">Verified Email or Phone</label>
                  <div className="kn-input-wrap">
                    <Mail className="kn-input-icon" size={18} />
                    <input
                      id="fp-identifier"
                      type="text"
                      placeholder="owner@shop.in or 9876543210"
                      value={identifier}
                      onChange={(e) => setIdentifier(e.target.value)}
                      required
                    />
                  </div>
                </div>

                <button type="submit" className="kn-auth-submit" disabled={loading}>
                  <span>{loading ? "Sending..." : "Send Recovery Code"}</span>
                  <ArrowRight size={17} />
                </button>

                {verifiedMsg && (
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={() =>
                      navigate("/reset-password", { state: { identifier, mode: "VERIFIED" } })
                    }
                  >
                    Enter Reset Code
                  </button>
                )}
              </form>
            </>
          )}

          <div className="kn-auth-foot">
            Remembered your password? <Link to="/login">Sign in</Link>
          </div>
        </div>
      </main>
    </div>
  );
};

export default ForgotPassword;
