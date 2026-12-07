import React, { useCallback, useEffect, useRef, useState } from "react";
import { RefreshCw, ShieldAlert, ShieldCheck } from "lucide-react";

const PROVIDER_CONFIG = {
  turnstile: {
    label: "Cloudflare Turnstile",
    scriptSrc: "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit",
    isLoaded: () => typeof window !== "undefined" && Boolean(window.turnstile),
  },
  recaptcha: {
    label: "Google reCAPTCHA",
    scriptSrc: "https://www.google.com/recaptcha/api.js?render=explicit",
    isLoaded: () => typeof window !== "undefined" && Boolean(window.grecaptcha?.render),
  },
};

const scriptPromises = new Map();

function loadProviderScript(provider) {
  if (typeof window === "undefined" || typeof document === "undefined") {
    return Promise.reject(new Error("Browser environment is required for CAPTCHA."));
  }

  const meta = PROVIDER_CONFIG[provider];
  if (!meta) {
    return Promise.reject(new Error(`Unsupported CAPTCHA provider: ${provider}`));
  }

  if (meta.isLoaded()) {
    return Promise.resolve();
  }

  if (scriptPromises.has(provider)) {
    return scriptPromises.get(provider);
  }

  const promise = new Promise((resolve, reject) => {
    const existing = document.querySelector(`script[src="${meta.scriptSrc}"]`);
    if (existing) {
      if (meta.isLoaded()) {
        resolve();
        return;
      }
      existing.addEventListener("load", () => resolve(), { once: true });
      existing.addEventListener(
        "error",
        () => {
          scriptPromises.delete(provider);
          reject(new Error(`Failed to load ${meta.label} script.`));
        },
        { once: true }
      );
      return;
    }

    const script = document.createElement("script");
    script.src = meta.scriptSrc;
    script.async = true;
    script.defer = true;
    script.onload = () => resolve();
    script.onerror = () => {
      scriptPromises.delete(provider);
      script.remove();
      reject(new Error(`Unable to load ${meta.label} verification widget.`));
    };
    document.head.appendChild(script);
  });

  scriptPromises.set(provider, promise);
  return promise;
}

