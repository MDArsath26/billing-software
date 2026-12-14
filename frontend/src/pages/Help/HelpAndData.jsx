import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Download, HelpCircle, Send, Sparkles } from "lucide-react";
import { EmptyState, LoadingSkeleton, StatusBadge, useToast } from "../../components/ui";
import { useAuth } from "../../context/AuthContext";
import api, { getStoreEntitlements } from "../../services/api";

const HelpAndData = () => {
  const { hasPermission } = useAuth();
  const toast = useToast();
  const isOwner = hasPermission("staff.manage");
  const canSubmitSupport = hasPermission("support.manage");

  const [entitlements, setEntitlements] = useState(null);
  const [tickets, setTickets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [message, setMessage] = useState({ type: "", text: "" });
  const [form, setForm] = useState({
    request_type: "SUPPORT",
    subject: "",
    message: "",
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [entRes, reqRes] = await Promise.all([
        getStoreEntitlements(),
        api.get("/api/support/requests/"),
      ]);
      setEntitlements(entRes.data);
      setTickets(reqRes.data || []);
    } catch {
      setMessage({ type: "error", text: "Failed to load plan & support info." });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleDownloadBundle = async () => {
    setMessage({ type: "", text: "" });
    try {
      const res = await api.get("/api/support/export-bundle/", { responseType: "blob" });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", "kanakku-store-data-export.json");
      document.body.appendChild(link);
      link.click();
      link.remove();
      setMessage({ type: "success", text: "Full shop data bundle exported successfully." });
      toast?.success?.("Full shop data bundle exported.");
    } catch (err) {
      const msg = err?.response?.data?.detail || "Only the Store Owner can download full store exports.";
      setMessage({ type: "error", text: msg });
      toast?.error?.(msg);
    }
  };

  const handleSubmitTicket = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setMessage({ type: "", text: "" });
    try {
      await api.post("/api/support/requests/", form);
      setForm({ request_type: "SUPPORT", subject: "", message: "" });
      setMessage({ type: "success", text: "Request submitted to platform support." });
      toast?.success?.("Support request submitted.");
      await loadAll();
    } catch (err) {
      const msg = err?.response?.data?.detail || "Failed to submit request.";
      setMessage({ type: "error", text: msg });
      toast?.error?.(msg);
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="page-container">
        <LoadingSkeleton variant="cards" count={3} />
        <div className="mt-6">
          <LoadingSkeleton variant="lines" count={5} />
        </div>
      </div>
    );
  }

  return (
    <div className="page-container">
      <div className="page-header flex-wrap gap-3">
        <div>
          <h1>Plan, Data Export &amp; Help</h1>
          <p className="text-sm text-gray-500">
            View current plan entitlements, download shop data backups, or contact support
          </p>
        </div>

        {isOwner && (
          <button type="button" className="btn btn-primary" onClick={handleDownloadBundle}>
            <Download size={16} />
            <span>Download Full Shop Data (JSON)</span>
          </button>
        )}
      </div>

      {message.text && (
        <div
          className={`kn-alert ${
            message.type === "success" ? "kn-alert--success" : "kn-alert--error"
          }`}
        >
          {message.text}
        </div>
      )}

      {entitlements && (
        <div className="card p-6 mb-6">
          <div className="flex justify-between items-center flex-wrap gap-3 mb-4">
            <div>
              <h2 className="text-lg font-bold flex items-center gap-2">
                <Sparkles size={18} color="#f5a623" />
                <span>
                  Current Plan: {entitlements.plan_name} ({entitlements.status})
                </span>
              </h2>
              <p className="text-xs text-gray-500 mt-1">
                Core billing &amp; inventory tools remain free at launch—no subscription payment
                is required.
                {entitlements.trial_days_remaining !== null &&
                  ` ${entitlements.trial_days_remaining} day(s) remaining in your 14-day Premium trial.`}
              </p>
            </div>
            <span className="kn-pill kn-pill--gold">{entitlements.plan_code || "FREE"}</span>
          </div>

          <div className="grid grid-cols-3 gap-4 text-sm">
            <div className="p-3 rounded border bg-gray-50">
              <div className="text-xs text-gray-500">Active Products</div>
              <div className="font-bold text-lg tabular-nums">
                {entitlements.usage?.product_limit ?? 0} /{" "}
                {entitlements.limits?.product_limit === -1
                  ? "Unlimited"
                  : entitlements.limits?.product_limit ?? 100}
              </div>
            </div>
            <div className="p-3 rounded border bg-gray-50">
              <div className="text-xs text-gray-500">Active Staff</div>
              <div className="font-bold text-lg tabular-nums">
                {entitlements.usage?.staff_limit ?? 0} /{" "}
                {entitlements.limits?.staff_limit === -1
                  ? "Unlimited"
                  : entitlements.limits?.staff_limit ?? 1}
              </div>
            </div>
            <div className="p-3 rounded border bg-gray-50">
              <div className="text-xs text-gray-500">Invoices This Month</div>
              <div className="font-bold text-lg tabular-nums">
                {entitlements.usage?.monthly_invoices ?? 0} /{" "}
                {entitlements.limits?.monthly_invoices === -1
                  ? "Unlimited"
                  : entitlements.limits?.monthly_invoices ?? 300}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap gap-2 mt-4">
            {Object.entries(entitlements.features || {}).map(([key, enabled]) => (
              <StatusBadge key={key} variant={enabled ? "warning" : "neutral"}>
                {enabled && <CheckCircle2 size={12} />}
                <span>{key.replace(/_/g, " ")}</span>
              </StatusBadge>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 gap-6">
        {canSubmitSupport && (
          <div className="card p-6">
            <h2 className="text-lg font-bold mb-4 flex items-center gap-2">
              <HelpCircle size={18} color="#f5a623" />
              <span>Submit Support or Account Request</span>
            </h2>
            <form onSubmit={handleSubmitTicket} className="flex flex-col gap-3">
              <div>
                <label className="text-sm font-semibold block mb-1">Request Type</label>
                <select
                  value={form.request_type}
                  onChange={(e) => setForm({ ...form, request_type: e.target.value })}
                >
                  <option value="SUPPORT">General Support / Setup Help</option>
                  <option value="DATA_EXPORT">Request Assisted Data Archive</option>
                  {isOwner && (
                    <option value="ACCOUNT_DELETION">
                      Account Cancellation / Deletion (30-day recovery window)
                    </option>
                  )}
                </select>
              </div>
              <div>
                <label className="text-sm font-semibold block mb-1">Subject *</label>
                <input
                  type="text"
                  value={form.subject}
                  onChange={(e) => setForm({ ...form, subject: e.target.value })}
                  placeholder="How can we help?"
                  required
                />
              </div>
              <div>
                <label className="text-sm font-semibold block mb-1">Details</label>
                <textarea
                  rows="4"
                  value={form.message}
                  onChange={(e) => setForm({ ...form, message: e.target.value })}
                  placeholder="Describe your question or request..."
                />
              </div>
              <button type="submit" className="btn btn-gold" disabled={submitting}>
                <Send size={15} />
                <span>{submitting ? "Submitting..." : "Submit Request"}</span>
              </button>
            </form>
          </div>
        )}

        <div className="card p-6">
          <h2 className="text-lg font-bold mb-4">Your Requests History</h2>
          {tickets.length === 0 ? (
            <EmptyState
              icon={HelpCircle}
              title="No requests yet"
              description="Submitted support and data export requests will appear here."
            />
          ) : (
            <div className="flex flex-col gap-3">
              {tickets.map((t) => (
                <div key={t.id} className="p-3 border rounded bg-gray-50">
                  <div className="flex justify-between items-center gap-2">
                    <span className="font-bold text-sm">{t.subject}</span>
                    <StatusBadge
                      variant={
                        t.status === "RESOLVED"
                          ? "warning"
                          : t.status === "OPEN"
                          ? "info"
                          : "neutral"
                      }
                    >
                      {t.status}
                    </StatusBadge>
                  </div>
                  <div className="text-xs text-gray-500 mt-1">
                    {t.request_type} · {t.created_at ? new Date(t.created_at).toLocaleDateString() : ""}
                  </div>
                  {t.resolution_note && (
                    <div className="text-xs mt-2 font-medium" style={{ color: "#b45309" }}>
                      Resolution: {t.resolution_note}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default HelpAndData;
