# Application-Wide Responsive Design Implementation Plan

**Status:** Approved planning direction — implementation not started  
**Scope:** All KANAKKU panels and roles  
**Design reference:** Zobaze-inspired mobile POS navigation and action placement; adapt to KANAKKU's own charcoal-and-gold design system.

## 1. Objective

Make every KANAKKU panel usable on mobile, tablet, laptop, and desktop. Mobile should use an app-like layout with role-aware bottom navigation and important actions positioned within easy reach, similar in interaction pattern to Zobaze.

This is an application-wide responsive adaptation, not a Shop Owner-only redesign.

## 2. Panels and roles in scope

- Super Admin panel
- Shop Owner panel
- Manager panel
- Cashier panel
- Shared authentication, onboarding, and account-related screens where applicable

Navigation items and actions must always be filtered by the signed-in user's existing permissions. A responsive layout must never grant additional access.

## 3. Responsive navigation model

### Mobile

Use a fixed bottom navigation bar for the primary destinations in each panel. Keep the number of primary destinations small (target: up to five including the overflow destination). Place less-frequently-used modules under **More**.

Proposed Shop Owner navigation:
- Home
- Products
- New Sale
- Customers
- More

Proposed Manager navigation:
- Home
- Products
- New Sale
- Customers
- More

Proposed Cashier navigation:
- Home
- New Sale
- Sales
- More

Proposed Super Admin navigation:
- Dashboard
- Shops
- Support
- More

These are planning defaults, not permission overrides. Before implementation, inspect the actual route tree and role permissions. If a role cannot access a proposed destination, hide it and use the next most relevant permitted destination. Avoid dead links and duplicate destinations.

### Tablet

Use a compact/collapsible sidebar or an adaptive navigation pattern based on available width. Keep primary actions visible and avoid squeezing desktop navigation into a narrow viewport.

### Laptop and desktop

Preserve the existing desktop sidebar/navigation and established workflows. Do not force bottom navigation onto desktop. Keep the current information hierarchy unless an audit identifies a specific usability issue.

## 4. Mobile action placement

- Use sticky/fixed bottom action areas for high-value actions where they improve reachability.
- Shop Owner/Manager/Cashier POS: make **New Sale** easy to reach from primary navigation.
- POS checkout: keep the checkout/complete-sale action visible near the bottom with cart total and relevant context.
- Forms: place the primary submit/save action where it remains reachable without covering fields or validation messages.
- Detail pages: use a contextual sticky action bar only when the page has a clear primary action.
- Respect safe-area insets on supported phones.
- Ensure sticky controls do not cover content, bottom navigation, browser controls, or the on-screen keyboard.
- Do not add a floating or sticky button to every screen by default; use it only where the workflow benefits.

## 5. Screen coverage

Audit and adapt every route, not just dashboards.

### Shared and authentication
- Login, registration, recovery, onboarding, profile and account settings.
- Password fields, verification/configuration screens, and error/empty states.

### Shop Owner, Manager and Cashier
- Dashboard and quick actions.
- POS/New Sale, product search, cart, quantity controls, checkout and receipt flow.
- Products, categories, variants and inventory/stock.
- Customers and customer history.
- Sales, invoices, returns and cancellations.
- Staff and permissions (only for authorized roles).
- Reports, exports, settings, help/support and other existing modules.

### Super Admin
- Dashboard and operational summaries.
- Shops and shop details/lifecycle actions.
- Support inbox and ticket details.
- Users, platform configuration, audit/activity, reports and other existing modules.

Maintain feature parity for permitted actions. Do not silently remove important desktop functionality on mobile; move secondary actions into clearly labelled menus when necessary.

## 6. Data-heavy screens

For tables and long lists, choose the most usable pattern per screen:
- Responsive table with a deliberate horizontal-scroll container when columns must remain tabular.
- Mobile card/list presentation when it improves scanning and action access.
- Keep row actions reachable and prevent critical columns from being clipped.
- Handle long product names, customer names, invoice numbers, and large values gracefully.
- Do not make the entire page horizontally scroll when only a table needs scrolling.

## 7. Forms, dialogs and overlays

- Fit dialogs and drawers within the viewport; use full-screen or bottom-sheet patterns on narrow screens where appropriate.
- Keep dropdowns, date pickers, validation messages and menus within the visible viewport.
- Ensure focused fields are not obscured by the mobile keyboard.
- Preserve entered values when opening/closing visibility controls or handling validation.
- Ensure overlays can be dismissed and remain keyboard accessible.
- Prevent nested scroll traps and background scrolling where inappropriate.

