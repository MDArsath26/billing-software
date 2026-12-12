import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Calendar, Eye, Plus, Receipt, RotateCcw } from "lucide-react";
import { EmptyState, LoadingSkeleton, SearchInput, StatusBadge } from "../../components/ui";
import { useAuth } from "../../context/AuthContext";
import api from "../../services/api";
import { formatLocalYyyyMmDd } from "../../utils/dateUtils";
import "./Sales.css";

const InvoiceList = () => {
  const { hasPermission } = useAuth();
  const canCreate = hasPermission("invoices.create");

  const [tab, setTab] = useState("invoices"); // invoices | returns
  const [invoices, setInvoices] = useState([]);
  const [returnsList, setReturnsList] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [invRes, retRes] = await Promise.all([
        api.get("/api/invoices/", {
          params: statusFilter !== "ALL" ? { status: statusFilter } : {},
        }),
        api.get("/api/invoices/returns/"),
      ]);
      setInvoices(invRes.data);
      setReturnsList(retRes.data);
    } catch {
      // Handled gracefully
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const matchesDateRange = (isoDate) => {
    if (!startDate && !endDate) return true;
    if (!isoDate) return false;
    const dayStr = formatLocalYyyyMmDd(isoDate);
    if (!dayStr) return false;
    if (startDate && dayStr < startDate) return false;
    if (endDate && dayStr > endDate) return false;
    return true;
  };

  const filteredInvoices = invoices.filter((inv) => {
    if (!matchesDateRange(inv.created_at)) return false;
    const q = searchTerm.toLowerCase();
    return (
      inv.invoice_no.toLowerCase().includes(q) ||
      (inv.customer_name && inv.customer_name.toLowerCase().includes(q)) ||
      (inv.customer_phone && inv.customer_phone.includes(q))
    );
  });

  const statusVariant = (st) => {
    if (st === "CANCELLED") return "danger";
    if (st === "RETURNED" || st === "PARTIALLY_RETURNED") return "warning";
    return "neutral";
  };

  return (
    <div className="page-container">
      <div className="page-header flex-wrap gap-3">
        <div>
          <h1>Sales, Invoices &amp; Returns</h1>
          <p className="text-sm text-gray-500">
            Immutable financial invoices, credit notes, and print history
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className={`btn ${tab === "invoices" ? "btn-primary" : "btn-secondary"}`}
            onClick={() => setTab("invoices")}
          >
            Invoices ({invoices.length})
          </button>
          <button
            type="button"
            className={`btn ${tab === "returns" ? "btn-primary" : "btn-secondary"}`}
            onClick={() => setTab("returns")}
          >
            <RotateCcw size={15} />
            <span>Returns &amp; Credit Notes ({returnsList.length})</span>
          </button>
          {canCreate && (
            <Link to="/sales/new" className="btn btn-gold">
              <Plus size={18} />
              <span>New POS Bill</span>
            </Link>
          )}
        </div>
      </div>

      {tab === "invoices" ? (
        <>
          <div className="table-controls flex-wrap gap-3">
            <SearchInput
              placeholder="Search invoice #, customer, or phone..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />

            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="kn-filter-select"
              aria-label="Filter by status"
            >
              <option value="ALL">All Statuses</option>
              <option value="COMPLETED">Completed</option>
              <option value="PARTIALLY_RETURNED">Partially Returned</option>
              <option value="RETURNED">Returned</option>
              <option value="CANCELLED">Cancelled</option>
            </select>

            <div className="flex flex-wrap items-center gap-2">
              <Calendar size={15} className="text-gray-500" />
              <input
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                aria-label="From date"
                style={{ width: "auto" }}
              />
              <span className="text-gray-400">–</span>
              <input
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                aria-label="To date"
                style={{ width: "auto" }}
              />
            </div>
          </div>

          <div className="card">
            {loading ? (
              <div className="p-4">
                <LoadingSkeleton variant="table" rows={6} />
              </div>
            ) : filteredInvoices.length === 0 ? (
              <div className="p-6">
                <EmptyState
                  icon={Receipt}
                  title="No invoices found"
                  description="Adjust your search, status, or date filters, or create a new POS bill."
                />
              </div>
            ) : (
              <div className="table-responsive">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Invoice #</th>
                      <th>Customer</th>
                      <th>Status</th>
                      <th>Payment</th>
                      <th>Total</th>
                      <th>View / Return</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredInvoices.map((inv) => (
                      <tr key={inv.id}>
                        <td className="text-xs text-gray-500">
                          {new Date(inv.created_at).toLocaleDateString()}
                        </td>
                        <td className="font-semibold tabular-nums">{inv.invoice_no}</td>
                        <td>
                          <div>{inv.customer_name || "Walk-in"}</div>
                          {inv.customer_phone && (
                            <div className="text-xs text-gray-500">{inv.customer_phone}</div>
                          )}
                        </td>
                        <td>
                          <StatusBadge variant={statusVariant(inv.status)}>
                            {inv.status || "COMPLETED"}
                          </StatusBadge>
                        </td>
                        <td>
                          <div className="flex flex-wrap gap-1 items-center">
                            <span className="kn-pill kn-pill--neutral">{inv.payment_method}</span>
                            {inv.payment_tracking_initialized && inv.payment_status && (
                              <StatusBadge
                                variant={
                                  inv.payment_status === "PAID" ||
                                  inv.payment_status === "PARTIALLY_REFUNDED"
                                    ? "warning"
                                    : inv.payment_status === "PARTIAL"
                                    ? "info"
                                    : inv.payment_status === "REFUNDED"
                                    ? "danger"
                                    : "neutral"
                                }
                              >
                                {inv.payment_status.replace(/_/g, " ")}
                              </StatusBadge>
                            )}
                          </div>
                        </td>
                        <td className="font-bold tabular-nums">
                          ₹{parseFloat(inv.total).toFixed(2)}
                        </td>
                        <td>
                          <Link
                            to={`/sales/${inv.id}`}
                            className="btn btn-secondary btn-sm"
                            title="View, Print, or Process Return"
                          >
                            <Eye size={14} />
                            <span>Open</span>
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      ) : (
        <div className="card">
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Credit Note #</th>
                  <th>Invoice #</th>
                  <th>Type</th>
                  <th>Reason</th>
                  <th>Refund</th>
                </tr>
              </thead>
              <tbody>
                {returnsList.length > 0 ? (
                  returnsList.map((ret) => (
                    <tr key={ret.id}>
                      <td className="text-xs text-gray-500">
                        {ret.created_at ? new Date(ret.created_at).toLocaleDateString() : "-"}
                      </td>
                      <td className="font-semibold">{ret.return_no}</td>
                      <td>
                        <Link to={`/sales/${ret.invoice_id}`} className="text-blue-600 font-medium">
                          {ret.invoice_no}
                        </Link>
                      </td>
                      <td>
                        <span className="kn-pill kn-pill--warning">{ret.return_type}</span>
                      </td>
                      <td className="text-sm">{ret.reason}</td>
                      <td className="font-bold text-red-500 tabular-nums">
                        -₹{parseFloat(ret.total_refund).toFixed(2)}
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={6} className="text-center p-6 text-gray-500">
                      No returns or cancellations recorded yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};

export default InvoiceList;
