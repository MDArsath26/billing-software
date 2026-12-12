# KANAKKU – Phase 3 Stage 3 Independent Code Review Report

**Review Type:** Strict Read-Only Independent Code Review  
**Repository:** `MDArsath26/billing-software`  
**Branch:** `arshad` (Baseline `28e056c`)  
**Review Date:** 2026-12-13  
**Verdict:** **APPROVED WITH MINOR ISSUES**

---

## 1. Safety & Scope Verification

- Verified branch `arshad` and `git status --short`.
- Zero source files or backend files were modified during this review.
- Confirmed **Suppliers & Purchase Management** pages do not exist in `frontend/src/pages/` or `frontend/src/App.jsx`; no fake screens or mock metrics were added.

---

## 2. Screen-by-Screen & Functional Audit

### A. Dashboard (`Dashboard.jsx`, `Dashboard.css`) — **PASS**
- `Today's Sales` (`stats.today_sales`, `stats.today_invoices`), `Net Sales Revenue`, `Customers`, `Completed Invoices`, and `Active Products` continue to consume `/api/reports/dashboard/?days=${days}` and `getStoreEntitlements()`.
- `LoadingSkeleton` (5 cards + 5-row table), `error` alert banner, `<EmptyState>`, `<StatusBadge>`, and permission-gated Quick Actions (`invoices.create`, `products.write`, `inventory.read`, `reports.sales`) are properly wired.
- Green `.bg-green` and blue `#0ea5e9` chart bars were replaced with Charcoal (`.bg-charcoal`) and Gold (`#f5a623`).

### B. Products & Product Variants (`ProductList.jsx`, `ProductForm.jsx`) — **PASS WITH MINOR ISSUES**
- **ProductList:** `<ConfirmDialog>` replaces `window.confirm()`, `<SearchInput>` replaces `.search-wrapper`, green `badge-success` is replaced with `<StatusBadge>`, and **Low Stock Only** + **Manage Categories** (`/settings`) are added cleanly.
- **Product Variant API Audit (`ProductForm.jsx` ↔ `backend/products/views.py`):**
  - `GET /api/products/${id}/variants/` matches `ProductVariantListCreateAPIView.get` (`views.py:485`).
  - `POST /api/products/${id}/variants/` matches `ProductVariantListCreateAPIView.post` (`views.py:498`), sending `{ size, colour, sku, selling_price, stock_qty }`.
  - `PATCH /api/products/variants/${editingVariant.id}/` matches `ProductVariantDetailAPIView.patch` (`views.py:612`), routing stock deltas through `atomic_adjust_stock` (`views.py:579`).
  - `DELETE /api/products/variants/${deleteVariantTarget.id}/` matches `ProductVariantDetailAPIView.delete` (`views.py:615`). Backend checks `Invoice` and `InvoiceReturn` history (`views.py:623–638`) and rejects hard deletion with `400 VARIANT_IN_USE` unless `?archive=true`, protecting historical invoices and stock records.
  - Tenant isolation is enforced server-side via `TenantScopedDocument` and `CanManageProducts` (`views.py:483, 538`).
  - *(Minor P2/P3 notes below on synchronous double-submit ref guard and 1-click archive fallback.)*

### C. Customers (`CustomerList.jsx`, `Customers.css`) — **PASS WITH MINOR ISSUES**
- `<SearchInput>`, `<Modal>`, `<ConfirmDialog>`, `<EmptyState>`, `<LoadingSkeleton>`, `useToast()`, and Gold focus rings in `Customers.css` are cleanly integrated with zero global CSS overrides.
- Purchase History modal preserves `invoice_count`, `total_spend`, and invoice links.
- *(Minor P2 note: `New POS Bill` links to `/sales/new` without passing `historyData.customer` pre-selection state; deferred until Stage 4 POS integration.)*

### D. Inventory (`InventoryPage.jsx`) — **PASS**
- Stock adjustment submits solely through `POST /api/products/inventory/adjust/` with `{ product_id, variant_id, movement_type, quantity_delta, reason }`.
- Quick chips (`+1`, `+5`, `+10`, `-1`) update `quantity_delta` in the `<Modal>` without bypassing backend atomic ledger calculations.
- Stock Ledger tab adds client-side search and movement-type filtering (`ALL`, `PURCHASE`, `SALE`, `RETURN`, `ADJUSTMENT`, `CORRECTION`).
- Green `.kn-pill--success` and `.text-green-600` are eliminated.

