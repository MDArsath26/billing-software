# KANAKKU – Phase 2: Shop Owner Portal UI/UX Modernization Master Plan

**Document Status:** Approved Planning Specification (Planning Only — No Code Implemented)  
**Repository:** `MDArsath26/billing-software`  
**Branch:** `arshad`  
**Audit Baseline:** `dev_docs/implementation/02_SHOP_OWNER_PORTAL_UI_UX_AUDIT.md`  
**Date:** 2026-12-11  

---

## 1. Executive Summary

This master plan translates the 20 prioritized findings from Phase 1 (`02_SHOP_OWNER_PORTAL_UI_UX_AUDIT.md`) into an implementation-ready blueprint for modernizing the **KANAKKU Shop Owner Portal** (`frontend/src`).

The plan establishes a cohesive **Charcoal/Obsidian + Gold** SaaS design system, eliminates CSS cascade collisions (`Customers.css`, cross-file `.search-wrapper` dependencies), introduces a standardized reusable UI component kit (`frontend/src/components/ui/`), resolves responsive bottlenecks (especially the `1024px` POS layout squeeze and `Reports.jsx` unwrapped tables), and upgrades the **POS / Billing** workflow (`InvoiceForm.jsx`) with fast Zobaze-inspired counter ergonomics (tap-to-add catalog, barcode shortcuts, split-payment breakdown, cash-change calculator, and post-checkout receipt preview + 1-click New Bill) **without altering any backend business logic, GST calculation, invoice numbering, or database schemas**.

---

## 2. Existing Architecture Summary

- **Frontend Stack:** React + `react-router-dom` + `lucide-react` + `recharts` + `axios` built with Vite (`frontend/package.json`).
- **Styling Layer:** Hand-authored CSS tokens and utility helpers in `frontend/src/styles/kanakku.css` + global element rules in `frontend/src/App.css`, supplemented by page-level stylesheets (`Dashboard.css`, `Products.css`, `Sales.css`, `Customers.css`, `Reports.css`, `Settings.css`, `Layout.css`, `Login.css`). No Tailwind runtime is installed.
- **Auth & Tenant Context:** `frontend/src/context/AuthContext.jsx` provides `user`, `hasPermission(perm)`, `switchStore(storeId)`, `logout()`. Protected routes mount inside `ProtectedRoute` in `frontend/src/App.jsx`.
- **Navigation Shell:**
  - Desktop (`>= 1024px`): Persistent left `Sidebar` (`frontend/src/components/Layout/Sidebar.jsx`) + sticky `.top-header` (`Layout.jsx`).
  - Tablet (`768px–1023px`): Topbar `.menu-btn` toggles off-canvas `.sidebar` drawer.
  - Mobile (`< 768px`): Role-aware fixed `MobileBottomNav` (`frontend/src/components/Navigation/MobileBottomNav.jsx`) + `More` bottom sheet configured via `ownerNavConfig.js` and `useMobileViewport.js`.
- **Backend API Contracts Reused As-Is:**
  - `POST /api/invoices/` (`InvoiceCreateSerializer` in `backend/sales/serializers.py`) already accepts `payment_method` (`CASH`, `UPI`, `CARD`, `SPLIT`) and `split_payments` (`dict`).
  - `GET/POST /api/products/<product_id>/variants/` and `GET/PATCH/DELETE /api/products/variants/<variant_id>/` (`backend/products/urls.py`) already provide full Variant CRUD.
  - `GET /api/reports/dashboard/` (`backend/reports/views.py`) already returns `today_sales`, `today_invoices`, `total_revenue`, `daily_sales`, `low_stock_products`, and `recent_invoices`.

---

## 3. Design Principles

### 3.1 KANAKKU Brand Direction
- **Primary Surface & Chrome:** Charcoal / Obsidian (`#0a0d12`, `#121722`, `#1e293b`) paired with crisp off-white canvas (`#f4f7fb`) and pure white elevated cards (`#ffffff`).
- **Brand Accent:** Fintech Gold (`#f5a623` / `#d97706`) for primary CTAs, active indicators, key revenue highlights, and focus rings.
- **No Green Brand Styling:** Remove non-status green accents (`bg-green` KPI tiles, `#10b981` profit chart lines, green feature pills) and cyan-blue `.btn-primary` brand drift. Reserve semantic green/amber/red strictly for genuine status indicators (e.g., `COMPLETED`, `LOW STOCK`, `CANCELLED`, inline success/error alerts).
- **Typography & Hierarchy:** `Inter` sans-serif, `tabular-nums` on all prices, quantities, SKUs, dates, and invoice numbers; clear `page-header` → KPI/filter strip → primary surface hierarchy.

