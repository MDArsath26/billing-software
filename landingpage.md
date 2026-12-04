# Billing Software — Landing Page Content & Design Specification

> **Purpose:** This document is the content and implementation reference for the public marketing landing page of the Billing Software SaaS.
>
> **Visual reference:** `getnera-landing.html` supplied for this project. Reuse its section rhythm, visual polish, motion principles and interaction patterns—not its WhatsApp CRM copy, brand assets, contact details, company information or static HTML implementation.
>
> **Implementation target:** Existing React + Vite + Tailwind frontend. The landing page must be built as React components and must not replace the existing application or authentication flows.

---

## 1. Product positioning

### Product category
Retail billing, inventory and shop management software for small and growing retail businesses.

### Primary audience
- Clothing and textile shops
- Boutiques and fashion stores
- General retail stores
- Small and growing shop owners who need billing and stock visibility

### Core promise
**Billing, stock and shop management — all in one simple workspace.**

### Supporting message
Create bills faster, keep product stock organised and understand how your shop is performing without managing multiple spreadsheets or disconnected tools.

### Brand voice
- Clear, practical and confident
- Friendly to non-technical shop owners
- Benefit-led rather than technical
- Avoid exaggerated promises and unsupported claims

### Suggested hero copy

**Eyebrow:** BUILT FOR EVERYDAY RETAIL

**Headline:** Run your shop with more clarity. Less busywork.

**Supporting paragraph:** Create customer bills, manage products and track inventory from one simple billing workspace—designed for clothing, textile and retail businesses.

**Primary CTA:** Start Free Trial

**Secondary CTA:** Explore Features

**Trust note:** Create your account, set up your shop and start a 14-day Premium trial. No card required. A Free plan remains available after the trial.

**Hero visual direction:** A polished, believable product dashboard mockup showing a billing/POS screen, today's sales summary, low-stock indicators and recent invoices. Use illustrative sample data only; do not imply that the figures are real customer results.

---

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
| Register | Public self-service registration route |
| Start Free Trial | Public self-service registration/onboarding route |
| Login | Existing `/login` route |

On mobile, use an accessible menu button and close the menu after navigation. Do not break the existing login route.

---

## 3. Landing page sections

The page follows the five-part storytelling structure inspired by the supplied reference:

1. Hero
2. Features
3. How It Works
4. Pricing
5. Final CTA and Footer

A compact retail-benefits strip and a short FAQ can sit within these sections without changing the main five-section structure.

---

## 4. Section 01 — Hero

**Section ID:** `home`

**Eyebrow:** RETAIL BILLING, MADE SIMPLE

**Headline:** Run your shop with more clarity. Less busywork.

**Description:** From the first bill of the day to the final stock check, manage your everyday shop operations in one organised place.

**Buttons:**
- Primary: Start Free Trial
- Secondary: See How It Works

**Supporting microcopy:** Start free. Upgrade when your business needs more.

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

---

## 5. Section 02 — Features

**Section ID:** `features`

**Eyebrow:** EVERYTHING IN ONE WORKSPACE

**Headline:** The everyday tools your shop needs, working together.

**Description:** Spend less time switching between records. Keep billing, products, stock and customer information organised in one place.

### Feature cards

#### 1. Fast Billing & POS
**Card title:** Create bills with confidence

**Copy:** Add products, update quantities and generate clear customer invoices from a simple billing screen. Keep everyday checkout work organised.

#### 2. Product Management
**Card title:** Keep every product organised

**Copy:** Maintain product details, categories and pricing in one place, so your catalogue is easier to manage as your shop grows.

#### 3. Inventory Tracking
**Card title:** Know what is in stock

**Copy:** Track stock levels as sales are recorded and make it easier to spot products that need attention.

#### 4. Invoices & Sales Records
**Card title:** Find sales records when you need them

**Copy:** Keep invoices and sales history organised, making it easier to review past transactions and serve customers.

#### 5. Customer Management
**Card title:** Keep customer details together

**Copy:** Maintain customer information alongside your shop records for a more organised customer experience.

#### 6. Reports & Analytics
**Card title:** Understand how your shop is performing

**Copy:** Review sales summaries and visual reports to get a clearer view of business activity.

#### 7. Staff & Access
**Card title:** Give your team an organised workspace

