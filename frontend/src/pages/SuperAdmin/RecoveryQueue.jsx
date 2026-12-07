import React, { useCallback, useEffect, useState } from "react";
import {
  CheckCircle2,
  Copy,
  KeyRound,
  Search,
  ShieldAlert,
  ShieldCheck,
  X,
  XCircle,
} from "lucide-react";
import adminApi from "../../services/adminApi";

const statusBadgeClass = (status) => {
  switch (status) {
    case "APPROVED":
    case "COMPLETED":
      return "sa-badge sa-badge-active";
    case "REJECTED":
    case "EXPIRED":
      return "sa-badge sa-badge-suspended";
    case "UNDER_REVIEW":
    case "PENDING":
      return "sa-badge sa-badge-trial";
    default:
      return "sa-badge sa-badge-neutral";
  }
};

const EVIDENCE_FIELDS = [
  { key: "phone_callback_verified", label: "Callback to registered phone verified" },
  { key: "shop_details_verified", label: "Shop name / city / GST preference verified" },
  { key: "owner_name_matched", label: "Owner full name matched" },
  { key: "recent_activity_confirmed", label: "Recent account/shop context confirmed" },
];

const RecoveryQueue = () => {
  const [items, setItems] = useState([]);
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [selected, setSelected] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [notes, setNotes] = useState("");
  const [rejectionReason, setRejectionReason] = useState("");
  const [checklist, setChecklist] = useState({});
  const [actionLoading, setActionLoading] = useState(false);
  const [modalError, setModalError] = useState("");
  const [issuedToken, setIssuedToken] = useState(null);
  const [copied, setCopied] = useState(false);

  const loadRequests = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await adminApi.get("/api/admin/recovery-requests/", {
        params: {
          status: statusFilter,
          search: search.trim(),
        },
      });
      setItems(res.data?.results || []);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to load recovery requests.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, search]);

  useEffect(() => {
    const timer = setTimeout(() => {
      loadRequests();
    }, 200);
    return () => clearTimeout(timer);
  }, [loadRequests]);

  const openDetailModal = async (recId) => {
    setModalError("");
    setIssuedToken(null);
    setCopied(false);
    setDetailLoading(true);
    try {
      const res = await adminApi.get(`/api/admin/recovery-requests/${recId}/`);
      setSelected(res.data);
      setNotes(res.data.verification_notes || "");
      setRejectionReason(res.data.rejection_reason || "");
      setChecklist(res.data.evidence_checklist || {});
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to load recovery details.");
    } finally {
      setDetailLoading(false);
    }
  };

  const handleSaveReview = async () => {
    if (!selected) return;
    setActionLoading(true);
    setModalError("");
    try {
      const res = await adminApi.post(`/api/admin/recovery-requests/${selected.id}/review/`, {
        verification_notes: notes,
        evidence_checklist: checklist,
      });
      setSelected(res.data);
      await loadRequests();
    } catch (err) {
      const data = err?.response?.data;
      setModalError(data?.verification_notes?.[0] || data?.detail || "Failed to save review.");
    } finally {
      setActionLoading(false);
    }
  };

  const handleApprove = async () => {
    if (!selected) return;
    setActionLoading(true);
    setModalError("");
    try {
      const res = await adminApi.post(`/api/admin/recovery-requests/${selected.id}/approve/`, {
        verification_notes: notes,
        evidence_checklist: checklist,
      });
      setSelected(res.data);
      setIssuedToken({
        token: res.data.recovery_token,
        expiresAt: res.data.token_expires_at,
        notice: res.data.delivery_notice,
      });
      await loadRequests();
    } catch (err) {
      const data = err?.response?.data;
      setModalError(data?.verification_notes?.[0] || data?.detail || "Failed to approve recovery.");
    } finally {
      setActionLoading(false);
    }
  };

  const handleReject = async () => {
    if (!selected) return;
    setActionLoading(true);
    setModalError("");
    try {
      const res = await adminApi.post(`/api/admin/recovery-requests/${selected.id}/reject/`, {
        rejection_reason: rejectionReason,
      });
      setSelected(res.data);
      setIssuedToken(null);
      await loadRequests();
    } catch (err) {
      const data = err?.response?.data;
      setModalError(data?.rejection_reason?.[0] || data?.detail || "Failed to reject request.");
    } finally {
      setActionLoading(false);
    }
  };

  const copyToken = async () => {
    if (!issuedToken?.token) return;
    try {
      await navigator.clipboard.writeText(issuedToken.token);
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div>
      <div className="sa-page-header">
        <div>
          <h1 className="sa-page-title">Account Recovery Queue</h1>
          <p className="sa-page-subtitle">
            Manually verify ownership for unverified Shop Owner accounts and issue one-time recovery tokens out of band
          </p>
        </div>
      </div>

      {error && <div className="sa-alert sa-alert-error">{error}</div>}

      <div className="sa-card">
        <div className="sa-filters">
          <div className="sa-search-box">
            <Search size={16} />
            <input
              type="text"
              placeholder="Search reference code, email, owner name, phone, or shop..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>

          <select
            className="sa-filter-select"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="ALL">All Statuses</option>
            <option value="PENDING">Pending Review</option>
            <option value="UNDER_REVIEW">Under Review</option>
            <option value="APPROVED">Approved (Token Active)</option>
            <option value="COMPLETED">Completed</option>
            <option value="REJECTED">Rejected</option>
            <option value="EXPIRED">Expired</option>
          </select>
        </div>

        {loading ? (
          <div className="sa-loading">Loading account recovery queue...</div>
        ) : items.length === 0 ? (
          <div className="sa-loading">
            <KeyRound size={30} style={{ opacity: 0.5, marginBottom: "0.5rem" }} />
            <div>No support-assisted recovery requests match these filters.</div>
          </div>
        ) : (
          <div className="sa-table-wrap">
            <table className="sa-table">
              <thead>
                <tr>
                  <th>Reference</th>
                  <th>Account &amp; Verification</th>
                  <th>Claimed Details</th>
                  <th>Callback Contact</th>
                  <th>Status</th>
                  <th>Submitted</th>
                  <th style={{ textAlign: "right" }}>Action</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr
                    key={item.id}
                    className="clickable"
                    onClick={() => openDetailModal(item.id)}
                  >
                    <td>
                      <code style={{ fontWeight: 700 }}>{item.reference_code}</code>
                    </td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{item.submitted_identifier}</div>
                      <span
                        className={`sa-badge ${
                          item.account?.email_verified ? "sa-badge-active" : "sa-badge-suspended"
                        }`}
                        style={{ marginTop: "0.2rem" }}
                      >
                        {item.account?.email_verified ? "Email Verified" : "Unverified Email"}
                      </span>
                    </td>
                    <td>
                      <div>{item.claimed_full_name || "-"}</div>
                      <div style={{ fontSize: "0.76rem", color: "#94a3b8" }}>
                        {item.claimed_shop_name || "No shop claimed"}
                      </div>
                    </td>
                    <td>
                      <div>{item.contact_phone || "-"}</div>
                      <div style={{ fontSize: "0.76rem", color: "#94a3b8" }}>
                        {item.contact_email || "-"}
                      </div>
                    </td>
                    <td>
                      <span className={statusBadgeClass(item.status)}>{item.status}</span>
                    </td>
                    <td style={{ fontSize: "0.8rem", color: "#94a3b8" }}>
                      {item.created_at ? new Date(item.created_at).toLocaleString() : "-"}
                    </td>
                    <td style={{ textAlign: "right" }}>
                      <button
                        type="button"
                        className="sa-btn sa-btn-secondary sa-btn-sm"
                        onClick={(e) => {
                          e.stopPropagation();
                          openDetailModal(item.id);
                        }}
                      >
                        Review
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {(selected || detailLoading) && (
        <div
          className="sa-modal-backdrop"
          onClick={() => {
            if (!actionLoading) setSelected(null);
          }}
        >
          <div className="sa-modal" style={{ maxWidth: "680px" }} onClick={(e) => e.stopPropagation()}>
            <div className="sa-modal-header">
              <h2 style={{ fontSize: "1.05rem", fontWeight: 700 }}>
                {selected ? `Recovery Request ${selected.reference_code}` : "Loading Request..."}
              </h2>
              <button
                type="button"
                className="sa-btn sa-btn-secondary sa-btn-sm"
                onClick={() => setSelected(null)}
              >
                <X size={16} />
              </button>
            </div>

            {detailLoading ? (
              <div className="sa-loading">Loading details...</div>
            ) : (
              selected && (
                <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
                  {modalError && <div className="sa-alert sa-alert-error">{modalError}</div>}

                  {issuedToken && (
                    <div className="sa-alert sa-alert-success" style={{ flexDirection: "column", alignItems: "flex-start" }}>
                      <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontWeight: 700 }}>
                        <KeyRound size={16} />
                        <span>One-Time Support Recovery Token Issued (Expires Soon)</span>
                      </div>
                      <p style={{ fontSize: "0.8rem", margin: 0 }}>{issuedToken.notice}</p>
                      <div style={{ display: "flex", gap: "0.5rem", width: "100%", alignItems: "center", marginTop: "0.35rem" }}>
                        <code
                          style={{
                            flex: 1,
                            padding: "0.45rem 0.6rem",
                            background: "rgba(15, 23, 42, 0.7)",
                            borderRadius: "6px",
                            fontSize: "0.82rem",
                            wordBreak: "break-all",
                          }}
                        >
                          {issuedToken.token}
                        </code>
                        <button type="button" className="sa-btn sa-btn-secondary sa-btn-sm" onClick={copyToken}>
                          <Copy size={14} />
                          <span>{copied ? "Copied" : "Copy"}</span>
                        </button>
                      </div>
                    </div>
                  )}

                  <div style={{ fontSize: "0.84rem", color: "#cbd5e1", display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.5rem" }}>
                    <div><strong>Submitted ID:</strong> {selected.submitted_identifier}</div>
                    <div><strong>Account Status:</strong> {selected.account?.email_verified ? "Verified" : "Unverified Email"}</div>
                    <div><strong>Claimed Owner:</strong> {selected.claimed_full_name}</div>
                    <div><strong>Claimed Shop:</strong> {selected.claimed_shop_name || "-"}</div>
                    <div><strong>Callback Phone:</strong> {selected.contact_phone || "-"}</div>
                    <div><strong>Contact Email:</strong> {selected.contact_email || "-"}</div>
                  </div>

                  {selected.reason && (
                    <div style={{ fontSize: "0.82rem", color: "#94a3b8", padding: "0.6rem 0.75rem", background: "rgba(15, 23, 42, 0.45)", borderRadius: "8px" }}>
                      <strong>User Context:</strong> {selected.reason}
                    </div>
                  )}

                  {Array.isArray(selected.shops) && selected.shops.length > 0 && (
                    <div style={{ fontSize: "0.82rem", color: "#cbd5e1" }}>
                      <strong>Linked Shops on Account:</strong>
                      <ul style={{ marginTop: "0.35rem", paddingLeft: "1.1rem" }}>
                        {selected.shops.map((sh) => (
                          <li key={sh.store_id}>
                            {sh.name} (<code>/{sh.slug}</code> · {sh.status} · {sh.city || "No city"})
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {["PENDING", "UNDER_REVIEW"].includes(selected.status) ? (
                    <>
                      <div className="sa-form-group" style={{ marginBottom: 0 }}>
                        <label>Manual Identity Verification Checklist (No sensitive documents stored)</label>
                        <div style={{ display: "grid", gap: "0.45rem", marginTop: "0.35rem" }}>
                          {EVIDENCE_FIELDS.map((ef) => (
                            <label key={ef.key} className="sa-toggle-row" style={{ cursor: "pointer" }}>
                              <span>{ef.label}</span>
                              <input
                                type="checkbox"
                                checked={Boolean(checklist[ef.key])}
                                onChange={(e) =>
                                  setChecklist({ ...checklist, [ef.key]: e.target.checked })
                                }
                              />
                            </label>
                          ))}
                        </div>
                      </div>

                      <div className="sa-form-group" style={{ marginBottom: 0 }}>
                        <label>Verification Evidence Notes (Required for Approval) *</label>
                        <textarea
                          rows={2}
                          value={notes}
                          onChange={(e) => setNotes(e.target.value)}
                          placeholder="e.g., Called owner on registered phone +91...; confirmed shop slug and city."
                        />
                      </div>

                      <div className="sa-form-group" style={{ marginBottom: 0 }}>
                        <label>Rejection Reason (Required only if Rejecting)</label>
                        <input
                          type="text"
                          value={rejectionReason}
                          onChange={(e) => setRejectionReason(e.target.value)}
                          placeholder="e.g., Unable to confirm shop ownership on callback."
                        />
                      </div>

                      <div className="sa-modal-footer" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem" }}>
                        <button
                          type="button"
                          className="sa-btn sa-btn-danger"
                          disabled={actionLoading}
                          onClick={handleReject}
                        >
                          <XCircle size={15} />
                          <span>Reject Request</span>
                        </button>
                        <div style={{ display: "flex", gap: "0.5rem" }}>
                          <button
                            type="button"
                            className="sa-btn sa-btn-secondary"
                            disabled={actionLoading}
                            onClick={handleSaveReview}
                          >
                            <CheckCircle2 size={15} />
                            <span>Save Review</span>
                          </button>
                          <button
                            type="button"
                            className="sa-btn sa-btn-primary"
                            disabled={actionLoading}
                            onClick={handleApprove}
                          >
                            <ShieldCheck size={15} />
                            <span>Approve &amp; Issue Token</span>
                          </button>
                        </div>
                      </div>
                    </>
                  ) : (
                    <div className="sa-alert sa-alert-info" style={{ fontSize: "0.82rem", marginBottom: 0 }}>
                      <ShieldAlert size={16} style={{ flexShrink: 0 }} />
                      <div>
                        Status is <strong>{selected.status}</strong>.{" "}
                        {selected.verification_notes && `Notes: ${selected.verification_notes}`}
                        {selected.rejection_reason && ` Rejection reason: ${selected.rejection_reason}`}
                      </div>
                    </div>
                  )}
                </div>
              )
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default RecoveryQueue;
