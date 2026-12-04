# Public Landing Page — Implementation Plan

## Status

**Planning only.** This plan captures the implementation sequence for the proposed public landing page. Do not begin coding until the product owner confirms the open decisions in `LANDING_PAGE_REQUIREMENTS.md` and explicitly approves implementation.

## Objective

Introduce a polished, responsive public landing page for Billing Software while preserving the existing login experience and separate application portals.

## Implementation principles

- Review the existing React/Vite application structure and routing before making changes.
- Reuse the project's current Tailwind CSS, Lucide React, and established frontend conventions.
- Keep the landing page isolated from portal layouts while integrating with the separately planned public authentication and self-service onboarding flow.
- Use reusable components for navigation, sections, feature items, pricing cards, and footer content where appropriate.
- Use real approved product and plan information; do not invent testimonials, customer counts, integrations, prices, or entitlements.
- Prefer lightweight CSS-based transitions/animations and existing dependencies. Do not add a new animation library without a clear need and approval.
- Respect reduced-motion preferences and maintain keyboard accessibility.
- Public registration and provisioning are a separate dependent workstream; do not implement them as incidental landing-page UI changes.

## Proposed task sequence

### LP-01 — Pre-implementation review
- Inspect current frontend routes, app entry points, shared layouts, styles, and installed dependencies.
- Confirm how the current `/login` route is registered and ensure it remains intact.
- Confirm the final landing-page route and whether it should become the public root route.
- Record any existing components that can be safely reused.

**Exit condition:** A short implementation note identifies the exact files/routes to be added or changed, with no code modified during this review.

### LP-02 — Landing page foundation and navigation
- Build the public page shell and responsive navigation.
- Add the five section anchors: Hero, Features, How It Works, Pricing, and Final CTA/Footer.
- Wire Login to the existing `/login` route.
- Wire Register and Start Free Trial to the approved public registration route; preserve Login at `/login`.

**Exit condition:** Navigation works on desktop and mobile without breaking login or portal routes.

### LP-03 — Hero section
- Add approved headline, supporting copy, and CTA labels.
- Create a high-quality product/dashboard preview using approved UI assets or a clearly illustrative mockup.
- Add restrained entrance and interaction animations.

**Exit condition:** The product value is immediately understandable and the hero remains responsive and accessible.

### LP-04 — Features section
- Present the approved tenant/shop-owner feature set.
- Use consistent icons, concise descriptions, and a responsive layout.
- Verify feature names and plan availability against approved product configuration.

**Exit condition:** All published feature claims are accurate.

### LP-05 — How It Works section
- Present the approved self-service journey: account registration/sign-in (email, phone or Google), shop details, automatic shop provisioning, 14-day Premium trial activation, and Shop Owner dashboard.
- Clearly state no card is required.
- Keep copy aligned with the actual implemented workflow.

**Exit condition:** Every displayed step matches the approved real workflow.

### LP-06 — Pricing section
- Build responsive plan comparison cards.
- Populate prices, intervals, limits, and included features from approved plan data/configuration. Explain the 14-day Premium trial accurately and distinguish trial from the always-available Free plan.
- Clearly identify any trial, annual discount, or tax treatment only when confirmed.

**Exit condition:** Pricing and entitlement claims match the approved business plan and platform configuration.

### LP-07 — Final CTA and footer
- Add the approved closing message and CTA.
- Add only confirmed footer destinations and legal/support links.

**Exit condition:** All footer and CTA links resolve to approved destinations.

### LP-08 — Motion, responsiveness, and accessibility
- Add and tune section reveal, hover, and product-preview motion.
- Verify reduced-motion behavior.
- Check keyboard focus, contrast, semantic headings, and mobile navigation.
- Avoid animation that blocks content or causes layout shifts.

**Exit condition:** Motion enhances the experience without harming usability or performance.

### LP-09 — Verification and regression
- Run the frontend lint/build checks available in the repository.
- Test the landing page at desktop, tablet, and mobile widths.
- Verify section navigation, Login, Register and Start Free Trial destinations.
- Regression-test existing login and portal routes.
- Confirm no backend or unrelated files were changed.

**Exit condition:** Checks pass and existing application entry points remain functional.

## Explicitly out of scope

Unless separately approved, this work does not include:
- Redesigning the existing login page.
- Implementing registration/onboarding backend flows (tracked in `PUBLIC_SELF_SERVICE_ONBOARDING_PLAN.md`).
- Changing Super Admin or Shop Owner dashboards.
- Changing subscription/payment APIs or plan enforcement.
- Adding fabricated testimonials, logos, usage statistics, or customer claims.
- Deploying the application.

## Required product-owner approvals

Before LP-02 begins, confirm:
1. Landing page route (for example, public root `/`) and relationship to the current login route.
2. Brand identity and final copy.
3. Register / Start Free Trial destination and tenant onboarding flow from `PUBLIC_SELF_SERVICE_ONBOARDING_PLAN.md`.
4. Final feature descriptions and plan mapping.
5. Final pricing, limits, billing intervals, and tax presentation.
6. Footer/legal/support destinations.

## Delivery expectation

Deliver the landing page as a focused frontend change, with a clear summary of modified files, test/build results, and confirmation that existing login and portal behavior is preserved.
