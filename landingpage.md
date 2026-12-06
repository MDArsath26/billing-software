# KANAKKU — Landing Page Content & Design Specification

> **Purpose:** This document is the content and implementation reference for the public marketing landing page of the KANAKKU retail management SaaS.
>
> **Visual reference:** `getnera-landing.html` supplied for this project. Reuse its section rhythm, visual polish, motion principles and interaction patterns—not its WhatsApp CRM copy, brand assets, contact details, company information or static HTML implementation.
>
> **Implementation target:** Existing React + Vite + Tailwind frontend. The landing page must be built as React components and must not replace the existing application or authentication flows.

---

## 1. Product positioning

### Product category
Cloud-based retail business management platform covering billing, inventory, sales and everyday shop operations.

### Primary audience
- Clothing and textile shops
- Boutiques and fashion stores
- General retail stores
- Small and growing shop owners

### Core promise
**Beyond Billing. Built for Business Growth.**

### Supporting message
From billing to inventory, sales and customer management — manage everything effortlessly with KANAKKU.

### Brand voice
- Clear, practical and confident
- Friendly to non-technical shop owners
- Benefit-led rather than technical
- Modern, professional and trustworthy
- Avoid exaggerated promises and unsupported claims

### Approved brand identity
- Product name: **KANAKKU**
- Primary brand colour: Charcoal Black `#17191F`
- Money/coin accent: Gold `#D5A642`
- Supporting accent: Ice Blue `#8ECDF0`
- Avoid green as a brand palette colour.
- Current logo direction is a preferred concept, not yet a final production-approved logo asset. Prepare separate header, footer, favicon/app icon, mobile and copyright usage assets before launch.

### Approved hero copy

**Eyebrow:** SMART RETAIL MANAGEMENT

**Headline:** Beyond Billing. Built for Business Growth.

**Supporting paragraph:** From billing to inventory, sales and customer management — manage everything effortlessly with KANAKKU.

**Primary CTA:** Start Free Trial

**Secondary CTA:** Explore Features

**Trust note:** 14-day Premium trial. No credit card required.

**Hero visual direction:** A polished, believable product dashboard mockup showing a billing/POS screen, sales summary, low-stock indicators and recent invoices. Use illustrative sample data only; do not imply that the figures are real customer results.

## 2. Navigation

Use a clean sticky navigation bar.

| Item | Destination / behaviour |
|---|---|
| Brand logo | Landing page root `/` |
| Home | `/#home` |
| Features | `/#features` |
| How It Works | `/#how-it-works` |
| Pricing | `/#pricing` |
| Login | Existing `/login` route |
| Register | Same public self-service registration/onboarding route as Start Free Trial |
| Start Free Trial | Same public self-service registration/onboarding route as Register |

Header actions are **Login**, **Register** and **Start Free Trial**. Register and Start Free Trial must enter the same approved public onboarding flow. Login must continue to use the existing `/login` route.

On mobile, use an accessible menu button and close the menu after navigation. Do not break the existing login route.

## 3. Landing page sections

The landing page must be organized into these five primary sections, in this order:

1. Hero
2. Features
3. How It Works
4. Pricing Plans
5. Final CTA and Footer

The FAQ is a supporting content block within the final page flow, placed before the Final CTA; it is not a separate primary section. The retail workflow strip is a supporting visual within the Features-to-How-It-Works transition, not a separate primary section.

### Page hierarchy
- Primary section 1: Hero
- Primary section 2: Features (may include the retail workflow strip)
- Primary section 3: How It Works
- Primary section 4: Pricing Plans
- Primary section 5: Final CTA and Footer (FAQ appears immediately before the final CTA as supporting content)

## 4. Section 01 — Hero

**Section ID:** `home`

**Eyebrow:** SMART RETAIL MANAGEMENT

**Headline:** Beyond Billing. Built for Business Growth.

**Description:** From billing to inventory, sales and customer management — manage everything effortlessly with KANAKKU.

**Buttons:**
- Primary: Start Free Trial
- Secondary: Explore Features

**Supporting microcopy:** 14-day Premium trial. No credit card required.

### Hero dashboard visual
Build a product-led dashboard composition rather than a generic stock illustration.

Suggested visual elements:
- Left navigation: Dashboard, New Sale, Products, Inventory, Invoices, Customers, Reports
- Summary cards: Today's Sales, Bills Created, Products, Low Stock
- Recent sales/invoices list
- Small sales chart
- Low-stock notification
- A compact POS/bill preview layered in front of the dashboard

