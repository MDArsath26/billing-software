# KANAKKU – Invoice Payment & Receipt Preview
## STEP 3: Frontend Analysis and Implementation Plan

**Project:** KANAKKU Billing & Inventory SaaS  
**Branch:** `arshad`  
**Status:** STEP 3 Planning Only (Awaiting Approval Before Implementation)  
**Backend Prerequisite:** STEP 2 Backend Invoice Payment Architecture (Audited & Approved)

---

## 1. Existing Frontend Architecture & Flow

### 1.1 Current POS / Invoice Form (`frontend/src/pages/Sales/InvoiceForm.jsx`)
- **Dual-mode component:** `InvoiceForm` handles both new POS checkout (`/sales/new`) and Invoice Detail / Actions (`/sales/:id`), controlled by `isEditMode = Boolean(id)`.
- **Current checkout flow (`!isEditMode`):**
  1. Cashier selects products/variants, quantities, customer details, GST options, and discount.
  2. Cashier picks a `payment_method` from a `<select>` (`CASH`, `UPI`, `CARD`, `SPLIT`), though **no `split_payments` breakdown inputs or `amount_received` input currently exist**.
  3. Clicking the desktop submit button (`<button type="submit">`) or the mobile sticky bar submit button (`<button type="submit" form="kn-pos-checkout-form">`) invokes `handleSubmit` directly.
  4. `handleSubmit` generates/reuses an idempotency key (`idempotencyKeyRef`), posts directly to `POST /api/invoices/`, and immediately calls `navigate(\`/sales/\${res.data.id}\`)` — bypassing payment collection, cash change calculation, and receipt preview.
- **Current printing flow (`InvoiceForm.jsx` & `InvoicePrint.jsx`):**
  - `useReactToPrint` is wired via `componentRef` to a hidden `<div style={{ display: "none" }}><InvoicePrint ref={componentRef} invoice={formData} settings={storeSettings} /></div>`.
  - `InvoicePrint` supports `A4`, `THERMAL_80MM`, and `THERMAL_58MM` paper formats driven by `storeSettings.invoice_paper_size` (or equivalent store settings).
- **Current detail view (`isEditMode`):**
  - Displays invoice items, customer info, totals, lifecycle status (`COMPLETED`, `PARTIALLY_RETURNED`, `RETURNED`, `CANCELLED`), and existing modals for **Process Return** (`POST /api/invoices/<id>/returns/`) and **Cancel Invoice** (`POST /api/invoices/<id>/cancel/`).
  - Does not display `payment_status`, `total_received`, `balance_due`, `payments` history, or a **Receive Additional Payment** action.

### 1.2 Shared UI & API Infrastructure
- **API Client (`frontend/src/services/api.js`):** Axios instance configured with `API_BASE_URL`, JWT auth interceptors, and `X-Store-ID` multi-store header injection, plus named helper exports.
- **Shared Stage 1 UI Components (`frontend/src/components/ui/`):**
  - `Modal` (`isOpen`, `onClose`, `title`, `size="sm"|"md"|"lg"`, `footer`)
  - `Button` (`primary` Charcoal `#0a0d12` / `#1e293b`, `gold` `#f5a623`, `secondary`, `danger`, `loading`)
  - `StatusBadge`
  - `useToast()`
  - `EmptyState`, `LoadingSkeleton`
- **Sales List (`frontend/src/pages/Sales/InvoiceList.jsx`):** Lists invoices and returns; will continue to function without breaking changes and can optionally surface `payment_status` badges cleanly.

---

## 2. Exact Files to Modify / Create

### New Files to Create
1. `frontend/src/components/Sales/ReceivePaymentModal.jsx` — Reusable payment collection modal for both **initial POS checkout** and **subsequent invoice payment collection**.
2. `frontend/src/components/Sales/ReceiptPreviewModal.jsx` — On-screen receipt preview modal wrapping `InvoicePrint` with format-preserving print and `New Sale` / `View Invoice` actions.
3. `frontend/src/components/Sales/PaymentHistoryCard.jsx` — Clean payment summary & immutable payment ledger list for `InvoiceForm` in `isEditMode` (`/sales/:id`), including `Receive Additional Payment` trigger and per-payment `View Receipt` action.
4. `frontend/src/pages/Sales/__tests__/InvoicePaymentFlow.test.jsx` (or Vitest/RTL test suite matching repo test runner setup) — Frontend unit/component tests for payment modal validation, split payments, receipt preview, and subsequent payment flows.

