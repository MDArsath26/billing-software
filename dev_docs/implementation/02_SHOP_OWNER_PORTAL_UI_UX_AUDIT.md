# KANAKKU – Phase 1: Shop Owner Portal Complete UI/UX Audit

**Audit Type:** Read-Only Architecture, UI/UX, Responsive & Design System Audit  
**Repository:** `MDArsath26/billing-software`  
**Branch:** `arshad`  
**Audit Date:** 2026-12-11  

---

## 1. Executive Summary

The KANAKKU Shop Owner Portal is a functional React 19 + Vite single-page application (`frontend/src`) with multi-tenant RBAC routing, role-aware mobile bottom navigation, an obsidian/charcoal sidebar, Zobaze-inspired simplified product creation (`ProductForm.jsx`), a `QuantityStepper` (`− 0 +`) component, and comprehensive operational modules (POS, Products, Inventory Ledger, Customers, Sales/Returns, Staff, Reports, Settings, and Plan/Help).

However, a line-by-line code audit reveals **significant UI/UX friction, CSS architecture collisions, brand-token drift, and missing reusable primitives** that limit daily speed and visual polish:

- **Brand Direction Drift:** While KANAKKU's brand identity is **Charcoal/Obsidian + Gold**, `App.css` defines `.btn-primary` as a bright cyan-blue gradient (`#0ea5e9` → `#2563eb`), resulting in mixed blue vs. gold primary CTAs across pages, alongside green icon accents (`bg-green`, `#10b981`, `badge-success`) on `Dashboard`, `Reports`, `ProductList`, and `InventoryPage`.
- **CSS Architecture & Specificity Bugs:** `Customers.css` globally overrides `.font-bold` to `font-weight: 500` and `.text-center` to `padding: 2rem`, and `InventoryPage.jsx` / `CustomerList.jsx` rely on `.search-wrapper` or `.modal-overlay` styles that are not centralized in `kanakku.css`.
- **POS Counter Speed Friction:** `InvoiceForm.jsx` stacks a dropdown product list above the cart table, forces navigation away from `/sales/new` to `/sales/:id` on every checkout (requiring extra clicks to print or start the next bill), lacks a split-payment breakdown UI (`SPLIT` is a label-only dropdown option) and cash-tendered/change calculator, and uses 32px `sm` steppers that fall below the 44px touch target standard.
- **Missing Reusable Primitives:** There are no shared `Button`, `Modal`, `EmptyState`, `LoadingSpinner`/`Skeleton`, `Toast`, `ConfirmDialog` (screens still call `window.confirm()`), or `PasswordInput` (zero password show/hide eye toggles across Login, Register, Reset Password, Change Password, and Add Staff).

---

## 2. Current Frontend Architecture

- **Framework & Build:** React + `react-router-dom` + `lucide-react` + `recharts` + `axios` bundled via Vite (`frontend/package.json`).
- **Styling System:** No Tailwind runtime is installed. Instead, `frontend/src/styles/kanakku.css` provides hand-written CSS custom properties (`--kn-obsidian`, `--kn-gold`, `--kn-blue`, `--kn-canvas`, etc.) and a partial subset of Tailwind-like utility classes (`.flex`, `.grid-cols-2`, `.p-6`, `.text-sm`, etc.), imported by `frontend/src/App.css`. Page CSS files (`Dashboard.css`, `Products.css`, `Sales.css`, `Customers.css`, `Reports.css`, `Settings.css`, `Layout.css`, `Login.css`) are imported directly inside individual page components without CSS Modules or scoping prefixes.
- **Auth & RBAC Context:** `frontend/src/context/AuthContext.jsx` exposes `user`, `hasPermission(perm)`, `switchStore(storeId)`, `logout()`. Routes are wrapped in `<ProtectedRoute>` inside `frontend/src/App.jsx`.
- **Navigation Shell:**
  - **Desktop (`>= 1024px`):** Persistent left obsidian `Sidebar` (`frontend/src/components/Layout/Sidebar.jsx`) + sticky top header (`Layout.jsx`) with page title, multi-store selector, role pill, and notification popover.
  - **Tablet (`768px–1023px`):** Topbar `.menu-btn` toggles off-canvas slide-in `.sidebar` drawer (`Layout.css`).
  - **Mobile (`< 768px`):** Fixed `MobileBottomNav` (`frontend/src/components/Navigation/MobileBottomNav.jsx`) + accessible `More` bottom sheet, driven by `ownerNavConfig.js` and keyboard-visibility hook `useMobileViewport.js`.