Use clearly marked illustrative sample values. Keep the visual readable on mobile by simplifying or stacking the cards rather than shrinking the entire desktop dashboard.

## 5. Section 02 — Features

**Section ID:** `features`

**Eyebrow:** EVERYTHING YOUR SHOP NEEDS

**Headline:** Everything Your Shop Needs. All in One Place.

**Description:** From managing products and tracking stock to creating bills and analysing sales — KANAKKU makes your daily business operations simpler and smarter.

### Feature cards

Represent all nine approved feature areas in the landing page. Use concise descriptions and suitable icons or product-interface visuals.

#### 1. POS / New Sale
**Card title:** Fast, organised billing

**Copy:** Create customer bills, process sales and keep everyday transactions organised with a simple POS workflow.

#### 2. Products & Categories
**Card title:** Keep your catalogue organised

**Copy:** Add and organise products and categories so your shop catalogue is easy to manage.

#### 3. Inventory / Stock Management
**Card title:** Stay on top of stock

**Copy:** Track product stock levels and identify low-stock items so you can manage inventory with greater clarity.

#### 4. Invoices
**Card title:** Keep invoice records handy

**Copy:** Create and access organised invoice records for your shop's sales.

#### 5. Customers
**Card title:** Organise customer details

**Copy:** Maintain customer information and purchase history in one place for easier day-to-day management.

#### 6. Staff Management
**Card title:** Keep your team organised

**Copy:** Manage staff accounts and role-based access according to the permissions enabled for your shop.

#### 7. Reports & Analytics
**Card title:** Understand business performance

**Copy:** Review sales summaries and visual reports to get a clearer picture of your shop's business activity.

#### 8. Returns
**Card title:** Manage returns with ease

**Copy:** Keep product returns organised alongside your shop's sales records.

#### 9. Shop Settings
**Card title:** Configure your shop

**Copy:** Manage your shop profile and available business settings from one place.

### Feature availability guardrail
The landing page may describe these platform capability areas, but must not imply that every feature is available on every subscription plan. Final plan-wise availability must be checked against the approved Super Admin plan and entitlement configuration before publication.

### Feature visual treatments
Each card should use a small product-interface preview or purposeful icon—not unrelated stock photos. Use subtle hover lift, pointer spotlight where suitable and staggered scroll reveals.

## 6. Retail workflow strip

This is a short visual bridge between Features and How It Works.

**Headline:** From product entry to completed bill, keep the workflow connected.

**Five workflow labels:**
1. Add Products
2. Organise Categories
3. Create a Bill
4. Update Stock
5. Review Sales

**Supporting copy:** Record a sale and keep the related shop records organised as part of the same workflow.

Use connected nodes, a moving progress indicator or a simple animated line. The animation must also have a clear static state for reduced-motion users.

---

## 7. Section 03 — How It Works

**Section ID:** `how-it-works`

**Eyebrow:** GET STARTED STEP BY STEP

**Headline:** Get Started in 3 Simple Steps

**Description:** Set up your shop and bring your everyday business operations together with KANAKKU.

### Step 01 — Create Your Account
Choose **Register** or **Start Free Trial**. Create or access your account using any supported method:
- Email + password
- Phone + password
- Google sign-in

Complete the required verification steps in the approved self-service onboarding flow.

### Step 02 — Set Up Your Shop
Enter your shop details and complete the required setup information. After successful setup, KANAKKU automatically:
- Creates the shop / tenant using the existing tenant model
- Creates the owner membership for the account
- Activates the 14-day Premium trial

No credit card or payment method is required to start the trial.

### Step 03 — Start Managing
After provisioning and trial activation, continue to the Shop Owner dashboard. Add products, create bills, track inventory and manage your shop from one platform.

**Closing line:** Your everyday shop operations, brought into one organised workflow.

### Onboarding accuracy and implementation guardrails
- Register and Start Free Trial must lead to the same approved public self-service onboarding flow.
- Login remains the existing `/login` route.
- The 14-day Premium trial begins only after successful shop provisioning, not merely when the visitor opens the registration page.
- Do not claim an automatic provisioning step is live until it has been implemented and verified end-to-end.
- No backend, authentication, tenant provisioning or existing portal behaviour changes are included in the landing-page UI task unless separately approved.

### Animation direction
Use a scroll-driven step sequence inspired by the reference's workflow panel and horizontal onboarding cards. On smaller screens, convert it into a vertical sequence. Do not force horizontal scrolling on mobile.

## 8. Section 04 — Pricing

**Section ID:** `pricing`

