import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  Calendar,
  DollarSign,
  Package,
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

  useEffect(() => {
    let active = true;
    Promise.all([
      api.get(`/api/reports/dashboard/?days=${days}`),
      getStoreEntitlements().catch(() => ({ data: null })),
    ])
      .then(([dashRes, entRes]) => {
        if (!active) return;
        setStats(dashRes.data);
        setEntitlements(entRes.data);
      })
      .catch(() => {})
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [days]);

  if (loading) return <div className="page-container">Loading Kanakku dashboard...</div>;

  return (
    <div className="page-container">
      <div className="page-header flex-wrap gap-3">
        <div>
          <h1>Shop Overview</h1>
          <p className="text-sm text-gray-500">
            Live billing, stock alerts, and daily sales performance
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Calendar size={16} className="text-gray-500" />
          <select
            value={days}
            onChange={(e) => {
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
          <Link to="/sales/new" className="btn btn-primary">
            New POS Bill
          </Link>
        </div>
      </div>

      {entitlements?.status === "TRIAL" && (
        <div className="kn-alert kn-alert--info flex justify-between items-center flex-wrap">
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
          color="bg-green"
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
            <TrendingUp size={20} color="#0ea5e9" />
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
                <Bar dataKey="revenue" fill="#0ea5e9" radius={[6, 6, 0, 0]} />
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
            <Link to="/inventory" className="text-sm text-blue-600 font-semibold">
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
            <div className="text-gray-500 text-center py-4">
              All products are well stocked!
            </div>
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
                      <Link to={`/sales/${inv.id}`} className="text-blue-600">
                        {inv.invoice_no}
                      </Link>
                    </td>
                    <td>{inv.customer_name}</td>
                    <td>
                      <span
                        className={`kn-pill ${
                          inv.status === "CANCELLED"
                            ? "kn-pill--danger"
                            : inv.status?.includes("RETURN")
                            ? "kn-pill--warning"
                            : "kn-pill--success"
                        }`}
                      >
                        {inv.status || "COMPLETED"}
                      </span>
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
          <div className="text-gray-500 text-sm">No invoices recorded yet.</div>
        )}
      </div>
    </div>
  );
};

export default Dashboard;
