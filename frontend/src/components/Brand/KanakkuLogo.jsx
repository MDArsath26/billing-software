import React from "react";

export const KANAKKU_LOGO_SRC = "/KANAKKU%20Premium%20Fintech%20Brand%20Logo.png";

const KanakkuLogo = ({
  variant = "compact",
  dark = true,
  subtitle = "Grow Your Business Smarter",
}) => {
  if (variant === "hero") {
    return (
      <div className="kn-logo-hero">
        <img
          src={KANAKKU_LOGO_SRC}
          alt="Kanakku — Grow Your Business Smarter"
          className="kn-logo-hero-img"
        />
      </div>
    );
  }

  return (
    <div className={`kn-brand-lockup ${dark ? "kn-brand-lockup--dark" : "kn-brand-lockup--light"}`}>
      <div className="kn-brand-thumb">
        <img src={KANAKKU_LOGO_SRC} alt="Kanakku logo" />
      </div>
      <div className="kn-brand-copy">
        <span className="kn-brand-title">KANAKKU</span>
        {subtitle && <span className="kn-brand-sub">{subtitle}</span>}
      </div>
    </div>
  );
};

export default KanakkuLogo;
