import React, { useState } from "react";
import {
  AlertTriangle,
  BarChart3,
  Boxes,
  FileText,
  LayoutDashboard,
  Package,
  Receipt,
  Users,
} from "lucide-react";

const SAMPLE_BARS = [
  { day: "Mon", height: "42%" },
  { day: "Tue", height: "58%" },
  { day: "Wed", height: "50%" },
  { day: "Thu", height: "74%" },
  { day: "Fri", height: "66%" },
  { day: "Sat", height: "92%", peak: true },
];

const SAMPLE_INVOICES = [
  { id: "INV-1048", item: "Cotton Kurti • M", amount: "₹1,450" },
  { id: "INV-1047", item: "Linen Shirt • L", amount: "₹1,890" },
  { id: "INV-1046", item: "Denim Jeans • 32", amount: "₹2,200" },
];

const RAIL_LINKS = [
  { label: "Dashboard", icon: LayoutDashboard, active: true },
  { label: "New Sale", icon: Receipt },
  { label: "Products", icon: Package },
  { label: "Inventory", icon: Boxes },
  { label: "Invoices", icon: FileText },
  { label: "Customers", icon: Users },
  { label: "Reports", icon: BarChart3 },
];

const HeroDashboardPreview = () => {
  const [tilt, setTilt] = useState({ rotateX: 0, rotateY: 0 });

  const handleMouseMove = (event) => {
    if (
      typeof window === "undefined" ||
      !window.matchMedia("(hover: hover) and (pointer: fine)").matches ||
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    ) {
      return;
    }
    const rect = event.currentTarget.getBoundingClientRect();
    const x = (event.clientX - rect.left) / rect.width - 0.5;
    const y = (event.clientY - rect.top) / rect.height - 0.5;
    setTilt({
      rotateX: Number((-y * 4).toFixed(2)),
      rotateY: Number((x * 5).toFixed(2)),
    });
  };

  const resetTilt = () => setTilt({ rotateX: 0, rotateY: 0 });

  return (
    <div
      className="lp-preview-shell"
      onMouseMove={handleMouseMove}
      onMouseLeave={resetTilt}
    >
      <div
        className="lp-preview-card"
        style={{
          transform: `rotateX(${tilt.rotateX}deg) rotateY(${tilt.rotateY}deg)`,
        }}
        role="region"
        aria-label="Illustrative sample retail billing dashboard preview"
      >
        <div className="lp-preview-topbar">
          <div className="lp-preview-dots" aria-hidden="true">
            <span />
            <span />
            <span />
          </div>
          <span>Shop Workspace Preview</span>
          <span className="lp-preview-badge">Sample Data</span>
        </div>

        <div className="lp-preview-body">
          <aside className="lp-preview-rail" aria-hidden="true">
            {RAIL_LINKS.map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.label}
                  className={`lp-rail-item ${item.active ? "lp-rail-item--active" : ""}`}
                >
                  <Icon size={14} />
                  <span>{item.label}</span>
                </div>
              );
            })}
          </aside>

          <div className="lp-preview-main">
            <div className="lp-kpi-row">
              <div className="lp-kpi-box">
                <div className="lp-kpi-label">Today&apos;s Sales</div>
                <div className="lp-kpi-value">₹18,450</div>
              </div>
              <div className="lp-kpi-box">
                <div className="lp-kpi-label">Bills Created</div>
                <div className="lp-kpi-value">24</div>
              </div>
              <div className="lp-kpi-box">
                <div className="lp-kpi-label">Products</div>
                <div className="lp-kpi-value">412</div>
              </div>
              <div className="lp-kpi-box lp-kpi-box--warn">
                <div className="lp-kpi-label">Low Stock</div>
                <div className="lp-kpi-value">6 items</div>
              </div>
            </div>

            <div className="lp-preview-split">
              <div className="lp-mini-panel">
                <div className="lp-mini-panel-title">
                  <span>Weekly Sales</span>
                  <span>Illustrative</span>
                </div>
                <div className="lp-mini-bars" aria-hidden="true">
                  {SAMPLE_BARS.map((bar) => (
                    <div key={bar.day} className="lp-mini-bar-col">
                      <div
                        className={`lp-mini-bar ${bar.peak ? "lp-mini-bar--peak" : ""}`}
                        style={{ height: bar.height }}
                      />
                      <span className="lp-mini-bar-day">{bar.day}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="lp-mini-panel">
                <div className="lp-mini-panel-title">
                  <span>Recent Invoices</span>
                  <span>Synced</span>
                </div>
                <div className="lp-invoice-list">
                  {SAMPLE_INVOICES.map((inv) => (
                    <div key={inv.id} className="lp-invoice-row">
                      <span>
                        <strong>{inv.id}</strong> · {inv.item}
                      </span>
                      <strong>{inv.amount}</strong>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <div className="lp-low-stock-alert">
              <span style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem" }}>
                <AlertTriangle size={14} color="#b45309" aria-hidden="true" />
                <strong>Low Stock:</strong> Cotton Kurti (Size M) — 3 units left
              </span>
              <span style={{ color: "#1f8a5b", fontWeight: 700 }}>Stock tracked</span>
            </div>
          </div>
        </div>
      </div>

      <div className="lp-pos-overlay" aria-label="Sample POS bill card">
        <div className="lp-pos-head">
          <span>NEW SALE • POS BILL</span>
          <span className="lp-pos-pill">GST Optional</span>
        </div>
        <div className="lp-pos-items">
          <div className="lp-pos-item">
            <span>Linen Shirt (L) × 2</span>
            <span>₹1,980</span>
          </div>
          <div className="lp-pos-item">
            <span>Cotton Trouser (32) × 1</span>
            <span>₹1,260</span>
          </div>
        </div>
        <div className="lp-pos-total">
          <span>Sample Total</span>
          <span>₹3,240</span>
        </div>
      </div>
    </div>
  );
};

export default HeroDashboardPreview;