**Copy:** Support day-to-day shop operations with role-based access for the team, according to the permissions enabled for your account.

#### 8. Shop Settings
**Card title:** Set up the software for your shop

**Copy:** Configure your shop details and available billing preferences in one place. GST can be enabled when it applies to your business.

### Feature visual treatments
Each card should use a small product-interface preview or purposeful icon—not unrelated stock photos. Use subtle hover lift, pointer spotlight where suitable and staggered scroll reveals.

---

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

**Headline:** Set up your shop. Start billing. Stay organised.

**Description:** A straightforward setup flow helps you move from shop details to everyday billing.

### Step 01 — Create your account
Register using email + password, phone + password, or Google sign-in. Verify the chosen contact method before enabling account recovery and sensitive account actions.

### Step 02 — Set up your shop
Complete the shop details form, including shop name, business type, contact details, address and optional GST configuration. Reuse the same canonical shop fields/validation used by the platform's tenant model.

### Step 03 — Add your products
Create product records, organise categories and enter the details needed for billing and stock tracking.

### Step 04 — Create your first bill
Open the billing screen, add products and quantities, and generate an invoice for your customer.

### Step 05 — Keep track of your shop
Review sales, invoices and inventory information from your dashboard and reports.

**Closing line:** Your everyday shop operations, brought into one organised workflow.

### Animation direction
Use a scroll-driven step sequence inspired by the reference's workflow panel and horizontal onboarding cards. On smaller screens, convert it into a vertical sequence. Do not force horizontal scrolling on mobile.

---

## 8. Section 04 — Pricing

**Section ID:** `pricing`

**Eyebrow:** SIMPLE, TRANSPARENT PLANS

**Headline:** Start with what you need. Grow when you're ready.

**Description:** Choose a plan that suits your shop today. You can move to a higher plan as your requirements grow.

### Billing toggle
- Monthly
- Annual — **2 months free**

Annual pricing should be calculated as 10 months of the monthly price, billed annually. Show the annual total clearly before checkout.

### Plan cards

| Plan | Monthly price | Annual billing total | Positioning |
|---|---:|---:|---|
| Free | ₹0 | ₹0 | Start organising your shop |
| Starter | ₹199/month | ₹1,990/year | Essential tools for everyday retail |
| Pro | ₹499/month | ₹4,990/year | More room for a growing shop |
| Enterprise | ₹899/month | ₹8,990/year | Advanced shop operations |

### Plan descriptions and CTAs

**Free**
- Description: Get started with the essentials.
- CTA: Start Free

**Starter — ₹199/month**
- Description: The next step for shops that need more everyday capability.
- CTA: Choose Starter

**Pro — ₹499/month**
- Description: More capability for shops managing growing operations.
- CTA: Choose Pro

**Enterprise — ₹899/month**
- Description: A higher-tier option for shops with broader operational needs.
- CTA: Choose Enterprise

### Pricing content rules
- These are the approved plan names and price points for this landing-page draft.
- Do not invent plan-specific feature limits, staff counts, invoice limits, storage limits or support promises. Add a feature comparison only after the exact entitlement matrix is confirmed in the product.
- Clearly explain what is included in each plan once the Super Admin plan configuration and entitlement matrix are finalised.
- Do not imply that every plan has every feature.
- Keep the Free plan visible; do not hide it behind the paid plans.
- Annual price is 10 × monthly price (two months free).
- Use the same currency format consistently: ₹199, ₹499, ₹899.

### Trial and subscription policy note
A 14-day Premium trial starts automatically once a new user completes shop setup successfully. No card/payment method is required and no automatic charge occurs at trial expiry. At expiry, the shop automatically transitions to the applicable Free experience while retaining business data. The live trial lifecycle must match `BUSINESS_POLICIES.md` and `PUBLIC_SELF_SERVICE_ONBOARDING_PLAN.md`. Do not promise a refund or cancellation workflow beyond the approved policy and implemented billing experience.

---

## 9. Section 05 — Final CTA

**Eyebrow:** READY TO GET ORGANISED?

**Headline:** Make your next shop day easier to manage.

**Description:** Bring billing, products, inventory and sales records into one workspace built for everyday retail.

**Primary CTA:** Start Free Trial

**Secondary CTA:** Login

Use a visually strong dark-green or deep-ink panel with a restrained accent glow, clear text contrast and a subtle dashboard detail in the background.

