import React, { useEffect } from "react";
import { X } from "lucide-react";
import "./ui.css";

const Modal = ({
  isOpen,
  onClose,
  title,
  size = "md",
  children,
  footer = null,
}) => {
  useEffect(() => {
    if (!isOpen) return undefined;

    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const handleKeyDown = (e) => {
      if (e.key === "Escape") {
        onClose?.();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const sizeClass =
    size === "lg" ? "kn-modal--lg" : size === "sm" ? "kn-modal--sm" : "";

  return (
    <div
      className="kn-modal-backdrop"
      onClick={() => onClose?.()}
      role="presentation"
    >
      <div
        className={`kn-modal ${sizeClass}`}
        role="dialog"
        aria-modal="true"
        aria-label={typeof title === "string" ? title : "Dialog"}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="kn-modal-header">
          <h2>{title}</h2>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => onClose?.()}
            aria-label="Close dialog"
          >
            <X size={16} />
          </button>
        </div>
        <div>{children}</div>
        {footer && <div className="kn-modal-footer">{footer}</div>}
      </div>
    </div>
  );
};

export default Modal;
