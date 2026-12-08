# Shop Owner Implementation Plan

**Version:** 1.0 | **Date:** 11 November 2026  
**Estimate baseline:** 15 modules · 55 tasks · 66h 30m

## Scope
The Shop Owner portal is the daily operating workspace for owners and authorized staff. It must be tenant-scoped and permission-aware on every API request.

## OWN-M1 — Owner Onboarding & Shop Profile
- First-login setup for shop name, contact, address and preferences.
- Configure optional GST details and invoice identity.
- Validate owner membership and default store context.
**Acceptance:** owner completes setup and cannot edit another shop.

## OWN-M2 — Dashboard
- Sales totals, invoice counts, low-stock summary and recent activity.
- Date-range filtering and tenant-scoped aggregation.
- Respect role permissions for sensitive metrics.
**Acceptance:** dashboard reconciles with invoice and inventory records.

## OWN-M3 — Product Catalogue
- Product create/read/update/archive.
- Name, SKU/barcode, category, subcategory, purchase/selling price, tax rate and stock policy.
- Tenant-scoped SKU uniqueness and input validation.
**Acceptance:** duplicate SKU rejected only within the same tenant.

## OWN-M4 — Category & Subcategory
- Create, rename and archive categories/subcategories.
- Prevent unsafe deletion when products depend on a category.
- Scope all operations to current tenant.
**Acceptance:** no cross-shop category visibility or reference.

## OWN-M5 — Clothing Variants
- Model parent product and sellable variants.
- Support size and colour initially; allow future attributes.
- Each variant may have its own SKU/barcode, price and stock.
- Define how legacy non-variant products coexist during migration.
**Acceptance:** POS identifies the exact size/colour variant and updates its stock.

## OWN-M6 — Inventory & Stock Ledger
- Display stock by product/variant.
- Record opening stock, purchase/adjustment, sale, return and correction movements.
- Use atomic conditional decrement to prevent overselling.
- Record actor, reason, reference, quantity delta and timestamp.
**Acceptance:** concurrent checkout cannot produce negative stock; ledger reconciles to balance.

## OWN-M7 — POS Cart & Checkout
- Search by name/SKU/barcode.
- Add/remove items, quantity changes, discount and totals.
- Validate prices and stock server-side at checkout.
- Support payment method capture; split payments can be a later enhancement.
- Use idempotency key to prevent duplicate invoice on retry.
**Acceptance:** checkout creates one invoice and one set of stock movements.

## OWN-M8 — Invoicing
- Generate sequential per-shop financial-year invoice numbers.
- Preserve line item and tax snapshots.
- Invoice list/detail, print-friendly layout and authorized cancellation flow.
- Do not hard-delete completed financial invoices.
**Acceptance:** invoice number uniqueness per shop/FY and historical totals remain stable.

## OWN-M9 — Optional GST
- Shop-level GST enable/disable.
- When enabled, validate required shop GST configuration and calculate applicable tax.
- Support CGST/SGST or IGST based on configured place-of-supply rules.
- Clearly distinguish tax-inclusive and tax-exclusive pricing; default remains a product decision.
**Acceptance:** GST-off invoice has no GST charged; GST-on totals match tested examples.

## OWN-M10 — Customers
- Customer create/edit/search and purchase history.
- Tenant-scoped phone uniqueness policy.
- Minimize personal data and restrict exports.
**Acceptance:** customer records never cross tenant boundaries.

## OWN-M11 — Staff & Permissions
- Invite/manage staff and assign OWNER/MANAGER/CASHIER roles.
- Define permission matrix for products, stock, invoices, reports and settings.
- Deactivate access promptly when staff leave.
**Acceptance:** API denies actions outside role permissions.

## OWN-M12 — Reports & Exports
- Sales by day/month, payment method and product.
- Inventory valuation/low stock and movement reports.
- CSV/Excel export with tenant and role scoping.
- Profit reports require cost-price snapshot and restricted permission.
**Acceptance:** reports reconcile with source records and exports do not leak other shops.

