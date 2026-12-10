import React, { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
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
import { useMobileViewport } from "../../hooks/useMobileViewport";
import MobileBottomNav from "../Navigation/MobileBottomNav";
import {
  clearAdminSession,
  getAdminSessionUser,
} from "../../services/adminApi";
import "../../pages/SuperAdmin/SuperAdmin.css";

const NAV_ITEMS = [
  { to: "/super-admin/dashboard", label: "Dashboard", mobileLabel: "Dashboard", icon: LayoutDashboard },
  { to: "/super-admin/shops", label: "Shops Directory", mobileLabel: "Shops", icon: Store },
  { to: "/super-admin/plans", label: "Plans & Matrix", mobileLabel: "Plans", icon: CreditCard },
  { to: "/super-admin/support", label: "Support Queue", mobileLabel: "Support", icon: LifeBuoy },
  { to: "/super-admin/recovery", label: "Recovery Queue", mobileLabel: "Recovery", icon: KeyRound },
  { to: "/super-admin/audit", label: "Audit Trail", mobileLabel: "Audit", icon: FileClock },
  { to: "/super-admin/settings", label: "Platform Settings", mobileLabel: "Settings", icon: Settings },
];

const ADMIN_PRIMARY_PATHS = new Set([
  "/super-admin/dashboard",
  "/super-admin/shops",
  "/super-admin/support",
]);

const AdminLayout = () => {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  useMobileViewport();
  const adminUser = getAdminSessionUser();

  const handleLogout = () => {
    clearAdminSession();
    navigate("/super-admin/login", { replace: true });
  };

  useEffect(() => {
    if (!sidebarOpen) return undefined;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const handleKeyDown = (e) => {
      if (e.key === "Escape") {
        setSidebarOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [sidebarOpen]);

  const mappedNav = NAV_ITEMS.map((item) => ({
    path: item.to,
    label: item.label,
    mobileLabel: item.mobileLabel,
    icon: item.icon,
  }));
  const mobilePrimaryItems = mappedNav.filter((item) => ADMIN_PRIMARY_PATHS.has(item.path));
  const mobileMoreItems = mappedNav.filter((item) => !ADMIN_PRIMARY_PATHS.has(item.path));

  return (
    <div className="sa-root sa-shell">
      <aside
        id="sa-admin-sidebar"
        className={`sa-sidebar ${sidebarOpen ? "open" : ""}`}
        aria-label="Super admin navigation"
      >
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

      {sidebarOpen && (
        <div
          className="sa-sidebar-overlay"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      <div className="sa-main-area">
        <header className="sa-topbar">
          <div className="sa-topbar-left">
            <button
              type="button"
              className="sa-mobile-menu-btn"
              onClick={() => setSidebarOpen((prev) => !prev)}
              aria-label="Toggle navigation"
              aria-expanded={sidebarOpen}
              aria-controls="sa-admin-sidebar"
            >
              <Menu size={18} />
            </button>
            <span className="sa-topbar-label">
              KANAKKU SAAS PLATFORM ADMINISTRATION
            </span>
          </div>

          <div className="sa-topbar-right">
            <div className="sa-admin-pill">
              <ShieldCheck size={15} color="#f5a623" />
              <span>
                <span className="sa-admin-pill-prefix">Admin: </span>
                <strong style={{ color: "#f1f5f9" }}>{adminUser?.username || "SuperAdmin"}</strong>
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

      <MobileBottomNav
        primaryItems={mobilePrimaryItems}
        moreItems={mobileMoreItems}
        pathname={location.pathname}
        variant="admin"
        workspaceLabel={adminUser?.username || "SuperAdmin"}
        workspaceBadge="Platform Admin"
        onLogout={handleLogout}
        logoutLabel="Exit Console"
      />
    </div>
  );
};

export default AdminLayout;
