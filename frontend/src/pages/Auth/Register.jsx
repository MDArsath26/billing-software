import React, { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Info,
  Lock,
  Mail,
  Phone,
  User,
} from "lucide-react";
import CaptchaWidget from "../../components/Auth/CaptchaWidget";
import KanakkuLogo from "../../components/Brand/KanakkuLogo";
import { useAuth } from "../../context/AuthContext";
import { getOnboardingConfig, registerAccount } from "../../services/api";
import "../Login/Login.css";

const Register = () => {
  const [config, setConfig] = useState(null);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [captchaToken, setCaptchaToken] = useState("");
  const [captchaResetKey, setCaptchaResetKey] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const { completeTokenAuth } = useAuth();
  const navigate = useNavigate();

  const idempotencyKeyRef = useRef(
    typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID()
      : `reg-${Date.now()}-${Math.random().toString(36).slice(2)}`
  );

  useEffect(() => {
    let active = true;
    getOnboardingConfig()
      .then((res) => {
        if (active) setConfig(res.data);
      })
      .catch(() => {
        if (active) setConfig({ registration_enabled: false, channels: {}, captcha: { enabled: false } });
      });
    return () => {
      active = false;
    };
  }, []);

  const captchaEnabled = Boolean(config?.captcha?.enabled);
  const captchaSiteKey =
    (config?.captcha?.site_key || import.meta.env?.VITE_CAPTCHA_SITE_KEY || "").trim();
  const captchaConfigured = Boolean(captchaEnabled && captchaSiteKey);

  const handleRegister = async (e) => {
    e.preventDefault();
    setError("");

    if (password !== confirmPassword) {
      setError("Password and confirm password do not match.");
      return;
    }
    if (captchaEnabled) {
      if (!captchaConfigured) {
        setError("Security verification is not configured yet. Please try again later.");
        return;
      }
      if (!captchaToken.trim()) {
        setError("Please complete the security verification challenge.");
        return;
      }
    }

    setLoading(true);
    try {
      const payload = {
        channel: "EMAIL",
        full_name: fullName.trim(),
        email: email.trim(),
        phone: phone.trim(),
        password,
        confirm_password: confirmPassword,
      };
      if (captchaEnabled) {
        payload.captcha_token = captchaToken.trim();
      }
      const res = await registerAccount(payload, idempotencyKeyRef.current);
      const userData = completeTokenAuth(res.data);
      if (userData?.requires_shop_setup) {
        navigate("/onboarding/shop-setup", { replace: true });
      } else {
        navigate("/dashboard", { replace: true });
      }
    } catch (err) {
      const data = err?.response?.data;
      setError(
        data?.detail ||
          data?.full_name?.[0] ||
          data?.email?.[0] ||
          data?.phone?.[0] ||
          data?.password?.[0] ||
          data?.confirm_password?.[0] ||
          "Unable to create account. Please check your details."
      );
      if (captchaEnabled) {
        setCaptchaToken("");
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
          <KanakkuLogo dark subtitle="Grow Your Business Smarter" />
          <Link to="/" className="kn-auth-back-link">
            <ArrowLeft size={15} />
            <span>Back to Home</span>
          </Link>
        </div>

        <div className="kn-auth-showcase">
          <KanakkuLogo variant="hero" />
          <h1>
            Start your <span>14-Day Free Trial</span> in 2 minutes.
          </h1>
          <p>
            Open self-service onboarding with zero invitation codes or manual approvals. Create your
            account, set up your shop profile, and begin billing right away.
          </p>
          <div className="kn-auth-highlights">
            <div className="kn-auth-highlight">
              <CheckCircle2 size={16} color="#D5A642" />
              <span>Email + password signup — no mandatory OTP barrier</span>
            </div>
            <div className="kn-auth-highlight">
              <CheckCircle2 size={16} color="#D5A642" />
              <span>No credit card or payment details required</span>
            </div>
            <div className="kn-auth-highlight">
              <CheckCircle2 size={16} color="#8ECDF0" />
              <span>Automatic shop setup &amp; 14-day Premium trial</span>
            </div>
          </div>
        </div>

        <div className="kn-auth-brand-foot">
          <span>© 2026 KANAKKU</span>
          <span>Open Registration V1.0</span>
        </div>
      </aside>

      <main className="kn-auth-form-pane">
        <div className="kn-auth-card">
          <div className="kn-auth-mobile-bar">
            <KanakkuLogo dark={false} subtitle="" />
            <Link to="/" className="kn-auth-mobile-home">
              <ArrowLeft size={14} />
              <span>Home</span>
            </Link>
          </div>
          <div className="kn-auth-header">
            <h2>Create your Kanakku account</h2>
            <p>Step 1 of 2 — Enter your owner details to set up your retail shop</p>
          </div>

          {config && !config.registration_enabled && (
            <div className="kn-alert kn-alert--warning">
              Public registrations are currently paused by the platform administrator.
            </div>
          )}

          <div className="kn-alert kn-alert--info" style={{ fontSize: "0.82rem" }}>
            <Info size={16} style={{ flexShrink: 0, marginTop: "2px" }} />
            <span>
              Your email will start as <strong>unverified</strong>. Email verification will be added
              later when automated verification is enabled.
            </span>
          </div>

          {error && <div className="kn-alert kn-alert--error">{error}</div>}

          <form onSubmit={handleRegister} className="kn-auth-form">
            <div className="kn-field">
              <label htmlFor="reg-name">Full Name *</label>
              <div className="kn-input-wrap">
                <User className="kn-input-icon" size={18} />
                <input
                  id="reg-name"
                  type="text"
                  placeholder="Aravind Kumar"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  required
                />
              </div>
            </div>

            <div className="kn-field">
              <label htmlFor="reg-email">Email Address *</label>
              <div className="kn-input-wrap">
                <Mail className="kn-input-icon" size={18} />
                <input
                  id="reg-email"
                  type="email"
                  autoComplete="email"
                  placeholder="owner@yourshop.in"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
              </div>
            </div>

            <div className="kn-field">
              <label htmlFor="reg-phone">Phone Number *</label>
              <div className="kn-input-wrap">
                <Phone className="kn-input-icon" size={18} />
                <input
                  id="reg-phone"
                  type="tel"
                  autoComplete="tel"
                  placeholder="9876543210 or +919876543210"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  required
                />
              </div>
            </div>

            <div className="kn-field">
              <label htmlFor="reg-password">Password *</label>
              <div className="kn-input-wrap">
                <Lock className="kn-input-icon" size={18} />
                <input
                  id="reg-password"
                  type="password"
                  autoComplete="new-password"
                  placeholder="At least 8 characters"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  minLength={8}
                  required
                />
              </div>
            </div>

            <div className="kn-field">
              <label htmlFor="reg-confirm-password">Confirm Password *</label>
              <div className="kn-input-wrap">
                <Lock className="kn-input-icon" size={18} />
                <input
                  id="reg-confirm-password"
                  type="password"
                  autoComplete="new-password"
                  placeholder="Re-enter your password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  minLength={8}
                  required
                />
              </div>
            </div>

            {captchaEnabled && (
              <CaptchaWidget
                enabled={captchaEnabled}
                provider={config?.captcha?.provider}
                siteKey={captchaSiteKey}
                resetTrigger={captchaResetKey}
                onTokenChange={setCaptchaToken}
              />
            )}

            <button
              type="submit"
              className="kn-auth-submit"
              disabled={loading || (captchaEnabled && !captchaConfigured)}
            >
              <span>{loading ? "Creating Account..." : "Create Account & Continue"}</span>
              <ArrowRight size={17} />
            </button>
          </form>

          <div className="kn-auth-foot">
            Already have a shop? <Link to="/login">Sign in to your account</Link>
          </div>
        </div>
      </main>
    </div>
  );
};

export default Register;
