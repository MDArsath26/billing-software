# KANAKKU – Invoice Payment Collection & Receipt Preview Implementation Plan

**Document Status:** STEP 1 Plan — Revised After Review (Awaiting Final Approval Before STEP 2)  
**Repository:** `MDArsath26/billing-software`  
**Branch:** `arshad`  
**Baseline Commit:** `a577b03`  
**Date:** 2026-12-11  

---

## 1. Executive Summary & Target Workflow

Currently, clicking **Complete & Issue Invoice** (`Issue Invoice` on mobile) in `frontend/src/pages/Sales/InvoiceForm.jsx` immediately fires `POST /api/invoices/` and navigates directly to `/sales/:id`, without allowing the cashier to enter the amount received, calculate balance due or cash change, or preview a receipt before leaving POS.

This plan introduces a complete **Invoice Payment Collection & Receipt Preview** workflow while preserving all existing GST, invoice numbering, inventory atomicity, idempotency, return, cancellation, and print behaviors:

`POS (/sales/new)` → **Invoice** button → **Receive Payment Modal** (enter Amount Received, Payment Method / Split, see live Balance Due & Cash Change) → **Confirm Payment** → **Invoice Created + Initial `InvoicePayment` Recorded** → **On-Screen Receipt Preview Modal** (`InvoicePrint.jsx` with Print Receipt + New Sale + View Invoice Detail) → **Invoice Detail Page** (with Payment Status, Total Received, Balance Due, Payment History, and Receive Additional Payment).

---

## 2. Existing Architecture Findings

1. **Backend (`backend/sales/`):**
   - `models.py`: Defines `InvoiceSequence`, `InvoiceItem`, `Invoice`, `InvoiceReturnItem`, and `InvoiceReturn` (all tenant-scoped via `TenantScopedDocument`). No `InvoicePayment` model or payment balance tracking exists yet.
   - `serializers.py`: `InvoiceCreateSerializer` already accepts `payment_method` (`CASH`, `UPI`, `CARD`, `SPLIT`) and `split_payments` (`DictField`).
   - `services.py`: Provides `money(value)` (`Decimal` `ROUND_HALF_UP`), `compute_line_tax_and_totals(...)`, and `next_sequential_number(store_id, prefix=...)`.
   - `views.py`: Local and production deployments may run standalone MongoDB (without replica-set multi-document ACID transactions). Therefore, `sales/views.py` uses **atomic single-document conditional operations** + **reverse compensating rollbacks** (`_rollback_stock_changes`) + `config/idempotency.py` (`acquire_idempotency_lock`, `complete_idempotent_response`, `release_idempotency_lock`).
2. **Frontend (`frontend/src/pages/Sales/`):**
   - `InvoiceForm.jsx`: Handles both `/sales/new` (POS) and `/sales/:id` (Invoice Detail / Print / Return / Cancel).
   - `InvoicePrint.jsx` & `InvoicePrint.css`: Renders `A4`, `THERMAL_80MM`, and `THERMAL_58MM` receipts into a hidden container triggered by `react-to-print`.
   - `InvoiceList.jsx`: Displays Invoices and Returns tables.

---

## 3. Files Involved

### Backend
- `backend/sales/models.py` — Add `InvoicePayment` model + additive payment/accounting summary fields on `Invoice`.
- `backend/sales/serializers.py` — Extend `InvoiceCreateSerializer` with `amount_received` / `payment_notes`; add `InvoicePaymentCreateSerializer`.
- `backend/sales/views.py` — Update `InvoiceCreateAPIView`, `_serialize_invoice`, `InvoiceDetailAPIView`, `InvoiceReturnListCreateAPIView`, `InvoiceCancelAPIView`, and add `InvoicePaymentListCreateAPIView`.
- `backend/sales/urls.py` — Register `/api/invoices/<str:invoice_id>/payments/`.
- `backend/sales/tests_phase2.py` — Add comprehensive payment, concurrency, refund, cancellation, and RBAC tests.