### Existing Files to Modify
1. `frontend/src/services/api.js` — Add named helper functions for `getInvoicePayments(invoiceId)` (`GET /api/invoices/${invoiceId}/payments/`) and `collectInvoicePayment(invoiceId, payload, config)` (`POST /api/invoices/${invoiceId}/payments/`).
2. `frontend/src/pages/Sales/InvoiceForm.jsx`:
   - Intercept POS checkout submit (`!isEditMode`) to validate cart items and open `ReceivePaymentModal` instead of immediately posting `POST /api/invoices/`.
   - Confirming payment in `ReceivePaymentModal` submits `POST /api/invoices/` with `amount_received`, `payment_method`, `split_payments` (when `SPLIT`), `payment_notes`, and `Idempotency-Key`.
   - On `201 Created`, open `ReceiptPreviewModal` instead of immediately navigating away; keep cart intact on API error so cashier never loses work.
   - In `isEditMode` (`/sales/:id`), render `PaymentHistoryCard`, separate `status` (lifecycle) from `payment_status`, handle legacy invoices safely, wire `Receive Additional Payment` to `ReceivePaymentModal` (`POST /api/invoices/:id/payments/`), and allow viewing/printing receipts for individual payment records.
   - Update Return / Cancel display to reflect `returned_item_value`, `balance_adjustment_amount`, and `actual_refund_amount` where shown.
3. `frontend/src/pages/Sales/InvoicePrint.jsx` — Preserve all existing `A4`, `THERMAL_80MM`, and `THERMAL_58MM` layouts/CSS; add optional payment receipt metadata block (Payment Receipt No., Amount Tendered / Cash Received, Change Amount, Balance Due, Payment Method, Original Invoice Reference) when payment tracking is present or a specific `payment` record is previewed.
4. `frontend/src/pages/Sales/InvoicePrint.css` — Minimal additive styling for the payment summary/receipt rows only, preserving all thermal widths (`58mm`, `80mm`) and `A4` page rules.
5. `frontend/src/pages/Sales/Sales.css` — Styling for `ReceivePaymentModal` split-payment grid, quick-cash/full-amount buttons, live balance/change summary, `ReceiptPreviewModal` preview stage, and `PaymentHistoryCard` following KANAKKU Charcoal + Gold tokens.
6. `frontend/src/pages/Sales/InvoiceList.jsx` — Optionally display `payment_status` alongside invoice status if `payment_tracking_initialized` is true (backward-compatible with legacy invoices).

---

## 3. Proposed Component Structure

```text
InvoiceForm (/sales/new & /sales/:id)
├── POS Checkout Mode (!isEditMode)
│   ├── Cart & Totals + Desktop/Mobile Sticky "Invoice / Collect Payment" Submit
│   ├── ReceivePaymentModal (mode="initial")
│   │   ├── Invoice Total (read-only)
│   │   ├── Payment Method Selector (CASH | UPI | CARD | SPLIT)
│   │   ├── Split Breakdown Inputs (CASH, UPI, CARD) [when SPLIT]
│   │   ├── Amount Received Input + Quick Fill ("Exact Amount", "₹0 / Credit")
│   │   ├── Payment Notes (optional)
│   │   └── Live Summary: Applied Amount, Balance Due, Cash Change
│   └── ReceiptPreviewModal
│       ├── Preview Stage -> <InvoicePrint invoice={createdInvoice} payment={selectedPayment} settings={storeSettings} />
│       └── Footer Actions: "Print Receipt" (react-to-print), "New Sale", "View Invoice Detail"
│
└── Invoice Detail Mode (isEditMode)
    ├── Lifecycle Status Badge + Payment Status Badge (strictly separated)
    ├── PaymentHistoryCard
    │   ├── Summary: Invoice Total, Total Received, Refunded, Balance Adjusted, Balance Due
    │   ├── "Receive Additional Payment" Button (when balance_due > 0 && status !== 'CANCELLED')
    │   └── Payment Ledger Table/Cards (Receipt No, Date, Method, Tendered, Applied, Change, View Receipt)
    ├── ReceivePaymentModal (mode="subsequent")
    └── ReceiptPreviewModal (for original invoice or specific subsequent payment receipt)
```

---

## 4. API Integration Details & Actual Field Mappings

