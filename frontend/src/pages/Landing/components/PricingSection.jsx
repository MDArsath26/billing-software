import React, { useState } from "react";
import { ArrowRight, Info } from "lucide-react";
import { PRICING_PLANS } from "../landingConfig";
import OnboardingActionButton from "./OnboardingActionButton";

const PricingSection = ({ onPendingOnboarding }) => {
  const [billingCycle, setBillingCycle] = useState("monthly");
  const isAnnual = billingCycle === "annual";

  return (
    <section id="pricing" className="lp-section" aria-labelledby="lp-pricing-heading">
      <div className="lp-container">
        <div className="lp-section-head lp-section-head--center lp-reveal">
          <span className="lp-eyebrow">SIMPLE, TRANSPARENT PLANS</span>
          <h2 id="lp-pricing-heading" className="lp-h2">
            Start with what you need. Grow when you&apos;re ready.
          </h2>
          <p className="lp-lead">
            Choose a plan that suits your shop today. You can move to a higher plan as your
            requirements grow.
          </p>
        </div>

        <div className="lp-billing-toggle-wrap lp-reveal">
          <div className="lp-billing-toggle" role="group" aria-label="Billing interval">
            <button
              type="button"
              className={`lp-toggle-btn ${!isAnnual ? "lp-toggle-btn--active" : ""}`}
              aria-pressed={!isAnnual}
              onClick={() => setBillingCycle("monthly")}
            >
              Monthly
            </button>
            <button
              type="button"
              className={`lp-toggle-btn ${isAnnual ? "lp-toggle-btn--active" : ""}`}
              aria-pressed={isAnnual}
              onClick={() => setBillingCycle("annual")}
            >
              <span>Annual</span>
              <span className="lp-save-pill">2 months free</span>
            </button>
          </div>
        </div>

        <div className="lp-pricing-grid">
          {PRICING_PLANS.map((plan) => {
            const displayPrice = isAnnual ? plan.annualTotal : plan.monthlyPrice;
            const formattedPrice = `₹${displayPrice.toLocaleString("en-IN")}`;
            const periodLabel =
              plan.monthlyPrice === 0
                ? isAnnual
                  ? "/year"
                  : "/month"
                : isAnnual
                  ? "/year"
                  : "/month";

            return (
              <article
                key={plan.id}
                className={`lp-plan-card lp-reveal ${
                  plan.highlighted ? "lp-plan-card--highlight" : ""
                }`}
              >
                <div>
                  <div className="lp-plan-head">
                    <h3 className="lp-plan-name">{plan.name}</h3>
                    {plan.highlighted && <span className="lp-plan-tag">Popular Tier</span>}
                  </div>
                  <p className="lp-plan-pos">{plan.positioning}</p>

                  <div className="lp-plan-price-row">
                    <span className="lp-plan-price">{formattedPrice}</span>
                    <span className="lp-plan-period">{periodLabel}</span>
                  </div>

                  <div className="lp-plan-subprice">
                    {isAnnual && plan.monthlyPrice > 0
                      ? `10 × ₹${plan.monthlyPrice}/month (2 months free)`
                      : plan.monthlyPrice === 0
                        ? "Core billing free at launch"
                        : "Monthly billing"}
                  </div>

                  <p className="lp-plan-desc">{plan.description}</p>
                </div>

                <div className="lp-plan-foot">
                  <OnboardingActionButton
                    kind="startTrial"
                    planName={plan.name}
                    className={`lp-btn ${
                      plan.highlighted ? "lp-btn--primary" : "lp-btn--secondary"
                    }`}
                    onPendingOnboarding={onPendingOnboarding}
                  >
                    {plan.ctaLabel}
                    <ArrowRight size={15} aria-hidden="true" />
                  </OnboardingActionButton>
                  <span className="lp-plan-note">{plan.note}</span>
                </div>
              </article>
            );
          })}
        </div>

        <div className="lp-policy-box lp-reveal">
          <Info size={18} color="#17191F" style={{ flexShrink: 0, marginTop: "2px" }} aria-hidden="true" />
          <p>
            <strong>14-day Premium trial &amp; Free plan policy:</strong> A 14-day Premium trial
            starts automatically once a new shop completes self-service setup—no card required and
            no automatic charge on expiry. After the trial, the shop transitions to the applicable
            Free experience while retaining all business records. Plan names, indicative pricing,
            and entitlement limits remain configurable by Super Admin.
          </p>
        </div>
      </div>
    </section>
  );
};

export default PricingSection;
