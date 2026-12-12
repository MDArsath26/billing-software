import React, { useCallback, useEffect, useState } from "react";
import { Calendar, DollarSign, Download, Package, TrendingUp } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { EmptyState, LoadingSkeleton, StatusBadge, useToast } from "../../components/ui";
import { useAuth } from "../../context/AuthContext";
import api from "../../services/api";
import { formatLocalYyyyMmDd } from "../../utils/dateUtils";
import "./Reports.css";

const Reports = () => {
  const { hasPermission } = useAuth();
  const toast = useToast();
  const canViewProfit = hasPermission("reports.profit");
  const canExport = hasPermission("reports.export");

  const [activeTab, setActiveTab] = useState("sales");
  const [startDate, setStartDate] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() - 30);
    return formatLocalYyyyMmDd(d);
  });
  const [endDate, setEndDate] = useState(() => formatLocalYyyyMmDd(new Date()));
  const [loading, setLoading] = useState(true);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  const fetchReportData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      let endpoint = "";
      if (activeTab === "sales") {
        endpoint = `/api/reports/sales/?start_date=${startDate}&end_date=${endDate}`;
      } else if (activeTab === "inventory") {
        endpoint = "/api/reports/inventory/";
      } else if (activeTab === "profit" && canViewProfit) {
        endpoint = `/api/reports/profit/?start_date=${startDate}&end_date=${endDate}`;
      }
      if (endpoint) {
        const response = await api.get(endpoint);
        setData(response.data);
      }
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to load report.");
      setData(null);
    } finally {
      setLoading(false);
    }
  }, [activeTab, startDate, endDate, canViewProfit]);

  useEffect(() => {
    fetchReportData();
  }, [fetchReportData]);

  const handleExportCsv = async () => {
    try {
      let url = "";
      let filename = "report.csv";
      if (activeTab === "sales") {
        url = `/api/reports/sales/export/?start_date=${startDate}&end_date=${endDate}`;
        filename = "sales_report.csv";
      } else if (activeTab === "inventory") {
        url = "/api/reports/inventory/export/";
        filename = "inventory_report.csv";
      } else if (activeTab === "profit") {
        url = `/api/reports/profit/export/?start_date=${startDate}&end_date=${endDate}`;
        filename = "profit_report.csv";
      }
      const res = await api.get(url, { responseType: "blob" });
      const blobUrl = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement("a");
      link.href = blobUrl;
      link.setAttribute("download", filename);
      document.body.appendChild(link);
      link.click();
      link.remove();
      toast?.success?.(`Exported ${filename}`);
    } catch {
      const msg = "Failed to export CSV or permission denied.";
      setError(msg);
      toast?.error?.(msg);
    }
  };

  const applyDatePreset = (preset) => {
    const now = new Date();
    if (preset === "today") {
      const todayStr = formatLocalYyyyMmDd(now);
      setStartDate(todayStr);
      setEndDate(todayStr);
    } else if (preset === "7d") {
      const start = new Date(now);
      start.setDate(start.getDate() - 7);
      setStartDate(formatLocalYyyyMmDd(start));
      setEndDate(formatLocalYyyyMmDd(now));
    } else if (preset === "30d") {
      const start = new Date(now);
      start.setDate(start.getDate() - 30);
      setStartDate(formatLocalYyyyMmDd(start));
      setEndDate(formatLocalYyyyMmDd(now));
    } else if (preset === "month") {
      const start = new Date(now.getFullYear(), now.getMonth(), 1);
      setStartDate(formatLocalYyyyMmDd(start));
      setEndDate(formatLocalYyyyMmDd(now));
    }
  };

  const renderSalesTab = () => (
    <div className="report-content">
      <div className="stats-grid mb-6">
        <div className="stat-card">
          <div className="stat-icon bg-charcoal">
            <DollarSign size={24} />
          </div>
          <div className="stat-info">
            <h3>Gross Sales</h3>
            <p className="tabular-nums">₹{Number(data?.total_sales || 0).toFixed(2)}</p>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon bg-gold">
            <TrendingUp size={24} />
          </div>
          <div className="stat-info">
            <h3>Net Sales (After Returns)</h3>
            <p className="tabular-nums">₹{Number(data?.net_sales ?? data?.total_sales ?? 0).toFixed(2)}</p>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon bg-purple">
            <DollarSign size={24} />
          </div>
          <div className="stat-info">
            <h3>GST Collected ({data?.invoice_count || 0} bills)</h3>
            <p className="tabular-nums">₹{Number(data?.total_tax || 0).toFixed(2)}</p>
          </div>
        </div>
      </div>

      <div className="card p-6 mb-6" style={{ height: "340px" }}>
        <h3 className="text-lg font-semibold mb-4">Sales Trend</h3>
        <ResponsiveContainer width="100%" height="85%">
          <BarChart data={data?.chart_data || []}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="date" />
            <YAxis />
            <Tooltip />
            <Legend />
            <Bar dataKey="sales" fill="#f5a623" name="Sales (₹)" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="kn-reports-two-col">
        <div className="card p-6">
          <h3 className="text-lg font-semibold mb-3">By Payment Method</h3>
          {data?.payment_methods?.length > 0 ? (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Method</th>
                    <th>Bills</th>
                    <th className="text-right">Amount</th>
                  </tr>
                </thead>
                <tbody>
                  {data.payment_methods.map((pm) => (
                    <tr key={pm.method}>
                      <td className="font-semibold">{pm.method}</td>
                      <td>{pm.count}</td>
                      <td className="text-right font-bold tabular-nums">
                        ₹{Number(pm.amount).toFixed(2)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState
              icon={DollarSign}
              title="No payment breakdown"
              description="No sales recorded in the selected date range."
            />
          )}
        </div>

        <div className="card p-6">
          <h3 className="text-lg font-semibold mb-3">Top Selling Products</h3>
          {data?.top_products?.length > 0 ? (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Product</th>
                    <th>Qty</th>
                    <th className="text-right">Revenue</th>
                  </tr>
                </thead>
                <tbody>
                  {data.top_products.slice(0, 8).map((prod) => (
                    <tr key={prod.sku}>
                      <td>
                        <div className="font-medium">{prod.name}</div>
                        <div className="text-xs text-gray-500">{prod.sku}</div>
                      </td>
                      <td>{prod.qty}</td>
                      <td className="text-right font-bold tabular-nums">
                        ₹{Number(prod.revenue).toFixed(2)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState
              icon={Package}
              title="No product sales yet"
              description="Top-selling items will appear here once invoices are recorded."
            />
          )}
        </div>
      </div>
    </div>
  );

  const renderInventoryTab = () => (
    <div className="report-content">
      <div className="stats-grid mb-6">
        <div className="stat-card">
          <div className="stat-icon bg-blue">
            <Package size={24} />
          </div>
          <div className="stat-info">
            <h3>Active Products</h3>
            <p>{data?.product_count || 0}</p>
          </div>
        </div>
        {data?.total_cost_value !== undefined && (
          <div className="stat-card">
            <div className="stat-icon bg-orange">
              <DollarSign size={24} />
            </div>
            <div className="stat-info">
              <h3>Inventory Cost Value</h3>
              <p className="tabular-nums">₹{Number(data?.total_cost_value || 0).toFixed(2)}</p>
            </div>
          </div>
        )}
        <div className="stat-card">
          <div className="stat-icon bg-gold">
            <TrendingUp size={24} />
          </div>
          <div className="stat-info">
            <h3>Potential Sales Value</h3>
            <p className="tabular-nums">₹{Number(data?.total_sales_value || 0).toFixed(2)}</p>
          </div>
        </div>
      </div>

      <div className="card p-6">
        <h3 className="text-lg font-semibold mb-4">Product Valuation</h3>
        <div className="table-responsive">
          <table className="data-table">
            <thead>
              <tr>
                <th>Product</th>
                <th>SKU</th>
                <th className="text-center">Stock</th>
                {data?.total_cost_value !== undefined && (
                  <th className="text-right">Cost Price</th>
                )}
                <th className="text-right">Selling Price</th>
                {data?.total_cost_value !== undefined && (
                  <th className="text-right">Total Cost Value</th>
                )}
              </tr>
            </thead>
            <tbody>
              {data?.products?.map((p) => (
                <tr key={p.id}>
                  <td>{p.name}</td>
                  <td>{p.sku}</td>
                  <td className="text-center">
                    <StatusBadge
                      variant={
                        p.stock_qty < (data.low_stock_threshold || 5)
                          ? "danger"
                          : "neutral"
                      }
                    >
                      {p.stock_qty}
                    </StatusBadge>
                  </td>
                  {data?.total_cost_value !== undefined && (
                    <td className="text-right tabular-nums">
                      ₹{Number(p.cost_price || 0).toFixed(2)}
                    </td>
                  )}
                  <td className="text-right tabular-nums">
                    ₹{Number(p.selling_price || 0).toFixed(2)}
                  </td>
                  {data?.total_cost_value !== undefined && (
                    <td className="text-right font-medium tabular-nums">
                      ₹{Number(p.total_cost || 0).toFixed(2)}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );

  const renderProfitTab = () => (
    <div className="report-content">
      <div className="stats-grid mb-6">
        <div className="stat-card">
          <div className="stat-icon bg-charcoal">
            <DollarSign size={24} />
          </div>
          <div className="stat-info">
            <h3>Net Revenue (Excl. Tax)</h3>
            <p className="tabular-nums">₹{Number(data?.total_sales || 0).toFixed(2)}</p>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon bg-orange">
            <DollarSign size={24} />
          </div>
          <div className="stat-info">
            <h3>COGS (Historical Snapshot)</h3>
            <p className="tabular-nums">₹{Number(data?.total_cost || 0).toFixed(2)}</p>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon bg-gold">
            <TrendingUp size={24} />
          </div>
          <div className="stat-info">
            <h3>Gross Profit</h3>
            <p className="tabular-nums">₹{Number(data?.gross_profit || 0).toFixed(2)}</p>
            <small className="font-semibold" style={{ color: "#b45309" }}>
              {data?.total_sales > 0
                ? ((data.gross_profit / data.total_sales) * 100).toFixed(1)
                : 0}
              % Margin
            </small>
          </div>
        </div>
      </div>

      <div className="card p-6" style={{ height: "340px" }}>
        <h3 className="text-lg font-semibold mb-4">Profit Trend</h3>
        <ResponsiveContainer width="100%" height="85%">
          <LineChart data={data?.chart_data || []}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="date" />
            <YAxis />
            <Tooltip />
            <Legend />
            <Line type="monotone" dataKey="sales" stroke="#0f172a" name="Sales" strokeWidth={2} />
            <Line
              type="monotone"
              dataKey="profit"
              stroke="#f5a623"
              name="Profit"
              strokeWidth={2.5}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );

  return (
    <div className="page-container">
      <div className="page-header flex-wrap gap-3">
        <div>
          <h1>Reports &amp; Exports</h1>
          <p className="text-sm text-gray-500">
            Reconciled sales, inventory valuation, and margin analytics
          </p>
        </div>

        <div className="flex flex-wrap gap-2 items-center w-full sm:w-auto">
          {activeTab !== "inventory" && (
            <>
              <div className="kn-report-presets">
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => applyDatePreset("today")}>
                  Today
                </button>
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => applyDatePreset("7d")}>
                  7D
                </button>
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => applyDatePreset("30d")}>
                  30D
                </button>
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => applyDatePreset("month")}>
                  This Month
                </button>
              </div>
              <div className="kn-report-date-range">
                <Calendar size={16} className="text-gray-500" />
                <input
                  type="date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  style={{ width: "auto", border: "none", padding: "0" }}
                />
                <span className="text-gray-400">–</span>
                <input
                  type="date"
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                  style={{ width: "auto", border: "none", padding: "0" }}
                />
              </div>
            </>
          )}

          {canExport && (
            <button type="button" onClick={handleExportCsv} className="btn btn-gold">
              <Download size={16} />
              <span>Export CSV</span>
            </button>
          )}
        </div>
      </div>

      {error && <div className="kn-alert kn-alert--error">{error}</div>}

      <div className="report-tabs">
        <button
          type="button"
          className={`tab-btn ${activeTab === "sales" ? "active" : ""}`}
          onClick={() => setActiveTab("sales")}
        >
          Sales Report
        </button>
        <button
          type="button"
          className={`tab-btn ${activeTab === "inventory" ? "active" : ""}`}
          onClick={() => setActiveTab("inventory")}
        >
          Inventory Value
        </button>
        {canViewProfit && (
          <button
            type="button"
            className={`tab-btn ${activeTab === "profit" ? "active" : ""}`}
            onClick={() => setActiveTab("profit")}
          >
            Profit &amp; Loss
          </button>
        )}
      </div>

      <div className="report-body mt-6">
        {loading ? (
          <div className="flex flex-col gap-4">
            <LoadingSkeleton variant="cards" count={3} />
            <LoadingSkeleton variant="table" rows={5} />
          </div>
        ) : data ? (
          <>
            {activeTab === "sales" && renderSalesTab()}
            {activeTab === "inventory" && renderInventoryTab()}
            {activeTab === "profit" && canViewProfit && renderProfitTab()}
          </>
        ) : (
          <div className="card p-6">
            <EmptyState
              icon={TrendingUp}
              title="No report data available"
              description="Adjust your date range or record transactions to populate reports."
            />
          </div>
        )}
      </div>
    </div>
  );
};

export default Reports;