All contracts below match the approved STEP 2 backend (`backend/sales/serializers.py`, `backend/sales/views.py`, `backend/sales/services.py`):

### 4.1 `POST /api/invoices/` (Initial Invoice + Optional Payment)
- **Request Payload:**
  - Existing fields: `is_gst_enabled`, `tax_inclusive`, `gst_type`, `customer_id`, `customer_name`, `customer_phone`, `customer_address`, `discount_amount`, `items` (`[{ product_id, variant_id, qty }]`)
  - Payment fields:
    - `payment_method`: `"CASH" | "UPI" | "CARD" | "SPLIT"`
    - `split_payments`: `{ CASH: string|number, UPI: string|number, CARD: string|number }` (required/sent when `payment_method === "SPLIT"`)
    - `amount_received`: Decimal/string `>= 0` (sent explicitly from `ReceivePaymentModal`; if omitted by legacy callers, backend defaults to full `total`)
    - `payment_notes`: optional string
  - Header: `Idempotency-Key: <uuid>`
- **Response (`201 Created`):** `_serialize_invoice(inv)`
  - Core: `id`, `invoice_no`, `status` (`COMPLETED | PARTIALLY_RETURNED | RETURNED | CANCELLED`)
  - Payment Summary:
    - `payment_tracking_initialized` (`boolean`)
    - `payment_status` (`UNPAID | PARTIAL | PAID | PARTIALLY_REFUNDED | REFUNDED`)
    - `total`, `total_received`, `gross_received`, `total_refunded`, `total_balance_adjusted`, `total_returned_value`, `net_collected`, `net_bill_payable`, `balance_due`, `refundable_balance`, `last_change_amount`, `latest_receipt_no`
  - History: `payments`: `[{ id, receipt_no, invoice_id, invoice_no, payment_method, split_payments, amount_tendered, applied_amount, change_amount, notes, collected_by, created_at }]`

### 4.2 `GET /api/invoices/<id>/payments/`
- **Response (`200 OK`):**
  - `{ invoice_id, invoice_no, payment_status, total_received, gross_received, total_refunded, total_balance_adjusted, total_returned_value, net_collected, net_bill_payable, balance_due, refundable_balance, payments }`

### 4.3 `POST /api/invoices/<id>/payments/` (Subsequent Payment Collection)
- **Request Payload:**
  - `amount_received`: Decimal/string `> 0`
  - `payment_method`: `"CASH" | "UPI" | "CARD" | "SPLIT"`
  - `split_payments`: `{ CASH, UPI, CARD }` (when `SPLIT`)
  - `notes`: optional string
  - Header: `Idempotency-Key: <uuid>`
- **Response (`201 Created`):**
  - `{ invoice: <serialized_invoice>, payment: <serialized_payment> }`

### 4.4 `POST /api/invoices/<id>/returns/`
- **Response (`credit_note`):** includes `returned_item_value`, `balance_adjustment_amount`, `actual_refund_amount`, `total_refund`.

### 4.5 Legacy Invoice Handling
- If `!invoice.payment_tracking_initialized && (!invoice.payments || invoice.payments.length === 0)`:
  - Do not display misleading `UNPAID` or `₹0.00` collected warnings.
  - Display a neutral `"Legacy Invoice"` / `"Pre-tracking"` indicator or treat as settled per legacy behavior, and hide `Receive Additional Payment` unless `payment_tracking_initialized === true` and `balance_due > 0`.

---

## 5. POS Payment Modal Design & Validation Rules

### 5.1 Modal UX (`ReceivePaymentModal`)
- Built on shared `<Modal size="md">` and `<Button>` components using KANAKKU Charcoal + Gold styling.
- **Displays:**
  - Reference amount due: `Invoice Total` (initial) or `Outstanding Balance Due` (subsequent).
  - Payment Method pills/buttons: `Cash`, `UPI`, `Card`, `Split`.
  - **Amount Received** numeric input (`inputMode="decimal"`), plus quick helper chips:
    - `"Full Amount"` (fills exact amount due)
    - `"Unpaid (₹0)"` (initial checkout only, sets `0.00` for credit/pay-later)
  - **Split Payment Section** (visible when `SPLIT` selected):
    - Separate inputs for `CASH`, `UPI`, `CARD`.
    - Auto-computes `Amount Received = CASH + UPI + CARD` (or validates exact match if manual entry is shown; simpler & less error-prone to derive `amount_received` from the sum of split legs in `SPLIT` mode while showing the sum clearly).
  - **Live Calculation Summary Panel:**
    - `Amount Due`: `₹X.XX`
    - `Amount Tendered`: `₹Y.YY`
    - `Applied to Invoice`: `₹min(Y, X)` (or exact for non-cash)
    - `Balance Due After Payment`: `₹max(0, X - Y)`
    - `Cash Change`: `₹max(0, Y - X)` (highlighted in Gold when `CASH` overpayment occurs, or `SPLIT` cash leg overpayment if permitted—note validation rule below).
  - **Optional Payment Notes** input.