### 3.2 Zobaze Reference Boundary
- **Use Zobaze ONLY as a workflow benchmark for POS / Billing:** fast product search/scan, tap-to-add simplicity, `− 0 +` `QuantityStepper` controls, instant cart total visibility, and 1-tap next-bill flow.
- **Do NOT copy Zobaze's overall UI, navigation, or colors** across Dashboard, Inventory, Reports, Settings, or Admin screens. All screens follow KANAKKU's own Charcoal + Gold identity.

---

## 4. Complete Screen-by-Screen Modernization Specifications

### 4.1 Layout, Topbar, Sidebar & Mobile Nav (`Layout.jsx`, `Sidebar.jsx`, `MobileBottomNav.jsx`, `App.jsx`)
- **Current:** Topbar `.kn-role-pill` is blue; notification popover lacks outside-click dismissal; `ProtectedRoute` in `App.jsx` does not enforce route-level permissions before mounting page components.
- **Proposed Layout & Behavior:**
  - **Header/Nav:** Change `.kn-role-pill` to charcoal/gold badge; add click-outside backdrop/listener on notification popover; add `requiredPermission` prop to `ProtectedRoute` in `App.jsx` so unauthorized direct URL visits render a clean `<EmptyState>` access-denied card or redirect to `/dashboard` without firing forbidden API calls.
  - **Mobile/Tablet/Desktop:** Preserve `< 768px` bottom nav (`Owner/Manager`: Home, Products, New Sale, Customers, More; `Cashier`: Home, New Sale, Sales, More), `768px–1023px` collapsible drawer, `>= 1024px` persistent 260px sidebar.
  - **Reusable Components:** `Badge`, `Popover`, `EmptyState` (for 403 route guard).
  - **Preserve:** Multi-store switcher, `Escape` closing, `useMobileViewport` keyboard hiding, `hasPermission()` gating.
  - **Priority:** P1.

### 4.2 Dashboard (`/dashboard` — `Dashboard.jsx`, `Dashboard.css`)
- **Current:** 5 KPI cards (`Today's Sales`, `Net Sales Revenue` with `.bg-green`, `Customers`, `Completed Invoices`, `Active Products`), blue `New POS Bill` CTA, blue `BarChart` (`7/14/30` days), Low Stock list, Recent Invoices table, plain-text loading.
- **Proposed Layout:**
  - **Header:** Gold `New POS Bill` primary button (`btn-gold`) + date range selector (`7`, `14`, `30` days).
  - **Main Content:** Quick-action bar (only permitted actions: `New POS Bill`, `Add Item`, `Adjust Stock`, `Sales Report`); 5-card responsive KPI grid (`Today's Sales` highlighted in gold, `Net Sales Revenue` in obsidian/gold instead of green, `Customers`, `Completed Invoices`, `Active Products`); Recharts `BarChart` using gold/charcoal gradient (`#f5a623` / `#1e293b`); Low Stock card + Recent Invoices card.
  - **States:** `<LoadingSkeleton variant="dashboard" />` while fetching; `<EmptyState>` for zero invoices/all-stocked; inline `<Alert>` on error.
  - **Mobile / Tablet / Desktop:** 2-col KPI cards on mobile/tablet (`375px`, `390px`, `768px`), single-column chart + low stock below `1024px`, `2fr 1fr` grid at `>= 1024px`.
  - **Preserve:** Trial banner, `/api/reports/dashboard/?days=` contract, `today_sales` & `today_invoices` display.
  - **Priority:** P2.

### 4.3 POS / New Sale (`/sales/new` — `InvoiceForm.jsx`, `Sales.css`)
- *Full detail in Section 5.*
- **Current:** `1fr 380px` grid squeezes cart at `1024px`; dropdown list above cart; `sm` stepper is `32px`; `SPLIT` has no split inputs; no cash-change calculator; redirects away after submit.
- **Priority:** P0 (1024px grid fix) & P1 (workflow modernization).