**Eyebrow:** SIMPLE, FLEXIBLE PLANS

**Headline:** Simple Plans. Smarter Business.

**Description:** Choose the right plan for your business. Start small, upgrade as your business grows.

**Current public display:** **Plans & Pricing — Coming Soon**

### Pricing content rules
- Do not display draft monthly prices or annual totals on the public landing page yet.
- Do not invent plan-specific feature limits, staff counts, invoice limits, storage limits or support promises.
- Publish plan prices and comparisons only after the pricing and entitlement matrix are formally approved.
- Annual billing may offer 2 months free, subject to final pricing approval.
- Keep the section visually complete while clearly communicating that plan details are coming soon.

### Trial and subscription policy note
A 14-day Premium trial starts automatically once a new user completes shop setup successfully. No card/payment method is required and no automatic charge occurs at trial expiry. At expiry, the shop automatically transitions to the applicable Free experience while retaining business data. The live trial lifecycle must match `BUSINESS_POLICIES.md` and `PUBLIC_SELF_SERVICE_ONBOARDING_PLAN.md`.

## 9. Final CTA

**Eyebrow:** READY TO GROW?

**Headline:** Ready to Grow Your Business Smarter?

**Description:** Start managing your shop with KANAKKU. Simplify your daily operations and focus on what matters most — growing your business.

**Primary CTA:** Get Started for Free

**Trust note:** 14-Day Premium Free Trial · No Credit Card Required

Use a visually strong charcoal panel with restrained gold and ice-blue accents, clear text contrast and a subtle dashboard detail in the background.

## 10. FAQ content

Keep answers concise and factual. Use an accessible accordion.

### What is KANAKKU?
KANAKKU is a cloud-based retail business management platform that helps shops manage billing, inventory, sales, customers and everyday operations in one place.

### Who can use KANAKKU?
KANAKKU is designed for clothing, textile, boutique, fashion and other retail shops.

### Can I manage my inventory and billing together?
Yes. Billing and inventory workflows are connected so shop owners can manage sales and stock from one platform.

### Is KANAKKU cloud-based?
KANAKKU is designed as a cloud-based platform. Users can access their shop management workspace online.

### Does KANAKKU support GST and non-GST billing?
GST is optional. Shops can configure the billing settings that apply to their business. Do not present this as tax or legal advice.

### Is there a free trial?
Yes. New shops receive a 14-day Premium trial after successful shop setup. No credit card is required.

### Can I upgrade my plan later?
The plan structure is designed to let a shop move to a higher plan as its requirements grow. Publish exact upgrade details once the live pricing and plan configuration are confirmed.

### How do I create an account?
Use Register or Start Free Trial and follow the self-service registration and shop setup process.

### How do I access my account?
Use the Login link in the navigation to open the existing `/login` route.

## 11. Footer

### Brand statement
**KANAKKU**

Beyond Billing. Built for Business Growth.

### Supporting copy
A smarter way to manage your shop, simplify daily operations and grow your business.

### Footer link groups

**Quick Links**
- Home
- Features
- How It Works
- Pricing
- FAQ

**Legal**
- Terms & Conditions (link only when the policy page exists)
- Privacy Policy (link only when the policy page exists)
- Refund Policy (link only when the policy page exists)

**Contact**
- Business email and WhatsApp details will be added later.
- Do not show invented or unverified contact details.

**Copyright:** © 2026 KANAKKU. All Rights Reserved. Confirm the correct legal business name before public launch.

## 12. Visual design system

Use a premium, modern SaaS visual language with editorial typography, strong charcoal/light contrast, restrained gold details and ice-blue accents.

### Approved brand palette

| Token | Value | Usage |
|---|---|---|
| Charcoal | `#17191F` | Primary brand colour, dark panels and strong text |
| Gold | `#D5A642` | Coin/money elements and selected premium highlights |
| Ice Blue | `#8ECDF0` | Supporting accent, links and selected UI highlights |
| Background | `#F7F8FA` | Main page background |
| Paper | `#FFFFFF` | Cards and surfaces |
| Muted | `#687080` | Supporting text |
| Line | `#E4E7EC` | Borders and dividers |

Do not use a green palette. Gold should be used primarily for money/coin-related logo elements and restrained highlights, not as a dominant page background. Keep the palette consistent across the landing page and dashboard; do not change authenticated application theme tokens without a separate implementation review.

### Typography
- Use a clean sans-serif for UI and body copy.
- Keep body text highly readable and headings responsive.
- Load external fonts efficiently and provide system fallbacks.

