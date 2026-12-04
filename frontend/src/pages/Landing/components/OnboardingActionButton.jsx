import React from "react";
import { Link } from "react-router-dom";
import { ONBOARDING_ROUTES } from "../landingConfig";

const OnboardingActionButton = ({
  kind = "startTrial",
  className = "lp-btn lp-btn--primary",
  children,
  onPendingOnboarding,
  onAfterClick,
  planName = null,
}) => {
  const destination =
    kind === "register" ? ONBOARDING_ROUTES.register : ONBOARDING_ROUTES.startTrial;

  if (destination) {
    const targetUrl = planName
      ? `${destination}?plan=${encodeURIComponent(planName.toLowerCase())}`
      : destination;
    return (
      <Link to={targetUrl} className={className} onClick={onAfterClick}>
        {children}
      </Link>
    );
  }

  return (
    <button
      type="button"
      className={className}
      onClick={() => {
        if (onAfterClick) onAfterClick();
        onPendingOnboarding?.({ kind, planName });
      }}
    >
      {children}
    </button>
  );
};

export default OnboardingActionButton;
