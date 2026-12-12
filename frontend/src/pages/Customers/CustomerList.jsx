import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Download, Edit, History, Plus, ShoppingCart, Trash2, Users } from "lucide-react";
import {
  Button,
  ConfirmDialog,
  EmptyState,
  LoadingSkeleton,
  Modal,
  SearchInput,
  StatusBadge,
  useToast,
} from "../../components/ui";
import { useAuth } from "../../context/AuthContext";
import api from "../../services/api";
import "./Customers.css";

const CustomerList = () => {
  const { hasPermission } = useAuth();
  const toast = useToast();
  const canExport = hasPermission("customers.export");
  const canCreateInvoice = hasPermission("invoices.create");

  const [customers, setCustomers] = useState([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [loading, setLoading] = useState(false);
  const [showModal, setShowModal] = useState(false);
  const [editingCustomer, setEditingCustomer] = useState(null);
  const [saving, setSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);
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

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    setError("");
    try {
      await api.delete(`/api/customers/${deleteTarget.id}/`);
      toast?.success?.(`Customer "${deleteTarget.name}" removed.`);
      setDeleteTarget(null);
      fetchCustomers();
    } catch (err) {
      const msg = err?.response?.data?.detail || "Only Owners/Managers can delete customers.";
      setError(msg);
      toast?.error?.(msg);
    } finally {
      setDeleting(false);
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
    setSaving(true);
    try {
      if (editingCustomer) {
        await api.put(`/api/customers/${editingCustomer.id}/`, formData);
        toast?.success?.("Customer updated.");
      } else {
        await api.post("/api/customers/", formData);
        toast?.success?.("Customer added.");
      }
      setShowModal(false);
      fetchCustomers();
    } catch (err) {
      setError(err.response?.data?.phone?.[0] || err.response?.data?.detail || "Failed to save customer.");
    } finally {
      setSaving(false);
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
          <button type="button" className="btn btn-gold" onClick={handleAddNew}>
            <Plus size={18} />
            <span>Add Customer</span>
          </button>
        </div>
      </div>

      {error && <div className="kn-alert kn-alert--error">{error}</div>}

      <div className="card">
        <div className="table-actions">
          <SearchInput
            placeholder="Search customers by name, phone, or email..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
          />
        </div>

        {loading ? (
          <div className="p-4">
            <LoadingSkeleton variant="table" rows={5} />
          </div>
        ) : customers.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={Users}
              title="No customers found"
              description="Add customer profiles to track repeat purchases and fast counter billing."
              action={
                <Button variant="gold" onClick={handleAddNew}>
                  <Plus size={16} />
                  <span>Add Customer</span>
                </Button>
              }
            />
          </div>
        ) : (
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
                {customers.map((customer) => (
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
                          aria-label={`Edit ${customer.name}`}
                        >
                          <Edit size={16} />
                        </button>
                        {canExport && (
                          <button
                            type="button"
                            className="btn-icon delete-btn"
                            onClick={() => setDeleteTarget(customer)}
                            title="Delete"
                            aria-label={`Delete ${customer.name}`}
                          >
                            <Trash2 size={16} />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal
        isOpen={showModal}
        onClose={() => !saving && setShowModal(false)}
        title={editingCustomer ? "Edit Customer" : "Add New Customer"}
        size="md"
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setShowModal(false)} disabled={saving}>
              Cancel
            </Button>
            <Button type="submit" form="kn-customer-form" variant="gold" loading={saving}>
              {editingCustomer ? "Update Customer" : "Save Customer"}
            </Button>
          </div>
        }
      >
        <form id="kn-customer-form" onSubmit={handleSubmit} className="flex flex-col gap-3">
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
          <div className="grid-2">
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
        </form>
      </Modal>

      <Modal
        isOpen={Boolean(historyData)}
        onClose={() => setHistoryData(null)}
        title={`Purchase History — ${historyData?.customer?.name || ""}`}
        size="lg"
        footer={
          <div className="flex flex-wrap justify-between items-center gap-2 w-full">
            <Button variant="secondary" onClick={() => setHistoryData(null)}>
              Close
            </Button>
            {canCreateInvoice && (
              <Link
                to="/sales/new"
                state={historyData.customer ? { customer: historyData.customer } : undefined}
                className="btn btn-gold"
              >
                <ShoppingCart size={16} />
                <span>New POS Bill</span>
              </Link>
            )}
          </div>
        }
      >
        {historyData && (
          <>
            <div className="kn-alert kn-alert--info flex justify-between flex-wrap gap-2 mb-3">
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
                          <Link
                            to={`/sales/${inv.id}`}
                            style={{ color: "#0f172a", fontWeight: 700, textDecoration: "underline" }}
                          >
                            {inv.invoice_no}
                          </Link>
                        </td>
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
                            {inv.status}
                          </StatusBadge>
                        </td>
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
          </>
        )}
      </Modal>

      <ConfirmDialog
        isOpen={Boolean(deleteTarget)}
        onClose={() => !deleting && setDeleteTarget(null)}
        onConfirm={handleConfirmDelete}
        title="Delete Customer"
        message={`Remove customer "${deleteTarget?.name || ""}"? Existing invoices will remain intact.`}
        confirmLabel={deleting ? "Deleting..." : "Delete"}
        variant="danger"
        loading={deleting}
      />
    </div>
  );
};

export default CustomerList;