## 8. Visual and accessibility standards

- Reuse KANAKKU's charcoal/black foundation and gold accent; do not introduce green as a brand color.
- Use consistent spacing, typography, icon sizing and button hierarchy.
- Provide comfortable touch targets (target approximately 44 by 44 CSS pixels where practical).
- Maintain readable contrast, visible focus indicators, accessible names and logical keyboard order.
- Respect reduced-motion preferences.
- Charts and images must resize without losing essential labels or meaning.
- Do not communicate status by colour alone.

## 9. Breakpoints and test viewports

Start with the project's existing Tailwind/CSS breakpoints after auditing them. Avoid creating a second competing breakpoint system. Document the final shared tokens before implementation.

Representative viewport checks:
- 360 × 800
- 390 × 844
- 430 × 932
- 768 × 1024
- 1024 × 768
- 1280 × 800
- 1440 × 900

Also test narrow-height screens, browser zoom, portrait/landscape where relevant, and real mobile browsers.

## 10. Implementation phases

### Phase 0 — Read-only audit
- Confirm current branch and clean/dirty Git state.
- Inventory routes, layouts, role permissions and shared components.
- Record existing breakpoints and identify fixed widths/overflow.
- Capture baseline screenshots for representative screens and roles.
- Identify any existing mobile navigation/action components to reuse.

### Phase 1 — Shared responsive foundation
- Define shared responsive layout primitives and breakpoint conventions.
- Implement role-aware mobile navigation shell and More destination.
- Implement tablet navigation behaviour.
- Preserve desktop sidebar behaviour.
- Add safe-area and sticky-action layout utilities where needed.

### Phase 2 — Core Shop Owner/Manager/Cashier workflows
- Adapt dashboard, product and customer lists.
- Adapt POS/New Sale and checkout as the highest-priority mobile workflow.
- Adapt sales, invoices, returns and inventory.
- Verify role-specific navigation and permissions.

### Phase 3 — Super Admin workflows
- Adapt dashboard, shops, support inbox, shop details, settings and other routes.
- Ensure administrative tables and lifecycle actions remain usable.

### Phase 4 — Remaining screens and polish
- Adapt authentication, onboarding, forms, reports, exports, settings, help and less-frequent modules.
- Fix responsive issues found during cross-route review.
- Verify empty, loading, error and long-content states.

### Phase 5 — Regression and acceptance
- Run frontend lint/build and relevant automated tests.
- Perform route-by-route visual and interaction checks at the defined viewports.
- Test keyboard navigation, focus, touch targets, reduced motion and mobile keyboard behaviour.
- Record unresolved issues rather than marking unverified screens complete.

## 11. Autopilot-first requirements

Apply KANAKKU's Autopilot-First Product Principles to any supporting behaviour introduced by this work:
- Navigation is derived from the authenticated user's actual role and permissions.
- Responsive controls reuse the same authorized actions and server-side checks as desktop.
- Avoid duplicate actions caused by repeated taps; preserve existing idempotency protections for sensitive workflows.
- Failures and unavailable data must have clear recovery states.
- Do not silently trigger financial, inventory, tenant, or account changes from layout/navigation interactions.
- Log/audit only where the underlying action already requires it; do not log sensitive form contents.

## 12. Acceptance criteria

- All in-scope panels and permitted roles have a coherent mobile navigation pattern.
- Mobile primary navigation is role-aware and offers a clear More destination for secondary modules.
- Desktop sidebar and established desktop workflows remain intact.
- POS/New Sale and checkout are comfortable to use on phone and tablet.
- Important actions are reachable and never obscured by sticky bars, navigation, safe areas or the keyboard.
- Every existing route is reviewed at mobile, tablet and desktop widths.
- No unintended page-level horizontal overflow, clipped critical controls, overlapping content or inaccessible dialogs.
- Tables/lists remain usable and important row actions are reachable.
- Accessibility and permission checks pass.
- Frontend lint/build and relevant regression tests pass.
- Completion is recorded only for screens actually verified.

## 13. Out of scope

- Replacing the application's visual identity or performing an unrelated full redesign.
- Changing business logic, billing calculations, stock rules, invoice logic or role permissions.
- Removing desktop features to simplify mobile layouts.
- Automatically performing business or financial actions from responsive navigation.

## 14. Implementation guardrails

