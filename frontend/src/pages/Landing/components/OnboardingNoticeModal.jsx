import React, { useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Sparkles, X } from "lucide-react";
import { ONBOARDING_ROUTES } from "../landingConfig";

const OnboardingNoticeModal = ({ pendingContext, onClose }) => {
  const closeBtnRef = useRef(null);

  useEffect(() => {
    if (!pendingContext) return undefined;
    closeBtnRef.current?.focus();

    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [pendingContext, onClose]);

  if (!pendingContext) return null;

  const isRegister = pendingContext.kind === "register";
  const heading = pendingContext.planName
    ? `${pendingContext.planName} Plan — Self-Service Onboarding`
    : isRegister
      ? "Register Your Retail Shop"
      : "Start Your 14-Day Free Trial";

  return (
    <div
      className="lp-modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="lp-onboarding-modal-title"
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className="lp-modal">
        <button
          ref={closeBtnRef}
          type="button"
          className="lp-modal-close"
          aria-label="Close onboarding status dialog"
          onClick={onClose}
        >
          <X size={18} aria-hidden="true" />
        </button>

        <span className="lp-eyebrow">
          <Sparkles size={13} aria-hidden="true" />
          Self-Service Integration Next
        </span>

        <h2 id="lp-onboarding-modal-title" className="lp-modal-title">
          {heading}
        </h2>

        <p className="lp-modal-copy">
          Public self-service account registration (email + password, phone + password, or Google
          sign-in) and automatic 14-day Premium trial provisioning are planned for the next
          onboarding release.
        </p>

        <div className="lp-modal-box">
          <strong>Already have a Shop Owner account?</strong> Sign in through the existing shop
          login portal, or review the 5-step onboarding workflow on this page.
        </div>

        <div className="lp-modal-actions">
          <Link to={ONBOARDING_ROUTES.login} className="lp-btn lp-btn--primary" onClick={onClose}>
            Go to Login
            <ArrowRight size={15} aria-hidden="true" />
          </Link>
          <a href="#how-it-works" className="lp-btn lp-btn--secondary" onClick={onClose}>
            See How It Works
          </a>
        </div>
      </div>
    </div>
  );
};

export default OnboardingNoticeModal;
