import React, { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ArrowLeft, ArrowRight, Lock, User } from "lucide-react";
import KanakkuLogo from "../../components/Brand/KanakkuLogo";
import GoogleSignInButton from "../../components/Auth/GoogleSignInButton";
import { useAuth } from "../../context/AuthContext";
import { getOnboardingConfig } from "../../services/api";
import "./Login.css";

const Login = () => {
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [onboardingCfg, setOnboardingCfg] = useState(null);

  const { login, loginWithGoogle } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const from = location.state?.from?.pathname || "/dashboard";

  useEffect(() => {
    let active = true;
    getOnboardingConfig()
      .then((res) => {
        if (active) setOnboardingCfg(res.data);
      })
      .catch(() => {
        if (active) setOnboardingCfg(null);
      });
    return () => {
      active = false;
    };
  }, []);

  const routeAfterAuth = useCallback(
    (userData) => {
      if (userData?.requires_shop_setup) {
        navigate("/onboarding/shop-setup", { replace: true });
      } else {
        navigate(from === "/onboarding/shop-setup" ? "/dashboard" : from, { replace: true });
      }
    },
    [from, navigate]
  );

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const userData = await login(identifier.trim(), password);
      routeAfterAuth(userData);
    } catch (err) {
      const msg =
        err?.response?.data?.detail ||
        "Invalid credentials. Please check your email, phone, username, or password.";
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  const handleGoogleCredential = useCallback(
    async (idToken, nonce) => {
      setError("");
      setLoading(true);
      try {
        const userData = await loginWithGoogle(idToken, nonce);
        routeAfterAuth(userData);
      } catch (err) {
        const data = err?.response?.data;
        setError(
          data?.detail || "Google sign-in failed. Please try again or sign in with password."
        );
      } finally {
        setLoading(false);
      }
    },
    [loginWithGoogle, routeAfterAuth]
  );

  const handleGoogleError = useCallback((err) => {
    if (typeof err === "string") {
      setError(err);
    } else {
      setError(err?.response?.data?.detail || "Google sign-in failed.");
    }
  }, []);

  const showGoogle =
    Boolean(onboardingCfg?.channels?.google_oauth) && Boolean(onboardingCfg?.google_client_id);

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
            Built for Indian <span>Retail &amp; Textile</span> Shops.
          </h1>
          <p>
            Fast POS billing, clothing size &amp; colour variants, immutable stock tracking,
            optional GST invoicing, and real-time profit insights—all in one workspace.
          </p>
          <div className="kn-auth-highlights">
            <div className="kn-auth-highlight">
              <span className="kn-auth-highlight-dot" />
              <span>Multi-tenant isolated workspace for every shop</span>
            </div>
            <div className="kn-auth-highlight">
              <span className="kn-auth-highlight-dot" />
              <span>Sign in with verified Email, Phone, Username, or Google</span>
            </div>
            <div className="kn-auth-highlight">
              <span className="kn-auth-highlight-dot" />
              <span>14-day Premium trial for new shops with zero card required</span>
            </div>
          </div>
        </div>

        <div className="kn-auth-brand-foot">
          <span>© {new Date().getFullYear()} Kanakku SaaS</span>
          <span>Secure JWT &amp; RBAC Protected</span>
        </div>
      </aside>

      <main className="kn-auth-form-pane">
        <div className="kn-auth-card">
          <div className="kn-auth-header">
            <h2>Sign in to Kanakku</h2>
            <p>Access your Shop Owner &amp; POS workspace</p>
          </div>

          {error && <div className="kn-alert kn-alert--error">{error}</div>}

          <form onSubmit={handleSubmit} className="kn-auth-form">
            <div className="kn-field">
              <label htmlFor="login-identifier">Email, Phone, or Username</label>
              <div className="kn-input-wrap">
                <User className="kn-input-icon" size={18} />
                <input
                  id="login-identifier"
                  type="text"
                  autoComplete="username"
                  placeholder="owner@shop.in or 9876543210"
                  value={identifier}
                  onChange={(e) => setIdentifier(e.target.value)}
                  required
                />
              </div>
            </div>

            <div className="kn-field">
              <label htmlFor="login-password">Password</label>
              <div className="kn-input-wrap">
                <Lock className="kn-input-icon" size={18} />
                <input
                  id="login-password"
                  type="password"
                  autoComplete="current-password"
                  placeholder="Enter your password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
              </div>
            </div>

            <div className="kn-auth-links">
              <Link to="/forgot-password">Forgot password?</Link>
              <Link to="/super-admin/login">Platform Admin</Link>
            </div>

            <button type="submit" className="kn-auth-submit" disabled={loading}>
              <span>{loading ? "Signing in..." : "Sign In"}</span>
              <ArrowRight size={17} />
            </button>
          </form>

          {showGoogle && (
            <>
              <div className="kn-auth-divider">or</div>
              <GoogleSignInButton
                clientId={onboardingCfg.google_client_id}
                flow="login"
                onCredential={handleGoogleCredential}
                onError={handleGoogleError}
                disabled={loading}
              />
            </>
          )}

          <div className="kn-auth-foot">
            New to Kanakku? <Link to="/register">Create a free shop account</Link>
          </div>
        </div>
      </main>
    </div>
  );
};

export default Login;
