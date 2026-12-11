import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Download, Edit, History, Plus, Search, Trash2, X } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import api from "../../services/api";
import "./Customers.css";

const CustomerList = () => {
  const { hasPermission } = useAuth();
  const canExport = hasPermission("customers.export");

  const [customers, setCustomers] = useState([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [loading, setLoading] = useState(false);
  const [showModal, setShowModal] = useState(false);
  const [editingCustomer, setEditingCustomer] = useState(null);
  const [historyData, setHistoryData] = useState(null);

  const [formData, setFormData] = useState({ name: "", phone: "", email: "", address: "" });
  const [error, setError] = useState("");

  const fetchCustomers = useCallback(async () => {
    setLoading(true);
    try {
      const response = await api.get("/api/customers/", {
        params: searchTerm ? { search: searchTerm } : {},
      });
      setCustomers(response.data);
    } catch {
      setError("Failed to load customers.");
    } finally {
      setLoading(false);
    }
  }, [searchTerm]);

  useEffect(() => {
    fetchCustomers();
  }, [fetchCustomers]);

  const handleDelete = async (id) => {
    if (!window.confirm("Are you sure you want to delete this customer?")) return;
    try {
      await api.delete(`/api/customers/${id}/`);
      fetchCustomers();
    } catch (err) {
      setError(err?.response?.data?.detail || "Only Owners/Managers can delete customers.");
    }
  };

  const handleEdit = (customer) => {
    setEditingCustomer(customer);
    setFormData({
      name: customer.name,
      phone: customer.phone,
      email: customer.email || "",
      address: customer.address || "",
    });
    setError("");
    setShowModal(true);
  };

  const handleAddNew = () => {
    setEditingCustomer(null);
    setFormData({ name: "", phone: "", email: "", address: "" });
    setError("");
    setShowModal(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    try {
      if (editingCustomer) {
        await api.put(`/api/customers/${editingCustomer.id}/`, formData);
      } else {
        await api.post("/api/customers/", formData);
      }
      setShowModal(false);
      fetchCustomers();
    } catch (err) {
      setError(err.response?.data?.phone?.[0] || "Failed to save customer.");
    }
  };

  const handleOpenHistory = async (customerId) => {
    try {
      const res = await api.get(`/api/customers/${customerId}/history/`);
      setHistoryData(res.data);
    } catch {
      setError("Failed to load customer purchase history.");
    }
  };

  const handleExportCsv = async () => {
    try {
      const res = await api.get("/api/customers/export/", { responseType: "blob" });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", "customers_export.csv");
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch {
      setError("Export failed or permission denied.");
    }
  };

  return (
    <div className="page-container">
      <div className="page-header flex-wrap gap-3">
        <div>
          <h1>Customers</h1>
          <p className="text-sm text-gray-500">
            Tenant-isolated customer profiles and purchase history
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {canExport && (
            <button type="button" className="btn btn-secondary" onClick={handleExportCsv}>
              <Download size={16} />
              <span>Export CSV</span>
            </button>
          )}
          <button type="button" className="btn btn-primary" onClick={handleAddNew}>
            <Plus size={18} />
            <span>Add Customer</span>
          </button>
        </div>
      </div>

      {error && <div className="kn-alert kn-alert--error">{error}</div>}

      <div className="card">
        <div className="table-actions">
          <div className="search-bar">
            <Search size={18} className="search-icon" />
            <input
              type="text"
              placeholder="Search customers by name, phone, or email..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
          </div>
        </div>

        <div className="table-responsive">
          <table className="data-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Phone</th>
                <th>Address</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={4} className="text-center p-6">
                    Loading...
                  </td>
                </tr>
              ) : customers.length === 0 ? (
                <tr>
                  <td colSpan={4} className="text-center p-6 text-gray-500">
                    No customers found.
                  </td>
                </tr>
              ) : (
                customers.map((customer) => (
                  <tr key={customer.id}>
                    <td>
                      <div className="font-bold">{customer.name}</div>
                      <div className="text-xs text-gray-500">{customer.email}</div>
                    </td>
                    <td className="tabular-nums">{customer.phone}</td>
                    <td>{customer.address || "-"}</td>
                    <td>
                      <div className="action-buttons">
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleOpenHistory(customer.id)}
                          title="Purchase History"
                        >
                          <History size={14} />
                          <span>History</span>
                        </button>
                        <button
                          type="button"
                          className="btn-icon"
                          onClick={() => handleEdit(customer)}
                          title="Edit"
                        >
                          <Edit size={16} />
                        </button>
                        {canExport && (
                          <button
                            type="button"
                            className="btn-icon delete-btn"
                            onClick={() => handleDelete(customer.id)}
                            title="Delete"
                          >
                            <Trash2 size={16} />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {showModal && (
        <div className="kn-modal-backdrop" onClick={() => setShowModal(false)}>
          <div className="kn-modal" onClick={(e) => e.stopPropagation()}>
            <div className="kn-modal-header">
              <h2>{editingCustomer ? "Edit Customer" : "Add New Customer"}</h2>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setShowModal(false)}
              >
                <X size={16} />
              </button>
            </div>
            <form onSubmit={handleSubmit} className="flex flex-col gap-3">
              {error && <div className="kn-alert kn-alert--error">{error}</div>}
              <div>
                <label className="text-sm font-semibold block mb-1">Name *</label>
                <input
                  type="text"
                  value={formData.name}
                  onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                  required
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-sm font-semibold block mb-1">Phone *</label>
                  <input
                    type="text"
                    value={formData.phone}
                    onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                    required
                  />
                </div>
                <div>
                  <label className="text-sm font-semibold block mb-1">Email (Optional)</label>
                  <input
                    type="email"
                    value={formData.email}
                    onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  />
                </div>
              </div>
              <div>
                <label className="text-sm font-semibold block mb-1">Address</label>
                <textarea
                  rows="3"
                  value={formData.address}
                  onChange={(e) => setFormData({ ...formData, address: e.target.value })}
                />
              </div>
              <div className="flex justify-end gap-2 mt-2">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setShowModal(false)}
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Save Customer
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {historyData && (
        <div className="kn-modal-backdrop" onClick={() => setHistoryData(null)}>
          <div className="kn-modal kn-modal--lg" onClick={(e) => e.stopPropagation()}>
            <div className="kn-modal-header">
              <h2>Purchase History — {historyData.customer?.name}</h2>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setHistoryData(null)}
              >
                <X size={16} />
              </button>
            </div>
            <div className="kn-alert kn-alert--info flex justify-between flex-wrap gap-2">
              <span>Invoices: <strong>{historyData.invoice_count}</strong></span>
              <span>Total Spend: <strong className="tabular-nums">₹{historyData.total_spend}</strong></span>
            </div>
            <div className="table-responsive border rounded">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Invoice #</th>
                    <th>Status</th>
                    <th>Payment</th>
                    <th>Total</th>
                  </tr>
                </thead>
                <tbody>
                  {historyData.invoices?.length > 0 ? (
                    historyData.invoices.map((inv) => (
                      <tr key={inv.id}>
                        <td className="text-xs text-gray-500">
                          {inv.created_at ? new Date(inv.created_at).toLocaleDateString() : "-"}
                        </td>
                        <td>
                          <Link to={`/sales/${inv.id}`} className="text-blue-600 font-semibold">
                            {inv.invoice_no}
                          </Link>
                        </td>
                        <td>{inv.status}</td>
                        <td>{inv.payment_method}</td>
                        <td className="font-bold tabular-nums">₹{inv.total}</td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan={5} className="text-center p-4 text-gray-500">
                        No invoices for this customer yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default CustomerList;