### 5.2 Client-Side Validation Rules (Mirroring Backend STEP 2 Rules)
1. **Non-negative / Positive amount:**
   - Initial checkout: `amount_received >= 0` (must be a valid finite decimal with max 2 decimal places).
   - Subsequent payment: `amount_received > 0` (cannot collect `₹0` on an additional payment).
2. **Overpayment rules:**
   - `UPI` or `CARD`: **Reject** `amount_received > amountDue` with clear inline error: `"UPI/Card payments cannot exceed the balance due."`
   - `CASH`: Allow `amount_received > amountDue`; calculate `change = amount_received - amountDue`.
   - `SPLIT`: Validate non-negative split legs, at least one leg `> 0`, sum of `CASH + UPI + CARD` equals `amount_received`, and `UPI + CARD` portion alone does not exceed `amountDue` (non-cash overpayment rejected; excess must only come from `CASH` if backend permits, or if backend rejects any `SPLIT` overpayment above `balance_due`, mirror backend's exact rule in `serializers.py`—verify during implementation so client & server never disagree).
3. **Invoice state guard (subsequent):**
   - Block submission if `invoice.status === "CANCELLED"` or `balance_due <= 0`.

---

## 6. Receipt Preview & Print Compatibility Strategy

- **Reuse `InvoicePrint.jsx` directly:** Do not duplicate receipt markup or alter `A4`, `THERMAL_80MM`, or `THERMAL_58MM` print dimensions/styles.
- **Additive payment metadata in `InvoicePrint.jsx`:**
  - Accept optional `payment` prop (`selectedPayment || invoice.payments?.[invoice.payments.length - 1]`).
  - When `invoice.payment_tracking_initialized` or `payment` is present, render a compact payment block inside the existing receipt totals section:
    - `Payment Receipt No`: `payment?.receipt_no || invoice.latest_receipt_no`
    - `Payment Method`: `payment?.payment_method || invoice.payment_method`
    - `Amount Received / Tendered`: `payment?.amount_tendered` (or `invoice.total_received`)
    - `Change Given`: shown if `change_amount > 0`
    - `Balance Due`: shown if `invoice.balance_due > 0`
    - `Original Invoice Ref`: `invoice.invoice_no`
- **`ReceiptPreviewModal` behavior:**
  - Opens automatically after successful `POST /api/invoices/` (initial checkout) or on-demand from `PaymentHistoryCard` (`View Receipt`).
  - Displays the rendered `<InvoicePrint ref={previewPrintRef} ... />` inside a scrollable preview frame sized cleanly for `A4`, `80mm`, or `58mm`.
  - **Actions:**
    - **Print Receipt:** Calls `useReactToPrint` targeting `previewPrintRef` (never auto-prints on open).
    - **New Sale** (on initial checkout): Resets POS form state, clears cart, generates a fresh `idempotencyKeyRef`, closes modal, and stays on `/sales/new` ready for the next customer.
    - **View Invoice Detail** (on initial checkout): Navigates to `/sales/${createdInvoice.id}`.
    - **Close** (on detail view): Closes modal without leaving `/sales/:id`.

---

## 7. Subsequent Payment Workflow

1. User opens `/sales/:id` (`InvoiceForm` in `isEditMode`).
2. `fetchInvoiceDetail` loads `GET /api/invoices/<id>/` (which includes `payments` and all payment summary fields) and/or refreshes via `GET /api/invoices/<id>/payments/`.
3. `PaymentHistoryCard` displays:
   - `Payment Status` badge (`PAID`, `PARTIAL`, `UNPAID`, `PARTIALLY_REFUNDED`, `REFUNDED`) — visually distinct from `Invoice.status` (`COMPLETED`, `PARTIALLY_RETURNED`, `RETURNED`, `CANCELLED`).
   - Financial breakdown: `Invoice Total`, `Total Received`, `Total Refunded` (if `> 0`), `Balance Adjusted` (if `> 0`), `Balance Due`.
   - Chronological list of immutable `InvoicePayment` entries (`receipt_no`, `created_at`, `payment_method`, `amount_tendered`, `applied_amount`, `change_amount`, `notes`, and a `Receipt` button).
4. If `invoice.payment_tracking_initialized && Number(invoice.balance_due) > 0 && invoice.status !== "CANCELLED"`, show **Receive Additional Payment** button (Gold accent).
5. Clicking **Receive Additional Payment** opens `ReceivePaymentModal` (`mode="subsequent"`, `amountDue={invoice.balance_due}`).
6. On confirm, `POST /api/invoices/<id>/payments/` runs with a stable `Idempotency-Key`.
7. On `201 Created`:
   - Update local `formData` / invoice state immediately with `res.data.invoice`.
   - Show success toast (`"Payment recorded: <receipt_no>"`).
   - Close `ReceivePaymentModal` and open `ReceiptPreviewModal` for `res.data.payment` (with `res.data.invoice` summary) so cashier can optionally print the new payment receipt.
   - Never creates a duplicate invoice.

---

## 8. Loading, Error & Idempotency Handling

- **Double-submit prevention:**
  - Maintain `isSubmittingPayment` state in `ReceivePaymentModal` and disable Confirm/Cancel buttons while in flight (`Button loading={isSubmitting}`).
  - Guard submit handler with an immediate ref lock (`submittingRef.current`) to block rapid double-clicks or Enter-key repeats before React state flushes.
- **Idempotency key lifecycle:**
  - **Initial checkout:** Generate a UUID `idempotencyKeyRef.current` when the cart is ready / modal opens. Reuse the **same** key if the request fails due to network timeout/5xx and the user retries the **same** payment payload. Regenerate the key if the user cancels the modal and changes cart items or payment inputs, or after a successful `201 Created` when starting `New Sale`.
  - **Subsequent payment:** Generate a UUID when `ReceivePaymentModal` opens for that collection attempt; reuse on retry for the same payload; regenerate on input edit or modal reopen.
- **Error recovery:**
  - On `409 Conflict` (idempotency mismatch or active payment lock contention): Display clear inline alert + toast asking user to refresh/retry without clearing the POS cart or losing entered inputs.
  - On `400 Bad Request` (e.g., overpayment, invalid split, insufficient stock): Surface backend validation message inline inside `ReceivePaymentModal` (or return to cart if stock error) without clearing the cart.
  - On `403 Forbidden`: Inform user they lack permission (`CASHIER` vs `MANAGER`/`OWNER` checks).

---

## 9. Responsive & Accessibility Plan

- **Responsive Breakpoints (`375px`, `390px`, `768px`, `1024px`, `1366px`, `1440px`):**
  - **Mobile (`< 640px`):**
    - `ReceivePaymentModal` uses Stage 1 `Modal` bottom-sheet/full-width responsive behavior, large `44px+` touch targets for payment method pills and quick-amount buttons, `inputMode="decimal"` for numeric keypad, and sticky modal footer buttons (`Cancel` / `Confirm Payment`).
    - Both desktop submit button and `.kn-pos-sticky-bar` submit button on `/sales/new` trigger the exact same `handleSubmit` -> `ReceivePaymentModal` flow.
    - `PaymentHistoryCard` stacks payment entries cleanly as mobile cards below `640px` (no horizontal page overflow).
  - **Tablet & Desktop (`>= 768px`):**
    - Centered `Modal` (`md` for payment, `lg` for receipt preview) with 2-column summary/split layout.
- **Accessibility:**
  - `aria-modal="true"`, focus trap / initial focus on `Amount Received` input when `ReceivePaymentModal` opens, `Escape` key closes modal when not submitting.
  - Explicit `<label htmlFor>` on all inputs, `aria-live="polite"` on live balance due / change readout and validation errors.
  - High-contrast Charcoal (`#0a0d12`, `#1e293b`) + Gold (`#f5a623`) tokens; **no green brand styling**.

---

## 10. Test Plan (Exact Scenarios)

1. **Full Payment (POS):** Cart total ₹1,000, `CASH` ₹1,000 -> modal shows Balance ₹0, Change ₹0 -> confirms -> `POST /api/invoices/` returns `PAID` -> `ReceiptPreviewModal` opens -> `New Sale` resets cart.
2. **Partial Payment (POS):** Cart total ₹2,500, `CASH` ₹1,500 -> modal shows Balance Due ₹1,000 -> confirms -> invoice `PARTIAL`, `balance_due: "1000.00"` -> receipt shows Paid ₹1,500 and Balance Due ₹1,000.
3. **Zero / Unpaid Payment (POS):** Cart total ₹1,200, `₹0` -> confirms -> `amount_received: "0.00"` sent -> invoice `UNPAID`, `balance_due: "1200.00"`, no `InvoicePayment` record created.
4. **Cash Overpayment & Change:** Total ₹450, `CASH` tendered ₹500 -> shows Change ₹50 -> receipt displays Tendered ₹500 and Change ₹50.
5. **UPI / Card Overpayment Rejection:** Total ₹500, `UPI` or `CARD` ₹600 -> inline validation blocks submission before API call.
6. **Split Payment:** `SPLIT` selected -> `CASH` ₹500 + `UPI` ₹500 = ₹1,000 -> sends `split_payments` object accurately -> rejected if sum `<= 0` or invalid.
7. **Subsequent Payment Collection:** Open `/sales/:id` with `balance_due: "1000.00"` -> click `Receive Additional Payment` -> pay ₹1,000 -> `POST /api/invoices/:id/payments/` -> `balance_due` becomes `0.00`, `payment_status` becomes `PAID`, ledger shows 2 distinct receipts, no duplicate invoice.
8. **Double-Submit & Error Recovery:** Rapid double-click on Confirm sends only 1 API request; simulated `500`/`400` keeps POS cart intact and displays error.
9. **Receipt Preview & Print:** `Get Receipt` / `View Receipt` opens preview without auto-printing; `Print Receipt` triggers `react-to-print`; `A4`, `80mm`, `58mm` layouts remain intact.
10. **Legacy Invoice Compatibility:** Invoice with `payment_tracking_initialized: false` renders safely without crashing or showing false `UNPAID` warnings.
11. **Return / Cancel Accounting Display:** Partially returned/cancelled invoice displays separated lifecycle `status` and `payment_status`, `total_refunded`, and `total_balance_adjusted` accurately.
12. **Responsive & Keyboard Checks:** Verify `375px`, `390px`, `768px`, `1024px`, `1366px` layouts (no horizontal overflow), `Escape` close, and `npm run lint` + `npm run build` pass.

---

## 11. Ordered Implementation Stages & Estimated Effort

| Stage | Scope | Est. Effort |
|---|---|---|
| **3.1** | Add payment API helpers in `api.js` + create `ReceivePaymentModal.jsx` & CSS | 2.5 hrs |
| **3.2** | Update `InvoicePrint.jsx` & `InvoicePrint.css` + create `ReceiptPreviewModal.jsx` | 2.0 hrs |
| **3.3** | Integrate `ReceivePaymentModal` & `ReceiptPreviewModal` into POS checkout in `InvoiceForm.jsx` | 2.0 hrs |
| **3.4** | Create `PaymentHistoryCard.jsx` & integrate subsequent payments + legacy handling in `InvoiceForm.jsx` (`/sales/:id`) and `InvoiceList.jsx` | 2.5 hrs |
| **3.5** | Frontend tests, responsive verification (`375px`–`1440px`), `npm run lint` & `npm run build` | 2.0 hrs |

---

## 12. Risks & Dependencies

1. **SPLIT Overpayment Alignment:** Ensure `ReceivePaymentModal` client validation for `SPLIT` overpayment matches `backend/sales/serializers.py` (`InvoiceCreateSerializer` / `InvoicePaymentCreateSerializer`) exactly so valid cash-excess splits are not blocked or unexpected 400s occur.
2. **Legacy Invoices Without `payment_tracking_initialized`:** Older invoices in MongoDB will have `payment_tracking_initialized: false`; UI must gate payment badges and `Receive Additional Payment` on `payment_tracking_initialized === true`.
3. **Browser Print Focus / Modal Portal:** `react-to-print` requires the target `ref` element to remain mounted in the DOM during print dialog execution; `ReceiptPreviewModal` must keep `InvoicePrint` mounted until print completes.
4. **Existing Uncommitted Changes:** Branch `arshad` currently holds uncommitted STEP 2 backend files and earlier local changes; STEP 3 implementation must touch only the planned frontend files without disturbing backend or unrelated work.