### E. Reports (`Reports.jsx`, `Reports.css`) — **PASS WITH MINOR ISSUES**
- Tab navigation, `/api/reports/sales/`, `/api/reports/inventory/`, `/api/reports/profit/`, and CSV exports (`/export/`) preserve all backend contracts and calculations.
- Charts and cards use Charcoal (`#0f172a`) + Gold (`#f5a623`), `.table-responsive` wraps both Sales tables, and `.kn-reports-two-col` stacks below `768px`.
- *(Minor P2 note: `applyDatePreset` uses `toISOString().split("T")[0]` which converts local midnight to UTC, causing a 1-day shift in positive-offset timezones such as IST before 05:30 AM.)*

### F. Invoice List & Details (`InvoiceList.jsx`, `InvoiceForm.jsx`) — **PASS WITH MINOR ISSUES**
- **InvoiceForm.jsx Diff Verification:** Confirmed via `git diff frontend/src/pages/Sales/InvoiceForm.jsx` that **only 1 line changed** (`kn-pill--success` → `kn-pill--neutral` on `formData.status` at line `716`). POS checkout, `ReceivePaymentModal`, `ReceiptPreviewModal`, `PaymentHistoryCard`, `InvoicePrint`, GST, returns, and cancellations are **100% untouched**.
- **InvoiceList:** `<SearchInput>`, `<StatusBadge>`, `<LoadingSkeleton>`, `<EmptyState>`, and `payment_status` badges work cleanly.
- *(Minor P2 note: `matchesDateRange` at `InvoiceList.jsx:47` uses `toISOString().split("T")[0]` UTC date rather than local date.)*

---

## 3. Findings Classified by Priority

### P0 – Blocking / Serious Regression
- *None.*

### P1 – Important Functional / Security Issue
- *None.*

### P2 – Minor Usability / Functional Edge Cases
1. **UTC vs Local Date Shift in Date Presets & Filtering**
   - **Files & Lines:** `frontend/src/pages/Reports/Reports.jsx:95` (`applyDatePreset`) and `frontend/src/pages/Sales/InvoiceList.jsx:47` (`matchesDateRange`).
   - **Exact Issue:** `d.toISOString().split("T")[0]` converts local `Date` objects to UTC. In `UTC+5:30` (IST), `new Date(now.getFullYear(), now.getMonth(), 1)` (local midnight) becomes `previous-month-last-dayT18:30:00Z`, shifting `"This Month"` start date back by 1 day, and timestamps between `00:00–05:29` IST match the previous UTC date.
   - **Impact:** `"This Month"` preset in Reports and date-range filtering in `InvoiceList` can be off by 1 day in non-UTC timezones.
   - **Recommended Fix:** Format dates using local year/month/day components (`getFullYear()`, `getMonth() + 1`, `getDate()`).

2. **`New POS Bill` in Customer Purchase History Does Not Pre-Select Customer**
   - **File & Line:** `frontend/src/pages/Customers/CustomerList.jsx:318`.
   - **Exact Issue:** `<Link to="/sales/new">` opens POS without passing `state: { customer: historyData.customer }`.
   - **Impact:** Cashier must re-search the customer on `/sales/new` after clicking `New POS Bill`.
   - **Recommended Fix:** Pass `state={{ customer: historyData.customer }}` on the `<Link>` and read `location.state?.customer` in `InvoiceForm.jsx` during Stage 4 (POS Modernization).

3. **Variant Save Lacks Synchronous Ref Guard**
   - **File & Line:** `frontend/src/pages/Products/ProductForm.jsx:272-304` (`handleSaveVariant`).
   - **Exact Issue:** Relies on React `variantSaving` state (`disabled`/`loading` on `Button`) without a synchronous `useRef` guard against rapid Enter-key repeats before React re-renders.
   - **Impact:** Low risk of duplicate submission on rapid Enter keypresses; backend unique SKU constraint still blocks duplicate SKUs.
   - **Recommended Fix:** Add a `variantSubmittingRef` synchronous guard in `handleSaveVariant`.

### P3 – Optional Improvements
1. **1-Click Archive Fallback on `VARIANT_IN_USE` (`ProductForm.jsx:306-318`):** When `DELETE /api/products/variants/:id/` returns `400 VARIANT_IN_USE`, offer a confirmation prompt to call `DELETE /api/products/variants/:id/?archive=true`.

---

