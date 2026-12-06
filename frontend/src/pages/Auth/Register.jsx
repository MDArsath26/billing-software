import React, { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft, ArrowRight, CheckCircle2, Lock, Mail, Phone, RefreshCw, ShieldCheck, User } from "lucide-react";
import KanakkuLogo from "../../components/Brand/KanakkuLogo";
import GoogleSignInButton from "../../components/Auth/GoogleSignInButton";
import { useAuth } from "../../context/AuthContext";
import {
  getOnboardingConfig,
  registerAccount,
  resendInitialOtp,
  verifyInitialOtp,
} from "../../services/api";
import "../Login/Login.css";

const Register = () => {
  const [config, setConfig] = useState(null);
  const [channel, setChannel] = useState("EMAIL");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [step, setStep] = useState("FORM"); // FORM | OTP
  const [otp, setOtp] = useState("");
  const [targetMasked, setTargetMasked] = useState("");
  const [cooldown, setCooldown] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");

  const { completeTokenAuth, loginWithGoogle } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    let active = true;
    getOnboardingConfig()
      .then((res) => {
        if (!active) return;
        setConfig(res.data);
        if (!res.data?.channels?.email_otp && res.data?.channels?.phone_otp) {
          setChannel("PHONE");
        }
      })
      .catch(() => {
        if (active) setConfig({ registration_enabled: false, channels: {} });
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (cooldown <= 0) return undefined;
    const t = window.setInterval(() => {
      setCooldown((prev) => (prev <= 1 ? 0 : prev - 1));
    }, 1000);
    return () => window.clearInterval(t);
  }, [cooldown]);

  const currentTarget = channel === "EMAIL" ? email.trim() : phone.trim();

  const handleRegister = async (e) => {
    e.preventDefault();
    setError("");
    setInfo("");
    setLoading(true);
    try {
      const payload =
        channel === "EMAIL"
          ? { channel: "EMAIL", email: email.trim(), password, full_name: fullName.trim() }
          : { channel: "PHONE", phone: phone.trim(), password, full_name: fullName.trim() };
      const res = await registerAccount(payload);
      setTargetMasked(res.data.target_masked || currentTarget);
      setCooldown(res.data.resend_cooldown_seconds || 60);
      setStep("OTP");
      setInfo(res.data.detail || "Enter the 6-digit verification code sent to your contact.");
    } catch (err) {
      const data = err?.response?.data;
      setError(
        data?.detail ||
          data?.password?.[0] ||
          data?.email?.[0] ||
          data?.phone?.[0] ||
          "Unable to create account. Please check your details."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await verifyInitialOtp({
        channel,
        target: currentTarget,
        otp: otp.trim(),
      });
      const userData = completeTokenAuth(res.data);
      if (userData?.requires_shop_setup) {
        navigate("/onboarding/shop-setup", { replace: true });
      } else {
        navigate("/dashboard", { replace: true });
      }
    } catch (err) {
      setError(err?.response?.data?.detail || "Invalid or expired 6-digit verification code.");
    } finally {
      setLoading(false);
    }
  };

  const handleResend = async () => {
    if (cooldown > 0) return;
    setError("");
    setInfo("");
    setLoading(true);
    try {
      const res = await resendInitialOtp({ channel, target: currentTarget });
      setCooldown(res.data.resend_cooldown_seconds || 60);
      setInfo(res.data.detail || "Verification code re-sent.");
    } catch (err) {
      setError(err?.response?.data?.detail || "Unable to resend verification code.");
    } finally {
      setLoading(false);
    }
  };

  const handleGoogleCredential = useCallback(
    async (idToken, nonce) => {
      setError("");
      setLoading(true);
      try {
        const userData = await loginWithGoogle(idToken, nonce);
        if (userData?.requires_shop_setup) {
          navigate("/onboarding/shop-setup", { replace: true });
        } else {
          navigate("/dashboard", { replace: true });
        }
      } catch (err) {
        setError(err?.response?.data?.detail || "Google registration failed.");
      } finally {
        setLoading(false);
      }
    },
    [loginWithGoogle, navigate]
  );

  const handleGoogleError = useCallback((err) => {
    setError(typeof err === "string" ? err : err?.response?.data?.detail || "Google sign-in failed.");
  }, []);

  const showPhoneTab = Boolean(config?.channels?.phone_otp);
  const showGoogle = Boolean(config?.channels?.google_oauth) && Boolean(config?.google_client_id);

  return (
    <div className="kn-auth-shell">
      <aside className="kn-auth-brand-pane">
        <div className="kn-auth-brand-top">
          <KanakkuLogo dark subtitle="Grow Your Business Smarter" />
          <Link to="/" className="kn-auth-back-link">
            <ArrowLeft size={15} />
            <span>Back to Home</span>
          </Link>
        </div>

        <div className="kn-auth-showcase">
          <KanakkuLogo variant="hero" />
          <h1>
            Start your <span>14-Day Free Trial</span> in 2 minutes.
          </h1>
          <p>
            Self-service onboarding with zero manual approvals. Verify your contact, set up your
            retail shop profile, and start billing immediately.
          </p>
          <div className="kn-auth-highlights">
            <div className="kn-auth-highlight">
              <CheckCircle2 size={16} color="#10b981" />
              <span>No credit card or payment details required</span>
            </div>
            <div className="kn-auth-highlight">
              <CheckCircle2 size={16} color="#10b981" />
              <span>Automatic fallback to ₹0 Free plan after trial</span>
            </div>
            <div className="kn-auth-highlight">
              <CheckCircle2 size={16} color="#10b981" />
              <span>Clothing variants, GST optional, &amp; full data export</span>
            </div>
          </div>
        </div>

        <div className="kn-auth-brand-foot">
          <span>© {new Date().getFullYear()} Kanakku SaaS</span>
          <span>Autopilot Onboarding</span>
        </div>
      </aside>

      <main className="kn-auth-form-pane">
        <div className="kn-auth-card">
          {step === "FORM" ? (
            <>
              <div className="kn-auth-header">
                <h2>Create your Kanakku account</h2>
                <p>Step 1 of 2 — Verify your identity to provision your shop</p>
              </div>

              {config && !config.registration_enabled && (
                <div className="kn-alert kn-alert--warning">
                  Public registrations are currently paused by the platform administrator. Existing
                  pending accounts can still verify below.
                </div>
              )}

              {config && channel === "EMAIL" && config.channels && !config.channels.email_otp && (
                <div className="kn-alert kn-alert--warning">
                  Email verification delivery is not configured on this server right now.
                  {showGoogle ? " You can still continue with Google Sign-In below." : ""}
                </div>
              )}

              {error && <div className="kn-alert kn-alert--error">{error}</div>}

              {showPhoneTab && (
                <div className="kn-auth-tabs">
                  <button
                    type="button"
                    className={`kn-auth-tab ${channel === "EMAIL" ? "active" : ""}`}
                    onClick={() => setChannel("EMAIL")}
                  >
                    <Mail size={15} />
                    <span>Email</span>
                  </button>
                  <button
                    type="button"
                    className={`kn-auth-tab ${channel === "PHONE" ? "active" : ""}`}
                    onClick={() => setChannel("PHONE")}
                  >
                    <Phone size={15} />
                    <span>Phone OTP</span>
                  </button>
                </div>
              )}

              <form onSubmit={handleRegister} className="kn-auth-form">
                <div className="kn-field">
                  <label htmlFor="reg-name">Your Full Name *</label>
                  <div className="kn-input-wrap">
                    <User className="kn-input-icon" size={18} />
                    <input
                      id="reg-name"
                      type="text"
                      placeholder="Aravind Kumar"
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      required
                    />
                  </div>
                </div>

                {channel === "EMAIL" ? (
                  <div className="kn-field">
                    <label htmlFor="reg-email">Business Email *</label>
                    <div className="kn-input-wrap">
                      <Mail className="kn-input-icon" size={18} />
                      <input
                        id="reg-email"
                        type="email"
                        placeholder="owner@yourshop.in"
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        required
                      />
                    </div>
                  </div>
                ) : (
                  <div className="kn-field">
                    <label htmlFor="reg-phone">Mobile Number *</label>
                    <div className="kn-input-wrap">
                      <Phone className="kn-input-icon" size={18} />
                      <input
                        id="reg-phone"
                        type="tel"
                        placeholder="9876543210 or +919876543210"
                        value={phone}
                        onChange={(e) => setPhone(e.target.value)}
                        required
                      />
                    </div>
                  </div>
                )}

                <div className="kn-field">
                  <label htmlFor="reg-password">Create Password *</label>
                  <div className="kn-input-wrap">
                    <Lock className="kn-input-icon" size={18} />
                    <input
                      id="reg-password"
                      type="password"
                      placeholder="At least 8 characters"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      minLength={8}
                      required
                    />
                  </div>
                </div>

                <button type="submit" className="kn-auth-submit" disabled={loading}>
                  <span>{loading ? "Sending Verification Code..." : "Continue & Verify"}</span>
                  <ArrowRight size={17} />
                </button>
              </form>

              {showGoogle && (
                <>
                  <div className="kn-auth-divider">or</div>
                  <GoogleSignInButton
                    clientId={config.google_client_id}
                    flow="login"
                    label="Sign up with Google"
                    onCredential={handleGoogleCredential}
                    onError={handleGoogleError}
                    disabled={loading}
                  />
                </>
              )}
            </>
          ) : (
            <>
              <div className="kn-auth-header">
                <h2>Enter 6-Digit Verification Code</h2>
                <p>
                  We sent a verification code to <strong>{targetMasked}</strong>
                </p>
              </div>

              {info && <div className="kn-alert kn-alert--info">{info}</div>}
              {error && <div className="kn-alert kn-alert--error">{error}</div>}

              <form onSubmit={handleVerifyOtp} className="kn-auth-form">
                <div className="kn-field">
                  <label htmlFor="otp-code">6-Digit OTP</label>
                  <input
                    id="otp-code"
                    type="text"
                    inputMode="numeric"
                    maxLength={6}
                    className="kn-otp-input"
                    placeholder="••••••"
                    value={otp}
                    onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
                    required
                    autoFocus
                  />
                </div>

                <button type="submit" className="kn-auth-submit" disabled={loading || otp.length !== 6}>
                  <ShieldCheck size={17} />
                  <span>{loading ? "Verifying..." : "Verify & Continue to Shop Setup"}</span>
                </button>

                <div className="kn-auth-links">
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => setStep("FORM")}
                  >
                    Change Contact
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    disabled={cooldown > 0 || loading}
                    onClick={handleResend}
                  >
                    <RefreshCw size={14} />
                    <span>{cooldown > 0 ? `Resend in ${cooldown}s` : "Resend OTP"}</span>
                  </button>
                </div>
              </form>
            </>
          )}

          <div className="kn-auth-foot">
            Already have a shop? <Link to="/login">Sign in to your account</Link>
          </div>
        </div>
      </main>
    </div>
  );
};

export default Register;
