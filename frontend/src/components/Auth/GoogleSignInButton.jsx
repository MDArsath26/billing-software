import React, { useEffect, useRef, useState } from "react";
import { issueGoogleChallenge } from "../../services/api";

let gsiScriptPromise = null;

function loadGoogleIdentityScript() {
  if (typeof window === "undefined") return Promise.reject(new Error("No window"));
  if (window.google?.accounts?.id) return Promise.resolve();
  if (gsiScriptPromise) return gsiScriptPromise;

  gsiScriptPromise = new Promise((resolve, reject) => {
    const existing = document.querySelector('script[src="https://accounts.google.com/gsi/client"]');
    if (existing) {
      existing.addEventListener("load", () => resolve());
      existing.addEventListener("error", () => reject(new Error("Failed to load Google Sign-In")));
      return;
    }
    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.defer = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("Failed to load Google Sign-In script"));
    document.head.appendChild(script);
  });
  return gsiScriptPromise;
}

const GoogleSignInButton = ({
  clientId,
  flow = "login",
  label = "Continue with Google",
  onCredential,
  onError,
  disabled = false,
}) => {
  const [busy, setBusy] = useState(false);
  const nonceRef = useRef(null);
  const btnContainerRef = useRef(null);
  const [gisReady, setGisReady] = useState(false);

  useEffect(() => {
    let active = true;
    if (!clientId) return undefined;

    loadGoogleIdentityScript()
      .then(async () => {
        if (!active || !window.google?.accounts?.id) return;
        const challengeRes = await issueGoogleChallenge({ flow, client_id: clientId });
        if (!active) return;
        nonceRef.current = challengeRes.data.nonce;

        window.google.accounts.id.initialize({
          client_id: clientId,
          nonce: challengeRes.data.nonce,
          callback: async (response) => {
            if (!response?.credential) {
              onError?.("Google did not return a credential.");
              return;
            }
            setBusy(true);
            try {
              await onCredential(response.credential, nonceRef.current);
              // Refresh challenge nonce in case user retries
              const nextChallenge = await issueGoogleChallenge({ flow, client_id: clientId });
              nonceRef.current = nextChallenge.data.nonce;
            } catch (err) {
              onError?.(err);
            } finally {
              setBusy(false);
            }
          },
        });

        if (btnContainerRef.current) {
          btnContainerRef.current.innerHTML = "";
          window.google.accounts.id.renderButton(btnContainerRef.current, {
            theme: "outline",
            size: "large",
            width: "100%",
            text: flow === "link" ? "continue_with" : "signin_with",
          });
        }
        setGisReady(true);
      })
      .catch(() => {
        if (active) setGisReady(false);
      });

    return () => {
      active = false;
    };
  }, [clientId, flow, onCredential, onError]);

  if (!clientId) return null;

  return (
    <div className="kn-google-wrap">
      <div
        ref={btnContainerRef}
        style={{
          display: gisReady ? "flex" : "none",
          justifyContent: "center",
          opacity: disabled || busy ? 0.6 : 1,
          pointerEvents: disabled || busy ? "none" : "auto",
        }}
      />
      {!gisReady && (
        <button
          type="button"
          className="kn-google-fallback-btn"
          disabled={disabled || busy}
          onClick={() => onError?.("Google Sign-In is still initializing or blocked in this browser.")}
        >
          <span>{busy ? "Verifying Google..." : label}</span>
        </button>
      )}
    </div>
  );
};

export default GoogleSignInButton;