const CaptchaWidget = ({
  enabled = false,
  provider: propProvider,
  siteKey: propSiteKey,
  resetTrigger = 0,
  onTokenChange,
  label = "Security Verification",
}) => {
  const resolvedProvider = (
    propProvider ||
    import.meta.env?.VITE_CAPTCHA_PROVIDER ||
    "turnstile"
  )
    .trim()
    .toLowerCase();
  const resolvedSiteKey = (
    propSiteKey ||
    import.meta.env?.VITE_CAPTCHA_SITE_KEY ||
    ""
  ).trim();

  const containerRef = useRef(null);
  const widgetIdRef = useRef(null);
  const onTokenChangeRef = useRef(onTokenChange);

  const [widgetState, setWidgetState] = useState("loading"); // loading | ready | verified | expired | error
  const [widgetError, setWidgetError] = useState("");
  const [reloadNonce, setReloadNonce] = useState(0);

  useEffect(() => {
    onTokenChangeRef.current = onTokenChange;
  }, [onTokenChange]);

  const clearToken = useCallback(() => {
    onTokenChangeRef.current?.("");
  }, []);

  useEffect(() => {
    if (!enabled || !resolvedSiteKey || !PROVIDER_CONFIG[resolvedProvider]) {
      return undefined;
    }

    let cancelled = false;
    const container = containerRef.current;
    if (!container) return undefined;

    loadProviderScript(resolvedProvider)
      .then(() => {
        if (cancelled || !containerRef.current) return;

        const renderCallbacks = {
          sitekey: resolvedSiteKey,
          theme: "light",
          callback: (token) => {
            if (cancelled) return;
            setWidgetState("verified");
            setWidgetError("");
            onTokenChangeRef.current?.(token || "");
          },
          "expired-callback": () => {
            if (cancelled) return;
            setWidgetState("expired");
            setWidgetError("Security verification expired. Please verify again.");
            clearToken();
          },
          "error-callback": () => {
            if (cancelled) return;
            setWidgetState("error");
            setWidgetError("Security verification failed to load. Please retry.");
            clearToken();
          },
        };

        container.innerHTML = "";
        if (resolvedProvider === "turnstile" && window.turnstile) {
          widgetIdRef.current = window.turnstile.render(container, renderCallbacks);
          setWidgetState("ready");
          setWidgetError("");
        } else if (resolvedProvider === "recaptcha" && window.grecaptcha?.ready) {
          window.grecaptcha.ready(() => {
            if (cancelled || !containerRef.current || !window.grecaptcha?.render) return;
            widgetIdRef.current = window.grecaptcha.render(container, renderCallbacks);
            setWidgetState("ready");
            setWidgetError("");
          });
        } else {
          throw new Error("CAPTCHA SDK initialized unexpectedly.");
        }
      })
      .catch((err) => {
        if (cancelled) return;
        setWidgetState("error");
        setWidgetError(err?.message || "Unable to load security verification widget.");
        clearToken();
      });

    return () => {
      cancelled = true;
      const wid = widgetIdRef.current;
      widgetIdRef.current = null;
      if (wid !== null && wid !== undefined && resolvedProvider === "turnstile" && window.turnstile?.remove) {
        try {
          window.turnstile.remove(wid);
        } catch {
          // Ignore unmount cleanup error
        }
      }
      if (container) {
        container.innerHTML = "";
      }
    };
  }, [enabled, resolvedProvider, resolvedSiteKey, reloadNonce, clearToken]);

  useEffect(() => {
    if (!enabled || !resetTrigger) return;
    const wid = widgetIdRef.current;
    if (wid === null || wid === undefined) return;
    clearToken();
    const timer = window.setTimeout(() => {
      try {
        if (resolvedProvider === "turnstile" && window.turnstile?.reset) {
          window.turnstile.reset(wid);
          setWidgetState("ready");
        } else if (resolvedProvider === "recaptcha" && window.grecaptcha?.reset) {
          window.grecaptcha.reset(wid);
          setWidgetState("ready");
        }
      } catch {
        setReloadNonce((n) => n + 1);
      }
    }, 0);
    return () => window.clearTimeout(timer);
  }, [enabled, resetTrigger, resolvedProvider, clearToken]);

  const handleManualRetry = () => {
    clearToken();
    setWidgetState("loading");
    setWidgetError("");
    const wid = widgetIdRef.current;
    if (wid !== null && wid !== undefined) {
      try {
        if (resolvedProvider === "turnstile" && window.turnstile?.reset) {
          window.turnstile.reset(wid);
          setWidgetState("ready");
          return;
        }
        if (resolvedProvider === "recaptcha" && window.grecaptcha?.reset) {
          window.grecaptcha.reset(wid);
          setWidgetState("ready");
          return;
        }
      } catch {
        // Fall through to full re-render
      }
    }
    setReloadNonce((n) => n + 1);
  };

  if (!enabled) {
    return null;
  }

  if (!resolvedSiteKey || !PROVIDER_CONFIG[resolvedProvider]) {
    return (
      <div className="kn-alert kn-alert--warning" style={{ fontSize: "0.82rem" }}>
        <ShieldAlert size={16} style={{ flexShrink: 0, marginTop: "2px" }} />
        <span>
          Bot protection is enabled, but public CAPTCHA site-key configuration is incomplete.
          Please contact platform support if this persists.
        </span>
      </div>
    );
  }

  return (
    <div className="kn-field">
      <label>
        {label} ({PROVIDER_CONFIG[resolvedProvider].label}) *
      </label>

      <div
        style={{
          minHeight: "68px",
          padding: "0.5rem",
          borderRadius: "10px",
          border: "1px solid #e2e8f0",
          background: "#f8fafc",
          display: "flex",
          flexDirection: "column",
          alignItems: "flex-start",
          justifyContent: "center",
          gap: "0.4rem",
        }}
      >
        <div ref={containerRef} />

        {widgetState === "loading" && (
          <span style={{ fontSize: "0.8rem", color: "#64748b" }}>
            Loading security check...
          </span>
        )}

        {widgetState === "verified" && (
          <span
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "0.35rem",
              fontSize: "0.78rem",
              color: "#0f766e",
              fontWeight: 600,
            }}
          >
            <ShieldCheck size={14} />
            <span>Verification completed</span>
          </span>
        )}

        {(widgetState === "expired" || widgetState === "error") && (
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              width: "100%",
              gap: "0.5rem",
              flexWrap: "wrap",
            }}
          >
            <span style={{ fontSize: "0.78rem", color: "#b91c1c" }}>
              {widgetError || "Verification check needs retry."}
            </span>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={handleManualRetry}
              style={{ display: "inline-flex", alignItems: "center", gap: "0.3rem" }}
            >
              <RefreshCw size={13} />
              <span>Retry</span>
            </button>
          </div>
        )}
      </div>
    </div>
  );
};

export default CaptchaWidget;
