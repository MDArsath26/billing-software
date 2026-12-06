import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft, ArrowRight, Mail } from "lucide-react";
import KanakkuLogo from "../../components/Brand/KanakkuLogo";
import api from "../../services/api";
import "../Login/Login.css";

const ForgotPassword = () => {
  const [identifier, setIdentifier] = useState("");
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    setMessage("");
    try {
      const res = await api.post(
        "/api/auth/forgot-password/",
        { identifier: identifier.trim() },
        { skipAuthRedirect: true }
      );
      setMessage(res.data.detail);
    } catch (err) {
      setError(err?.response?.data?.detail || "Unable to process recovery request.");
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
            Recover access <span>safely</span>.
          </h1>
          <p>
            Enter your verified email address or mobile number to receive a single-use password
            recovery code.
          </p>
        </div>
        <div className="kn-auth-brand-foot">
          <span>© {new Date().getFullYear()} Kanakku SaaS</span>
        </div>
      </aside>

      <main className="kn-auth-form-pane">
        <div className="kn-auth-card">
          <div className="kn-auth-header">
            <h2>Forgot Password</h2>
            <p>Request a single-use recovery code</p>
          </div>

          {error && <div className="kn-alert kn-alert--error">{error}</div>}
          {message && (
            <div className="kn-alert kn-alert--success">
              <span>{message}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="kn-auth-form">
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

            {message && (
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => navigate("/reset-password", { state: { identifier } })}
              >
                Enter Reset Code
              </button>
            )}
          </form>

          <div className="kn-auth-foot">
            Remembered your password? <Link to="/login">Sign in</Link>
          </div>
        </div>
      </main>
    </div>
  );
};

export default ForgotPassword;
