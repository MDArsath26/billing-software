import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { LogOut, MoreHorizontal, Store, X } from "lucide-react";
import "./MobileBottomNav.css";

/**
 * Role-aware fixed mobile bottom navigation (< 768px) with an accessible More drawer.
 * Shared across Shop Owner/Manager/Cashier and Super Admin portals.
 */
const MobileBottomNav = ({
  primaryItems = [],
  moreItems = [],
  pathname = "",
  isActiveFn,
  variant = "owner",
  workspaceLabel = "",
  workspaceBadge = "",
  storeSwitcher = null,
  onLogout,
  logoutLabel = "Sign Out",
}) => {
  const [openPath, setOpenPath] = useState(null);
  const moreOpen = openPath === pathname;

  useEffect(() => {
    if (!moreOpen) return undefined;

    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const handleKeyDown = (e) => {
      if (e.key === "Escape") {
        setOpenPath(null);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [moreOpen]);

  const checkActive = (path) =>
    isActiveFn ? isActiveFn(pathname, path) : pathname === path || pathname.startsWith(`${path}/`);

  const moreHasActiveRoute = moreItems.some((item) => checkActive(item.path));
  const totalSlots = primaryItems.length + 1;

  return (
    <>
      {moreOpen && (
        <div
          className={`kn-more-sheet-backdrop ${variant === "admin" ? "is-admin" : ""}`}
          onClick={() => setOpenPath(null)}
          role="presentation"
        >
          <div
            className={`kn-more-sheet ${variant === "admin" ? "is-admin" : ""}`}
            role="dialog"
            aria-modal="true"
            aria-label="More navigation options"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="kn-more-sheet-handle" aria-hidden="true" />
            <div className="kn-more-sheet-header">
              <div className="kn-more-sheet-title-group">
                {workspaceLabel && (
                  <div className="kn-more-sheet-workspace">{workspaceLabel}</div>
                )}
                {workspaceBadge && (
                  <span className="kn-more-sheet-badge">{workspaceBadge}</span>
                )}
              </div>
              <button
                type="button"
                className="kn-more-sheet-close"
                onClick={() => setOpenPath(null)}
                aria-label="Close navigation sheet"
              >
                <X size={20} />
              </button>
            </div>

            {storeSwitcher && storeSwitcher.stores?.length > 1 && (
              <div className="kn-more-store-switcher">
                <label htmlFor="kn-mobile-store-select" className="kn-more-store-label">
                  <Store size={14} />
                  <span>Active Shop</span>
                </label>
                <select
                  id="kn-mobile-store-select"
                  value={storeSwitcher.activeStoreId || ""}
                  onChange={(e) => {
                    storeSwitcher.onSwitchStore(e.target.value);
                    setOpenPath(null);
                  }}
                  className="kn-more-store-select"
                >
                  {storeSwitcher.stores.map((s) => (
                    <option key={s.store_id} value={s.store_id}>
                      {s.store_name} ({s.role})
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div className="kn-more-grid">
              {moreItems.map((item) => {
                const Icon = item.icon;
                const active = checkActive(item.path);
                return (
                  <Link
                    key={item.path}
                    to={item.path}
                    className={`kn-more-item ${active ? "active" : ""}`}
                    onClick={() => setOpenPath(null)}
                  >
                    <span className="kn-more-item-icon">
                      <Icon size={20} />
                    </span>
                    <span className="kn-more-item-label">{item.label}</span>
                  </Link>
                );
              })}
            </div>

            {onLogout && (
              <div className="kn-more-sheet-footer">
                <button
                  type="button"
                  onClick={() => {
                    setOpenPath(null);
                    onLogout();
                  }}
                  className="kn-more-logout-btn"
                >
                  <LogOut size={18} />
                  <span>{logoutLabel}</span>
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      <nav
        className={`kn-bottom-nav ${variant === "admin" ? "is-admin" : ""}`}
        style={{ "--kn-nav-cols": totalSlots }}
        aria-label="Mobile quick navigation"
      >
        {primaryItems.map((item) => {
          const Icon = item.icon;
          const active = checkActive(item.path);
          return (
            <Link
              key={item.path}
              to={item.path}
              className={`kn-bottom-nav-item ${active ? "active" : ""} ${
                item.isPrimaryAction ? "is-cta" : ""
              }`}
              aria-current={active ? "page" : undefined}
            >
              <span className="kn-bottom-nav-icon">
                <Icon size={item.isPrimaryAction ? 20 : 19} />
              </span>
              <span className="kn-bottom-nav-label">
                {item.mobileLabel || item.label}
              </span>
            </Link>
          );
        })}

        <button
          type="button"
          className={`kn-bottom-nav-item ${moreOpen || moreHasActiveRoute ? "active" : ""}`}
          onClick={() => setOpenPath((prev) => (prev === pathname ? null : pathname))}
          aria-expanded={moreOpen}
          aria-haspopup="dialog"
        >
          <span className="kn-bottom-nav-icon">
            <MoreHorizontal size={19} />
          </span>
          <span className="kn-bottom-nav-label">More</span>
        </button>
      </nav>
    </>
  );
};

export default MobileBottomNav;
