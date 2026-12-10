import React, { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, CheckCircle2, LogOut, Sparkles, Store } from "lucide-react";
import KanakkuLogo from "../../components/Brand/KanakkuLogo";
import { useAuth } from "../../context/AuthContext";
import { checkShopSlug, provisionShop } from "../../services/api";
import "../Login/Login.css";

const slugify = (val) =>
  val
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9\s-]/g, "")
    .replace(/\s+/g, "-")
    .replace(/-+/g, "-")
    .replace(/^-|-$/g, "");

const ShopSetupWizard = () => {
  const { user, completeTokenAuth, logout } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    name: "",
    slug: "",
    business_type: "Clothing & Textile Retail",
    owner_name: user?.full_name || "",
    phone: user?.phone || "",
    email: user?.email || "",
    address_line1: "",
    city: "",
    state: "",
    pincode: "",
    gst_enabled: false,
    gstin: "",
    tax_inclusive: false,
  });
  const [slugTouched, setSlugTouched] = useState(false);
  const [slugCheck, setSlugCheck] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const idempotencyKeyRef = useRef(
    typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID()
      : `setup-${Date.now()}-${Math.random().toString(36).slice(2)}`
  );

  useEffect(() => {
    if (user && !user.requires_shop_setup) {
      navigate("/dashboard", { replace: true });
    }
  }, [user, navigate]);

  useEffect(() => {
    if (!form.slug) {
      setSlugCheck(null);
      return undefined;
    }
    const timer = window.setTimeout(async () => {
      try {
        const res = await checkShopSlug({ slug: form.slug });
        setSlugCheck(res.data);
      } catch {
        setSlugCheck(null);
      }
    }, 300);
    return () => window.clearTimeout(timer);
  }, [form.slug]);

  const handleNameChange = (value) => {
    setForm((prev) => ({
      ...prev,
      name: value,
      slug: slugTouched ? prev.slug : slugify(value),
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await provisionShop(form, idempotencyKeyRef.current);
      completeTokenAuth(res.data);
      navigate("/dashboard", { replace: true });
    } catch (err) {
      const data = err?.response?.data;
      if (data?.detail) {
        setError(data.detail);
      } else if (data && typeof data === "object") {
        const msg = Object.entries(data)
          .map(([k, v]) => `${k}: ${Array.isArray(v) ? v[0] : v}`)
          .join(" | ");
        setError(msg || "Unable to complete shop setup.");
      } else {
        setError("Unable to complete shop setup.");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="kn-auth-shell">
      <aside className="kn-auth-brand-pane">
        <div className="kn-auth-brand-top">
          <KanakkuLogo dark subtitle="Shop Provisioning" />
          <button
            type="button"
            className="kn-auth-back-link"
            style={{ background: "none", border: "none" }}
            onClick={() => {
              logout();
              navigate("/login");
            }}
          >
            <LogOut size={15} />
            <span>Sign out</span>
          </button>
        </div>

        <div className="kn-auth-showcase">
          <KanakkuLogo variant="hero" />
          <h1>
            Almost ready! Configure <span>your shop</span>.
          </h1>
          <p>
            Once you save your shop details, Kanakku automatically provisions your isolated store
            workspace, owner permissions, and 14-day Premium trial.
          </p>
          <div className="kn-auth-highlights">
            <div className="kn-auth-highlight">
              <Sparkles size={16} color="#D5A642" />
              <span>14-day Premium trial activated automatically</span>
            </div>
            <div className="kn-auth-highlight">
              <CheckCircle2 size={16} color="#D5A642" />
              <span>No card required &amp; zero automatic charges</span>
            </div>
            <div className="kn-auth-highlight">
              <CheckCircle2 size={16} color="#8ECDF0" />
              <span>Enable or disable GST anytime in Shop Settings</span>
            </div>
          </div>
        </div>

        <div className="kn-auth-brand-foot">
          <span>© 2026 KANAKKU</span>
          <span>Step 2 of 2</span>
        </div>
      </aside>

      <main className="kn-auth-form-pane">
        <div className="kn-auth-card kn-auth-card--wide">
          <div className="kn-auth-mobile-bar">
            <KanakkuLogo dark={false} subtitle="" />
            <button
              type="button"
              className="kn-auth-mobile-home"
              onClick={() => {
                logout();
                navigate("/login");
              }}
            >
              <LogOut size={14} />
              <span>Sign out</span>
            </button>
          </div>
          <div className="kn-auth-header">
            <h2>
              <Store size={22} style={{ display: "inline", verticalAlign: "-4px", marginRight: "8px", color: "#17191F" }} />
              Set up your Retail Shop
            </h2>
            <p>Step 2 of 2 — Create your store workspace and activate your 14-day Premium trial</p>
          </div>

          {user && !user.email_verified && (
            <div className="kn-alert kn-alert--info" style={{ fontSize: "0.82rem" }}>
              Your owner email is currently unverified. You can complete shop setup now and verify
              your email once email verification launches.
            </div>
          )}

          {error && <div className="kn-alert kn-alert--error">{error}</div>}

          <form onSubmit={handleSubmit} className="kn-auth-form">
            <div className="grid grid-cols-2 gap-3">
              <div className="kn-field">
                <label htmlFor="shop-name">Shop Name *</label>
                <input
                  id="shop-name"
                  type="text"
                  placeholder="Aravind Silks & Menswear"
                  value={form.name}
                  onChange={(e) => handleNameChange(e.target.value)}
                  required
                />
              </div>

              <div className="kn-field">
                <label htmlFor="shop-slug">Unique Shop Identifier *</label>
                <input
                  id="shop-slug"
                  type="text"
                  placeholder="aravind-silks"
                  value={form.slug}
                  onChange={(e) => {
                    setSlugTouched(true);
                    setForm({ ...form, slug: slugify(e.target.value) });
                  }}
                  required
                />
                {slugCheck && (
                  <small
                    style={{
                      color: slugCheck.valid && slugCheck.available ? "#17191F" : "#dc2626",
                      fontSize: "0.75rem",
                      fontWeight: 600,
                    }}
                  >
                    {slugCheck.valid
                      ? slugCheck.available
                        ? `/${slugCheck.slug} is available`
                        : `Already taken (try /${slugCheck.suggested})`
                      : slugCheck.detail}
                  </small>
                )}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="kn-field">
                <label htmlFor="owner-name">Owner Name *</label>
                <input
                  id="owner-name"
                  type="text"
                  placeholder="Aravind Kumar"
                  value={form.owner_name}
                  onChange={(e) => setForm({ ...form, owner_name: e.target.value })}
                  required
                />
              </div>
              <div className="kn-field">
                <label htmlFor="shop-phone">Shop Contact Phone</label>
                <input
                  id="shop-phone"
                  type="text"
                  placeholder="+91 98765 43210"
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                />
              </div>
            </div>

            <div className="kn-field">
              <label htmlFor="shop-biz-type">Business Type</label>
              <select
                id="shop-biz-type"
                value={form.business_type}
                onChange={(e) => setForm({ ...form, business_type: e.target.value })}
              >
                <option value="Clothing & Textile Retail">Clothing &amp; Textile Retail</option>
                <option value="Boutique & Fashion">Boutique &amp; Fashion</option>
                <option value="General Retail Store">General Retail Store</option>
                <option value="Footwear & Accessories">Footwear &amp; Accessories</option>
                <option value="Other Retail">Other Retail</option>
              </select>
            </div>

            <div className="kn-field">
              <label htmlFor="shop-addr">Shop Address *</label>
              <input
                id="shop-addr"
                type="text"
                placeholder="42 Nehru Street, Anna Nagar"
                value={form.address_line1}
                onChange={(e) => setForm({ ...form, address_line1: e.target.value })}
                required
              />
            </div>

            <div className="grid grid-cols-3 gap-3">
              <div className="kn-field">
                <label htmlFor="shop-city">City *</label>
                <input
                  id="shop-city"
                  type="text"
                  placeholder="Chennai"
                  value={form.city}
                  onChange={(e) => setForm({ ...form, city: e.target.value })}
                  required
                />
              </div>
              <div className="kn-field">
                <label htmlFor="shop-state">State</label>
                <input
                  id="shop-state"
                  type="text"
                  placeholder="Tamil Nadu"
                  value={form.state}
                  onChange={(e) => setForm({ ...form, state: e.target.value })}
                />
              </div>
              <div className="kn-field">
                <label htmlFor="shop-pin">Pincode</label>
                <input
                  id="shop-pin"
                  type="text"
                  placeholder="600001"
                  value={form.pincode}
                  onChange={(e) => setForm({ ...form, pincode: e.target.value })}
                />
              </div>
            </div>

            <div className="p-3 rounded border bg-gray-50">
              <label className="flex items-center gap-2 cursor-pointer font-semibold text-sm">
                <input
                  type="checkbox"
                  checked={form.gst_enabled}
                  onChange={(e) => setForm({ ...form, gst_enabled: e.target.checked })}
                />
                <span>Enable GST Invoicing for this shop (Optional)</span>
              </label>

              {form.gst_enabled && (
                <div className="grid grid-cols-2 gap-3 mt-3">
                  <div className="kn-field">
                    <label htmlFor="shop-gstin">GSTIN (15 characters) *</label>
                    <input
                      id="shop-gstin"
                      type="text"
                      maxLength={15}
                      placeholder="33ABCDE1234F1Z5"
                      value={form.gstin}
                      onChange={(e) =>
                        setForm({ ...form, gstin: e.target.value.toUpperCase() })
                      }
                      required={form.gst_enabled}
                    />
                  </div>
                  <div className="kn-field flex items-center" style={{ paddingTop: "1.3rem" }}>
                    <label className="flex items-center gap-2 cursor-pointer text-sm">
                      <input
                        type="checkbox"
                        checked={form.tax_inclusive}
                        onChange={(e) =>
                          setForm({ ...form, tax_inclusive: e.target.checked })
                        }
                      />
                      <span>MRP includes GST (Tax Inclusive)</span>
                    </label>
                  </div>
                </div>
              )}
            </div>

            <button type="submit" className="kn-auth-submit" disabled={loading}>
              <span>
                {loading ? "Provisioning Workspace..." : "Create Shop & Start 14-Day Free Trial"}
              </span>
              <ArrowRight size={17} />
            </button>
          </form>
        </div>
      </main>
    </div>
  );
};

export default ShopSetupWizard;
