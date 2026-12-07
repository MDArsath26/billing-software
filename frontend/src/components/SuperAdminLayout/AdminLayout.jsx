import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  CreditCard,
  FileClock,
  KeyRound,
  LayoutDashboard,
  LifeBuoy,
  LogOut,
  Menu,
  Settings,
  ShieldCheck,
  Store,
  X,
} from "lucide-react";
import KanakkuLogo from "../Brand/KanakkuLogo";
import {
  clearAdminSession,
  getAdminSessionUser,
} from "../../services/adminApi";
import "../../pages/SuperAdmin/SuperAdmin.css";

const NAV_ITEMS = [
  { to: "/super-admin/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/super-admin/shops", label: "Shops Directory", icon: Store },
  { to: "/super-admin/plans", label: "Plans & Matrix", icon: CreditCard },
  { to: "/super-admin/support", label: "Support Queue", icon: LifeBuoy },
  { to: "/super-admin/recovery", label: "Recovery Queue", icon: KeyRound },
  { to: "/super-admin/audit", label: "Audit Trail", icon: FileClock },
  { to: "/super-admin/settings", label: "Platform Settings", icon: Settings },
];

const AdminLayout = () => {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const navigate = useNavigate();
  const adminUser = getAdminSessionUser();

  const handleLogout = () => {
    clearAdminSession();
    navigate("/super-admin/login", { replace: true });
  };

  return (
    <div className="sa-root sa-shell">
      <aside className={`sa-sidebar ${sidebarOpen ? "open" : ""}`}>
        <div>
          <div className="sa-sidebar-header">
            <KanakkuLogo dark subtitle="Super Admin" />
            <button
              type="button"
              className="sa-mobile-menu-btn"
              style={{ marginLeft: "auto" }}
              onClick={() => setSidebarOpen(false)}
              aria-label="Close sidebar"
            >
              <X size={16} />
            </button>
          </div>

          <nav className="sa-nav">
            {NAV_ITEMS.map((item) => {
              const NavIcon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className={({ isActive }) =>
                    `sa-nav-item ${isActive ? "active" : ""}`
                  }
                  onClick={() => setSidebarOpen(false)}
                >
                  <NavIcon size={18} />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </nav>
        </div>

        <div className="sa-sidebar-footer">
          <div
            style={{
              fontSize: "0.75rem",
              color: "#94a3b8",
              display: "flex",
              alignItems: "center",
              gap: "0.45rem",
            }}
          >
            <Activity size={14} color="#D5A642" />
            <span>Kanakku Control Plane</span>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="sa-btn sa-btn-secondary"
            style={{ width: "100%" }}
          >
            <LogOut size={16} />
            <span>Exit Console</span>
          </button>
        </div>
      </aside>

      <div className="sa-main-area">
        <header className="sa-topbar">
          <div className="sa-topbar-left">
            <button
              type="button"
              className="sa-mobile-menu-btn"
              onClick={() => setSidebarOpen((prev) => !prev)}
              aria-label="Toggle navigation"
            >
              <Menu size={18} />
            </button>
            <span
              style={{
                fontSize: "0.85rem",
                fontWeight: 600,
                color: "#94a3b8",
                letterSpacing: "0.03em",
              }}
            >
              KANAKKU SAAS PLATFORM ADMINISTRATION
            </span>
          </div>

          <div className="sa-topbar-right">
            <div className="sa-admin-pill">
              <ShieldCheck size={15} color="#f5a623" />
              <span>
                Admin: <strong style={{ color: "#f1f5f9" }}>{adminUser?.username || "SuperAdmin"}</strong>
              </span>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="sa-btn sa-btn-secondary sa-btn-sm"
            >
              <LogOut size={14} />
              <span>Exit</span>
            </button>
          </div>
        </header>

        <main className="sa-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
};

export default AdminLayout;
