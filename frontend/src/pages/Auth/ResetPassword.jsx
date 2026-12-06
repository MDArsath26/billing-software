import React, { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ArrowLeft, KeyRound, Lock, Mail } from "lucide-react";
import KanakkuLogo from "../../components/Brand/KanakkuLogo";
import api from "../../services/api";
import "../Login/Login.css";

const ResetPassword = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const [identifier, setIdentifier] = useState(location.state?.identifier || "");
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      await api.post(
        "/api/auth/reset-password/",
        {
          identifier: identifier.trim(),
          token: token.trim(),
          new_password: newPassword,
        },
        { skipAuthRedirect: true }
      );
      setDone(true);
    } catch (err) {
      const data = err?.response?.data;
      setError(data?.detail || data?.new_password?.[0] || "Invalid or expired recovery code.");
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
          <p>Paste the recovery token or 6-digit SMS code you received to reset your password.</p>
        </div>
        <div className="kn-auth-brand-foot">
          <span>© {new Date().getFullYear()} Kanakku SaaS</span>
        </div>
      </aside>

      <main className="kn-auth-form-pane">
        <div className="kn-auth-card">
          <div className="kn-auth-header">
            <h2>Reset Password</h2>
            <p>Verify your recovery code and choose a new password</p>
          </div>

          {error && <div className="kn-alert kn-alert--error">{error}</div>}
          {done ? (
            <div className="kn-auth-form">
              <div className="kn-alert kn-alert--success">
                Password updated successfully! You can now sign in.
              </div>
              <button type="button" className="kn-auth-submit" onClick={() => navigate("/login")}>
                Go to Sign In
              </button>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="kn-auth-form">
              <div className="kn-field">
                <label htmlFor="rp-identifier">Email or Phone</label>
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
                <label htmlFor="rp-token">Reset Token / OTP</label>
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
                <label htmlFor="rp-password">New Password</label>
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
