import React, { useMemo, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ChevronDown, LogOut, PlusCircle, X } from "lucide-react";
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
  const [collapsedGroups, setCollapsedGroups] = useState({});

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  const activeStore = user?.stores?.find((s) => s.store_id === user.active_store_id) || user?.stores?.[0];
  const navItems = getOwnerNavItems(hasPermission);

  const groupedNav = useMemo(() => {
    const groups = [];
    const byName = new Map();
    for (const item of navItems) {
      const groupName = item.group || "Workspace";
      if (!byName.has(groupName)) {
        const entry = { name: groupName, items: [] };
        byName.set(groupName, entry);
        groups.push(entry);
      }
      byName.get(groupName).items.push(item);
    }
    return groups;
  }, [navItems]);

  const toggleGroup = (name) => {
    setCollapsedGroups((prev) => ({ ...prev, [name]: !prev[name] }));
  };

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
          {groupedNav.map((group) => {
            const isCollapsed = Boolean(collapsedGroups[group.name]);
            return (
              <div key={group.name} className="kn-nav-group">
                <button
                  type="button"
                  className="kn-nav-group-toggle"
                  onClick={() => toggleGroup(group.name)}
                  aria-expanded={!isCollapsed}
                >
                  <span>{group.name}</span>
                  <ChevronDown
                    size={13}
                    className={`kn-nav-group-chevron ${isCollapsed ? "is-collapsed" : ""}`}
                  />
                </button>
                {!isCollapsed && (
                  <div className="kn-nav-group-items">
                    {group.items.map((item) => {
                      const Icon = item.icon;
                      const isActive = isOwnerNavPathActive(location.pathname, item.path);
                      return (
                        <Link
                          key={item.path}
                          to={item.path}
                          className={`nav-item ${isActive ? "active" : ""}`}
                          aria-current={isActive ? "page" : undefined}
                          onClick={() => setIsSidebarOpen(false)}
                        >
                          <span className="icon-wrapper">
                            <Icon size={18} />
                          </span>
                          <span className="link-text">{item.label}</span>
                        </Link>
                      );
                    })}
                  </div>
                )}
              </div>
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
          {user && (
            <div className="kn-sidebar-user">
              <div className="kn-sidebar-user-avatar" aria-hidden="true">
                {(user.full_name || user.username || "K").slice(0, 1).toUpperCase()}
              </div>
              <div className="kn-sidebar-user-meta">
                <div className="kn-sidebar-user-name">{user.full_name || user.username}</div>
                <div className="kn-sidebar-user-role">{user.role || "OWNER"}</div>
              </div>
            </div>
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
