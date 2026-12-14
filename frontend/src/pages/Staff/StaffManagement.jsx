import React, { useCallback, useEffect, useState } from "react";
import { Shield, UserPlus, Users } from "lucide-react";
import {
  Button,
  ConfirmDialog,
  EmptyState,
  LoadingSkeleton,
  Modal,
  PasswordInput,
  SearchInput,
  StatusBadge,
  useToast,
} from "../../components/ui";
import { useAuth } from "../../context/AuthContext";
import api from "../../services/api";

const StaffManagement = () => {
  const { hasPermission } = useAuth();
  const toast = useToast();
  const canManage = hasPermission("staff.manage");

  const [staff, setStaff] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [searchTerm, setSearchTerm] = useState("");
  const [roleFilter, setRoleFilter] = useState("ALL");
  const [modalOpen, setModalOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [statusTarget, setStatusTarget] = useState(null);
  const [toggling, setToggling] = useState(false);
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
    setSaving(true);
    try {
      await api.post("/api/staff/", form);
      setModalOpen(false);
      setForm({ full_name: "", email: "", phone: "", role: "CASHIER", password: "" });
      toast?.success?.("Staff member added successfully.");
      await loadStaff();
    } catch (err) {
      const d = err?.response?.data;
      setError(d?.detail || d?.password?.[0] || d?.email?.[0] || "Failed to add staff.");
    } finally {
      setSaving(false);
    }
  };

  const handleRoleChange = async (member, role) => {
    setError("");
    try {
      await api.patch(`/api/staff/${member.id}/`, { role });
      toast?.success?.(`Updated ${member.full_name}'s role to ${role}.`);
      await loadStaff();
    } catch (err) {
      const msg = err?.response?.data?.detail || "Unable to update role.";
      setError(msg);
      toast?.error?.(msg);
    }
  };

  const handleConfirmToggleActive = async () => {
    if (!statusTarget) return;
    setError("");
    setToggling(true);
    try {
      await api.patch(`/api/staff/${statusTarget.id}/`, { is_active: !statusTarget.is_active });
      toast?.success?.(
        statusTarget.is_active
          ? `${statusTarget.full_name} deactivated.`
          : `${statusTarget.full_name} reactivated.`
      );
      setStatusTarget(null);
      await loadStaff();
    } catch (err) {
      const msg = err?.response?.data?.detail || "Unable to update staff status.";
      setError(msg);
      toast?.error?.(msg);
    } finally {
      setToggling(false);
    }
  };

  const filteredStaff = staff.filter((m) => {
    if (roleFilter !== "ALL" && m.role !== roleFilter) return false;
    const q = searchTerm.trim().toLowerCase();
    if (!q) return true;
    return (
      (m.full_name && m.full_name.toLowerCase().includes(q)) ||
      (m.username && m.username.toLowerCase().includes(q)) ||
      (m.email && m.email.toLowerCase().includes(q)) ||
      (m.phone && m.phone.includes(q))
    );
  });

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
          <button type="button" className="btn btn-gold" onClick={() => setModalOpen(true)}>
            <UserPlus size={16} />
            <span>Add Staff Member</span>
          </button>
        )}
      </div>

      {error && <div className="kn-alert kn-alert--error">{error}</div>}

      <div className="card p-6 mb-6">
        <h3 className="text-sm font-bold mb-3 flex items-center gap-2">
          <Shield size={16} color="#f5a623" />
          <span>Role Permission Matrix</span>
        </h3>
        <div className="grid grid-cols-3 gap-3 text-xs" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))" }}>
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

      <div className="table-controls flex-wrap gap-3 mb-4">
        <SearchInput
          placeholder="Search staff by name, username, email, or phone..."
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
        />
        <select
          value={roleFilter}
          onChange={(e) => setRoleFilter(e.target.value)}
          className="kn-filter-select"
          aria-label="Filter by role"
        >
          <option value="ALL">All Roles</option>
          <option value="OWNER">OWNER</option>
          <option value="MANAGER">MANAGER</option>
          <option value="CASHIER">CASHIER</option>
        </select>
      </div>

      <div className="card">
        {loading ? (
          <div className="p-4">
            <LoadingSkeleton variant="table" rows={4} />
          </div>
        ) : filteredStaff.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={Users}
              title="No staff members found"
              description="Try adjusting your search or role filter, or invite a team member."
            />
          </div>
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
                {filteredStaff.map((m) => (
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
                        <StatusBadge variant="info">{m.role}</StatusBadge>
                      )}
                    </td>
                    <td>
                      <StatusBadge variant={m.is_active ? "warning" : "danger"}>
                        {m.is_active ? "ACTIVE" : "DEACTIVATED"}
                      </StatusBadge>
                    </td>
                    {canManage && (
                      <td>
                        <button
                          type="button"
                          className={`btn btn-sm ${
                            m.is_active ? "btn-secondary" : "btn-gold"
                          }`}
                          onClick={() => setStatusTarget(m)}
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

      <Modal
        isOpen={modalOpen}
        onClose={() => !saving && setModalOpen(false)}
        title="Add Staff Member"
        size="md"
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setModalOpen(false)} disabled={saving}>
              Cancel
            </Button>
            <Button type="submit" form="kn-add-staff-form" variant="gold" loading={saving}>
              Create Staff Account
            </Button>
          </div>
        }
      >
        <form id="kn-add-staff-form" onSubmit={handleAddStaff} className="flex flex-col gap-3">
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
        </form>
      </Modal>

      <ConfirmDialog
        isOpen={Boolean(statusTarget)}
        onClose={() => !toggling && setStatusTarget(null)}
        onConfirm={handleConfirmToggleActive}
        title={statusTarget?.is_active ? "Deactivate Staff Member" : "Reactivate Staff Member"}
        message={
          statusTarget?.is_active
            ? `Deactivate "${statusTarget?.full_name || ""}"? They will lose access to this shop immediately.`
            : `Reactivate "${statusTarget?.full_name || ""}"?`
        }
        confirmLabel={
          toggling
            ? "Updating..."
            : statusTarget?.is_active
            ? "Deactivate"
            : "Reactivate"
        }
        variant={statusTarget?.is_active ? "danger" : "gold"}
        loading={toggling}
      />
    </div>
  );
};

export default StaffManagement;
