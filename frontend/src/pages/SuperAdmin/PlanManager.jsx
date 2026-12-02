import React, { useCallback, useEffect, useState } from "react";
import { Archive, Check, Edit3, Plus, X } from "lucide-react";
import adminApi from "../../services/adminApi";
import PlanModal from "./components/PlanModal";
import { FEATURE_DEFINITIONS } from "./planConstants";

const formatLimit = (val, unit) => {
  if (val === -1) return `Unlimited ${unit}`;
  return `${val} ${unit}`;
};

const PlanManager = () => {
  const [plans, setPlans] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [editingPlan, setEditingPlan] = useState(null);

  const fetchPlans = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await adminApi.get("/api/admin/plans/");
      setPlans(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load subscription plans.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchPlans();
  }, [fetchPlans]);

  const handleSavePlan = async (formData, planId) => {
    if (planId) {
      await adminApi.put(`/api/admin/plans/${planId}/`, formData);
    } else {
      await adminApi.post("/api/admin/plans/", formData);
    }
    await fetchPlans();
  };

  const handleArchivePlan = async (plan) => {
    if (
      !window.confirm(
        `Archive plan "${plan.name}"? Existing subscribers will retain their plan until reassigned.`
      )
    ) {
      return;
    }
    try {
      await adminApi.delete(`/api/admin/plans/${plan.id}/`);
      await fetchPlans();
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to archive plan.");
    }
  };

  return (
    <div>
      <div className="sa-page-header">
        <div>
          <h1 className="sa-page-title">Subscription Plans & Entitlements</h1>
          <p className="sa-page-subtitle">
            Define plan pricing, feature flags, and usage limits across all SaaS tenants
          </p>
        </div>

        <button
          type="button"
          className="sa-btn sa-btn-primary"
          onClick={() => {
            setEditingPlan(null);
            setModalOpen(true);
          }}
        >
          <Plus size={16} />
          <span>Create Plan</span>
        </button>
      </div>

      {error && <div className="sa-alert sa-alert-error">{error}</div>}

      {loading ? (
        <div className="sa-loading">Loading plans...</div>
      ) : plans.length === 0 ? (
        <div className="sa-card">
          <p style={{ color: "#94a3b8" }}>
            No subscription plans found. Create your first plan or run{" "}
            <code>python scripts/seed_plans.py</code>.
          </p>
        </div>
      ) : (
        <div className="sa-grid-3">
          {plans.map((plan) => (
            <div
              key={plan.id}
              className={`sa-plan-card ${plan.is_archived ? "archived" : ""}`}
            >
              <div>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "flex-start",
                    gap: "0.75rem",
                  }}
                >
                  <div>
                    <span
                      style={{
                        fontSize: "0.72rem",
                        fontWeight: 700,
                        letterSpacing: "0.08em",
                        color: "#a5b4fc",
                      }}
                    >
                      {plan.code}
                    </span>
                    <h2 style={{ fontSize: "1.2rem", fontWeight: 700, marginTop: "0.15rem" }}>
                      {plan.name}
                    </h2>
                  </div>
                  <span
                    className={
                      plan.is_archived
                        ? "sa-badge sa-badge-expired"
                        : "sa-badge sa-badge-active"
                    }
                  >
                    {plan.is_archived ? "ARCHIVED" : `${plan.subscriber_count || 0} Shops`}
                  </span>
                </div>

                <div style={{ margin: "0.9rem 0" }}>
                  <span style={{ fontSize: "1.65rem", fontWeight: 700 }}>
                    ₹{Number(plan.price || 0).toLocaleString("en-IN")}
                  </span>
                  <span style={{ fontSize: "0.82rem", color: "#94a3b8" }}>
                    {" "}
                    / {plan.billing_interval?.toLowerCase()}
                  </span>
                </div>

                {plan.description && (
                  <p style={{ fontSize: "0.82rem", color: "#94a3b8", marginBottom: "0.75rem" }}>
                    {plan.description}
                  </p>
                )}

                <div
                  style={{
                    padding: "0.75rem",
                    borderRadius: "0.5rem",
                    background: "#0b1120",
                    border: "1px solid rgba(148,163,184,0.14)",
                    fontSize: "0.82rem",
                    display: "flex",
                    flexDirection: "column",
                    gap: "0.3rem",
                  }}
                >
                  <div>• {formatLimit(plan.limits?.product_limit ?? 0, "Products")}</div>
                  <div>• {formatLimit(plan.limits?.staff_limit ?? 0, "Staff Accounts")}</div>
                  <div>• {formatLimit(plan.limits?.monthly_invoices ?? 0, "Monthly Invoices")}</div>
                </div>

                <ul className="sa-feature-list">
                  {FEATURE_DEFINITIONS.map((feat) => {
                    const enabled = Boolean(plan.features?.[feat.key]);
                    return (
                      <li
                        key={feat.key}
                        style={{ color: enabled ? "#e2e8f0" : "#64748b" }}
                      >
                        {enabled ? (
                          <Check size={15} color="#10b981" />
                        ) : (
                          <X size={15} color="#64748b" />
                        )}
                        <span>{feat.label}</span>
                      </li>
                    );
                  })}
                </ul>
              </div>

              <div style={{ display: "flex", gap: "0.6rem", marginTop: "0.5rem" }}>
                <button
                  type="button"
                  className="sa-btn sa-btn-secondary"
                  style={{ flex: 1 }}
                  onClick={() => {
                    setEditingPlan(plan);
                    setModalOpen(true);
                  }}
                >
                  <Edit3 size={15} />
                  <span>Edit Plan</span>
                </button>
                {!plan.is_archived && (
                  <button
                    type="button"
                    className="sa-btn sa-btn-danger"
                    onClick={() => handleArchivePlan(plan)}
                    title="Archive plan"
                  >
                    <Archive size={15} />
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      <PlanModal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        onSave={handleSavePlan}
        initialPlan={editingPlan}
      />
    </div>
  );
};

export default PlanManager;
