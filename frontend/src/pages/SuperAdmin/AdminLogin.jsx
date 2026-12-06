import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, Lock, Mail, ShieldCheck } from "lucide-react";
import KanakkuLogo from "../../components/Brand/KanakkuLogo";
import adminApi, {
  ADMIN_STORAGE_KEYS,
  getAdminSessionUser,
} from "../../services/adminApi";
import "./SuperAdmin.css";

const AdminLogin = () => {
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    const existing = getAdminSessionUser();
    if (existing && existing.is_platform_admin) {
      navigate("/super-admin/dashboard", { replace: true });
    }
  }, [navigate]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const response = await adminApi.post("/api/admin/auth/login/", {
        username: identifier.trim(),
        password,
      });
      const { access, refresh, user } = response.data;
      localStorage.setItem(ADMIN_STORAGE_KEYS.ACCESS, access);
      localStorage.setItem(ADMIN_STORAGE_KEYS.REFRESH, refresh);
      localStorage.setItem(ADMIN_STORAGE_KEYS.USER, JSON.stringify(user));
      navigate("/super-admin/dashboard", { replace: true });
    } catch (err) {
      const detail =
        err.response?.data?.detail ||
        "Authentication failed. Verify your platform admin credentials.";
      setError(detail);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="sa-root sa-login-page">
      <div className="sa-login-card">
        <div className="sa-login-brand">
          <div style={{ display: "flex", justifyContent: "center", marginBottom: "0.9rem" }}>
            <KanakkuLogo dark subtitle="Grow Your Business Smarter" />
          </div>
          <div className="sa-login-badge">
            <ShieldCheck size={14} />
            <span>Kanakku Platform Control</span>
          </div>
          <h1>Super Admin Portal</h1>
          <p>Sign in with your internal administrator credentials</p>
        </div>

        {error && (
          <div className="sa-alert sa-alert-error">
            <AlertTriangle size={16} style={{ flexShrink: 0, marginTop: "2px" }} />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit}>
          <div className="sa-form-group">
            <label htmlFor="admin-email">Administrator Email or Username</label>
            <div style={{ position: "relative" }}>
              <Mail
                size={16}
                style={{
                  position: "absolute",
                  left: "0.8rem",
                  top: "50%",
                  transform: "translateY(-50%)",
                  color: "#64748b",
                }}
              />
              <input
                id="admin-email"
                name="username"
                type="text"
                autoComplete="username"
                placeholder="admin@kanakku.in"
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                style={{ paddingLeft: "2.4rem" }}
                required
                autoFocus
              />
            </div>
          </div>

          <div className="sa-form-group">
            <label htmlFor="admin-password">Password</label>
            <div style={{ position: "relative" }}>
              <Lock
                size={16}
                style={{
                  position: "absolute",
                  left: "0.8rem",
                  top: "50%",
                  transform: "translateY(-50%)",
                  color: "#64748b",
                }}
              />
              <input
                id="admin-password"
                name="password"
                type="password"
                autoComplete="current-password"
                placeholder="••••••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                style={{ paddingLeft: "2.4rem" }}
                required
              />
            </div>
          </div>

          <button
            type="submit"
            className="sa-btn sa-btn-primary"
            style={{ width: "100%", padding: "0.7rem 1rem", marginTop: "0.4rem" }}
            disabled={loading}
          >
            {loading ? "Verifying Access..." : "Sign In to Admin Console"}
          </button>
        </form>

        <div className="sa-login-warning">
          <AlertTriangle size={15} style={{ flexShrink: 0 }} />
          <span>Internal platform administration only. Standard store accounts are blocked.</span>
        </div>
      </div>
    </div>
  );
};

export default AdminLogin;