### Layout
- Constrain desktop content to a readable maximum width.
- Use generous vertical spacing and consistent section rhythm.
- Use a responsive grid for feature cards.
- Keep CTA buttons visually consistent.
- Use subtle borders, soft shadows and rounded corners rather than excessive glass effects.

### Logo usage
Prepare appropriate logo lockups and exports for:
- Header: compact horizontal logo with transparent background
- Footer: full wordmark/brand lockup
- Favicon and app icon: simplified K monogram
- Mobile header: compact symbol or short lockup
- Copyright/footer legal line: text wordmark where the full logo is too large

Use the approved charcoal, gold and ice-blue direction. Do not stretch, recolour arbitrarily or place the logo on low-contrast backgrounds.

## 13. Motion and interaction specification

The supplied HTML uses GSAP, ScrollTrigger and Lenis, alongside custom CSS/JavaScript interactions. Recreate only the useful patterns in the React application; do not copy the source HTML's entire script.

### Motion patterns to adapt
1. **Page entrance:** staggered reveal for navigation, hero copy and dashboard preview.
2. **Scroll progress:** thin progress indicator at the top of the page.
3. **Hero visual:** restrained pointer-based parallax/tilt on desktop only.
4. **Section reveals:** fade-up or clip reveal when content enters the viewport.
5. **Feature cards:** subtle hover lift and pointer spotlight on devices that support hover.
6. **Workflow:** connected progress line or active step transition.
7. **How-it-works:** scroll-triggered step/card progression on desktop; vertical cards on mobile.
8. **Pricing:** smooth monthly/annual price transition without layout jumps.
9. **CTA:** restrained glow or background movement.
10. **Navigation:** smooth anchor scrolling and clear active/hover states.

### Implementation guidance
- Use GSAP and ScrollTrigger where complex sequencing or scroll-linked motion adds real value.
- Use Lenis only if it integrates cleanly with the existing app and does not interfere with browser navigation, focus, accessibility or route changes.
- Prefer CSS transitions for simple hover/focus interactions.
- Clean up GSAP timelines, ScrollTriggers, event listeners and observers when React components unmount.
- Avoid duplicate animation initialisation during React Strict Mode.
- Do not animate every element; motion should guide attention and explain product workflows.
- Respect `prefers-reduced-motion: reduce`; provide a usable static experience.
- Avoid pointer-following effects on touch devices.
- Keep the page performant and avoid large layout shifts.

---

## 14. Responsive behaviour

### Desktop
- Full navigation with CTA.
- Two-column hero with dashboard visual.
- Multi-column feature and pricing grids.
- Scroll-driven workflow and onboarding animations where useful.

### Tablet
- Reduce dashboard visual complexity.
- Use two-column or compact feature layouts.
- Keep navigation and CTA comfortably tappable.

### Mobile
- Compact navigation with accessible menu.
- Stack hero copy and product visual.
- Use one-column feature and pricing cards.
- Convert horizontal/scroll-driven sections into vertical content.
- Keep buttons full-width where appropriate.
- Prevent horizontal overflow.
- Maintain readable font sizes and adequate touch targets.

---

## 15. Accessibility, SEO and quality requirements

- Use semantic `header`, `nav`, `main`, `section` and `footer` elements.
- Maintain a logical heading hierarchy.
- Ensure keyboard access and visible focus states for every interactive element.
- Provide accessible names for icon-only buttons.
- Maintain sufficient text/background contrast.
- Make accordions keyboard accessible and expose expanded state.
- Do not communicate important information through colour alone.
- Add a unique page title and meta description.
- Add Open Graph title and description.
- Use descriptive link text and meaningful image alt text.
- Keep the landing page indexable; do not accidentally apply noindex.
- Verify the page works on common mobile and desktop widths.
- Verify internal anchors and the existing `/login` route.
- Run the production build and fix errors before deployment.

### Suggested SEO metadata

**Title:** Retail Billing & Inventory Management Software | KANAKKU

**Description:** Manage shop billing, products, inventory, invoices and sales reports in one simple workspace. Built for clothing, textile and retail businesses.

---

## 16. Route and application integration

- Public landing page should be the default public route at `/`.
- Existing login page must remain available at `/login`.
- Preserve the existing Super Admin login route and Shop Owner authentication behaviour.
- Do not change backend authentication, API configuration, tenant isolation or role permissions as part of landing-page work.
- Register and Start Free Trial must use the same public self-service onboarding route (recommended `/register`, pending route audit); never create dead links. Login remains `/login`.
- Keep the landing page separate from authenticated portal layouts.

