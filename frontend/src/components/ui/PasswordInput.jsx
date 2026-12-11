import React, { useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import "./ui.css";

/**
 * Reusable password input with accessible show/hide visibility toggle.
 */
const PasswordInput = ({
  id,
  value,
  onChange,
  placeholder = "Enter password",
  autoComplete,
  required = false,
  minLength,
  disabled = false,
  icon: LeadingIcon = null,
  className = "",
  ...rest
}) => {
  const [visible, setVisible] = useState(false);

  return (
    <div
      className={`kn-password-wrap ${
        LeadingIcon ? "kn-password-wrap--with-icon" : ""
      } ${className}`}
    >
      {LeadingIcon && (
        <LeadingIcon className="kn-password-wrap__icon" size={18} aria-hidden="true" />
      )}
      <input
        id={id}
        type={visible ? "text" : "password"}
        className="kn-password-wrap__input"
        value={value}
        onChange={onChange}
        placeholder={placeholder}
        autoComplete={autoComplete}
        required={required}
        minLength={minLength}
        disabled={disabled}
        {...rest}
      />
      <button
        type="button"
        className="kn-password-toggle"
        onClick={() => setVisible((prev) => !prev)}
        disabled={disabled}
        aria-label={visible ? "Hide password" : "Show password"}
        aria-pressed={visible}
        title={visible ? "Hide password" : "Show password"}
      >
        {visible ? <EyeOff size={17} /> : <Eye size={17} />}
      </button>
    </div>
  );
};

export default PasswordInput;
