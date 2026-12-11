import React, { useCallback, useEffect, useState } from "react";
import { Shield, UserPlus, X } from "lucide-react";
import { PasswordInput } from "../../components/ui";
import { useAuth } from "../../context/AuthContext";
import api from "../../services/api";

const StaffManagement = () => {
  const { hasPermission } = useAuth();
  const canManage = hasPermission("staff.manage");

  const [staff, setStaff] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    role: "CASHIER",
    password: "",
  });

  const loadStaff = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.get("/api/staff/");
      setStaff(res.data);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to load staff members.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadStaff();
  }, [loadStaff]);

  const handleAddStaff = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("/api/staff/", form);
      setModalOpen(false);
      setForm({ full_name: "", email: "", phone: "", role: "CASHIER", password: "" });
      setToast("Staff member added successfully.");
      window.setTimeout(() => setToast(""), 3500);
      await loadStaff();
    } catch (err) {
      const d = err?.response?.data;
      setError(d?.detail || d?.password?.[0] || d?.email?.[0] || "Failed to add staff.");
    }
  };

  const handleRoleChange = async (member, role) => {
    setError("");
    try {
      await api.patch(`/api/staff/${member.id}/`, { role });
      await loadStaff();
    } catch (err) {
      setError(err?.response?.data?.detail || "Unable to update role.");
    }
  };

  const handleToggleActive = async (member) => {
    setError("");
    try {
      await api.patch(`/api/staff/${member.id}/`, { is_active: !member.is_active });
      await loadStaff();
    } catch (err) {
      setError(err?.response?.data?.detail || "Unable to update staff status.");
    }
  };

  return (
    <div className="page-container">
      <div className="page-header flex-wrap gap-3">
        <div>
          <h1>Staff &amp; Permissions</h1>
          <p className="text-sm text-gray-500">
            Role-based access control for Owners, Managers, and Counter Cashiers
          </p>
        </div>

        {canManage && (
          <button type="button" className="btn btn-primary" onClick={() => setModalOpen(true)}>
            <UserPlus size={16} />
            <span>Add Staff Member</span>
          </button>
        )}
      </div>

      {error && <div className="kn-alert kn-alert--error">{error}</div>}
      {toast && <div className="kn-alert kn-alert--success">{toast}</div>}

      <div className="card p-6 mb-6">
        <h3 className="text-sm font-bold mb-3 flex items-center gap-2">
          <Shield size={16} color="#0ea5e9" />
          <span>Role Permission Matrix</span>
        </h3>
        <div className="grid grid-cols-3 gap-3 text-xs">
          <div className="p-3 rounded border bg-gray-50">
            <div className="font-bold text-sm mb-1">OWNER</div>
            <p className="text-gray-600">
              Full store control: POS, products, inventory, returns, profit reports, staff, GST &amp;
              data export.
            </p>
          </div>
          <div className="p-3 rounded border bg-gray-50">
            <div className="font-bold text-sm mb-1">MANAGER</div>
            <p className="text-gray-600">
              Operations control: POS, products, stock adjustments, returns/cancellations, and all
              reports/exports.
            </p>
          </div>
          <div className="p-3 rounded border bg-gray-50">
            <div className="font-bold text-sm mb-1">CASHIER</div>
            <p className="text-gray-600">
              Counter checkout: POS billing, customer lookup/creation, view invoices &amp; stock.
              Blocked from profit reports &amp; shop settings.
            </p>
          </div>
        </div>
      </div>

      <div className="card">
        {loading ? (
          <div className="p-6 text-center text-gray-500">Loading team...</div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Staff Name</th>
                  <th>Contact</th>
                  <th>Role</th>
                  <th>Status</th>
                  {canManage && <th>Actions</th>}
                </tr>
              </thead>
              <tbody>
                {staff.map((m) => (
                  <tr key={m.id}>
                    <td>
                      <div className="font-semibold">{m.full_name}</div>
                      <div className="text-xs text-gray-500">{m.username}</div>
                    </td>
                    <td>
                      <div className="text-sm">{m.email || "-"}</div>
                      <div className="text-xs text-gray-500">{m.phone || "-"}</div>
                    </td>
                    <td>
                      {canManage ? (
                        <select
                          value={m.role}
                          onChange={(e) => handleRoleChange(m, e.target.value)}
                          style={{ width: "auto", minWidth: "118px" }}
                        >
                          <option value="OWNER">OWNER</option>
                          <option value="MANAGER">MANAGER</option>
                          <option value="CASHIER">CASHIER</option>
                        </select>
                      ) : (
                        <span className="kn-pill kn-pill--info">{m.role}</span>
                      )}
                    </td>
                    <td>
                      <span
                        className={`kn-pill ${
                          m.is_active ? "kn-pill--success" : "kn-pill--danger"
                        }`}
                      >
                        {m.is_active ? "ACTIVE" : "DEACTIVATED"}
                      </span>
                    </td>
                    {canManage && (
                      <td>
                        <button
                          type="button"
                          className={`btn btn-sm ${
                            m.is_active ? "btn-secondary" : "btn-primary"
                          }`}
                          onClick={() => handleToggleActive(m)}
                        >
                          {m.is_active ? "Deactivate" : "Reactivate"}
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {modalOpen && (
        <div className="kn-modal-backdrop" onClick={() => setModalOpen(false)}>
          <div className="kn-modal" onClick={(e) => e.stopPropagation()}>
            <div className="kn-modal-header">
              <h2>Add Staff Member</h2>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setModalOpen(false)}
              >
                <X size={16} />
              </button>
            </div>
            <form onSubmit={handleAddStaff} className="flex flex-col gap-3">
              <div>
                <label className="text-sm font-semibold block mb-1">Full Name *</label>
                <input
                  type="text"
                  value={form.full_name}
                  onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                  required
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-sm font-semibold block mb-1">Email</label>
                  <input
                    type="email"
                    value={form.email}
                    onChange={(e) => setForm({ ...form, email: e.target.value })}
                  />
                </div>
                <div>
                  <label className="text-sm font-semibold block mb-1">Phone</label>
                  <input
                    type="text"
                    value={form.phone}
                    onChange={(e) => setForm({ ...form, phone: e.target.value })}
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-sm font-semibold block mb-1">Role *</label>
                  <select
                    value={form.role}
                    onChange={(e) => setForm({ ...form, role: e.target.value })}
                  >
                    <option value="CASHIER">CASHIER</option>
                    <option value="MANAGER">MANAGER</option>
                    <option value="OWNER">OWNER</option>
                  </select>
                </div>
                <div>
                  <label className="text-sm font-semibold block mb-1">Initial Password *</label>
                  <PasswordInput
                    minLength={8}
                    value={form.password}
                    onChange={(e) => setForm({ ...form, password: e.target.value })}
                    autoComplete="new-password"
                    placeholder="At least 8 characters"
                  />
                </div>
              </div>
              <div className="flex justify-end gap-2 mt-2">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setModalOpen(false)}
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Create Staff Account
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default StaffManagement;