---

## 10. FAQ content

Keep answers concise and factual. Use an accessible accordion.

### Is this software suitable for clothing and textile shops?
Yes. The product is being positioned for clothing, textile, boutique and other retail shops that need billing and shop-management tools.

### Can I manage products and stock?
Yes. Product and inventory workflows are part of the shop-management experience.

### Can I create customer invoices?
Yes. The billing workflow supports creating sales records and customer invoices.

### Do I need GST enabled?
GST is optional. The shop can use the billing configuration that applies to its business. Do not present this as tax or legal advice.

### Is there a Free plan?
Yes. A Free plan is part of the proposed plan lineup.

### Is a card required for the Premium trial?
No card details are required for the 14-day Premium trial.

### Can I upgrade later?
The plan structure is designed to let a shop move to a higher plan as its requirements grow. The live upgrade flow must be verified before launch.

### How do I create an account?
Use Register or Start Free Trial and choose email + password, phone + password, or Google sign-in. Complete the shop setup form; the platform creates the shop and starts the trial automatically.

### How do I access my account?
Use the Login link in the navigation to open the existing `/login` route.

---

## 11. Footer

### Brand statement
**Billing Software**

Simple billing and shop management for clothing, textile and retail businesses.

### Footer link groups

**Product**
- Features
- How It Works
- Pricing
- Login

**Account**
- Login
- Register
- Start Free Trial

**Legal**
- Privacy Policy (link only when the policy page exists)
- Terms of Service (link only when the terms page exists)

**Contact**
- Add the verified business support email and phone number before launch.
- Do not copy the email address, phone number, company address, registration details or company links from the supplied Getnera reference HTML.

**Copyright:** Use the correct legal business name and current year after they are confirmed. Do not invent company registration details.

---

## 12. Visual design system

Use the supplied reference's visual language as inspiration: editorial typography, restrained green accents, a premium dark/light contrast, rounded panels and carefully staged product visuals.

### Suggested palette

| Token | Suggested value | Usage |
|---|---|---|
| Ink | `#0D1B14` | Main text |
| Ink secondary | `#1D2F26` | Secondary headings |
| Muted | `#5B6B63` | Supporting text |
| Line | `#E2E8E3` | Borders and dividers |
| Background | `#F8FAF7` | Main page background |
| Paper | `#FFFFFF` | Cards and surfaces |
| Accent | `#1F8A5B` | Primary green |
| Accent bright | `#3DDC84` | Highlights and progress |
| Accent soft | `#DCF5E7` | Soft green surfaces |
| Dark | `#08130E` | Dark CTA / dark panels |

Treat these as proposed design tokens. Keep the palette consistent across the landing page and do not change the authenticated application's existing theme without a separate decision.

### Typography
- Use a clean sans-serif for UI and body copy.
- An expressive serif italic can be used sparingly for selected headline words, following the reference's editorial style.
- Keep body text highly readable and headings responsive.
- Load external fonts efficiently and provide system fallbacks.

### Layout
- Constrain desktop content to a readable maximum width.
- Use generous vertical spacing and consistent section rhythm.
- Use a responsive grid for feature and pricing cards.
- Keep CTA buttons visually consistent.
- Use subtle borders, soft shadows and rounded corners rather than excessive glass effects.

---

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

**Title:** Retail Billing & Inventory Management Software | Billing Software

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

1. Product name should remain **Billing Software** until a final public brand name is approved.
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

- [ ] Landing page is served at `/`.
- [ ] Existing `/login` route still works.
- [ ] Five main sections are present: Hero, Features, How It Works, Pricing, CTA/Footer.
- [ ] Product messaging is specific to retail billing and shop management.
- [ ] Dashboard visual represents billing, sales and inventory—not WhatsApp CRM.
- [ ] Pricing shows Free, Starter ₹199, Pro ₹499 and Enterprise ₹899.
- [ ] Annual toggle shows 2 months free and correct annual totals.
- [ ] No unconfirmed plan limits or fake business contact details are displayed.
- [ ] Navigation anchors and CTA destinations work.
- [ ] Mobile layout has no horizontal overflow.
- [ ] Animations are smooth and cleaned up correctly.
- [ ] Reduced-motion preference is respected.
- [ ] Keyboard navigation and focus states are usable.
- [ ] SEO metadata is present.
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
