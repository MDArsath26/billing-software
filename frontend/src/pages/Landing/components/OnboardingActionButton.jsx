import React from "react";
import { Link } from "react-router-dom";
import { ONBOARDING_ROUTES } from "../landingConfig";

const OnboardingActionButton = ({
  kind = "startTrial",
  className = "lp-btn lp-btn--primary",
  children,
  onAfterClick,
}) => {
  const destination =
    kind === "register" ? ONBOARDING_ROUTES.register : ONBOARDING_ROUTES.startTrial;

  return (
    <Link to={destination} className={className} onClick={onAfterClick}>
      {children}
    </Link>
  );
};

export default OnboardingActionButton;
