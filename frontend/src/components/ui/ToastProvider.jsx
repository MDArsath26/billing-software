import React, { useCallback, useMemo, useRef, useState } from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from "lucide-react";
import { ToastContext } from "./toastContext";
import "./ui.css";

const TOAST_ICONS = {
  success: { Icon: CheckCircle2, color: "#10b981" },
  error: { Icon: AlertCircle, color: "#ef4444" },
  warning: { Icon: AlertTriangle, color: "#f5a623" },
  info: { Icon: Info, color: "#38bdf8" },
};

const ToastProvider = ({ children }) => {
  const [toasts, setToasts] = useState([]);
  const idCounter = useRef(0);

  const dismiss = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const showToast = useCallback(
    (message, type = "info", duration = 3500) => {
      if (!message) return;
      idCounter.current += 1;
      const id = idCounter.current;
      setToasts((prev) => [...prev, { id, message, type }]);
      if (duration > 0) {
        window.setTimeout(() => {
          dismiss(id);
        }, duration);
      }
    },
    [dismiss]
  );

  const value = useMemo(
    () => ({
      showToast,
      success: (msg, duration) => showToast(msg, "success", duration),
      error: (msg, duration) => showToast(msg, "error", duration),
      warning: (msg, duration) => showToast(msg, "warning", duration),
      info: (msg, duration) => showToast(msg, "info", duration),
    }),
    [showToast]
  );

  return (
    <ToastContext.Provider value={value}>
      {children}
      {toasts.length > 0 && (
        <div className="kn-toast-viewport" role="region" aria-label="Notifications" aria-live="polite">
          {toasts.map((t) => {
            const cfg = TOAST_ICONS[t.type] || TOAST_ICONS.info;
            const Icon = cfg.Icon;
            return (
              <div key={t.id} className={`kn-toast kn-toast--${t.type}`} role="status">
                <Icon size={18} color={cfg.color} style={{ flexShrink: 0, marginTop: "1px" }} />
                <span>{t.message}</span>
                <button
                  type="button"
                  className="kn-toast__close"
                  onClick={() => dismiss(t.id)}
                  aria-label="Dismiss notification"
                >
                  <X size={15} />
                </button>
              </div>
            );
          })}
        </div>
      )}
    </ToastContext.Provider>
  );
};

export default ToastProvider;
