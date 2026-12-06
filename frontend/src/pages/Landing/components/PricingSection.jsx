import React from "react";
import { ArrowRight, CheckCircle2, Info, Sparkles } from "lucide-react";
import OnboardingActionButton from "./OnboardingActionButton";

const PricingSection = () => {
  return (
    <section id="pricing" className="lp-section" aria-labelledby="lp-pricing-heading">
      <div className="lp-container">
        <div className="lp-section-head lp-section-head--center lp-reveal">
          <span className="lp-eyebrow">SIMPLE, FLEXIBLE PLANS</span>
          <h2 id="lp-pricing-heading" className="lp-h2">
            Simple Plans. Smarter Business.
          </h2>
          <p className="lp-lead">
            Choose the right plan for your business. Start small, upgrade as your business grows.
          </p>
        </div>

        <div className="lp-coming-soon-card lp-reveal">
          <div className="lp-coming-soon-main">
            <span className="lp-coming-soon-badge">
              <Sparkles size={13} aria-hidden="true" />
              Plans &amp; Pricing — Coming Soon
            </span>
            <h3 className="lp-coming-soon-title">Plans &amp; Pricing — Coming Soon</h3>
            <p className="lp-coming-soon-copy">
              Final subscription plans and pricing details will be published after plan and
              entitlement matrices are formally approved. Until then, start with our full
              self-service onboarding and explore KANAKKU risk-free.
            </p>
            <div className="lp-coming-soon-actions">
              <OnboardingActionButton kind="startTrial" className="lp-btn lp-btn--primary">
                Start Free Trial
                <ArrowRight size={16} aria-hidden="true" />
              </OnboardingActionButton>
            </div>
          </div>

          <div className="lp-coming-soon-highlights" aria-label="Trial and Free experience highlights">
            <div className="lp-coming-soon-item">
              <CheckCircle2 size={18} color="#17191F" style={{ flexShrink: 0, marginTop: "2px" }} aria-hidden="true" />
              <div>
                <strong>14-day Premium trial on shop setup</strong>
                <span>Activates automatically once you complete self-service store provisioning.</span>
              </div>
            </div>
            <div className="lp-coming-soon-item">
              <CheckCircle2 size={18} color="#17191F" style={{ flexShrink: 0, marginTop: "2px" }} aria-hidden="true" />
              <div>
                <strong>No credit card required</strong>
                <span>Zero payment details collected at signup and no automatic charge on expiry.</span>
              </div>
            </div>
            <div className="lp-coming-soon-item">
              <CheckCircle2 size={18} color="#17191F" style={{ flexShrink: 0, marginTop: "2px" }} aria-hidden="true" />
              <div>
                <strong>Seamless Free experience fallback</strong>
                <span>
                  After the trial ends, your shop transitions to the applicable Free experience
                  while retaining all your existing business data.
                </span>
              </div>
            </div>
          </div>
        </div>

        <div className="lp-policy-box lp-reveal">
          <Info size={18} color="#17191F" style={{ flexShrink: 0, marginTop: "2px" }} aria-hidden="true" />
          <p>
            <strong>Pricing transparency policy:</strong> Draft pricing tiers and plan limits are
            not published until formally approved. Annual billing discounts (such as 2 months free)
            remain subject to final pricing approval.
          </p>
        </div>
      </div>
    </section>
  );
};

export default PricingSection;
