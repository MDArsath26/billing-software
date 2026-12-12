import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Boxes,
  Calendar,
  DollarSign,
  Package,
  Plus,
  ShoppingCart,
  Sparkles,
  TrendingUp,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { EmptyState, LoadingSkeleton, StatusBadge } from "../../components/ui";
import { useAuth } from "../../context/AuthContext";
import api, { getStoreEntitlements } from "../../services/api";
import "./Dashboard.css";

const StatCard = ({ title, value, subtext, icon, color }) => (
  <div className="stat-card">
    <div className={`stat-icon ${color}`}>{icon}</div>
    <div className="stat-info">
      <h3>{title}</h3>
      <p className="tabular-nums">{value}</p>
      {subtext && <span className="stat-subtext">{subtext}</span>}
    </div>
  </div>
);

const Dashboard = () => {
  const { hasPermission } = useAuth();
  const [days, setDays] = useState(7);
  const [stats, setStats] = useState({
    today_sales: 0,
    today_invoices: 0,
    today_date: "",
    total_revenue: 0,
    total_invoices: 0,
    total_products: 0,
    total_customers: 0,
    low_stock_products: [],
    daily_sales: [],
    recent_invoices: [],
  });
  const [entitlements, setEntitlements] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([
      api.get(`/api/reports/dashboard/?days=${days}`),
      getStoreEntitlements().catch(() => ({ data: null })),
    ])
      .then(([dashRes, entRes]) => {
        if (!active) return;
        setError("");
        setStats(dashRes.data);
        setEntitlements(entRes.data);
      })
      .catch(() => {
        if (active) setError("Failed to load dashboard metrics. Please try again.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [days]);

  if (loading) {
    return (
      <div className="page-container">
        <div className="page-header flex-wrap gap-3">
          <div>
            <h1>Shop Overview</h1>
            <p className="text-sm text-gray-500">
              Live billing, stock alerts, and daily sales performance
            </p>
          </div>
        </div>
        <LoadingSkeleton variant="cards" count={5} />
        <div className="mt-6">
          <LoadingSkeleton variant="table" rows={5} />
        </div>
      </div>
    );
  }

  return (
    <div className="page-container">
      <div className="page-header flex-wrap gap-3">
        <div>
          <h1>Shop Overview</h1>
          <p className="text-sm text-gray-500">
            Live billing, stock alerts, and daily sales performance
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Calendar size={16} className="text-gray-500" />
          <select
            value={days}
            onChange={(e) => {
              setError("");
              setLoading(true);
              setDays(Number(e.target.value));
            }}
            style={{ width: "auto" }}
            aria-label="Date range"
          >
            <option value={7}>Last 7 Days</option>
            <option value={14}>Last 14 Days</option>
            <option value={30}>Last 30 Days</option>
          </select>
          {hasPermission("invoices.create") && (
            <Link to="/sales/new" className="btn btn-gold">
              <Plus size={16} />
              <span>New POS Bill</span>
            </Link>
          )}
        </div>
      </div>

      {error && <div className="kn-alert kn-alert--error mb-4">{error}</div>}

      <div className="kn-dash-quick-actions" aria-label="Quick actions">
        {hasPermission("invoices.create") && (
          <Link to="/sales/new" className="kn-dash-quick-chip">
            <ShoppingCart size={15} />
            <span>POS Checkout</span>
          </Link>
        )}
        {hasPermission("products.write") && (
          <Link to="/products/new" className="kn-dash-quick-chip">
            <Package size={15} />
            <span>Add Item</span>
          </Link>
        )}
        {hasPermission("inventory.read") && (
          <Link to="/inventory" className="kn-dash-quick-chip">
            <Boxes size={15} />
            <span>Stock &amp; Ledger</span>
          </Link>
        )}
        {hasPermission("reports.sales") && (
          <Link to="/reports" className="kn-dash-quick-chip">
            <BarChart3 size={15} />
            <span>Sales Reports</span>
          </Link>
        )}
      </div>

      {entitlements?.status === "TRIAL" && (
        <div className="kn-alert kn-alert--info flex justify-between items-center flex-wrap mb-4">
          <div className="flex items-center gap-2">
            <Sparkles size={17} color="#0284c7" />
            <span>
              <strong>14-Day Premium Trial Active:</strong> {entitlements.trial_days_remaining} day(s)
              remaining on {entitlements.plan_name}. No card required.
            </span>
          </div>
          <Link to="/help" className="btn btn-secondary btn-sm">
            View Plan Details
          </Link>
        </div>
      )}

      <div className="stats-grid">
        <StatCard
          title="Today's Sales"
          value={`₹${parseFloat(stats.today_sales || 0).toLocaleString("en-IN", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
          })}`}
          subtext={`${stats.today_invoices || 0} bill(s) today`}
          icon={<TrendingUp size={24} />}
          color="bg-gold"
        />
        <StatCard
          title="Net Sales Revenue"
          value={`₹${parseFloat(stats.total_revenue || 0).toLocaleString("en-IN", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
          })}`}
          icon={<DollarSign size={24} />}
          color="bg-charcoal"
        />
        <StatCard
          title="Customers"
          value={stats.total_customers || 0}
          icon={<Users size={24} />}
          color="bg-orange"
        />
        <StatCard
          title="Completed Invoices"
          value={stats.total_invoices || 0}
          icon={<ShoppingCart size={24} />}
          color="bg-purple"
        />
        <StatCard
          title="Active Products"
          value={stats.total_products || 0}
          icon={<Package size={24} />}
          color="bg-blue"
        />
      </div>

      <div className="dashboard-content-grid mt-6">
        <div className="card p-6 chart-container">
          <h2 className="text-lg font-semibold mb-4 flex items-center gap-2">
            <TrendingUp size={20} color="#f5a623" />
            <span>Last {days} Days Revenue</span>
          </h2>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={stats.daily_sales}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis
                  dataKey="date"
                  tickFormatter={(str) => {
                    const date = new Date(str);
                    return `${date.getDate()}/${date.getMonth() + 1}`;
                  }}
                  tick={{ fontSize: 12 }}
                />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip
                  formatter={(value) => [`₹${Number(value).toFixed(2)}`, "Revenue"]}
                  labelFormatter={(label) => new Date(label).toLocaleDateString()}
                />
                <Bar dataKey="revenue" fill="#f5a623" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-6">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-lg font-semibold mb-0 flex items-center gap-2">
              <AlertTriangle size={20} className="text-orange-500" />
              <span>Low Stock Alerts</span>
            </h2>
            <Link to="/inventory" className="text-sm font-semibold" style={{ color: "#b45309" }}>
              Manage Stock
            </Link>
          </div>
          {stats.low_stock_products?.length > 0 ? (
            <div className="low-stock-list">
              {stats.low_stock_products.map((p) => (
                <div key={p.id} className="low-stock-item">
                  <div>
                    <div className="font-medium">{p.name}</div>
                    <div className="text-sm text-gray-500">{p.sku}</div>
                  </div>
                  <div className="stock-badge tabular-nums">{p.stock_qty} left</div>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState
              icon={Package}
              title="All items stocked"
              description="No products are currently below your low-stock threshold."
            />
          )}
        </div>
      </div>

      <div className="card p-6 mt-6">
        <div className="flex justify-between items-center mb-4">
          <h2 className="text-lg font-semibold mb-0">Recent Invoices</h2>
          <Link to="/sales" className="btn btn-secondary btn-sm">
            <span>View All</span>
            <ArrowRight size={14} />
          </Link>
        </div>
        {stats.recent_invoices?.length > 0 ? (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Invoice #</th>
                  <th>Customer</th>
                  <th>Status</th>
                  <th className="text-right">Total</th>
                </tr>
              </thead>
              <tbody>
                {stats.recent_invoices.map((inv) => (
                  <tr key={inv.id}>
                    <td className="font-semibold">
                      <Link to={`/sales/${inv.id}`} style={{ color: "#0f172a", textDecoration: "underline" }}>
                        {inv.invoice_no}
                      </Link>
                    </td>
                    <td>{inv.customer_name || "Walk-in"}</td>
                    <td>
                      <StatusBadge
                        variant={
                          inv.status === "CANCELLED"
                            ? "danger"
                            : inv.status?.includes("RETURN")
                            ? "warning"
                            : "neutral"
                        }
                      >
                        {inv.status || "COMPLETED"}
                      </StatusBadge>
                    </td>
                    <td className="text-right font-bold tabular-nums">
                      ₹{Number(inv.total || 0).toFixed(2)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            icon={ShoppingCart}
            title="No invoices recorded yet"
            description="Create your first POS bill to see live sales activity here."
          />
        )}
      </div>
    </div>
  );
};

export default Dashboard;
