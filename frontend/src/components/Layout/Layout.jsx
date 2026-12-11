import React, { useCallback, useEffect, useRef, useState } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Bell,
  CheckCheck,
  ChevronDown,
  HelpCircle,
  LogOut,
  Menu,
  Settings,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import {
  getStoreNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from "../../services/api";
import { useMobileViewport } from "../../hooks/useMobileViewport";
import MobileBottomNav from "../Navigation/MobileBottomNav";
import {
  buildMobileOwnerNav,
  isOwnerNavPathActive,
} from "../Navigation/ownerNavConfig";
import Sidebar from "./Sidebar";
import "./Layout.css";

const ROUTE_TITLES = [
  { prefix: "/dashboard", title: "Dashboard Overview" },
  { prefix: "/sales/new", title: "POS Checkout" },
  { prefix: "/sales", title: "Sales, Invoices & Returns" },
  { prefix: "/products", title: "Product Catalogue & Clothing Variants" },
  { prefix: "/inventory", title: "Inventory & Stock Ledger" },
  { prefix: "/customers", title: "Customers" },
  { prefix: "/reports", title: "Reports & Exports" },
  { prefix: "/staff", title: "Staff & Permissions" },
  { prefix: "/settings", title: "Shop Settings & GST" },
  { prefix: "/help", title: "Plan, Data Export & Support" },
];

const Layout = () => {
  const { user, logout, switchStore, hasPermission } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  useMobileViewport();
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifFilter, setNotifFilter] = useState("all");
  const [profileOpen, setProfileOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const notifRef = useRef(null);
  const profileRef = useRef(null);

  const loadNotifications = useCallback(async () => {
    if (!user?.active_store_id) return;
    try {
      const res = await getStoreNotifications();
      setNotifications(res.data?.results || []);
      setUnreadCount(res.data?.unread_count || 0);
    } catch {
      // Non-blocking
    }
  }, [user?.active_store_id]);

  useEffect(() => {
    let active = true;
    if (!user?.active_store_id) return undefined;
    getStoreNotifications()
      .then((res) => {
        if (!active) return;
        setNotifications(res.data?.results || []);
        setUnreadCount(res.data?.unread_count || 0);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user?.active_store_id]);

  const handleMarkRead = async (id) => {
    try {
      await markNotificationRead(id);
      setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
      setUnreadCount((prev) => Math.max(0, prev - 1));
    } catch {
      // Ignore
    }
  };

  const handleMarkAll = async () => {
    try {
      await markAllNotificationsRead();
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
    } catch {
      // Ignore
    }
  };

  useEffect(() => {
    if (!isSidebarOpen && !notifOpen && !profileOpen) return undefined;
    const handleKeyDown = (e) => {
      if (e.key === "Escape") {
        setIsSidebarOpen(false);
        setNotifOpen(false);
        setProfileOpen(false);
      }
    };
    const handleMouseDown = (e) => {
      if (notifOpen && notifRef.current && !notifRef.current.contains(e.target)) {
        setNotifOpen(false);
      }
      if (profileOpen && profileRef.current && !profileRef.current.contains(e.target)) {
        setProfileOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    document.addEventListener("mousedown", handleMouseDown);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("mousedown", handleMouseDown);
    };
  }, [isSidebarOpen, notifOpen, profileOpen]);

  useEffect(() => {
    if (!isSidebarOpen) return undefined;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prevOverflow;
    };
  }, [isSidebarOpen]);

  const activeStore =
    user?.stores?.find((s) => s.store_id === user.active_store_id) || user?.stores?.[0];
  const { primaryItems, moreItems } = buildMobileOwnerNav(user, hasPermission);

  const handleMobileLogout = () => {
    logout();
    navigate("/login");
  };

  const pageTitle =
    ROUTE_TITLES.find((r) => location.pathname.startsWith(r.prefix))?.title || "Kanakku Retail";

  const visibleNotifications =
    notifFilter === "unread" ? notifications.filter((n) => !n.is_read) : notifications;

  return (
    <div className="app-container">
      <Sidebar isSidebarOpen={isSidebarOpen} setIsSidebarOpen={setIsSidebarOpen} />

      <div className={`main-wrapper ${isSidebarOpen ? "sidebar-open" : ""}`}>
        <header className="top-header">
          <div className="kn-topbar-left">
            <button
              type="button"
              onClick={() => setIsSidebarOpen((prev) => !prev)}
              className="menu-btn"
              aria-label="Toggle navigation menu"
              aria-expanded={isSidebarOpen}
              aria-controls="kn-owner-sidebar"
            >
              <Menu size={22} />
            </button>
            <div className="kn-topbar-heading">
              {activeStore?.store_name && (
                <span className="kn-topbar-breadcrumb">{activeStore.store_name}</span>
              )}
              <span className="kn-topbar-title">{pageTitle}</span>
            </div>
          </div>

          <div className="kn-topbar-right">
            {user?.stores?.length > 1 && (
              <select
                value={user.active_store_id || ""}
                onChange={(e) => switchStore(e.target.value)}
                className="kn-store-select"
                aria-label="Switch active shop"
              >
                {user.stores.map((s) => (
                  <option key={s.store_id} value={s.store_id}>
                    {s.store_name} ({s.role})
                  </option>
                ))}
              </select>
            )}

            {user?.role && <span className="kn-role-pill">{user.role}</span>}

            <div className="relative" ref={notifRef}>
              <button
                type="button"
                className="kn-notif-btn"
                onClick={() => {
                  const next = !notifOpen;
                  setNotifOpen(next);
                  setProfileOpen(false);
                  if (next) loadNotifications();
                }}
                aria-label="Notifications"
                aria-expanded={notifOpen}
                aria-haspopup="dialog"
              >
                <Bell size={18} />
                {unreadCount > 0 && <span className="kn-notif-dot">{unreadCount}</span>}
              </button>

              {notifOpen && (
                <div className="kn-notif-popover" role="dialog" aria-label="Notifications">
                  <div className="flex items-center justify-between flex-wrap p-3 border-b bg-gray-50 gap-2">
                    <div className="flex items-center flex-wrap gap-2">
                      <span className="font-bold text-sm">Notifications</span>
                      <div className="kn-notif-tabs">
                        <button
                          type="button"
                          className={`kn-notif-tab ${notifFilter === "all" ? "active" : ""}`}
                          onClick={() => setNotifFilter("all")}
                        >
                          All
                        </button>
                        <button
                          type="button"
                          className={`kn-notif-tab ${notifFilter === "unread" ? "active" : ""}`}
                          onClick={() => setNotifFilter("unread")}
                        >
                          Unread ({unreadCount})
                        </button>
                      </div>
                    </div>
                    {unreadCount > 0 && (
                      <button
                        type="button"
                        onClick={handleMarkAll}
                        className="btn btn-secondary btn-sm"
                      >
                        <CheckCheck size={13} />
                        <span>Mark all</span>
                      </button>
                    )}
                  </div>
                  <div className="max-h-48 overflow-y-auto">
                    {visibleNotifications.length === 0 ? (
                      <div className="p-4 text-center text-sm text-gray-500">
                        {notifFilter === "unread" ? "No unread notifications." : "No notifications yet."}
                      </div>
                    ) : (
                      visibleNotifications.map((n) => (
                        <button
                          type="button"
                          key={n.id}
                          onClick={() => !n.is_read && handleMarkRead(n.id)}
                          className={`kn-notif-item ${!n.is_read ? "is-unread" : ""}`}
                          aria-label={
                            n.is_read
                              ? n.title
                              : `${n.title}. Unread notification. Activate to mark as read.`
                          }
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold text-sm text-gray-900">{n.title}</span>
                            {!n.is_read && <span className="kn-pill kn-pill--gold">New</span>}
                          </div>
                          <p className="text-xs text-gray-600 mt-1">{n.message}</p>
                        </button>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            <div className="relative" ref={profileRef}>
              <button
                type="button"
                className="kn-profile-btn"
                onClick={() => {
                  setProfileOpen((prev) => !prev);
                  setNotifOpen(false);
                }}
                aria-label="User account menu"
                aria-expanded={profileOpen}
                aria-haspopup="menu"
              >
                <span className="kn-profile-avatar" aria-hidden="true">
                  {(user?.full_name || user?.username || "K").slice(0, 1).toUpperCase()}
                </span>
                <span className="kn-profile-name">
                  {user?.full_name || user?.username || "Account"}
                </span>
                <ChevronDown size={14} className="text-gray-500" />
              </button>

              {profileOpen && (
                <div className="kn-profile-popover" role="menu" aria-label="Account menu">
                  <div className="kn-profile-popover-head">
                    <div className="font-bold text-sm">
                      {user?.full_name || user?.username}
                    </div>
                    <div className="text-xs text-gray-500">
                      {user?.email || user?.username} · {user?.role}
                    </div>
                  </div>
                  {hasPermission("settings.read") && (
                    <Link
                      to="/settings"
                      className="kn-profile-menu-item"
                      role="menuitem"
                      onClick={() => setProfileOpen(false)}
                    >
                      <Settings size={15} />
                      <span>Shop Settings</span>
                    </Link>
                  )}
                  <Link
                    to="/help"
                    className="kn-profile-menu-item"
                    role="menuitem"
                    onClick={() => setProfileOpen(false)}
                  >
                    <HelpCircle size={15} />
                    <span>Plan &amp; Support</span>
                  </Link>
                  <button
                    type="button"
                    className="kn-profile-menu-item is-danger"
                    role="menuitem"
                    onClick={() => {
                      setProfileOpen(false);
                      handleMobileLogout();
                    }}
                  >
                    <LogOut size={15} />
                    <span>Sign Out</span>
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="content-area">
          <Outlet />
        </main>
      </div>

      <MobileBottomNav
        primaryItems={primaryItems}
        moreItems={moreItems}
        pathname={location.pathname}
        isActiveFn={isOwnerNavPathActive}
        variant="owner"
        workspaceLabel={activeStore?.store_name || user?.username || "Kanakku Shop"}
        workspaceBadge={user?.role}
        storeSwitcher={{
          stores: user?.stores || [],
          activeStoreId: user?.active_store_id,
          onSwitchStore: switchStore,
        }}
        onLogout={handleMobileLogout}
        logoutLabel="Sign Out"
      />
    </div>
  );
};

export default Layout;