---

## 17. Content and implementation guardrails

1. Use **KANAKKU** as the selected public product brand.
2. Never use Getnera, WhatsApp CRM, Meta API, lead inbox or the reference company's identity in our product copy.
3. Do not copy the source HTML's support email, telephone number, address, CIN, GSTIN or external company links.
4. Do not fabricate customer testimonials, customer counts, revenue outcomes, uptime guarantees, integrations or awards.
5. Do not invent plan limits or claim that a feature is included in a tier until the entitlement matrix confirms it.
6. Keep GST optional in the product messaging.
7. Use sample dashboard values only as clearly illustrative UI data.
8. Keep the existing React/Vite architecture and current authentication flows intact.
9. This document defines landing-page content and design direction; it does not mean the landing page has already been implemented.

---

## 18. Acceptance checklist

- [ ] The page contains exactly five primary sections in this order: Hero, Features, How It Works, Pricing Plans, Final CTA and Footer.
- [ ] FAQ is presented as supporting content in the final page flow, not as a sixth primary section.
- [ ] A visitor can understand the product and its tenant/shop-owner use cases.
- [ ] All nine requested feature areas are represented: POS/New Sale, Products/Categories, Inventory/Stock, Invoices, Customers, Staff Management, Reports/Analytics, Returns and Shop Settings.
- [ ] Feature descriptions and plan-wise availability are checked against the approved product/entitlement configuration before publication.
- [ ] The How It Works section accurately shows the confirmed self-service journey: Register/Start Free Trial, supported authentication methods, shop details, automatic shop and owner membership provisioning, 14-day Premium trial and Shop Owner dashboard.
- [ ] Trial activation is described as occurring after successful shop provisioning; no card is required.
- [ ] Pricing is based only on approved plan data; until then, display “Plans & Pricing — Coming Soon” without draft prices or unsupported entitlements.
- [ ] Login navigates to the existing `/login` route.
- [ ] Register and Start Free Trial navigate to the same approved registration/onboarding route.
- [ ] Navigation links move to the correct page sections.
- [ ] Animations and hover states feel smooth, purposeful and accessible.
- [ ] The page is responsive and remains readable on small screens.
- [ ] Existing login, Super Admin and Shop Owner portals continue to work.
- [ ] No backend, authentication, tenant provisioning or existing portal behaviour is changed as part of the landing-page UI task without separate approval.
- [ ] The Super Admin manual Create New Shop action is retired only after self-service provisioning is verified; the Shops management/list page remains.
- [ ] Production build passes.

## 19. Approved self-service registration update

- Header actions: Login, Register, Start Free Trial.
- Register and Start Free Trial enter the same self-service onboarding journey; recommended route is `/register`, subject to route audit during implementation.
- Login remains the existing `/login` route.
- Registration methods: email + password, phone + password, and Google sign-in.
- After authentication, collect shop details and automatically provision the Store/Tenant and OWNER membership in the existing tenant model.
- Automatically activate one 14-day Premium trial after successful shop provisioning. No card and no automatic charge; trial expiry returns to Free while preserving data.
- The created shop must appear in the existing Super Admin → Shops directory. Do not create a parallel shop listing.
- Super Admin manual Create New Shop is retired; shop monitoring and lifecycle management remain.
- Detailed security, idempotency, recovery and acceptance requirements: `dev_docs/PUBLIC_SELF_SERVICE_ONBOARDING_PLAN.md`.
- All new product features must follow `dev_docs/AUTOPILOT_FIRST_PRODUCT_PRINCIPLES.md`.


## 20. Approved landing-page content decisions

- Hero headline: **Beyond Billing. Built for Business Growth.**
- Hero supporting line: **From billing to inventory, sales and customer management — manage everything effortlessly with KANAKKU.**
- Features heading: **Everything Your Shop Needs. All in One Place.**
- How It Works heading: **Get Started in 3 Simple Steps**
- Pricing heading: **Simple Plans. Smarter Business.**
- Pricing display: **Plans & Pricing — Coming Soon** (no prices shown yet).
- FAQ heading: **Frequently Asked Questions**
- Final CTA heading: **Ready to Grow Your Business Smarter?**
- Final CTA button: **Get Started for Free**
- Footer contact details: add business email and WhatsApp later.
- Brand colours: Charcoal Black `#17191F`, Gold `#D5A642`, Ice Blue `#8ECDF0`; no green palette.
- Keep the selected logo direction as a concept pending final asset exports and approval.
