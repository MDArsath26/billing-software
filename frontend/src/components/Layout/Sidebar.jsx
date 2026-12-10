import React from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { LogOut, PlusCircle, X } from "lucide-react";
import KanakkuLogo from "../Brand/KanakkuLogo";
import { useAuth } from "../../context/AuthContext";
import {
  getOwnerNavItems,
  isOwnerNavPathActive,
} from "../Navigation/ownerNavConfig";
import "./Layout.css";

const Sidebar = ({ isSidebarOpen, setIsSidebarOpen }) => {
  const { user, logout, hasPermission } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  const activeStore = user?.stores?.find((s) => s.store_id === user.active_store_id) || user?.stores?.[0];
  const navItems = getOwnerNavItems(hasPermission);

  return (
    <>
      <aside
        id="kn-owner-sidebar"
        className={`sidebar ${isSidebarOpen ? "open" : ""}`}
        aria-label="Shop owner navigation"
      >
        <div className="sidebar-header">
          <KanakkuLogo dark subtitle="Retail Workspace" />
          <button
            type="button"
            className="close-sidebar-btn"
            onClick={() => setIsSidebarOpen(false)}
            aria-label="Close navigation"
          >
            <X size={20} />
          </button>
        </div>

        {activeStore && (
          <div className="kn-store-card">
            <div className="kn-store-name">{activeStore.store_name}</div>
            <div className="kn-store-meta">
              <span>/{activeStore.slug}</span>
              <span className="kn-trial-chip">{activeStore.status}</span>
            </div>
          </div>
        )}

        <nav className="sidebar-nav">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = isOwnerNavPathActive(location.pathname, item.path);

            return (
              <Link
                key={item.path}
                to={item.path}
                className={`nav-item ${isActive ? "active" : ""}`}
                onClick={() => setIsSidebarOpen(false)}
              >
                <span className="icon-wrapper">
                  <Icon size={18} />
                </span>
                <span className="link-text">{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          {hasPermission("invoices.create") && (
            <Link to="/sales/new" className="kn-pos-cta" onClick={() => setIsSidebarOpen(false)}>
              <PlusCircle size={16} />
              <span>Quick POS Bill</span>
            </Link>
          )}
          <button type="button" onClick={handleLogout} className="nav-item logout-item">
            <span className="icon-wrapper">
              <LogOut size={18} />
            </span>
            <span className="link-text">Sign Out</span>
          </button>
        </div>
      </aside>

      {isSidebarOpen && (
        <div className="sidebar-overlay" onClick={() => setIsSidebarOpen(false)} />
      )}
    </>
  );
};

export default Sidebar;