## OWN-M13 — Shop Settings & Receipt
- Shop details, invoice footer, receipt format and preferences.
- Support browser print and future thermal printer integration.
- Keep GST configuration distinct from SaaS billing.
**Acceptance:** printed invoice reflects saved shop settings and historical invoice values.

## OWN-M14 — Returns, Cancellations & Adjustments
- Define return/cancellation/credit-note workflow.
- Restock only when policy and physical return status permit.
- Link every reversal to original invoice and stock movement.
- Avoid editing or deleting original financial records.
**Acceptance:** return totals and stock ledger reconcile with original sale.

## OWN-M15 — Help, Data Export & Account Requests
- Help content and support request capture.
- Authenticated shop data export request.
- Account cancellation/deletion request workflow consistent with retention policy.
- Display account/entitlement state without implying subscriptions are required at launch.
**Acceptance:** requests are traceable and data-retention rules are followed.

## Task estimate
55 tasks across OWN-M1–OWN-M15; baseline effort 66h 30m. Split each module into UI, API, schema/migration, permissions and automated-test tasks before execution.

## Key dependencies
Tenant foundation, RBAC and the public self-service registration/provisioning workflow precede real shop onboarding. All routine first-run steps should be automated or guided in-product; support/admin intervention is exception-only. Product variants precede variant-aware POS. Stock ledger and idempotent checkout precede pilot sales. GST and invoice numbering require explicit test cases before public launch.

## Completion Status (Updated 2026-12-06)
- **OWN-M1 Onboarding & Shop Setup:** Completed (`ShopSetupWizard`, slug availability check `/api/onboarding/check-slug/`, idempotent shop provisioning `/api/onboarding/shop/`, 14-day trial activation, store switcher).
- **OWN-M2–OWN-M5 Catalog, Categories & Variants:** Completed (`Category`/`SubCategory` dependency-safe rename/delete, `Product` search/archive, clothing `ProductVariant` size/colour matrix with variant SKU/barcode/price).
- **OWN-M6–OWN-M7 Atomic Inventory & Stock Ledger:** Completed (`StockMovement` append-only ledger, conditional MongoDB `find_one_and_update` decrement/restock, `InventoryPage` stock-in/damage/audit adjustments & low-stock alerts).
- **OWN-M8–OWN-M9 POS Billing, GST & Receipt Printing:** Completed (`InvoiceSequence` Indian FY numbering, `InvoiceForm` barcode scan + variant selector + idempotency key, optional GST off/inclusive/exclusive with CGST+SGST vs IGST, `InvoicePrint` for A4 / 80mm / 58mm thermal).
- **OWN-M10 Customers & CRM:** Completed (`CustomerList`, `/api/customers/<id>/history/` purchase history modal, role-restricted CSV export `/api/customers/export/`).
- **OWN-M11 Staff & Role Access:** Completed (`StaffManagement`, invite/activate/role-change/remove for `MANAGER`/`CASHIER` enforced server-side).
- **OWN-M12 Reports & Analytics:** Completed (dashboard KPIs excluding `CANCELLED`, sales breakdown, inventory valuation masking cost for `CASHIER`, historical `cost_price` snapshot profit report restricted to `OWNER`/`MANAGER`, CSV exports).
- **OWN-M13 Shop Settings & Identity Security:** Completed (shop/receipt preferences, optional GST config, secondary OTP verification, Google account link/unlink).
- **OWN-M14 Returns & Cancellations:** Completed (`DELETE /api/invoices/<id>/` returns `405`; `/cancel/` and `/returns/` with `InvoiceReturn` `CN/...` numbering and conditional atomic restock).
- **OWN-M15 Help, Data Export & Account Requests:** Completed (`HelpAndData` + `/api/support/requests/` + `/api/support/export-bundle/`).

