import React from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  BarChart3,
  Boxes,
  HelpCircle,
  LayoutDashboard,
  LogOut,
  Package,
  PlusCircle,
  Receipt,
  Settings,
  Shield,
  Users,
  X,
} from "lucide-react";
import KanakkuLogo from "../Brand/KanakkuLogo";
import { useAuth } from "../../context/AuthContext";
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

  const navItems = [
    { path: "/dashboard", label: "Dashboard", icon: LayoutDashboard, visible: true },
    { path: "/sales/new", label: "POS Billing", icon: PlusCircle, visible: hasPermission("invoices.create") },
    { path: "/sales", label: "Sales & Returns", icon: Receipt, visible: hasPermission("invoices.read") },
    { path: "/products", label: "Products & Variants", icon: Package, visible: hasPermission("products.read") },
    { path: "/inventory", label: "Inventory & Ledger", icon: Boxes, visible: hasPermission("inventory.read") },
    { path: "/customers", label: "Customers", icon: Users, visible: hasPermission("customers.read") },
    { path: "/reports", label: "Reports & Exports", icon: BarChart3, visible: hasPermission("reports.sales") },
    { path: "/staff", label: "Staff & Roles", icon: Shield, visible: hasPermission("staff.read") },
    { path: "/settings", label: "Shop Settings", icon: Settings, visible: hasPermission("settings.read") },
    { path: "/help", label: "Plan, Export & Help", icon: HelpCircle, visible: true },
  ].filter((item) => item.visible);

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
            const isActive =
              item.path === "/sales"
                ? location.pathname === "/sales" ||
                  (location.pathname.startsWith("/sales/") && location.pathname !== "/sales/new")
                : location.pathname === item.path ||
                  (item.path !== "/dashboard" &&
                    item.path !== "/sales/new" &&
                    location.pathname.startsWith(`${item.path}/`));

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
          <Link to="/sales/new" className="kn-pos-cta" onClick={() => setIsSidebarOpen(false)}>
            <PlusCircle size={16} />
            <span>Quick POS Bill</span>
          </Link>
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
