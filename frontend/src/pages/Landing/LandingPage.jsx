import React, { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  BarChart3,
  Boxes,
  CheckCircle2,
  FileText,
  Package,
  Receipt,
  RotateCcw,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Tags,
  Users,
} from "lucide-react";
import KanakkuLogo from "../../components/Brand/KanakkuLogo";
import {
  FEATURE_ITEMS,
  HOW_IT_WORKS_STEPS,
  ONBOARDING_ROUTES,
  WORKFLOW_NODES,
} from "./landingConfig";
import LandingNavbar from "./components/LandingNavbar";
import HeroDashboardPreview from "./components/HeroDashboardPreview";
import PricingSection from "./components/PricingSection";
import FaqSection from "./components/FaqSection";
import OnboardingActionButton from "./components/OnboardingActionButton";
import OnboardingNoticeModal from "./components/OnboardingNoticeModal";
import "./Landing.css";

const FEATURE_ICONS = {
  Receipt,
  Tags,
  Boxes,
  FileText,
  Users,
  ShieldCheck,
  BarChart3,
  RotateCcw,
  SlidersHorizontal,
};

const LandingPage = () => {
  const pageRef = useRef(null);
  const [scrollProgress, setScrollProgress] = useState(0);
  const [activeWorkflowIdx, setActiveWorkflowIdx] = useState(2);
  const [activeHowStep, setActiveHowStep] = useState(0);
  const [pendingOnboarding, setPendingOnboarding] = useState(null);

  useEffect(() => {
    const prefersReducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let rafId = null;
    const updateProgress = () => {
      rafId = null;
      const doc = document.documentElement;
      const scrollable = doc.scrollHeight - window.innerHeight;
      if (scrollable <= 0) {
        setScrollProgress(0);
        return;
      }
      setScrollProgress(Math.min(1, Math.max(0, window.scrollY / scrollable)));
    };

    const onScroll = () => {
      if (rafId !== null) return;
      rafId = window.requestAnimationFrame(updateProgress);
    };

    if (!prefersReducedMotion) {
      updateProgress();
      window.addEventListener("scroll", onScroll, { passive: true });
    }

    return () => {
      window.removeEventListener("scroll", onScroll);
      if (rafId !== null) window.cancelAnimationFrame(rafId);
    };
  }, []);

  useEffect(() => {
    const root = pageRef.current;
    if (!root) return undefined;

    const revealElements = Array.from(root.querySelectorAll(".lp-reveal"));
    const prefersReducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (prefersReducedMotion || typeof window.IntersectionObserver !== "function") {
      revealElements.forEach((el) => el.classList.add("lp-reveal--visible"));
      return undefined;
    }

    const revealPassedOrVisible = () => {
      const viewportBottom = window.innerHeight * 0.95;
      revealElements.forEach((el) => {
        if (el.getBoundingClientRect().top <= viewportBottom) {
          el.classList.add("lp-reveal--visible");
        }
      });
    };

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting || entry.boundingClientRect.top <= window.innerHeight * 0.95) {
            entry.target.classList.add("lp-reveal--visible");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.08, rootMargin: "0px 0px -24px 0px" }
    );

    revealPassedOrVisible();
    revealElements.forEach((el) => {
      if (!el.classList.contains("lp-reveal--visible")) {
        observer.observe(el);
      }
    });

    window.addEventListener("hashchange", revealPassedOrVisible);
    window.addEventListener("scroll", revealPassedOrVisible, { passive: true });

    return () => {
      observer.disconnect();
      window.removeEventListener("hashchange", revealPassedOrVisible);
      window.removeEventListener("scroll", revealPassedOrVisible);
    };
  }, []);

  useEffect(() => {
    const prefersReducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReducedMotion) return undefined;

    const timer = window.setInterval(() => {
      setActiveWorkflowIdx((prev) => (prev + 1) % WORKFLOW_NODES.length);
    }, 2400);

    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    const root = pageRef.current;
    if (!root) return undefined;

    const prefersReducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReducedMotion || typeof window.IntersectionObserver !== "function") {
      return undefined;
    }

    const stepCards = Array.from(root.querySelectorAll("[data-how-step]"));
    if (!stepCards.length) return undefined;

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            const idx = Number(entry.target.getAttribute("data-how-step"));
            if (!Number.isNaN(idx)) {
              setActiveHowStep(idx);
            }
          }
        });
      },
      { threshold: 0.45, rootMargin: "-10% 0px -20% 0px" }
    );

    stepCards.forEach((card) => observer.observe(card));
    return () => observer.disconnect();
  }, []);

  const handleCardSpotlight = (event) => {
    if (
      typeof window === "undefined" ||
      !window.matchMedia("(hover: hover) and (pointer: fine)").matches
    ) {
      return;
    }
    const card = event.currentTarget;
    const rect = card.getBoundingClientRect();
    card.style.setProperty("--spot-x", `${event.clientX - rect.left}px`);
    card.style.setProperty("--spot-y", `${event.clientY - rect.top}px`);
  };

  return (
    <div ref={pageRef} className="lp-page">
      <a href="#main-content" className="lp-skip-link">
        Skip to content
      </a>

      <div className="lp-scroll-progress" aria-hidden="true">
        <div
          className="lp-scroll-progress-bar"
          style={{ transform: `scaleX(${scrollProgress})` }}
        />
      </div>

      <LandingNavbar onPendingOnboarding={setPendingOnboarding} />

      <main id="main-content">
        {/* Section 1 — Hero */}
        <section id="home" className="lp-hero" aria-labelledby="lp-hero-heading">
          <div className="lp-container">
            <div className="lp-hero-grid">
              <div>
                <span className="lp-eyebrow">
                  <Sparkles size={13} aria-hidden="true" />
                  SMART RETAIL MANAGEMENT
                </span>

                <h1 id="lp-hero-heading" className="lp-h1">
                  Beyond Billing.{" "}
                  <span className="lp-serif-italic">Built for Business Growth.</span>
                </h1>

                <p className="lp-hero-sub">
                  From billing to inventory, sales and customer management — manage everything
                  effortlessly with KANAKKU.
                </p>

                <div className="lp-hero-ctas">
                  <OnboardingActionButton
                    kind="startTrial"
                    className="lp-btn lp-btn--primary"
                    onPendingOnboarding={setPendingOnboarding}
                  >
                    Start Free Trial
                    <ArrowRight size={16} aria-hidden="true" />
                  </OnboardingActionButton>
                  <a href="#features" className="lp-btn lp-btn--secondary">
                    Explore Features
                  </a>
                </div>

                <div className="lp-hero-trust">
                  <CheckCircle2
                    size={18}
                    className="lp-hero-trust-icon"
                    aria-hidden="true"
                  />
                  <span>14-day Premium trial. No credit card required.</span>
                </div>

                <div className="lp-hero-micro" aria-label="Key retail capabilities">
                  <span className="lp-hero-micro-item">
                    <Package size={15} color="#17191F" aria-hidden="true" />
                    Clothing &amp; Retail Ready
                  </span>
                  <span className="lp-hero-micro-item">
                    <Boxes size={15} color="#17191F" aria-hidden="true" />
                    Autopilot-First Stock Sync
                  </span>
                  <span className="lp-hero-micro-item">
                    <SlidersHorizontal size={15} color="#17191F" aria-hidden="true" />
                    GST Optional per Shop
                  </span>
                </div>
              </div>

              <HeroDashboardPreview />
            </div>
          </div>
        </section>

        {/* Section 2 — Features */}
        <section id="features" className="lp-section" aria-labelledby="lp-features-heading">
          <div className="lp-container">
            <div className="lp-section-head lp-reveal">
              <span className="lp-eyebrow">EVERYTHING YOUR SHOP NEEDS</span>
              <h2 id="lp-features-heading" className="lp-h2">
                Everything Your Shop Needs. All in One Place.
              </h2>
              <p className="lp-lead">
                From managing products and tracking stock to creating bills and analysing sales –
                KANAKKU makes your daily business operations simpler and smarter.
              </p>
            </div>

            <div className="lp-features-grid">
              {FEATURE_ITEMS.map((item) => {
                const IconComponent = FEATURE_ICONS[item.icon] || Receipt;
                return (
                  <article
                    key={item.id}
                    className="lp-feature-card lp-reveal"
                    onMouseMove={handleCardSpotlight}
                  >
                    <div className="lp-feature-top">
                      <span className="lp-feature-icon" aria-hidden="true">
                        <IconComponent size={21} />
                      </span>
                      <span className="lp-feature-tag">{item.tag}</span>
                    </div>
                    <h3 className="lp-feature-title">{item.title}</h3>
                    <p className="lp-feature-copy">{item.description}</p>
                  </article>
                );
              })}
            </div>

            {/* Retail Workflow Bridge */}
            <div className="lp-workflow-strip lp-reveal" aria-label="Autopilot-first retail workflow">
              <div className="lp-workflow-header">
                <div>
                  <h3 className="lp-workflow-title">
                    From product entry to completed bill, keep the workflow connected.
                  </h3>
                  <p className="lp-workflow-sub">
                    Built on an autopilot-first principle—record a sale once and keep stock,
                    invoices, and shop reports updated automatically without repetitive manual entry.
                  </p>
                </div>
              </div>

              <div className="lp-workflow-nodes" role="list">
                {WORKFLOW_NODES.map((label, index) => (
                  <div
                    key={label}
                    role="listitem"
                    className={`lp-workflow-node ${
                      index === activeWorkflowIdx ? "lp-workflow-node--active" : ""
                    }`}
                  >
                    <span className="lp-workflow-num" aria-hidden="true">
                      {index + 1}
                    </span>
                    <span>{label}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* Section 3 — How It Works */}
        <section
          id="how-it-works"
          className="lp-section lp-how-section"
          aria-labelledby="lp-how-heading"
        >
          <div className="lp-container">
            <div className="lp-section-head lp-reveal">
              <span className="lp-eyebrow lp-eyebrow--dark">GET STARTED STEP BY STEP</span>
              <h2 id="lp-how-heading" className="lp-h2">
                Get Started in 3 Simple Steps
              </h2>
              <p className="lp-lead">
                Set up your shop and bring your everyday business operations together with KANAKKU.
              </p>
            </div>

            <div className="lp-steps-grid">
              {HOW_IT_WORKS_STEPS.map((item, idx) => {
                const isActive = activeHowStep === idx;
                return (
                  <article
                    key={item.step}
                    data-how-step={idx}
                    className={`lp-step-card lp-reveal ${isActive ? "lp-step-card--active" : ""}`}
                    onMouseEnter={() => setActiveHowStep(idx)}
                  >
                    <div className="lp-step-top">
                      <span className="lp-step-num">STEP {item.step}</span>
                      <span className="lp-step-badge">{item.badge}</span>
                    </div>
                    <h3 className="lp-step-title">{item.title}</h3>
                    <p className="lp-step-desc">{item.description}</p>
                  </article>
                );
              })}
            </div>

            <div className="lp-how-closing lp-reveal">
              <span>Your everyday shop operations, brought into one organised workflow.</span>
              <OnboardingActionButton
                kind="startTrial"
                className="lp-btn lp-btn--bright lp-btn--sm"
                onPendingOnboarding={setPendingOnboarding}
              >
                Start Free Trial
                <ArrowRight size={15} aria-hidden="true" />
              </OnboardingActionButton>
            </div>
          </div>
        </section>

        {/* Section 4 — Pricing */}
        <PricingSection onPendingOnboarding={setPendingOnboarding} />

        {/* FAQ Accordion */}
        <FaqSection />

        {/* Section 5 — Final CTA */}
        <section className="lp-container lp-reveal" aria-labelledby="lp-final-cta-heading">
          <div className="lp-cta-panel">
            <div>
              <span className="lp-eyebrow lp-eyebrow--dark">READY TO GET ORGANISED?</span>
              <h2 id="lp-final-cta-heading" className="lp-h2">
                Make your next shop day easier to manage.
              </h2>
              <p className="lp-cta-desc">
                Bring billing, products, inventory, returns, and sales reports into one workspace
                built for everyday clothing, textile, and retail shops.
              </p>
              <div className="lp-cta-actions">
                <OnboardingActionButton
                  kind="startTrial"
                  className="lp-btn lp-btn--bright"
                  onPendingOnboarding={setPendingOnboarding}
                >
                  Start Free Trial
                  <ArrowRight size={16} aria-hidden="true" />
                </OnboardingActionButton>
                <Link to={ONBOARDING_ROUTES.login} className="lp-btn lp-btn--outline-light">
                  Login to Existing Shop
                </Link>
              </div>
            </div>

            <div className="lp-cta-summary" aria-label="Trial and plan highlights">
              <div className="lp-cta-summary-row">
                <CheckCircle2 size={17} color="#D5A642" aria-hidden="true" />
                <span>14-day Premium trial after self-service shop setup</span>
              </div>
              <div className="lp-cta-summary-row">
                <CheckCircle2 size={17} color="#D5A642" aria-hidden="true" />
                <span>No card required &amp; no automatic charge at expiry</span>
              </div>
              <div className="lp-cta-summary-row">
                <CheckCircle2 size={17} color="#D5A642" aria-hidden="true" />
                <span>Always-available ₹0 Free plan with shop data retained</span>
              </div>
              <div className="lp-cta-summary-row">
                <CheckCircle2 size={17} color="#D5A642" aria-hidden="true" />
                <span>GST optional per shop billing preference</span>
              </div>
            </div>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="lp-footer">
        <div className="lp-container">
          <div className="lp-footer-grid">
            <div>
              <Link to="/" className="lp-brand">
                <KanakkuLogo dark={false} subtitle="Grow Your Business Smarter" />
              </Link>
              <p className="lp-footer-brand-desc">
                Kanakku helps clothing, textile, boutique, and independent retail businesses bill
                faster, track stock automatically, and grow smarter.
              </p>
            </div>

            <div>
              <h3 className="lp-footer-heading">Product</h3>
              <ul className="lp-footer-list">
                <li>
                  <a href="#features" className="lp-footer-link">
                    Features
                  </a>
                </li>
                <li>
                  <a href="#how-it-works" className="lp-footer-link">
                    How It Works
                  </a>
                </li>
                <li>
                  <a href="#pricing" className="lp-footer-link">
                    Pricing
                  </a>
                </li>
                <li>
                  <a href="#faq" className="lp-footer-link">
                    FAQ
                  </a>
                </li>
              </ul>
            </div>

            <div>
              <h3 className="lp-footer-heading">Account</h3>
              <ul className="lp-footer-list">
                <li>
                  <Link to={ONBOARDING_ROUTES.login} className="lp-footer-link">
                    Login
                  </Link>
                </li>
                <li>
                  <OnboardingActionButton
                    kind="register"
                    className="lp-footer-link"
                    onPendingOnboarding={setPendingOnboarding}
                  >
                    Register
                  </OnboardingActionButton>
                </li>
                <li>
                  <OnboardingActionButton
                    kind="startTrial"
                    className="lp-footer-link"
                    onPendingOnboarding={setPendingOnboarding}
                  >
                    Start Free Trial
                  </OnboardingActionButton>
                </li>
              </ul>
            </div>

            <div>
              <h3 className="lp-footer-heading">Policies</h3>
              <ul className="lp-footer-list">
                <li>Free core billing at launch</li>
                <li>14-day trial without a card</li>
                <li>Shop-configurable optional GST</li>
                <li>Data preserved across plan changes</li>
              </ul>
            </div>
          </div>

          <div className="lp-footer-bottom">
            <span>© {new Date().getFullYear()} Kanakku. All rights reserved.</span>
            <span>Grow Your Business Smarter · Retail Billing &amp; Inventory SaaS.</span>
          </div>
        </div>
      </footer>

      <OnboardingNoticeModal
        pendingContext={pendingOnboarding}
        onClose={() => setPendingOnboarding(null)}
      />
    </div>
  );
};

export default LandingPage;