## 4. Build Failure Investigation & Test Results

### First vs. Second Build Investigation
- In Stage 3, the first `eslint . && vite build` run failed during `eslint .` with `react-hooks/set-state-in-effect` at `Dashboard.jsx:63` (synchronous `setError("")` inside `useEffect`), which prevented `vite build` from running via `&&`. It was **not** a transient failure. Moving `setError("")` into the `.then()` callback and `<select onChange>` resolved the lint error, after which both ESLint and Vite build passed cleanly.

### Fresh Verification Results (Re-run in This Audit)
- `node --test frontend/src/components/Sales/paymentUtils.test.js frontend/src/components/Sales/salesComponents.test.js`: **12/12 passed** (`0` failed, `0` skipped).
- `cd frontend && ./node_modules/.bin/eslint .`: **Passed** (`0` errors, `0` warnings).
- `cd frontend && ./node_modules/.bin/vite build`: **Passed** (`2493` modules transformed cleanly).

---

## 5. Responsive Verification Limitations
- Breakpoints (`375px`, `390px`, `768px`, `1024px`, `1366px`, `1440px`), `.table-responsive`, `.kn-reports-two-col`, `.grid-2`, and Stage 1 `<Modal>` bottom-sheet styles were verified by **code inspection only**. Live browser visual/interactive testing was not performed in this environment.

---

## 6. Git Status
- **Branch:** `arshad` (HEAD `28e056c`)
- **Modified:** `CustomerList.jsx`, `Customers.css`, `Dashboard.css`, `Dashboard.jsx`, `InventoryPage.jsx`, `ProductForm.jsx`, `ProductList.jsx`, `Reports.css`, `Reports.jsx`, `InvoiceForm.jsx`, `InvoiceList.jsx`
- **Untracked:** `dev_docs/implementation/PHASE_3_STAGE_3_IMPLEMENTATION_REPORT.md`, `dev_docs/implementation/PHASE_3_STAGE_3_REVIEW_REPORT.md`

---

## 7. Final Verdict
**APPROVED WITH MINOR ISSUES** — Stage 3 is functionally sound, permission-safe, regression-free on POS/payments/printing, and ready to proceed (fix the P2 local-date formatting in `Reports.jsx` / `InvoiceList.jsx` and `variantSubmittingRef` before or alongside Stage 3 commit, and wire `New POS Bill` customer pre-fill in Stage 4).

---

## 8. Post-Review P2 Fixes Applied (2026-12-13)

All three P2 findings have been resolved:

1. **Local Date / UTC Timezone Shift (`frontend/src/utils/dateUtils.js`, `frontend/src/pages/Reports/Reports.jsx`, `frontend/src/pages/Sales/InvoiceList.jsx`):**
   - Added `formatLocalYyyyMmDd` helper using local `getFullYear()`, `getMonth() + 1`, and `getDate()` to prevent UTC midnight day shifts in positive-offset timezones.
   - Updated initial date range and `applyDatePreset` (`today`, `7d`, `30d`, `month`) in `Reports.jsx` and `matchesDateRange` in `InvoiceList.jsx`.
2. **New POS Bill Customer Context (`frontend/src/pages/Customers/CustomerList.jsx`, `frontend/src/pages/Sales/InvoiceForm.jsx`):**
   - Passed `state={{ customer: historyData.customer }}` on `New POS Bill` link in `CustomerList.jsx`.
   - Added `useLocation` pre-fill effect in `InvoiceForm.jsx` (`!isEditMode`) to populate `customer_id`, `customer_name`, `customer_phone`, and `customer_address` without modifying checkout or payment logic.
3. **Product Variant Duplicate Submission Guard (`frontend/src/pages/Products/ProductForm.jsx`):**
   - Added synchronous `variantSubmittingRef` guard in `handleSaveVariant` (reset in `finally` and on modal open) to block rapid Enter-key or double-click submissions while preserving retries after errors.

### Re-Verification Results
- `node --test frontend/src/utils/dateUtils.test.js frontend/src/components/Sales/paymentUtils.test.js frontend/src/components/Sales/salesComponents.test.js`: **13/13 passed** (`0` failed, `0` skipped).
- `cd frontend && ./node_modules/.bin/eslint .`: **Passed** (`0` errors, `0` warnings).
- `cd frontend && ./node_modules/.bin/vite build`: **Passed** (`2494` modules transformed).

### Updated Final Verdict
**APPROVED**
