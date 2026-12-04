import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Menu, ReceiptText, X } from "lucide-react";
import { NAV_ITEMS, ONBOARDING_ROUTES } from "../landingConfig";
import OnboardingActionButton from "./OnboardingActionButton";

const LandingNavbar = ({ onPendingOnboarding }) => {
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        setMobileOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  const closeMobile = () => setMobileOpen(false);

  return (
    <header className="lp-nav-wrap">
      <div className="lp-container">
        <nav className="lp-nav" aria-label="Primary navigation">
          <Link to="/" className="lp-brand" onClick={closeMobile}>
            <span className="lp-brand-mark" aria-hidden="true">
              <ReceiptText size={19} />
            </span>
            <span>Billing Software</span>
          </Link>

          <div className="lp-nav-links">
            {NAV_ITEMS.map((item) => (
              <a key={item.href} href={item.href} className="lp-nav-link">
                {item.label}
              </a>
            ))}
          </div>

          <div className="lp-nav-actions">
            <Link to={ONBOARDING_ROUTES.login} className="lp-btn lp-btn--ghost lp-btn--sm">
              Login
            </Link>
            <OnboardingActionButton
              kind="register"
              className="lp-btn lp-btn--secondary lp-btn--sm"
              onPendingOnboarding={onPendingOnboarding}
            >
              Register
            </OnboardingActionButton>
            <OnboardingActionButton
              kind="startTrial"
              className="lp-btn lp-btn--primary lp-btn--sm"
              onPendingOnboarding={onPendingOnboarding}
            >
              Start Free Trial
              <ArrowRight size={15} aria-hidden="true" />
            </OnboardingActionButton>
          </div>

          <button
            type="button"
            className="lp-mobile-toggle"
            aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
            aria-expanded={mobileOpen}
            aria-controls="lp-mobile-menu"
            onClick={() => setMobileOpen((prev) => !prev)}
          >
            {mobileOpen ? <X size={20} aria-hidden="true" /> : <Menu size={20} aria-hidden="true" />}
          </button>
        </nav>
      </div>

      {mobileOpen && (
        <div id="lp-mobile-menu" className="lp-mobile-drawer">
          {NAV_ITEMS.map((item) => (
            <a
              key={item.href}
              href={item.href}
              className="lp-mobile-link"
              onClick={closeMobile}
            >
              {item.label}
            </a>
          ))}

          <div className="lp-mobile-actions">
            <Link
              to={ONBOARDING_ROUTES.login}
              className="lp-btn lp-btn--secondary"
              onClick={closeMobile}
            >
              Login
            </Link>
            <OnboardingActionButton
              kind="register"
              className="lp-btn lp-btn--secondary"
              onPendingOnboarding={onPendingOnboarding}
              onAfterClick={closeMobile}
            >
              Register
            </OnboardingActionButton>
            <OnboardingActionButton
              kind="startTrial"
              className="lp-btn lp-btn--primary"
              onPendingOnboarding={onPendingOnboarding}
              onAfterClick={closeMobile}
            >
              Start Free Trial
              <ArrowRight size={15} aria-hidden="true" />
            </OnboardingActionButton>
          </div>
        </div>
      )}
    </header>
  );
};

export default LandingNavbar;