## Phase 2 — Shop Owner API Reliability Hardening (Updated 2026-12-08)
- **P2.1 POS Checkout Reliability (`sales/views.py`, `sales/serializers.py`):** Enforced server-side catalog pricing (`Product`/`ProductVariant` prices, GST off/exclusive/inclusive, discounts, round-off) ignoring client-supplied unit prices/totals; validated `customer_id` against active store tenant (`400` if invalid or cross-tenant); enforced `SPLIT` tender breakdown keys and exact sum against computed invoice total; aggregated duplicate cart lines before stock checks so partial-stock failures do not burn `InvoiceSequence` numbers.
- **P2.2 Stock Atomicity & Rollback (`products/services/inventory.py`, `sales/views.py`):** Updated `atomic_adjust_stock` to apply atomic conditional MongoDB updates on simple products/variants, use atomic `$inc` to sync parent `Product.stock_qty` across concurrent variant checkouts, and execute compensating `CORRECTION` stock rollbacks when `StockMovement.save()` or `Invoice.save()` fails.
- **P2.3 Atomic Idempotency & Replay Protection (`config/idempotency.py`, `sales/views.py`):** Added atomic `IN_PROGRESS` lock acquisition with bounded wait, SHA-256 request payload conflict checks (`409 IDEMPOTENCY_CONFLICT`), replay of completed responses, fail-closed `503` when MongoDB idempotency storage is unreachable, and lock release cleanup on transient failures.
- **P2.4 Returns & Cancellations (`sales/views.py`, `sales/serializers.py`):** Wired `Idempotency-Key` support onto `/api/invoices/<id>/cancel/` and `/api/invoices/<id>/returns/`; required non-blank reasons; aggregated duplicate return lines; claimed invoice state/line `returned_qty` via atomic conditional `find_one_and_update` before restocking; capped return refunds against `invoice.total - prior_refunds`; added compensation rollback on persistence errors.
- **P2.5 Product & Variant CRUD (`products/views.py`):** Added upfront nested `variants` validation and parent+variant rollback on SKU collisions; added `GET`/`PATCH` on `ProductVariantDetailAPIView`; routed `stock_qty` changes on variant `PUT`/`PATCH` through `atomic_adjust_stock` (`ADJUSTMENT` ledger entries); blocked hard `DELETE` with `400` (`PRODUCT_IN_USE` / `VARIANT_IN_USE`) when referenced by historical invoices/returns while supporting `?archive=true` soft-deactivation; added `VARIANT_CREATED`/`VARIANT_UPDATED`/`VARIANT_ARCHIVED`/`VARIANT_DELETED` audits.
- **P2.6 Customer CRUD & History (`customers/models.py`, `customers/serializers.py`, `customers/views.py`):** Added `is_active` soft-archive field, blank/whitespace validation, partial `PATCH`, explicit `(DoesNotExist, ValidationError, InvalidId)` lookups, and `CUSTOMER_UPDATED`/`CUSTOMER_ARCHIVED`/`CUSTOMER_DELETED` audits; updated `CustomerDetailView.delete` to soft-archive customers referenced by invoices; updated `CustomerHistoryView` to scope invoices strictly by tenant and subtract linked `InvoiceReturn` refunds from `total_spend`.
- **P2.7 Staff Onboarding & RBAC (`accounts/views_staff.py`):** Stopped falsely marking newly created staff contacts as OTP-verified (`email_verified=False`, `phone_verified=False`, `allow_unverified_email_login=True`, `registration_policy="STAFF_INVITE"`) and blocked binding accounts belonging to another active store (`409`).
- **P2.8 CSV Export Security & Streaming (`config/csv_utils.py`, `reports/views.py`, `customers/views.py`, `accounts/views_admin.py`):** Extracted shared `sanitize_csv_cell` (neutralizing leading `=`, `+`, `-`, `@`, `\t`, `\r` after whitespace while preserving numeric values) and true incremental row-streaming `stream_csv_response` preserving `tenant_scope` during response streaming.
- **Database Schema / Migrations:** No Django SQL migrations needed (all updates target existing MongoDB documents/additive `is_active` defaults and SQLite models remain unchanged).
