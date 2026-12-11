import React from "react";
import "./ui.css";

const VARIANT_CLASSES = {
  primary: "kn-btn--primary",
  gold: "kn-btn--gold",
  secondary: "kn-btn--secondary",
  outline: "kn-btn--outline",
  ghost: "kn-btn--ghost",
  danger: "kn-btn--danger",
};

const SIZE_CLASSES = {
  sm: "kn-btn--sm",
  md: "",
  lg: "kn-btn--lg",
};

const Button = ({
  children,
  variant = "primary",
  size = "md",
  loading = false,
  disabled = false,
  fullWidth = false,
  type = "button",
  className = "",
  ...rest
}) => {
  const classes = [
    "kn-btn",
    VARIANT_CLASSES[variant] || VARIANT_CLASSES.primary,
    SIZE_CLASSES[size] || "",
    fullWidth ? "kn-btn--full" : "",
    className,
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <button
      type={type}
      className={classes}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...rest}
    >
      {loading && <span className="kn-btn__spinner" aria-hidden="true" />}
      {children}
    </button>
  );
};

export default Button;
