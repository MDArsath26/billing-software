# Public Landing Page — Product & UI Requirements

## 1. Purpose

Create a premium, public-facing SaaS landing page for the Billing Software platform. The page is the first impression for prospective retail tenants/shop owners and must clearly explain the product, its value, available features, and pricing before they sign in or start using the platform.

This document records the approved product direction for planning. It does not by itself authorize implementation; implementation must follow the approved onboarding specification and task plan.

## 2. Audience

- Retail shop owners and prospective tenant businesses.
- In particular, clothing, textile, boutique, and other small-to-medium retail shops.
- Visitors evaluating whether the software fits their daily billing and shop-management needs.

## 3. Page structure — five sections

The landing page must be organized into these five primary content sections, in this order:

### Section 1 — Hero

**Goal:** Communicate the product value immediately and encourage visitors to take the next step.

Expected content and UI:
- A clear, strong headline explaining the billing and shop-management value.
- A short supporting description.
- Primary and secondary call-to-action buttons.
- A polished, animated billing/dashboard product preview or mockup.
- Clear navigation to the page sections, Login, Register and Start Free Trial.

The exact headline and supporting copy remain subject to copy review. Header actions are Login, Register and Start Free Trial. Register and Start Free Trial lead to the public self-service onboarding flow.

### Section 2 — Features

**Goal:** Explain the capabilities available to a tenant/shop owner.

Feature topics to communicate:
- POS / New Sale
- Products and Categories
- Inventory / Stock Management
- Invoices
- Customers
- Staff Management
- Reports and Analytics
- Returns
- Shop Settings

Present features with a clear visual hierarchy, concise descriptions, and suitable icons or product visuals. The final feature list and plan-wise availability must be checked against the approved product/entitlement configuration before publication.

### Section 3 — How It Works

**Goal:** Make the tenant onboarding and everyday usage journey easy to understand.

Show the confirmed self-service journey: choose Register or Start Free Trial; create/sign in to an account using email + password, phone + password, or Google; complete shop details; automatically create the shop and owner membership; automatically activate the 14-day Premium trial; enter the Shop Owner dashboard. Explain that no card is required.

### Section 4 — Pricing Plans

**Goal:** Let prospective tenants compare plans and understand what is included.

Expected UI:
- Clear, comparable pricing cards.
- Plan names, prices, billing interval, included features, and relevant limits.
- Visually distinguish the recommended plan only if a recommendation is approved.
- Explain monthly and annual billing clearly.
- Provide a CTA for each plan.

Pricing values, plan names, limits, tax presentation, and plan-specific feature access must be confirmed against the final business/financial plan and Super Admin plan configuration before release. Do not hard-code draft pricing as final or show unsupported plan entitlements.

### Section 5 — Final CTA and Footer

**Goal:** Give visitors a final clear next step and provide supporting navigation.

Expected content and UI:
- A strong closing message and Start Free Trial CTA, plus Login.
- Login link.
- Footer navigation and relevant business/legal links once their destinations and content are approved.
- Consistent branding and visual styling.

## 4. Navigation expectations

The discussed navigation items are:
- Home
- Features
- How It Works
- Pricing
- Login
- Get Started

Login must lead to the existing `/login` route. Register and Start Free Trial must link to the approved public registration/onboarding route once implemented. Login must continue to use `/login`.

## 5. Visual design and interaction direction

The page should feel like a polished, modern SaaS product rather than a generic static business website.

Required design qualities:
- Premium, powerful visual presentation.
- Smooth and purposeful scroll/reveal animations.
- Subtle hover and interaction states.
- Animated or motion-enhanced dashboard/product preview.
- Modern typography, considered spacing, and a cohesive color system.
- Attractive feature presentation and easy-to-compare pricing cards.
- Responsive behavior across desktop, tablet, and mobile.
- Motion must support comprehension and must not make the page difficult to use; respect reduced-motion preferences.

Avoid excessive animation, clutter, or effects that reduce readability, accessibility, or page performance.

## 6. Existing application context and boundaries

- The application currently opens at the existing `/login` page when run locally.
- This request is for a new public landing-page experience; it is not a request to replace or redesign the existing login page.
- The landing page is public-facing and tenant-focused.
- The Super Admin portal remains separate from the public tenant-facing experience.
- No backend, authentication, tenant provisioning, or existing portal behavior should be changed as part of the landing-page UI task unless separately approved.

## 7. Open decisions — must be resolved before implementation

1. Final product name, logo, brand colors, typography, and visual identity.
2. Final hero headline, supporting copy, and CTA wording.
3. Exact route naming and final UI copy for the approved self-service registration/onboarding flow (journey and auth methods are decided).
4. Final feature descriptions and which features belong to each plan.
5. Final plan names, prices, billing intervals, limits, and tax display.
6. Approved footer links and legal/support content.
7. Any trust signals, testimonials, customer logos, or metrics. Do not fabricate these.

## 8. Acceptance criteria

- The page contains the five sections in the specified order.
- A visitor can understand the product and its tenant/shop-owner use cases.
- The discussed feature areas are represented accurately.
- Pricing is clear and based only on approved plan data.
- Login navigates to the existing `/login` route.
- Register and Start Free Trial lead to the same approved registration/onboarding route; Login remains `/login`.
- Navigation links move to the correct page sections.
- Animations and hover states feel smooth, purposeful, and accessible.
- The page is responsive and remains readable on small screens.
- The existing login, Super Admin and Shop Owner portals continue to work; only the Super Admin manual Create New Shop action is retired after self-service provisioning is verified. The Shops management/list page remains.

## 9. Scope status

**Status: Product direction approved for planning; implementation still requires explicit task-level approval.**

The five-section structure, tenant-focused purpose, premium animated visual direction, Register / Start Free Trial journey, supported authentication methods and automatic shop/trial provisioning direction are confirmed. Remaining implementation decisions are route audit, final copy, plan/entitlement truth and verified legal/support links.