### 4.4 Invoice Detail (`/sales/:id` — `InvoiceForm.jsx` edit mode)
- **Current:** Reuses `InvoiceForm.jsx` with `readOnly` inputs, `Print Receipt`, `Process Return` modal (`<input type="number">`), `Cancel Invoice` modal, and Credit Notes list.
- **Proposed Layout:** Clean read-only invoice summary header (Invoice #, Status pill, Date, Payment Method + Split breakdown if present), itemized table, totals card, and `Print Receipt` (`btn-gold`), `Process Return`, `Cancel Invoice` buttons. Return modal upgraded to `QuantityStepper` (`− 0 +`) + live estimated refund calculation preview before submit; both Return and Cancel modals use `<Modal>` with `Escape` close and bottom-sheet mobile behavior.
- **Mobile / Tablet / Desktop:** Action buttons wrap cleanly; modals anchor as bottom sheets `< 640px`.
- **Preserve:** Immutable invoice audit rules, `POST /api/invoices/:id/returns/`, `POST /api/invoices/:id/cancel/`.
- **Priority:** P1 / P2.

### 4.5 Invoice Print (`InvoicePrint.jsx`, `InvoicePrint.css`)
- **Current:** Hidden printable component supporting `A4`, `THERMAL_80MM`, and `THERMAL_58MM` via `react-to-print`.
- **Proposed Layout:** Add an optional **On-Screen Receipt Preview** modal (reusing `<InvoicePrint />` visibly inside `<Modal>`) accessible after checkout and from Invoice Detail, alongside direct 1-click `Print Receipt`.
- **Preserve:** Exact A4 / 80mm / 58mm CSS print formatting, CGST/SGST/IGST breakdown, footer notes, and terms.
- **Priority:** P1.

### 4.6 Sales & Returns History (`/sales` — `InvoiceList.jsx`)
- **Current:** Tabs for `Invoices` and `Returns & Credit Notes`, search input, status dropdown, no date filter.
- **Proposed Layout:** Add compact `From Date` / `To Date` filter (client-side or existing query params if supported) + `All / Today / This Week` quick filter chips; use shared `<SearchInput>` and `<EmptyState>`; charcoal/gold active tab styling.
- **Mobile / Tablet / Desktop:** Horizontal scroll inside `.table-responsive` with `white-space: nowrap` on status/amount/action cells.
- **Preserve:** `/api/invoices/` and `/api/invoices/returns/` contracts, status pills, permission-gated `New POS Bill`.
- **Priority:** P1.

### 4.7 Products List (`/products` — `ProductList.jsx`, `Products.css`)
- **Current:** Gold `Add Item` CTA, search, category filter, table with thumbnails, green `badge-success` stock pill, `window.confirm()` delete.
- **Proposed Layout:** Add `Manage Categories` secondary link (for users with `settings.read`/`products.write`), Low Stock quick toggle chip, `<SearchInput>`, charcoal/gold stock badges (low/zero = red/amber, healthy = charcoal/neutral), `<ConfirmDialog>` replacing `window.confirm()`, `<EmptyState>` with `Add Item` CTA.
- **Mobile / Tablet / Desktop:** `.table-responsive` table with sticky-friendly action column; filters wrap cleanly at `375px`/`390px`.
- **Preserve:** Search by name/SKU/barcode, category filter, `products.write` gating.
- **Priority:** P1 / P2.

### 4.8 Product Add / Edit (`/products/new`, `/products/:id` — `ProductForm.jsx`, `Products.css`)
- **Current:** Zobaze-style simple form (`Item Name *`, `Category *`, `QuantityStepper`, `Selling Price *`, optional Image, sticky mobile Save bar). Legacy variant products (`has_variants === true`) disable stock input and offer **no UI** to manage variants.
- **Proposed Layout:**
  - Keep simple single-column creation workflow clean and uncluttered.
  - When editing an existing product with `has_variants === true` (or via an optional **"Manage Variants (Size / Colour)"** section in edit mode), render an inline Variant List + `Add / Edit / Archive Variant` modal wired to `/api/products/<id>/variants/` and `/api/products/variants/<variant_id>/`.
  - Add per-field inline validation messages below inputs.
- **Preserve:** Zobaze simple creation rules (no mandatory subcategory/sell-by-unit dropdowns), opening stock behavior, SKU/cost/GST/barcode preservation.
- **Priority:** P0 (Variant CRUD exposure).

### 4.9 Product Categories (`CategoryManagement.jsx` inside `/settings`)
- **Current:** Embedded in `Settings -> Categories`; uses `window.confirm()` on delete; no item count indicator.
- **Proposed Layout:** Keep inside `Settings -> Categories` AND link directly from `/products` (`Manage Categories`). Replace `window.confirm()` with `<ConfirmDialog>`; add `<EmptyState>` and consistent `<Button>` / `<Alert>` primitives.
- **Preserve:** `GET/POST /api/products/categories/`, `PUT/DELETE /api/products/categories/:id/` dependency checks.
- **Priority:** P1 / P2.

### 4.10 Inventory & Stock Ledger (`/inventory` — `InventoryPage.jsx`)
- **Current:** `Stock Balances` + `Stock Ledger` tabs, relies on `.search-wrapper` from `Products.css` (unimported!), uses `<input type="number">` in Adjust modal without `Escape` close, uses `.text-green-600`, no filters on Stock Ledger tab.
- **Proposed Layout:** Use shared `<SearchInput>` (from `kanakku.css`), add movement-type & search filters to `Stock Ledger` tab, upgrade `Adjust Stock` modal to `<Modal>` + `+1 / +5 / +10 / -1` quick delta chips + `QuantityStepper` helper, replace raw `"Loading..."` with `<LoadingSkeleton />` and `"text-green-600"` with neutral/gold positive styling.
- **Preserve:** `inventory.adjust` gating, atomic `/api/products/inventory/adjust/`, immutable ledger display.
- **Priority:** P0 (CSS dependency) & P2.

### 4.11 Customers & Purchase History (`/customers` — `CustomerList.jsx`, `Customers.css`)
- **Current:** `Customers.css` overrides global `.font-bold` and `.text-center`; uses `window.confirm()` on delete; Purchase History modal has no quick-bill action.
- **Proposed Layout:** Namespace `Customers.css` classes (`.kn-cust-*`) and remove `.font-bold` / `.text-center` overrides; use `<SearchInput>`, `<Modal>`, `<ConfirmDialog>`, `<EmptyState>`, gold `Add Customer` CTA, and add a **"New Bill for Customer"** button inside Purchase History modal (navigating to `/sales/new` with pre-selected customer state).
- **Preserve:** `customers.export` gating, customer CRUD, purchase history totals.
- **Priority:** P0 (`Customers.css` fix) & P3 (Quick-Bill link).

### 4.12 Staff & Permissions (`/staff` — `StaffManagement.jsx`)
- **Current:** Role matrix cards + staff table + Add Staff modal (`type="password"` without eye toggle) + instant deactivate without confirmation.
- **Proposed Layout:** Use `<PasswordInput>` inside Add Staff modal, `<ConfirmDialog>` before deactivating/reactivating a staff member, `<Modal>` with `Escape` close, and `<Toast>` feedback.
- **Preserve:** `OWNER`/`MANAGER`/`CASHIER` RBAC rules, `staff.manage` gating.
- **Priority:** P1.

### 4.13 Reports & Analytics (`/reports` — `Reports.jsx`, `Reports.css`)
- **Current:** Sales, Inventory Valuation, Profit & Margin tabs; manual date inputs only; green KPI/chart colors; inner `By Payment Method` & `Top Selling Products` tables lack `.table-responsive`.
- **Proposed Layout:** Wrap all tables in `.table-responsive`; add quick date preset pills (`Today`, `7D`, `30D`, `This Month`); align chart series & KPI icons to Charcoal + Gold (`#f5a623` / `#1e293b`); use `<LoadingSkeleton />` and `<EmptyState />`.
- **Preserve:** `reports.profit` and `reports.export` permission checks, CSV export endpoints, net sales / GST / margin formulas.
- **Priority:** P0 (table wrappers) & P1/P2.

### 4.14 Shop Settings (`/settings` — `Settings.jsx`, `Settings.css`)
- **Current:** 4 tabs (`Profile & Receipt`, `Optional GST`, `Categories`, `Security & Linked Auth`), long profile form without sticky mobile/desktop save footer, 3 password inputs without eye toggles, green `#10b981` verification shield.
- **Proposed Layout:** Use `<PasswordInput>` on all 3 Change Password fields, add a sticky/anchored Save bar on profile & GST tabs on mobile (`kn-sticky-mobile-bar` when keyboard closed), use gold/charcoal primary Save buttons, and keep `Categories` & `Security` clean.
- **Preserve:** `settings.write` read-only fallback, GST toggle & validation, Google OAuth link/unlink, secondary OTP verification.
- **Priority:** P1 / P2.

### 4.15 Subscription / Plan Management & Help (`/help` — `HelpAndData.jsx`)
- **Current:** Combines Plan Quota/Features + JSON Data Export + Support Ticket Form + Ticket History on one `/help` screen; uses green feature pills.
- **Proposed Layout:** Visually separate **Plan & Usage** section (gold progress bars/meters for Products, Staff, Monthly Invoices + neutral/gold feature chips) from **Data Export & Support** cards; add `<EmptyState>` for zero tickets and `<LoadingSkeleton />`. (If expanded later into a standalone `/plan` route, keep `/help` compatible via redirect/tab.)
- **Preserve:** `staff.manage` export gating, `support.manage` ticket gating, trial banner copy.
- **Priority:** P2 / P3.

### 4.16 Notifications (`Layout.jsx`)
- **Current:** Bell icon opens `.kn-notif-popover` (`max-h-48`) with no click-outside close or filtering.
- **Proposed Layout:** Add click-outside backdrop dismissal and `All / Unread` filter toggle inside the popover; optionally support an expanded modal/drawer view for reading older notifications without bloating sidebar navigation.
- **Preserve:** `getStoreNotifications`, `markNotificationRead`, `markAllNotificationsRead`.
- **Priority:** P1 / P3.

### 4.17 Auth & Onboarding Screens (`Login.jsx`, `Register.jsx`, `ForgotPassword.jsx`, `ResetPassword.jsx`, `ShopSetupWizard.jsx`)
- **Current:** Consistent split obsidian/white layout with `.kn-auth-mobile-bar` on `< 960px`; lacks password show/hide eye toggles on `Login`, `Register`, and `ResetPassword`.
- **Proposed Layout:** Drop in `<PasswordInput>` on every password/confirm-password field; ensure consistent focus rings (`#f5a623`) and button contrast.
- **Preserve:** Google Sign-In, CaptchaWidget, Open Registration V1.0 notices, Support Recovery vs Verified OTP tabs, idempotent shop provisioning.
- **Priority:** P1.

---

## 5. Detailed POS / Billing Modernization (`InvoiceForm.jsx`)

1. **Product Selection (Zobaze-Inspired Speed):**
   - Keep the barcode/SKU/name search bar with `F2` / `/` desktop focus shortcut and instant `Enter`-to-add on exact barcode/SKU match.
   - Below category filter chips, display a responsive **Quick Catalog Grid/List** (`2` cols on mobile/tablet, `3` cols on desktop `>= 1200px`) showing item thumbnail/initials, name, stock count, price, and an inline touch-friendly `QuantityStepper` (`− 0 +`) for standard items or `Select Variant` tap target for variant products—removing the cramped dropdown feel.
   - Maintain a clear **Selected Items / Cart** panel with live item badge count.
2. **Cart Management:**
   - Each cart line displays product name, variant (`Size / Colour`), SKU, unit price, `QuantityStepper` (`>= 40px` touch target), optional GST %, line total, and remove icon.
   - Discount input stays clamped `>= 0` with clear `Discount (₹)` label and live subtotal → GST → discount → `Grand Total` calculation.
3. **Checkout & Payment Experience:**
   - Move `Payment Method` segmented pills (`CASH`, `UPI`, `CARD`, `SPLIT`) and `Bill Summary` **above** optional Customer details on mobile so cashiers don't scroll past address fields to pay.
   - **Cash Tendered & Change Calculator (Frontend Helper):** When `payment_method === "CASH"`, provide quick cash chips (e.g., Exact, ₹100, ₹500, ₹2000) or numeric input for `Cash Received` to display live `Balance / Change to Return` (`Math.max(0, received - total)`) or `Remaining Balance`.
   - **Split Payment UI:** When `payment_method === "SPLIT"`, render `Cash (₹)`, `UPI (₹)`, `Card (₹)` inputs showing live `Paid` vs `Remaining Balance` (`total - sum(split)`) and send `split_payments` in the existing `POST /api/invoices/` payload.
4. **After Checkout (Zero Unnecessary Navigation):**
   - Instead of immediately redirecting away from `/sales/new`, open an **Invoice Issued Success Modal** displaying Invoice #, Grand Total, Payment Method, optional Change Due, an **On-Screen Receipt Preview** toggle (`<InvoicePrint />`), **Print Receipt** (`react-to-print`), **View Invoice Detail**, and **Start New Bill** (resets form state & generates a fresh `Idempotency-Key` in 1 click).

---

## 6. Responsive Design Specifications

| Breakpoint | Layout & Component Rules |
| :--- | :--- |
| **Mobile (`375px`, `390px`)** | - Fixed `MobileBottomNav` (`64px + env(safe-area-inset-bottom)`), auto-hidden on `body.kn-keyboard-open`.<br>- Single-column forms; modals open as bottom sheets (`border-radius: 16px 16px 0 0; max-height: 88dvh`).<br>- All buttons and stepper controls `>= 40px–44px` tap targets; POS puts Cart + Payment + Sticky Checkout Bar first, Customer lookup collapsible. |
| **Tablet (`768px`, `1024px`)** | - `768px`: Collapsible off-canvas `.sidebar` drawer via `.menu-btn`; `2-col` KPI grids and `2-col` POS catalog cards.<br>- `1024px`: Persistent `260px` sidebar; `.invoice-grid` stacks cleanly or uses a compact `320px` summary rail only at `>= 1200px` so the cart table is never squeezed below `520px`. |
| **Desktop (`1366px`, `1440px`)** | - Persistent `260px` obsidian sidebar + `max-width: 1600px` workspace.<br>- POS displays side-by-side Catalog+Cart (`1fr`) and Payment/Customer/Summary rail (`380px–400px`).<br>- Dashboard shows 5-card KPI row + `2fr 1fr` chart & low-stock grid. |

### Browser-Based Visual Audit Plan (Post-Implementation)
Before Phase 2 implementation sign-off, run live Chrome DevTools inspection (`chrome://inspect/#remote-debugging` enabled) across **Shop Owner**, **Manager**, and **Cashier** accounts at **`375×812`**, **`390×844`**, **`768×1024`**, **`1024×768`**, **`1366×768`**, and **`1440×900`**, checking zero horizontal overflow, touch target sizes, sticky bars with mobile keyboard, bottom-sheet modals, and desktop workflow parity.

---

## 7. Shared Design System (`frontend/src/styles/kanakku.css`)

- **Color Tokens:**
  - `--kn-obsidian: #0a0d12` (primary dark chrome / charcoal buttons)
  - `--kn-obsidian-2: #121722` (sidebar/sheet dark surface)
  - `--kn-gold: #f5a623`, `--kn-gold-hover: #d97706`, `--kn-gold-soft: rgba(245, 166, 35, 0.14)` (primary brand CTA & highlights)
  - `--kn-canvas: #f4f7fb`, `--kn-surface: #ffffff`, `--kn-border: #e2e8f0`, `--kn-ink: #0f172a`, `--kn-muted: #64748b`
  - Semantic only: `--kn-success: #047857`, `--kn-warning: #b45309`, `--kn-danger: #dc2626` (never used as brand/metric decoration)
- **Typography & Spacing:** `Inter`, `tabular-nums` for numbers, consistent `4px` scale (`0.5rem`, `0.75rem`, `1rem`, `1.25rem`, `1.5rem`), radii `10px` (inputs/buttons), `14px` (cards), `16px` (modals/sheets).
- **Global CSS Cleanup:** Move `.kn-search-wrap` into `kanakku.css`, remove `.font-bold` and `.text-center` overrides from `Customers.css`, and unify `.btn-primary` to Charcoal/Gold styling.

---

## 8. Component Modernization Plan (`frontend/src/components/ui/`)

| Component | Responsibility | Variants / Sizes |
| :--- | :--- | :--- |
| `<Button>` | Unified action trigger with loading spinner | `primary` (gold), `dark` (charcoal), `secondary`, `danger`, `ghost`; `sm` / `md` / `lg` |
| `<PasswordInput>` | Password input with accessible Eye/EyeOff toggle | `id`, `label`, `error`, `autoComplete` |
| `<SearchInput>` | Standardized icon-prefixed search box + clear (`×`) button | `placeholder`, `value`, `onChange`, `onKeyDown` |
| `<FormField>` | Label, input/select/textarea slot, helper text, inline error | `required`, `error`, `hint` |
| `<Modal>` | Accessible dialog (`Escape`, backdrop click, scroll lock, mobile bottom-sheet `< 640px`) | `sm`, `md`, `lg` |
| `<ConfirmDialog>` | Replaces all `window.confirm()` calls | `danger` / `warning` / `primary` |
| `<ToastProvider>` | Global non-blocking feedback toasts replacing per-page `setTimeout` | `success`, `error`, `info` |
| `<EmptyState>` | Icon, title, description, optional CTA button | `compact` / `page` |
| `<LoadingSkeleton>` | Card, table-row, and dashboard skeletons | `cards`, `table`, `form` |
| `<StatusBadge>` | Semantic `.kn-pill` wrapper | `gold`, `neutral`, `success`, `warning`, `danger` |
| `<DataTable>` | `.table-responsive` wrapper + consistent header/empty/loading handling | `columns`, `data`, `loading` |
| `<Pagination>` | Consistent prev/next page bar where paginated | `page`, `totalPages`, `onChange` |
| `<QuantityStepper>` | Existing `QuantityStepper.jsx` | Enlarge `sm` touch targets (`>= 38px` mobile) |

---

## 9. All 20 Audit Findings Mapped to Solutions

| # | Priority | Audit Finding | Proposed Solution | Affected Files | Dependencies | Stage | Acceptance Criteria |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | P0 | `Customers.css` overrides `.font-bold` & `.text-center` | Namespace to `.kn-cust-*` & remove global overrides | `Customers.css`, `CustomerList.jsx` | None | Stage 1 | `.font-bold` remains `700` everywhere |
| 2 | P0 | POS `.invoice-grid` squeezes cart at `1024px` | Switch 2-col threshold to `>= 1200px` | `Sales.css`, `InvoiceForm.jsx` | None | Stage 4 | Cart table >= 520px wide at `1024px` |
| 3 | P0 | Orphaned Product Variant editing in `ProductForm.jsx` | Add Variant Manager section/modal using existing variant APIs | `ProductForm.jsx`, `Products.css` | `<Modal>` | Stage 3 | Variants creatable/editable/archivable when `has_variants=true` |
| 4 | P0 | Unwrapped tables in `Reports.jsx` | Wrap payment & top-products tables in `.table-responsive` | `Reports.jsx` | None | Stage 5 | Zero horizontal overflow on `375px` |
| 5 | P0 | `InventoryPage.jsx` cross-file `.search-wrapper` dependency | Centralize `.kn-search-wrap` / `<SearchInput>` in `kanakku.css` | `kanakku.css`, `InventoryPage.jsx`, `Products.css` | None | Stage 1 | Search bar renders identically if page loaded standalone |
| 6 | P1 | Post-checkout redirect slows repeat billing in `InvoiceForm.jsx` | Add post-checkout Invoice Issued modal (Print, Preview, New Bill) | `InvoiceForm.jsx`, `InvoicePrint.jsx` | `<Modal>` | Stage 4 | Cashier can print & start new bill without leaving `/sales/new` |
| 7 | P1 | Cramped POS dropdown, no shortcuts, no split/change UI | Tap-friendly catalog grid, `F2` focus, split-payment & cash change UI | `InvoiceForm.jsx`, `Sales.css` | `QuantityStepper` | Stage 4 | `SPLIT` sends `split_payments`; cash change calculates live |
| 8 | P1 | Zero password show/hide eye toggles | Create & adopt `<PasswordInput>` on all password fields | `PasswordInput.jsx`, `Login.jsx`, `Register.jsx`, `ResetPassword.jsx`, `Settings.jsx`, `StaffManagement.jsx` | Stage 1 tokens | Stage 1/3/5 | Every password input toggles visibility accessibly |
| 9 | P1 | Native `window.confirm()` dialogs | Replace with `<ConfirmDialog>` | `ProductList.jsx`, `CustomerList.jsx`, `CategoryManagement.jsx`, `StaffManagement.jsx` | `<Modal>` | Stage 1/3 | Zero `window.confirm` calls remain |
| 10 | P1 | `ProtectedRoute` lacks route-level RBAC check | Support `requiredPermission` prop on `ProtectedRoute` | `App.jsx` | `AuthContext` | Stage 2 | Cashier visiting `/staff` sees clean access denied / redirect |
| 11 | P1 | Missing Reports quick date presets & InvoiceList date filter | Add `Today/7D/30D/Month` chips in `Reports` & date filter in `InvoiceList` | `Reports.jsx`, `InvoiceList.jsx` | None | Stage 5 | Presets update date filters & fetch cleanly |
| 12 | P1 | Notification popover lacks outside-click close; `sm` stepper `32px` | Add outside-click dismissal in `Layout.jsx`; enlarge `sm` stepper buttons | `Layout.jsx`, `QuantityStepper.css` | None | Stage 2 | Popover closes on outside click; stepper >= 38px touch target |
| 13 | P2 | Brand token drift (blue `.btn-primary`, green KPI/charts) | Unify primary CTA to Charcoal/Gold; remove non-status green | `App.css`, `kanakku.css`, `Dashboard.css`, `Dashboard.jsx`, `Reports.jsx`, `Reports.css`, `ProductList.jsx`, `Settings.jsx`, `HelpAndData.jsx` | Stage 1 | Stage 1/3/5 | Zero green/blue brand CTAs or metric tiles |
| 14 | P2 | Duplicate UI patterns, no shared UI kit | Build `components/ui/` (`Button`, `Modal`, `EmptyState`, `LoadingSkeleton`, `ToastProvider`, `DataTable`) | `frontend/src/components/ui/*` | Stage 1 | Stage 1 | Shared kit adopted across refactored pages |
| 15 | P2 | Raw number inputs in Return & Stock Adjust modals | Use `QuantityStepper` + live refund preview & `+1/+5/+10` chips | `InvoiceForm.jsx`, `InventoryPage.jsx` | `QuantityStepper` | Stage 4/3 | Stepper & live refund preview work cleanly |
| 16 | P2 | Settings lacks sticky Save bar; Products lacks Categories link | Add sticky Save bar on mobile Settings; add `Manage Categories` link on `ProductList` | `Settings.jsx`, `ProductList.jsx` | `kanakku.css` | Stage 3/5 | Save reachable without scrolling; Categories 1-click from Products |
| 17 | P3 | Compact notification popover only | Add expandable Notifications modal/drawer with All/Unread filter | `Layout.jsx` | `<Modal>` | Stage 5 | Users can filter & read full notification history |
| 18 | P3 | Plan info bundled inside Help screen | Separate Plan & Usage card clarity / modular tab in `/help` | `HelpAndData.jsx` | Stage 1 | Stage 5 | Clear Plan Quota vs Support sections |
| 19 | P3 | No barcode sticker / price tag printer | Optional printable tag modal/view on `ProductList` / `ProductForm` | `ProductList.jsx` (optional) | `react-to-print` | Stage 6 | Optional enhancement without altering product data |
| 20 | P3 | No quick-bill button in Customer History | Add `New Bill` link passing customer to `/sales/new` | `CustomerList.jsx`, `InvoiceForm.jsx` | None | Stage 3/4 | Opens POS pre-filled with selected customer |

---

## 10. Prioritized Implementation Roadmap

1. **Stage 1 – Foundation:** Clean up `kanakku.css` & `App.css` brand tokens (Charcoal + Gold, remove green/blue brand drift), fix `Customers.css` collisions, centralize search/table/pill styles, and build shared `components/ui/` (`Button`, `PasswordInput`, `SearchInput`, `Modal`, `ConfirmDialog`, `ToastProvider`, `EmptyState`, `LoadingSkeleton`, `StatusBadge`).
2. **Stage 2 – Navigation & Layout:** Update `.kn-role-pill`, add notification popover outside-click close, add `requiredPermission` route guards in `App.jsx`, and enlarge `QuantityStepper` mobile touch targets. *(Placed right after Foundation so all screens inherit safe routing and touch targets.)*
3. **Stage 3 – Core Business Screens:** Upgrade `Dashboard`, `ProductList`, `ProductForm` (expose Variant CRUD UI), `CategoryManagement`, `InventoryPage` (Ledger filters + Adjust modal), `CustomerList` (remove `window.confirm`, add Quick-Bill link), and `StaffManagement`.
4. **Stage 4 – POS / Billing:** Refactor `InvoiceForm.jsx` (`1200px` 2-col threshold, catalog grid + `QuantityStepper`, `F2` barcode shortcut, split-payment inputs, cash-change calculator, post-checkout Print/Preview/New Bill modal, Return modal stepper + live refund preview).
5. **Stage 5 – Secondary & Auth Screens:** Wrap `Reports.jsx` tables, add Reports quick date presets & `InvoiceList` date filter, add Settings sticky Save bar + `<PasswordInput>`, refine `HelpAndData.jsx` & `Auth` password toggles.
6. **Stage 6 – Final Polish & Verification:** Run `npm run lint`, `npm run build`, backend regression tests, and live Chrome DevTools visual audit across all 6 viewports (`375px`, `390px`, `768px`, `1024px`, `1366px`, `1440px`) and all Shop Owner roles (`OWNER`, `MANAGER`, `CASHIER`).

---

## 11. Dependencies and Risks

- **Global CSS Cascade Risk:** Refactoring `.btn-primary`, `.font-bold`, and `.modal-overlay` must not break `LandingPage.jsx` or `SuperAdmin/*`. Mitigation: Verify Landing and Super Admin routes alongside Shop Owner routes.
- **API Payload Compatibility:** POS `split_payments` and `ProductForm` Variant CRUD must strictly match `InvoiceCreateSerializer` and `ProductVariantListCreateAPIView` / `ProductVariantDetailAPIView` without modifying backend logic.
- **Live Browser Verification Dependency:** Requires Chrome remote debugging (`chrome://inspect/#remote-debugging`) to execute pixel-level checks.

---

## 12. Testing and Acceptance Criteria

- **Static & Build:** `cd frontend && npm run lint && npm run build` passes with 0 errors.
- **Backend Regression:** Existing backend test suites (`accounts.tests`, `products.tests`, `sales.tests`, `reports.tests`, `customers.tests`) continue passing unchanged.
- **Visual & Responsive Acceptance:** Live browser inspection across `375×812`, `390×844`, `768×1024`, `1024×768`, `1366×768`, and `1440×900` for `OWNER`, `MANAGER`, and `CASHIER` confirms zero horizontal overflow, >= 40–44px touch targets, accessible `Escape` / focus states, and intact desktop workflows.

---

## 13. Functional Preservation Checklist

- [ ] JWT authentication, Google Sign-In, Captcha, and multi-store switching preserved
- [ ] Tenant isolation (`X-Store-ID` / store membership) unchanged
- [ ] `OWNER`, `MANAGER`, `CASHIER` RBAC permissions preserved client & server side
- [ ] Zobaze-style simple Product Add/Edit defaults & legacy data preservation intact
- [ ] ProductVariant CRUD, StockMovement ledger, and atomic stock adjustments intact
- [ ] Customer CRUD, duplicate checks, purchase history, and CSV exports intact
- [ ] POS `Idempotency-Key` checkout, GST (CGST/SGST/IGST/inclusive/non-GST), invoice numbering, and A4/80mm/58mm printing intact
- [ ] Partial/full Returns and Cancellations + stock restoration intact
- [ ] Plan entitlements/quotas (`product_limit`, `staff_limit`, `monthly_invoices`) respected

---

## 14. Final Implementation Checklist

- [ ] Stage 1 complete (tokens, CSS fixes, `components/ui/`)
- [ ] Stage 2 complete (navigation, outside-click popover, `ProtectedRoute` RBAC, stepper touch targets)
- [ ] Stage 3 complete (Dashboard, Products + Variants, Categories, Inventory, Customers, Staff)
- [ ] Stage 4 complete (POS catalog, split payment, cash change, post-checkout preview/new bill, return stepper)
- [ ] Stage 5 complete (Reports, InvoiceList, Settings, Help, Auth password toggles)
- [ ] Stage 6 complete (`npm run lint`, `npm run build`, multi-viewport live browser audit)
