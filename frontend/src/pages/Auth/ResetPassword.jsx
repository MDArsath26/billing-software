import React, { useState } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowLeft, KeyRound, LifeBuoy, Lock, Mail } from "lucide-react";
import KanakkuLogo from "../../components/Brand/KanakkuLogo";
import api, { completeSupportRecovery } from "../../services/api";
import "../Login/Login.css";

const ResetPassword = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialMode =
    searchParams.get("mode")?.toLowerCase() === "support" ||
    location.state?.mode === "SUPPORT"
      ? "SUPPORT"
      : "VERIFIED";

  const [mode, setMode] = useState(initialMode);
  const [identifier, setIdentifier] = useState(location.state?.identifier || "");
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (newPassword !== confirmPassword) {
      setError("New password and confirm password do not match.");
      return;
    }

    setLoading(true);
    try {
      if (mode === "SUPPORT") {
        await completeSupportRecovery({
          identifier: identifier.trim(),
          token: token.trim(),
          new_password: newPassword,
          confirm_password: confirmPassword,
        });
      } else {
        await api.post(
          "/api/auth/reset-password/",
          {
            identifier: identifier.trim(),
            token: token.trim(),
            new_password: newPassword,
          },
          { skipAuthRedirect: true }
        );
      }
      setDone(true);
    } catch (err) {
      const data = err?.response?.data;
      setError(
        data?.detail ||
          data?.new_password?.[0] ||
          data?.confirm_password?.[0] ||
          data?.token?.[0] ||
          "Invalid or expired recovery token."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="kn-auth-shell">
      <aside className="kn-auth-brand-pane">
        <div className="kn-auth-brand-top">
          <KanakkuLogo dark subtitle="Reset Password" />
          <Link to="/login" className="kn-auth-back-link">
            <ArrowLeft size={15} />
            <span>Back to Login</span>
          </Link>
        </div>
        <div className="kn-auth-showcase">
          <KanakkuLogo variant="hero" />
          <h1>
            Set a new <span>strong password</span>.
          </h1>
          <p>
            Enter your single-use support recovery token or verified contact code to reset your
            password safely.
          </p>
        </div>
        <div className="kn-auth-brand-foot">
          <span>© 2026 KANAKKU</span>
          <span>Single-Use Token Security</span>
        </div>
      </aside>

      <main className="kn-auth-form-pane">
        <div className="kn-auth-card">
          <div className="kn-auth-mobile-bar">
            <KanakkuLogo dark={false} subtitle="" />
            <Link to="/login" className="kn-auth-mobile-home">
              <ArrowLeft size={14} />
              <span>Sign In</span>
            </Link>
          </div>
          <div className="kn-auth-header">
            <h2>Reset Password</h2>
            <p>Verify your single-use recovery token and set a new password</p>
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
              <span>Support Token</span>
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
              <KeyRound size={15} />
              <span>Verified OTP / Code</span>
            </button>
          </div>

          {error && <div className="kn-alert kn-alert--error">{error}</div>}
          {done ? (
            <div className="kn-auth-form">
              <div className="kn-alert kn-alert--info">
                Password updated successfully! You can now sign in with your new password.
              </div>
              <button type="button" className="kn-auth-submit" onClick={() => navigate("/login")}>
                Go to Sign In
              </button>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="kn-auth-form">
              <div className="kn-field">
                <label htmlFor="rp-identifier">
                  {mode === "SUPPORT" ? "Account Email or Username *" : "Verified Email or Phone *"}
                </label>
                <div className="kn-input-wrap">
                  <Mail className="kn-input-icon" size={18} />
                  <input
                    id="rp-identifier"
                    type="text"
                    value={identifier}
                    onChange={(e) => setIdentifier(e.target.value)}
                    required
                  />
                </div>
              </div>

              <div className="kn-field">
                <label htmlFor="rp-token">
                  {mode === "SUPPORT" ? "Support Recovery Token *" : "Reset Token / OTP *"}
                </label>
                <div className="kn-input-wrap">
                  <KeyRound className="kn-input-icon" size={18} />
                  <input
                    id="rp-token"
                    type="text"
                    value={token}
                    onChange={(e) => setToken(e.target.value)}
                    required
                  />
                </div>
              </div>

              <div className="kn-field">
                <label htmlFor="rp-password">New Password *</label>
                <div className="kn-input-wrap">
                  <Lock className="kn-input-icon" size={18} />
                  <input
                    id="rp-password"
                    type="password"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    minLength={8}
                    required
                  />
                </div>
              </div>

              <div className="kn-field">
                <label htmlFor="rp-confirm-password">Confirm New Password *</label>
                <div className="kn-input-wrap">
                  <Lock className="kn-input-icon" size={18} />
                  <input
                    id="rp-confirm-password"
                    type="password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    minLength={8}
                    required
                  />
                </div>
              </div>

              <button type="submit" className="kn-auth-submit" disabled={loading}>
                {loading ? "Updating..." : "Reset Password"}
              </button>
            </form>
          )}
        </div>
      </main>
    </div>
  );
};

export default ResetPassword;
