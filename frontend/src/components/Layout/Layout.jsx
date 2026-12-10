import React, { useCallback, useEffect, useState } from "react";
import { Outlet, useLocation, useNavigate } from "react-router-dom";
import { Bell, CheckCheck, Menu } from "lucide-react";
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
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);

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
    if (!isSidebarOpen && !notifOpen) return undefined;
    const handleKeyDown = (e) => {
      if (e.key === "Escape") {
        setIsSidebarOpen(false);
        setNotifOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isSidebarOpen, notifOpen]);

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
            <span className="kn-topbar-title">{pageTitle}</span>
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

            <div className="relative">
              <button
                type="button"
                className="kn-notif-btn"
                onClick={() => {
                  const next = !notifOpen;
                  setNotifOpen(next);
                  if (next) loadNotifications();
                }}
                aria-label="Notifications"
              >
                <Bell size={18} />
                {unreadCount > 0 && <span className="kn-notif-dot">{unreadCount}</span>}
              </button>

              {notifOpen && (
                <div className="kn-notif-popover">
                  <div className="flex items-center justify-between p-3 border-b bg-gray-50">
                    <span className="font-bold text-sm">Notifications</span>
                    {unreadCount > 0 && (
                      <button
                        type="button"
                        onClick={handleMarkAll}
                        className="btn btn-secondary btn-sm"
                      >
                        <CheckCheck size={13} />
                        <span>Mark all read</span>
                      </button>
                    )}
                  </div>
                  <div className="max-h-48 overflow-y-auto">
                    {notifications.length === 0 ? (
                      <div className="p-4 text-center text-sm text-gray-500">
                        No notifications yet.
                      </div>
                    ) : (
                      notifications.map((n) => (
                        <div
                          key={n.id}
                          onClick={() => !n.is_read && handleMarkRead(n.id)}
                          className="p-3 border-b cursor-pointer"
                          style={{
                            background: n.is_read ? "#ffffff" : "#f0f9ff",
                          }}
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-semibold text-sm">{n.title}</span>
                            {!n.is_read && <span className="kn-pill kn-pill--info">New</span>}
                          </div>
                          <p className="text-xs text-gray-600 mt-1">{n.message}</p>
                        </div>
                      ))
                    )}
                  </div>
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
