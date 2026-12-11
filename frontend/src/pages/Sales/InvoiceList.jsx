import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Eye, Plus, RotateCcw, Search } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import api from "../../services/api";
import "../Products/Products.css";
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

  const filteredInvoices = invoices.filter((inv) => {
    const q = searchTerm.toLowerCase();
    return (
      inv.invoice_no.toLowerCase().includes(q) ||
      (inv.customer_name && inv.customer_name.toLowerCase().includes(q)) ||
      (inv.customer_phone && inv.customer_phone.includes(q))
    );
  });

  const statusPillClass = (st) => {
    if (st === "CANCELLED") return "kn-pill kn-pill--danger";
    if (st === "RETURNED" || st === "PARTIALLY_RETURNED") return "kn-pill kn-pill--warning";
    return "kn-pill kn-pill--success";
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
            <div className="search-wrapper">
              <Search size={18} className="search-icon" />
              <input
                type="text"
                placeholder="Search invoice #, customer, or phone..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
              />
            </div>

            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="kn-filter-select"
            >
              <option value="ALL">All Statuses</option>
              <option value="COMPLETED">Completed</option>
              <option value="PARTIALLY_RETURNED">Partially Returned</option>
              <option value="RETURNED">Returned</option>
              <option value="CANCELLED">Cancelled</option>
            </select>
          </div>

          <div className="card">
            {loading ? (
              <div className="p-6 text-center text-gray-500">Loading invoices...</div>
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
                    {filteredInvoices.length > 0 ? (
                      filteredInvoices.map((inv) => (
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
                            <span className={statusPillClass(inv.status)}>
                              {inv.status || "COMPLETED"}
                            </span>
                          </td>
                          <td>
                            <div className="flex flex-wrap gap-1 items-center">
                              <span className="kn-pill kn-pill--neutral">{inv.payment_method}</span>
                              {inv.payment_tracking_initialized && inv.payment_status && (
                                <span
                                  className={`kn-pill ${
                                    inv.payment_status === "PAID" ||
                                    inv.payment_status === "PARTIALLY_REFUNDED"
                                      ? "kn-pill--warning"
                                      : inv.payment_status === "PARTIAL"
                                      ? "kn-pill--info"
                                      : inv.payment_status === "REFUNDED"
                                      ? "kn-pill--danger"
                                      : "kn-pill--neutral"
                                  }`}
                                >
                                  {inv.payment_status.replace(/_/g, " ")}
                                </span>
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
                      ))
                    ) : (
                      <tr>
                        <td colSpan={7} className="text-center p-6 text-gray-500">
                          No invoices found
                        </td>
                      </tr>
                    )}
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