---

## 3. Existing Shop Owner Routes and Screens

| Route | Component | File Path | Status |
| :--- | :--- | :--- | :--- |
| `/dashboard` | `Dashboard` | `frontend/src/pages/Dashboard/Dashboard.jsx` | Complete (with Today's Sales + chart + low stock + recent invoices) |
| `/sales/new` | `InvoiceForm` | `frontend/src/pages/Sales/InvoiceForm.jsx` | Complete (POS checkout) |
| `/sales/:id` | `InvoiceForm` (`isEditMode`) | `frontend/src/pages/Sales/InvoiceForm.jsx` | Complete (View, Print, Return modal, Cancel modal) |
| `/sales` | `InvoiceList` | `frontend/src/pages/Sales/InvoiceList.jsx` | Complete (Invoices + Returns tabs) |
| `/products` | `ProductList` | `frontend/src/pages/Products/ProductList.jsx` | Complete |
| `/products/new` | `ProductForm` | `frontend/src/pages/Products/ProductForm.jsx` | Complete (Zobaze-style simple form) |
| `/products/:id` | `ProductForm` | `frontend/src/pages/Products/ProductForm.jsx` | Complete (Edit mode) |
| `/inventory` | `InventoryPage` | `frontend/src/pages/Inventory/InventoryPage.jsx` | Complete (Balances + Stock Ledger + Adjust modal) |
| `/customers` | `CustomerList` | `frontend/src/pages/Customers/CustomerList.jsx` | Complete (CRUD + Purchase History modal + CSV export) |
| `/reports` | `Reports` | `frontend/src/pages/Reports/Reports.jsx` | Complete (Sales, Inventory, Profit tabs + CSV exports) |
| `/staff` | `StaffManagement` | `frontend/src/pages/Staff/StaffManagement.jsx` | Complete (Role matrix + Staff table + Add modal) |
| `/settings` | `Settings` + `CategoryManagement` | `frontend/src/pages/Settings/Settings.jsx`, `CategoryManagement.jsx` | Complete (Profile, Optional GST, Categories, Security & Linked Auth) |
| `/help` | `HelpAndData` | `frontend/src/pages/Help/HelpAndData.jsx` | Complete (Plan usage/features + JSON Export + Support form & list) |
| `/login`, `/register`, `/forgot-password`, `/reset-password`, `/onboarding/shop-setup` | Auth & Onboarding Pages | `frontend/src/pages/Login/Login.jsx`, `frontend/src/pages/Auth/*` | Complete entry points for Shop Owners |

---

## 4. Screen-by-Screen UI Audit

### 4.1 Layout, Topbar & Navigation (`Layout.jsx`, `Sidebar.jsx`, `Layout.css`, `MobileBottomNav.jsx`)
- **Layout & Visual Design:** Obsidian sidebar (`#0a0d12`) with gold accents (`#f5a623`) establishes a strong brand anchor. Topbar has `.kn-role-pill` styled in blue (`#e0f2fe` / `#0369a1`) instead of charcoal/gold, and `.kn-notif-popover` lacks click-outside dismissal (closes only via bell button or `Escape`) and lacks a dedicated "View all notifications" link.
- **UX & Functional:** `Sidebar.jsx` and `ownerNavConfig.js` cleanly gate links by `hasPermission(...)`. However, `ProtectedRoute` in `App.jsx` only checks authentication, not route-level permission—if a Cashier navigates manually to `/staff` or `/reports` (profit), the page mounts and fires an API call before showing an inline error banner.

### 4.2 Dashboard (`Dashboard.jsx`, `Dashboard.css`)
- **Layout & Visual Design:** Displays 5 KPI cards (`Today's Sales` in gold, `Net Sales Revenue` in green `.bg-green`, `Customers`, `Completed Invoices`, `Active Products`), a Recharts `BarChart` (`#0ea5e9` blue bars), Low Stock Alerts, and Recent Invoices.
- **UX:** Clicking `New POS Bill` uses `.btn-primary` (blue). Empty state for Low Stock is clean, while loading state is plain text (`Loading Kanakku dashboard...`) instead of structured skeleton cards. No quick-action strip for common owner tasks (Add Item, Stock In, View Reports) and chart date range only supports `7 / 14 / 30` days (no `Today` / `This Month` filter).

### 4.3 POS / New Sale (`InvoiceForm.jsx`, `Sales.css`, `InvoicePrint.jsx`)
- *See Section 6 (POS / Billing Special Audit) for detailed breakdown.*

### 4.4 Products List (`ProductList.jsx`, `Products.css`)
- **Layout & UX:** Clean header with gold `Add Item` CTA, search bar (name/SKU/barcode), and category dropdown. Table shows thumbnail/initials, SKU, variant badge, selling price, GST %, stock badge, and edit/delete icons.
- **Issues:** Uses `badge-success` (green) for in-stock badges, uses browser-native `window.confirm()` for delete confirmation, has no bulk actions or low-stock quick filter, and offers no direct "Manage Categories" shortcut from the Products page (categories live under `Settings -> Categories` or a quick `+` inside `ProductForm`).

### 4.5 Product Add / Edit (`ProductForm.jsx`, `Products.css`)
- **Layout & UX:** Clean Zobaze-style single-column card with Item Name, Category (+ quick Add Category modal), `QuantityStepper` (`− 0 +`), Selling Price, optional Image upload, and sticky mobile Save bar.
- **Issues:**
  - When editing a legacy product that has `has_variants === true` (`formData.has_variants`), the stock stepper is disabled with a hint `"Stock is managed across N variants"`, yet there is **no UI on `ProductForm.jsx` to view, add, or edit those variants**—legacy variant management is unreachable from the UI.
  - No inline validation error highlights per field (only a single top alert banner).

### 4.6 Product Categories (`CategoryManagement.jsx`)
- **Layout & UX:** Embedded inside `Settings -> Categories` tab. Supports inline add, inline rename, and delete.
- **Issues:** Uses `window.confirm()` for delete, does not display item counts per category, and sits buried inside Settings instead of also being linked from `Products`.

### 4.7 Inventory & Stock Ledger (`InventoryPage.jsx`)
- **Layout & UX:** Two tabs (`Stock Balances` and `Stock Ledger`) plus `Adjust` modal.
- **Issues:**
  - `InventoryPage.jsx` uses `.search-wrapper` and `.search-icon` (defined in `Products.css`, not imported by `InventoryPage.jsx`), risking unstyled search inputs if bundle order changes.
  - `Adjust` modal uses raw `<input type="number">` for `quantity_delta` instead of a stepper or quick `+1/+5/+10` chips, lacks `Escape` key dismissal, and uses `.text-green-600` for positive stock deltas.
  - `Stock Ledger` tab has no date-range, movement-type, or search filter.

### 4.8 Customers (`CustomerList.jsx`, `Customers.css`)
- **Layout & UX:** Header with `Export CSV` + `Add Customer`, search bar, customer table, Add/Edit modal, and Purchase History modal.
- **Issues:**
  - `Customers.css` defines `.font-bold { font-weight: 500; }` and `.text-center { padding: 2rem; }`, colliding globally with `kanakku.css` utilities.
  - `CustomerList.jsx` renders `.search-bar` on its own `.table-actions` row and mixes `.modal-overlay` / `.kn-modal-backdrop` patterns across CSS files.
  - Uses `window.confirm()` for delete; Purchase History modal has no quick "Create Bill for Customer" action.

### 4.9 Invoices / Sales History & Returns (`InvoiceList.jsx`, `InvoiceForm.jsx`)
- **Layout & UX:** Two tabs (`Invoices` and `Returns & Credit Notes`), status filter, search by invoice/customer/phone, and `Open` link to `/sales/:id`.
- **Issues:**
  - No date-range filter on `InvoiceList.jsx` (only status + text search).
  - Returns cannot be initiated directly from `InvoiceList.jsx` without opening an invoice first, and the `Process Return` modal in `InvoiceForm.jsx` uses `<input type="number">` instead of `QuantityStepper` and does not show live estimated refund total before submitting.

### 4.10 Staff Management (`StaffManagement.jsx`)
- **Layout & UX:** Role Permission Matrix cards (`OWNER`, `MANAGER`, `CASHIER`) above the team table and `Add Staff Member` modal.
- **Issues:**
  - `Initial Password *` inside `Add Staff Member` modal has `type="password"` with no show/hide toggle and no explicit validation helper when left blank vs filled (`minLength={8}`).
  - Deactivating a staff member happens immediately on click without a confirmation modal.

### 4.11 Reports & Analytics (`Reports.jsx`, `Reports.css`)
- **Layout & UX:** `Sales Report`, `Inventory Valuation`, and `Profit & Margin` tabs, date pickers, `Export CSV`, Recharts `BarChart` / `LineChart`, and breakdown tables (`By Payment Method`, `Top Selling Products`, `Product Valuation`, `Invoice Margins`).
- **Issues:**
  - No quick date presets (`Today`, `Yesterday`, `This Week`, `This Month`)—users must manually pick `startDate` and `endDate`.
  - Uses green accents (`bg-green`, `#10b981` profit line, `text-green-600` profit numbers) and blue `#0ea5e9` bars instead of KANAKKU charcoal/gold styling.
  - `By Payment Method` and `Top Selling Products` tables inside `Reports.jsx` (lines 138, 166) are **not wrapped in `.table-responsive`**, risking tight column compression on 375px phones.

### 4.12 Shop Settings (`Settings.jsx`, `Settings.css`)
- **Layout & UX:** 4 tabs (`Shop Profile & Receipt`, `Optional GST`, `Categories`, `Security & Linked Auth`) in a `240px + 1fr` desktop grid collapsing to a 2x2 tab bar on `< 768px`.
- **Issues:**
  - Very long profile form with no sticky Save bar at the bottom on mobile/desktop.
  - `Change Password` form has 3 password inputs with no show/hide toggle.
  - Uses green icons (`#10b981`) in `Verified Account Identities` and `.btn-primary` (blue) for Save buttons.

### 4.13 Subscription / Plan Management & Help (`HelpAndData.jsx`)
- **Layout & UX:** Displays current plan usage (`Active Products`, `Active Staff`, `Invoices This Month`), feature pills, full JSON export button, support request form, and ticket list.
- **Issues:**
  - Plan management and Help/Support are combined into a single `/help` screen without a dedicated plan comparison or upgrade/renewal workflow.
  - Uses `.kn-pill--success` (green) for enabled features.

### 4.14 Notifications (`Layout.jsx`)
- **Layout & UX:** Header bell popover showing unread badge, `Mark all read`, and notification cards.
- **Issues:** Popover only renders recent notifications with fixed `max-h-48`; there is no full notifications view, filter (unread/stock/security), or click-outside backdrop to close on desktop/mobile.

---

## 5. Responsive Design Audit

*Evaluation based on source CSS/JSX inspection across breakpoints (`375px`, `390px`, `768px`, `1024px`, `1366px`, `1440px`). Note: Automated Chrome DevTools live rendering was blocked in the prior verification run due to remote debugging timeout, so live pixel inspection remains pending.*

| Breakpoint | Evaluated Behavior & Code-Level Findings |
| :--- | :--- |
| **Mobile (`375px`, `390px`)** | - `MobileBottomNav` (`< 768px`) provides role-aware bottom tabs (`Home`, `Products`, `New Sale`, `Customers`, `More` for Owner/Manager; `Home`, `New Sale`, `Sales`, `More` for Cashier) and hides cleanly when `body.kn-keyboard-open` triggers.<br>- `.kn-modal` anchors as a bottom sheet (`< 640px`).<br>- **Issues found:** `Reports.jsx` inner tables (`By Payment Method`, `Top Selling Products`) lack `.table-responsive`; `Customers.css` `.search-bar` and `Reports.jsx` `.date-filter` wrap tightly; `InvoiceForm.jsx` puts Customer fields above Bill Summary when stacked vertically, pushing payment selection below the fold; `QuantityStepper` `sm` buttons (`32px`) are smaller than 44px touch targets. |
| **Tablet (`768px`, `1024px`)** | - `768px` uses topbar `.menu-btn` + collapsible `.sidebar` drawer; `1024px` switches to persistent `260px` desktop sidebar.<br>- **Issues found:** At `1024px` (`260px` sidebar leaves `764px` content width), `InvoiceForm.jsx` `.invoice-grid` (`1fr 380px` at `>= 1024px`) leaves only `~320px` for the entire product search + cart table, causing horizontal table scrolling inside POS on 1024px laptops/tablets! Also `Settings.css` (`240px 1fr`) leaves narrow form columns at `1024px`. |
| **Desktop (`1366px`, `1440px`)** | - `.page-container` maxes cleanly at `1600px`; grids (`2fr 1fr` on Dashboard, `1fr 380px` on POS) align well.<br>- **Issues found:** Dense forms (`Settings`, `StaffManagement`) lack visual section grouping/cards and consistent gold primary CTAs. |

---

## 6. POS / Billing Special Audit (`InvoiceForm.jsx`, `Sales.css`, `InvoicePrint.jsx`)

1. **Product & Barcode Search:** Single search box supports Enter-to-add on exact SKU/barcode match (`handleBarcodeKeyDown`), plus horizontal category filter chips. However, there is **no autofocus/shortcut** (`F2` / `/` / dedicated scan toggle) for USB barcode scanners, and search results render inside `.product-search-dropdown` directly above the cart table rather than a clean visual product catalog grid/split pane—making multi-item touch selection slower than Zobaze's tap-to-add flow.
2. **Product Selection & Variants:** Standard products show an inline `QuantityStepper` (`− 0 +`) in the dropdown; variant products (`has_variants`) open a clean `Select Size / Colour` modal (`variantPickerProduct`). **Gap:** The `sm` stepper buttons (`32×32px`) are too small for fast counter tapping on tablets/phones, and out-of-stock variants are disabled without an inline "Check Stock" cue.
3. **Cart Management & Discounts:** Line items show name, variant label, SKU, unit price, `QuantityStepper`, optional GST %, line total, and trash icon. Discount is a raw `<input type="number">` with no quick `%` vs `₹` toggle.
4. **Payment Methods & Checkout:** `payment_method` supports `CASH`, `UPI`, `CARD`, and `SPLIT`, **but selecting `SPLIT` provides no UI to enter split amounts** (e.g., ₹500 Cash + ₹300 UPI). There is also no cash tendered / balance-return calculator for fast cash counters.
5. **Post-Checkout & Printing (`InvoicePrint.jsx`):** Submitting (`handleSubmit`) uses idempotency headers properly, then **navigates away** to `/sales/${res.data.id}`. To print and start the next bill, the cashier must wait for reload, click `Print Receipt`, and click `Back` → `New POS Bill`. A post-checkout success modal with **Print Receipt**, **WhatsApp/Share**, and **New Bill** (1-click reset) would dramatically speed up counter billing. Also `InvoicePrint.jsx` renders into a hidden `div` (`display: none`) for `react-to-print` with A4 / 80mm / 58mm thermal support, which is solid, though no on-screen thermal preview exists before printing.

---

## 7. Reusable Components Audit

| UI Element | Current State | Standardization Opportunity |
| :--- | :--- | :--- |
| **Buttons** | Global `.btn`, `.btn-primary` (blue), `.btn-gold`, `.btn-secondary`, `.btn-danger` in `App.css`. | Unify primary CTA to **Gold** (or Charcoal + Gold) and create a `<Button loading variant size>` component to prevent duplicate spinner/disabled markup. |
| **Inputs & Password Controls** | Plain `<input>` + `.kn-input-wrap` icon wrapper. **Zero password show/hide eye toggles** in `Login.jsx`, `Register.jsx`, `ResetPassword.jsx`, `Settings.jsx`, `StaffManagement.jsx`. | Create shared `<FormField>`, `<SearchInput>`, and `<PasswordInput>` (with accessible Eye/EyeOff toggle). |
| **Modals & Confirmations** | `.kn-modal-backdrop` / `.kn-modal` in `kanakku.css`, `.modal-overlay` in `Customers.css`, plus `window.confirm()` in `ProductList`, `CustomerList`, `CategoryManagement`. | Extract shared `<Modal>` (with `Escape` close, focus trap, bottom-sheet mobile styling) and `<ConfirmDialog>` replacing all `window.confirm()` calls. |
| **Tables, Loading & Empty States** | Raw `<table className="data-table">` per page, plain text `"Loading..."` strings, plain `"No ... found"` rows. | Create `<DataTable>`, `<SkeletonLoader>` / `<Spinner>`, and `<EmptyState icon title description action />`. |
| **Alerts & Toasts** | `.kn-alert` inline banners + manual `setTimeout` toast state duplicated in `InventoryPage` and `StaffManagement`. | Extract global `<ToastProvider>` / `useToast()` + consistent inline `<Alert>`. |
| **Quantity Controls** | `QuantityStepper.jsx` (`− 0 +`) is well-built and accessible. | Increase `sm` button touch targets (`>= 38–40px` on mobile) and reuse in `InvoiceForm` Return Modal and `InventoryPage` Adjust Modal. |

---

## 8. Kanakku Design Consistency Audit

- **Primary Action Color Conflict:** `App.css` `.btn-primary` is `#0ea5e9 → #2563eb` (cyan/blue), while `ProductList` ("Add Item") and `InvoiceList` ("New POS Bill") use `.btn-gold` (`#f5a623 → #d97706`), and `Dashboard` ("New POS Bill") + `InvoiceForm` desktop checkout use `.btn-primary` (blue). Standardizing primary CTAs on **Charcoal (`#0a0d12`) / Gold (`#f5a623`)** will unify the entire portal.
- **Residual Green Brand Usage:** Green appears in non-status/brand places (`Dashboard.css` `.bg-green` on Net Sales Revenue, `Reports.jsx` `.bg-green` on Gross Sales & Potential Sales Value and `#10b981` profit chart, `ProductList.jsx` `badge-success`, `Settings.jsx` `#10b981` identity shield, `HelpAndData.jsx` `.kn-pill--success` feature chips). Reserve semantic green strictly for success alerts/badges if needed, and shift metrics/charts/brand highlights to **Gold (`#f5a623`) & Charcoal (`#1e293b`)**.
- **CSS Collision Hazard:** `Customers.css` overrides `.font-bold` (`font-weight: 500`) and `.text-center` (`padding: 2rem`) globally, causing subtle typography/alignment regressions depending on import order.

---

## 9. Missing or Incomplete Screens

1. **Product Variant Management UI:** `ProductForm.jsx` disables stock editing when `has_variants` is true, and there is no Shop Owner UI page/modal to add, edit, or archive size/colour variants (`ProductVariant` CRUD exists on backend, not exposed in Shop Owner UI).
2. **Split Payment & Cash Change UI in POS:** `SPLIT` payment option exists in `InvoiceForm.jsx`, but no split-tender breakdown inputs or cash change calculation UI exists.
3. **Standalone Notifications Center:** Only a compact `max-h-48` topbar popover exists; no full notification log screen or filter.
4. **Dedicated Plan & Billing Page:** Plan quota/features live inside `HelpAndData.jsx` (`/help`) as read-only info; no dedicated plan comparison / upgrade request screen exists.
5. **Printable Barcode / Price Tag Generator:** Products have barcode fields, but no Shop Owner screen exists to print barcode stickers/tags.

---

## 10. Prioritized Improvement Backlog

### P0 – Critical Usability or Layout Problems
1. **`Customers.css` Global Utility Override (`Customers.css` vs `kanakku.css`):** `.font-bold` (`500`) and `.text-center` (`padding: 2rem`) pollute global utility classes. **Fix:** Scope customer CSS classes (e.g., `.kn-cust-*`) and remove global utility overrides.
2. **POS Layout Breakpoint at `1024px` (`InvoiceForm.jsx`, `Sales.css`):** `1fr 380px` beside a `260px` sidebar squeezes the POS cart table to ~320px. **Fix:** Shift `.invoice-grid` two-column threshold to `>= 1200px` (or compact `320px` summary column at `1024px–1199px`).
3. **Orphaned Product Variant Editing (`ProductForm.jsx`):** Products with variants cannot have variants created/edited/restocked from the UI. **Fix:** Add a Variant Manager section/drawer in `ProductForm.jsx` when `has_variants` is enabled or toggled on.
4. **Unwrapped Tables in `Reports.jsx`:** `By Payment Method` and `Top Selling Products` tables lack `.table-responsive` wrappers. **Fix:** Wrap both tables in `.table-responsive`.
5. **Cross-File CSS Dependency (`InventoryPage.jsx`):** Uses `.search-wrapper` from `Products.css` without importing it. **Fix:** Move `.kn-search-wrap` into `kanakku.css` and use across all list pages.

### P1 – Important UX Improvements
6. **Post-Checkout Quick Receipt & New Bill Flow (`InvoiceForm.jsx`):** Navigating away to `/sales/:id` slows repeat counter billing. **Fix:** Show an inline/modal "Invoice Issued" summary with **Print Receipt**, **WhatsApp/Share**, and **New Bill** actions.
7. **POS Fast Catalog Grid & Keyboard Shortcuts (`InvoiceForm.jsx`):** Dropdown list above cart is cramped; no `F2`/barcode autofocus or split/cash-change helper. **Fix:** Split POS into fast tap-to-add catalog + sticky cart, add barcode focus shortcut and cash-tendered/change calculator.
8. **Password Show/Hide Toggles (`Login.jsx`, `Register.jsx`, `ResetPassword.jsx`, `Settings.jsx`, `StaffManagement.jsx`):** Zero password visibility toggles exist. **Fix:** Introduce reusable `<PasswordInput>` across all auth & staff password fields.
9. **Replace `window.confirm()` with Accessible `<ConfirmDialog>` (`ProductList.jsx`, `CustomerList.jsx`, `CategoryManagement.jsx`, `StaffManagement.jsx`):** Native browser confirms break visual consistency and mobile UX.
10. **Route-Level Permission Guard (`App.jsx`):** `ProtectedRoute` doesn't block unauthorized routes before mount. **Fix:** Add `requiredPermission` support on `ProtectedRoute` with clean 403/redirect UI.
11. **Reports Quick Date Presets (`Reports.jsx`) & Invoice Date Filter (`InvoiceList.jsx`):** Add `Today / 7D / 30D / This Month` pills to Reports and date filtering to Invoices.
12. **Click-Outside Dismissal & Larger Stepper Targets (`Layout.jsx`, `QuantityStepper.css`):** Close notification popover on outside click; enlarge `QuantityStepper` `sm` buttons to `>= 38px` on touch screens.

### P2 – Visual Consistency and Polish
13. **Unify Brand Tokens to Charcoal & Gold (`App.css`, `kanakku.css`, `Dashboard.css`, `Reports.css`):** Shift `.btn-primary` and chart/KPI highlights from cyan-blue/green to KANAKKU charcoal (`#0a0d12`) + gold (`#f5a623`), keeping semantic colors strictly for statuses.
14. **Standardize Reusable UI Kit (`frontend/src/components/ui/`):** Shared `<Button>`, `<Modal>`, `<EmptyState>`, `<LoadingSkeleton>`, `<ToastProvider>`, `<SearchInput>`.
15. **Live Refund Preview & Stepper in Returns (`InvoiceForm.jsx`, `InventoryPage.jsx`):** Use `QuantityStepper` in Return modal with live refund preview, and `+1/+5/+10` chips in Stock Adjust modal.
16. **Settings Sticky Save Bar (`Settings.jsx`) & Categories Shortcut (`ProductList.jsx`):** Make Settings Save button easily reachable and link `Manage Categories` from Products.

### P3 – Optional Enhancements
17. **Dedicated Notifications History View & Filter** (unread, low-stock, security).
18. **Dedicated Subscription & Plan Comparison Screen** separated from Help/Support.
19. **Printable Barcode Sticker / Price Tag Generator** for retail inventory.
20. **Customer Quick-Bill Action** inside `CustomerList` Purchase History modal.

---

## 11. Recommended Implementation Sequence

1. **Phase 2A — CSS & Design Token Foundation:** Fix `Customers.css` collisions, move shared search/table primitives to `kanakku.css`, align brand tokens (Charcoal + Gold, remove non-status green/blue primary drift), and wrap unwrapped `Reports.jsx` tables.
2. **Phase 2B — Reusable UI Component Kit:** Build `<PasswordInput>`, `<Modal>`, `<ConfirmDialog>`, `<EmptyState>`, `<LoadingSkeleton>`, `<ToastProvider>`, and upgrade `QuantityStepper` touch targets.
3. **Phase 2C — POS / Billing Modernization:** Upgrade `InvoiceForm.jsx` layout at `1024px–1440px` & mobile, add post-checkout Print/New-Bill modal, cash change calculator, and keyboard/barcode focus shortcuts.
4. **Phase 2D — Products, Inventory & Forms:** Expose Variant CRUD in `ProductForm.jsx`, add Category shortcut in `ProductList.jsx`, upgrade `InventoryPage` filters & Adjust modal, and add route-level permission guards.
5. **Phase 2E — Reports, Settings, Staff & Polish:** Add Reports date presets, InvoiceList date filter, Settings sticky Save bar, and full multi-viewport live Chrome DevTools verification.

---

## 12. Risks and Dependencies

- **CSS Cascade Sensitivity:** Because the project uses global class names without CSS Modules, refactoring `.btn-primary`, `.font-bold`, or `.modal-overlay` must be verified across **every** route (including Landing and Super Admin if any styles overlap).
- **Backend API Contracts:** All UI improvements must preserve existing API payloads, `Idempotency-Key` checkout handling, server-side RBAC, and `ProductForm` Zobaze-simple validation rules. Variant CRUD UI should reuse existing `/api/products/<id>/variants/` endpoints.
- **Browser Verification Dependency:** Live pixel & interaction verification across `375px`, `390px`, `768px`, `1024px`, `1366px`, and `1440px` requires Chrome remote debugging enabled (`chrome://inspect/#remote-debugging`) before Phase 2 sign-off.