### Frontend
- `frontend/src/pages/Sales/InvoiceForm.jsx` — Add Receive Payment Modal, post-checkout Receipt Preview Modal, and Invoice Detail payment summary + history + Receive Additional Payment modal.
- `frontend/src/pages/Sales/InvoicePrint.jsx` & `InvoicePrint.css` — Add payment receipt metadata (Cash/Amount Received, Change Amount, Balance Due, Payment Method, Payment Receipt #, Original Invoice Reference) while preserving A4/80mm/58mm formatting.
- `frontend/src/pages/Sales/InvoiceList.jsx` — Show `payment_status` badge alongside invoice lifecycle status.
- `frontend/src/pages/Sales/Sales.css` — Style Receive Payment modal summary, split rows, and Receipt Preview container cleanly in KANAKKU Charcoal + Gold tokens.

---

## 4. Payment Data Model

### 4.1 New `InvoicePayment` (`TenantScopedDocument`, collection `invoice_payments`)
- `receipt_no`: `StringField(required=True)` — sequential immutable receipt per store/FY via `next_sequential_number(store_id, prefix="RCP")` (e.g., `RCP-2026-0001`)
- `invoice_id`: `StringField(required=True)`
- `invoice_no`: `StringField(required=True)` — original invoice reference (e.g., `INV-2026-0001`)
- `payment_method`: `StringField(choices=("CASH", "UPI", "CARD", "SPLIT"), required=True)`
- `split_payments`: `DictField(default=dict)` — normalized `{ "CASH": "500.00", "UPI": "300.00" }`
- `amount_tendered`: `DecimalField(required=True, precision=2, min_value=0)` — amount handed over by customer
- `applied_amount`: `DecimalField(required=True, precision=2, min_value=0)` — amount applied toward invoice balance (`<= balance_due`)
- `change_amount`: `DecimalField(default=0, precision=2, min_value=0)` — `amount_tendered - applied_amount` for `CASH`
- `notes`: `StringField(default="", max_length=300)`
- `idempotency_key`: `StringField(null=True, default=None, max_length=128)` — optional deduplication key for crash-safe retries
- `collected_by`: `StringField(required=True)`
- `created_at`: `DateTimeField(default=datetime.utcnow)`
- **Indexes:** `("store_id", "receipt_no")` (unique), `("store_id", "invoice_id", "created_at")`, `{"fields": ["store_id", "invoice_id", "idempotency_key"], "unique": True, "sparse": True}`.
- **Immutability:** `InvoicePayment` records are append-only; `PUT`, `PATCH`, and `DELETE` are disallowed.

### 4.2 Additive Accounting Fields & Legacy Detection on `Invoice`
Keep `Invoice.status` (`COMPLETED`, `PARTIALLY_RETURNED`, `RETURNED`, `CANCELLED`) strictly separate from `Invoice.payment_status`:

- `PAYMENT_STATUS_CHOICES = ("UNPAID", "PARTIAL", "PAID", "PARTIALLY_REFUNDED", "REFUNDED")`
- `payment_tracking_initialized`: `BooleanField(default=False)` — explicit version/initialization flag (pre-feature MongoDB documents default to `False`; `InvoiceCreateAPIView` explicitly writes `True` on every new invoice)
- `payment_status`: `StringField(choices=PAYMENT_STATUS_CHOICES, default="UNPAID")`
- `total_received`: `DecimalField(default=0, precision=2, min_value=0)` — gross payments collected (`sum(InvoicePayment.applied_amount)`)
- `total_refunded`: `DecimalField(default=0, precision=2, min_value=0)` — cumulative actual cash/money refunded (`sum(InvoiceReturn.actual_refund_amount)`)
- `total_balance_adjusted`: `DecimalField(default=0, precision=2, min_value=0)` — cumulative return credit applied against unpaid `balance_due`
- `total_returned_value`: `DecimalField(default=0, precision=2, min_value=0)` — cumulative value of returned/cancelled items (`total_refunded + total_balance_adjusted`)
- `balance_due`: `DecimalField(default=0, precision=2, min_value=0)` — current outstanding balance owed by customer
- `last_change_amount`: `DecimalField(default=0, precision=2, min_value=0)`
- `payment_lock_token`: `StringField(default="", null=True)` — per-invoice concurrency serialization lock
- `payment_lock_expires_at`: `DateTimeField(null=True, default=None)`

**Safe Legacy Invoice Backward Compatibility:**
- Legacy detection relies strictly on `payment_tracking_initialized == False` (NEVER on `total_received == 0` or `len(payments) == 0`).
- Newly created `UNPAID` invoices explicitly persist `payment_tracking_initialized = True`, `total_received = 0`, `balance_due = total`, and `payment_status = "UNPAID"`, so they are **never** misclassified as legacy `PAID` invoices.
- Legacy pre-feature invoices (`not getattr(inv, "payment_tracking_initialized", False)` and zero `InvoicePayment` records) derive `gross_received = inv.total`, `net_collected = max(0, inv.total - legacy_refunds)`, `balance_due = 0`, and `payment_status = "PAID"` (or `"PARTIALLY_REFUNDED"` / `"REFUNDED"` if prior returns exist) without requiring destructive DB migrations.

### 4.3 Additive Fields on `InvoiceReturn`
- `returned_item_value`: `DecimalField(default=0, precision=2, min_value=0)` — gross retail/tax value of returned/cancelled items
- `balance_adjustment_amount`: `DecimalField(default=0, precision=2, min_value=0)` — portion credited against unpaid `balance_due`
- `total_refund` (`actual_refund_amount`): `DecimalField(default=0, precision=2, min_value=0)` — actual cash/money refunded to customer (`returned_item_value = balance_adjustment_amount + actual_refund_amount`)

---

## 5. Payment Status Definitions & Accounting Formulas

### 5.1 Separate Accounting Variables (All `Decimal` via `money(...)`)
1. `invoice_total` = original `Invoice.total` (immutable after creation)
2. `gross_received` (`Invoice.total_received`) = sum of `applied_amount` across all `InvoicePayment` records for the invoice
3. `total_refunded` (`Invoice.total_refunded`) = sum of actual cash/money `total_refund` across all `InvoiceReturn` records for the invoice
4. `net_collected` = `max(Decimal("0.00"), gross_received - total_refunded)` (money currently held by the shop)
5. `total_returned_value` (`Invoice.total_returned_value`) = cumulative retail/tax value of returned or cancelled items
6. `net_bill_payable` = `max(Decimal("0.00"), invoice_total - total_returned_value)` (effective bill amount after returns/cancellation)
7. `balance_due` (outstanding balance) = `max(Decimal("0.00"), net_bill_payable - net_collected)`

### 5.2 Exact Payment Status Calculation & Transitions
`payment_status` is derived deterministically from `(gross_received, total_refunded, net_collected, balance_due)`:
- **`UNPAID`**: `gross_received == 0` and `total_refunded == 0`
  *(Note: If an `UNPAID` invoice is cancelled, `status` → `CANCELLED`, `balance_due` → `0.00`, and `payment_status` remains `UNPAID` because no money was ever collected or refunded.)*
- **`PARTIAL`**: `gross_received > 0` and `total_refunded == 0` and `balance_due > 0`
- **`PAID`**: `gross_received > 0` and `total_refunded == 0` and `balance_due == 0`
- **`PARTIALLY_REFUNDED`**: `total_refunded > 0` and `net_collected > 0` (`total_refunded < gross_received`)
- **`REFUNDED`**: `total_refunded > 0` and `net_collected == 0` (`total_refunded == gross_received`)

### 5.3 Return & Actual Refund Separation (Three Independent Values)
Every return or cancellation tracks three distinct values (`Decimal`):
1. **`returned_item_value`**: Gross retail + tax value of the returned/cancelled items.
2. **`balance_adjustment_amount`**: Portion of `returned_item_value` that reduces the customer's unpaid `balance_due` (no cash leaves the register).
3. **`actual_refund_amount`** (`InvoiceReturn.total_refund`): Actual cash/UPI/card/store-credit refunded to the customer.

**Formulas & Effects:**
1. `balance_adjustment_amount = min(returned_item_value, current_balance_due)`
2. `actual_refund_amount = max(Decimal("0.00"), min(returned_item_value - balance_adjustment_amount, net_collected))`
3. `new_total_returned_value = min(invoice_total, total_returned_value + returned_item_value)`
4. `new_net_bill_payable = max(Decimal("0.00"), invoice_total - new_total_returned_value)`
5. `new_total_refunded = total_refunded + actual_refund_amount`
6. `new_net_collected = max(Decimal("0.00"), gross_received - new_total_refunded)`
7. `new_balance_due = max(Decimal("0.00"), new_net_bill_payable - new_net_collected)`
8. `refundable_balance` = `new_net_collected` (maximum cash still held by shop eligible for future refunds)
9. `payment_status` = derived from `(gross_received, new_total_refunded, new_net_collected, new_balance_due)` per Section 5.2.

**Worked Examples:**
- **Fully Paid (`₹2,500` paid, `₹600` return):** `returned_item_value = ₹600`, `balance_adjustment_amount = ₹0`, `actual_refund_amount = ₹600` → `net_bill_payable = ₹1,900`, `net_collected = ₹1,900`, `balance_due = ₹0`, `refundable_balance = ₹1,900`, `payment_status = PARTIALLY_REFUNDED`.
- **Partially Paid (`₹1,500` paid on `₹2,500`, `₹600` return):** `returned_item_value = ₹600`, `balance_adjustment_amount = ₹600`, `actual_refund_amount = ₹0` → `net_bill_payable = ₹1,900`, `net_collected = ₹1,500`, `balance_due = ₹400`, `refundable_balance = ₹1,500`, `payment_status = PARTIAL`.
- **Partially Paid Exceeding Balance (`₹1,500` paid on `₹2,500`, `₹1,200` return):** `returned_item_value = ₹1,200`, `balance_adjustment_amount = ₹1,000`, `actual_refund_amount = ₹200` → `net_bill_payable = ₹1,300`, `net_collected = ₹1,300`, `balance_due = ₹0`, `refundable_balance = ₹1,300`, `payment_status = PARTIALLY_REFUNDED`.
- **Unpaid (`₹0` paid on `₹2,500`, `₹600` return or `₹2,500` cancel):** `balance_adjustment_amount = ₹600` (or `₹2,500`), `actual_refund_amount = ₹0` → `net_collected = ₹0`, `balance_due = ₹1,900` (or `₹0`), `refundable_balance = ₹0`, `payment_status = UNPAID`.
- **Inventory:** Existing `atomic_adjust_stock` restoration behavior remains completely unchanged.

---

## 6. Atomic Payment Processing & Crash Recovery (Standalone MongoDB Safe)

We do **not** assume MongoDB replica-set multi-document ACID transactions are available.

### 6.1 Why Naive Snapshot `$set` Rollback Is Unsafe
If Payment Request A and Payment Request B run concurrently against the same invoice, and Request A rolls back a failed `InvoicePayment.save()` by `$set`ting `total_received` back to its pre-call snapshot, it would overwrite Request B's committed payment.

### 6.2 Safe Per-Invoice Lock Lease, Ownership Verification & Crash Reconciliation
1. **Idempotency Layer:** Both `POST /api/invoices/` (`scope="invoice_create"`) and `POST /api/invoices/<id>/payments/` (`scope="invoice_payment:{invoice_id}"`) acquire `acquire_idempotency_lock(...)` first, ensuring duplicate retries replay the original response and mismatched payloads return `409 Conflict`.
2. **Initial Checkout (`POST /api/invoices/`):**
   - Decrement stock atomically (`atomic_adjust_stock`), save `Invoice` (`payment_tracking_initialized=True`), then save initial `InvoicePayment` (if `amount_tendered > 0`).
   - If `InvoicePayment.save()` fails, delete the newly created `Invoice` (`Invoice._get_collection().delete_one({"_id": inv.id, "store_id": store_id})`) and execute `_rollback_stock_changes(...)`.
3. **Subsequent Payments (`POST /api/invoices/<id>/payments/`):**
   - **Step A (Acquire 30s Lock Lease):** Execute `Invoice._get_collection().find_one_and_update` matching `{"_id": oid, "store_id": store_id, "status": {"$ne": "CANCELLED"}, "$or": [{"payment_lock_token": {"$in": [None, ""]}}, {"payment_lock_expires_at": {"$lt": now}}]}`, setting `payment_lock_token = unique_token` and `payment_lock_expires_at = now + 30s`. If busy, return `409 Conflict`.
   - **Step B (Ledger Reconciliation on Entry):** Inside the lock (which also recovers cleanly after any expired lock / process crash), execute `_reconcile_invoice_payment_summary(inv)` directly from the append-only `InvoicePayment` and `InvoiceReturn` collections so any prior crash where `InvoicePayment` saved before `Invoice` updated is automatically healed before reading `balance_due`.
   - **Step C (Lease Renewal & Idempotent `InvoicePayment` Save):** Renew `payment_lock_expires_at = now + 30s` (conditional on `payment_lock_token == unique_token`) if needed. Check `InvoicePayment.objects(store_id=store_id, invoice_id=str(inv.id), idempotency_key=idempotency_key).first()` when `idempotency_key` is present (preventing duplicate `InvoicePayment` on retry after a crash). Save the new immutable `InvoicePayment` (`RCP-...`).
   - **Step D (Ownership-Verified Summary Update):** Update `Invoice` summary (`total_received`, `balance_due`, `last_change_amount`, `payment_status`) with filter `{"_id": oid, "store_id": store_id, "payment_lock_token": unique_token}`. If lock ownership was lost due to lease expiry, return `409` without mutating `Invoice`; if summary write fails transiently, the `InvoicePayment` ledger row remains intact and is reconciled automatically on the next read/retry (`_reconcile_invoice_payment_summary`) — **never** losing a collected payment or corrupting concurrent payments.
   - **Step E (Ownership-Verified Release):** In `finally`, release `payment_lock_token` **only** where `{"_id": oid, "store_id": store_id, "payment_lock_token": unique_token}` so a stalled worker can never release another worker's reclaimed lock.

---

## 7. Receipt Number & History Architecture (Section 4 Correction)

Every financial document maintains its own distinct, immutable identifier:
1. **Original Invoice Number (`Invoice.invoice_no`):** e.g., `INV-2026-0001` — identifies the sale/tax invoice itself (`InvoicePrint` header: `Invoice No` / `Original Invoice Ref`).
2. **Initial Payment Receipt Number (`InvoicePayment.receipt_no`):** e.g., `RCP-2026-0001` — created when an initial payment (`amount_tendered > 0`) is collected at checkout.
3. **Subsequent Payment Receipt Numbers (`InvoicePayment.receipt_no`):** e.g., `RCP-2026-0002`, `RCP-2026-0003` — each subsequent collection creates a new immutable `InvoicePayment` record with its own sequential `receipt_no` and references `invoice_id` + `invoice_no`.
4. **Refund / Credit Note References (`InvoiceReturn.return_no`):** e.g., `CN-2026-0001` — immutable return/cancellation reference linked to `invoice_id` + `invoice_no`.

Every `InvoicePayment` record permanently retains its own `receipt_no`, `payment_method`, `split_payments`, `amount_tendered`, `applied_amount`, `change_amount`, `collected_by`, and `created_at`.

---

## 8. API Specifications

1. **`POST /api/invoices/`** (Extended, backward-compatible)
   - Optional fields: `amount_received` (`Decimal >= 0`, defaults to `total` if omitted for backward compatibility with existing callers/tests), `payment_notes` (`str`).
   - Response (`201 Created`): Serialized `Invoice` including `payment_status`, `gross_received` (`total_received`), `total_refunded`, `net_collected`, `balance_due`, `last_change_amount`, `latest_receipt_no`, and `payments`.
2. **`GET /api/invoices/<invoice_id>/`**
   - Response (`200 OK`): Includes `returns`, `payments`, `payment_status`, `total_received` (`gross_received`), `total_refunded`, `net_collected`, `net_bill_payable`, `balance_due`, `refundable_balance`.
3. **`GET /api/invoices/<invoice_id>/payments/`**
   - Permissions: `IsAuthenticated`, `CanCreateInvoice` (tenant-scoped).
   - Returns `{ invoice_id, invoice_no, payment_status, total_received, total_refunded, net_collected, balance_due, payments }`.
4. **`POST /api/invoices/<invoice_id>/payments/`**
   - Permissions: `IsAuthenticated`, `CanCreateInvoice` (tenant-scoped).
   - Headers: `Idempotency-Key`.
   - Body: `{ amount_received, payment_method, split_payments?, notes? }`.
   - Response (`201 Created`): `{ invoice, payment }`.

---

## 9. Frontend Workflows (Steps 3–6)

- **Initial Payment Modal (Step 3):** Clicking **Invoice** on POS (`/sales/new`) validates cart items, then opens **Receive Payment Modal** (`Invoice Total`, `Payment Method` `CASH`/`UPI`/`CARD`/`SPLIT`, `Amount Received` pre-filled with total + quick chips `Exact`, `₹0 (Unpaid)`, `₹500`, `₹1000`, `₹2000`, Split breakdown inputs, live `Balance Due` and `Cash Change`). **Confirm Payment** submits `POST /api/invoices/` once.
- **Receipt Preview Modal (Step 5):** Immediately after `201 Created`, displays on-screen `<InvoicePrint />` (`A4`/`80mm`/`58mm`) showing Payment Receipt #, Original Invoice Reference, Payment Method, Cash/Amount Received, Change Amount, and Balance Due (when `> 0`), with **Print Receipt** (`react-to-print`, never auto-triggered), **New Sale** (resets POS & fresh `Idempotency-Key`), and **View Invoice Detail**.
- **Invoice Detail & Subsequent Collection (Steps 4 & 6):** On `/sales/:id`, preserves Invoice Lifecycle Status, Print Receipt, Process Return, Cancel Invoice, Customer & Product tables; adds **Payment Summary** (`Payment Status`, `Gross Received`, `Total Refunded`, `Net Collected`, `Outstanding Balance Due`), **Payment History** (`Receipt #`, `Date`, `Method`, `Tendered`, `Applied`, `Change`), and **Receive Additional Payment** button when `balance_due > 0 && status !== "CANCELLED"`.

---

## 10. Testing Strategy (Step 8)

1. **Backend (`backend/sales/tests_phase2.py` + `tests.py`):**
   - Full payment (`PAID`), partial payment (`PARTIAL`), zero payment (`UNPAID`), cash overpayment (`change_amount`), UPI/Card overpayment rejection, Split payment breakdown + mismatch rejection, multiple sequential payments (`2500 -> 1500 + 1000 -> PAID`, unique `RCP-` numbers), duplicate idempotent retry & key conflict (`409`), concurrent payment lock protection, partial return on paid/partial/unpaid invoices (`PARTIALLY_REFUNDED` / `REFUNDED` / `UNPAID` balance math), cancellation refund cap + stock restoration, cross-tenant isolation & RBAC.
2. **Frontend (`npm run lint`, `npm run build` + browser/UI checks):**
   - Receive Payment modal, Receipt Preview (`A4`/`80mm`/`58mm`), `Print Receipt`, `New Sale`, Invoice Detail payment history & subsequent collection, mobile responsiveness (`375px`/`390px`/`768px`/`1024px`).

---

## 11. Stage-Wise Implementation Checklist

- [ ] **Step 1:** Review & approve revised `04_INVOICE_PAYMENT_RECEIPT_IMPLEMENTATION_PLAN.md`
- [ ] **Step 2:** Backend `InvoicePayment` model, `Invoice` accounting fields, `/payments/` API, per-invoice atomic lock, and return/cancel refund accounting
- [ ] **Step 3:** Initial Payment Modal (`Receive Payment`) on `/sales/new`
- [ ] **Step 4:** Subsequent Payment Collection on `/sales/:id`
- [ ] **Step 5:** On-Screen Receipt Preview Modal & `InvoicePrint.jsx` payment fields
- [ ] **Step 6:** Invoice Detail payment summary & payment history table
- [ ] **Step 7:** Return & cancellation compatibility verification
- [ ] **Step 8:** Backend & frontend tests + full regression run
- [ ] **Step 9:** Implementation report + stop for commit/push approval
