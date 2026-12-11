import React from "react";

const VARIANT_MAP = {
  success: "kn-pill--success",
  warning: "kn-pill--warning",
  danger: "kn-pill--danger",
  error: "kn-pill--danger",
  info: "kn-pill--info",
  neutral: "kn-pill--neutral",
  gold: "kn-pill--gold",
};

const StatusBadge = ({ variant = "neutral", children, className = "" }) => {
  const pillClass = VARIANT_MAP[variant] || VARIANT_MAP.neutral;
  return <span className={`kn-pill ${pillClass} ${className}`}>{children}</span>;
};

export default StatusBadge;