- Inspect current code before selecting components or changing routes.
- Reuse existing components and avoid duplicate navigation systems.
- Implement in small, reviewable phases.
- Do not commit, push, deploy, or change production configuration/data without explicit approval.
- Update this plan with actual files, tests, screenshots and verification results as implementation progresses.


---

## 15. Implementation Log & Verification Status

### Implemented Features
- **Viewport & Global Foundation (`frontend/index.html`, `frontend/src/styles/kanakku.css`, `frontend/src/hooks/useMobileViewport.js`):**
  - Added `viewport-fit=cover` for notched mobile safe areas.
  - Added `useMobileViewport()` to track mobile viewport (`<= 767px`) and soft-keyboard state (`visualViewport` + focused editable fields), toggling `body.kn-keyboard-open` to hide fixed bottom bars while typing.
  - Upgraded `.kn-modal-backdrop` / `.kn-modal` and `.sa-modal-backdrop` / `.sa-modal` on `< 640px` to bottom-sheet dialogs (`border-radius: 16px 16px 0 0`, `max-height: 88dvh`, safe-area bottom padding, `overscroll-behavior: contain`).
  - Added `.kn-sticky-mobile-bar`, accessible `:focus-visible` gold outlines, and `@media (prefers-reduced-motion: reduce)`.
- **Role-Aware Mobile Navigation & Tablet Drawer (`MobileBottomNav.jsx`, `MobileBottomNav.css`, `ownerNavConfig.js`, `Layout.jsx`, `Layout.css`, `Sidebar.jsx`, `AdminLayout.jsx`, `SuperAdmin.css`):**
  - Shop Owner / Manager (`< 768px`): fixed bottom bar (`Home | Products | New Sale | Customers | More`) with gold CTA and permission-filtered `More` bottom sheet (secondary routes, multi-store switcher, Sign Out).
  - Cashier (`< 768px`): fixed bottom bar (`Home | New Sale | Sales | More`) with permission-filtered `More` sheet (excludes `/staff` and unpermitted modules).
  - Super Admin (`< 768px`): dark obsidian/gold bottom bar (`Dashboard | Shops | Support | More`) with `More` sheet (`Plans & Matrix`, `Recovery Queue`, `Audit Trail`, `Platform Settings`, `Exit Console`).
  - Tablet (`768px–1023px`): preserves collapsible slide-in sidebar drawer with backdrop & `Escape` dismissal and body scroll lock.
  - Desktop (`>= 1024px`): preserves existing desktop sidebar and workflows intact.
- **POS & Product Form Sticky Mobile Actions (`InvoiceForm.jsx`, `Sales.css`, `ProductForm.jsx`, `Products.css`):**
  - Added sticky mobile checkout bar above bottom nav on `/sales/new` showing live item count, `Grand Total`, and `Issue Invoice` submit button (`form="kn-pos-checkout-form"`).
  - Added sticky mobile `Cancel` / `Save` bar on `ProductForm.jsx` (`form="kn-product-form"`).
- **Auth, Onboarding, Admin & Shop Screen Refinements (`Register.jsx`, `ForgotPassword.jsx`, `ResetPassword.jsx`, `ShopSetupWizard.jsx`, `Login.css`, `ShopDetail.jsx`, `CustomerList.jsx`, `StaffManagement.jsx`):**
  - Added `.kn-auth-mobile-bar` mobile brand + navigation header across `Register`, `ForgotPassword`, `ResetPassword`, and `ShopSetupWizard`.
  - Added flex wrapping on `ShopDetail` header badge row and `CustomerList` purchase history summary alert, plus `minWidth` on `StaffManagement` role select.

### Automated Checks Executed
- `npm run lint` (`eslint .`): **Passed** (0 errors, 0 warnings).
- `npm run build` (`vite build`): **Passed** (`dist/` built cleanly).
- Backend regression checks (temporary isolated SQLite + MongoDB):
  - `manage.py check`: **Passed** (0 issues).
  - `accounts.tests`: **14/14 passed**.
  - `sales.tests`, `products.tests`, `tenants.tests_admin`: **28/28 passed**.

### Known Verification Limitations
- Live Chrome DevTools browser verification at `360×800`, `375×812`, `390×844`, `768×1024`, `1024×768`, `1280×800`, and `1440×900` could not run in this environment because Chrome remote debugging (`list_pages`) timed out waiting for user browser debugging approval (`Allow remote debugging?`). Physical device / live browser inspection at those 7 viewports remains pending.
