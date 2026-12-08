# Zobaze-Style Simple Product Form — Implementation Plan

**Status:** Approved for planning; implementation pending  
**Target branch:** `arshad`  
**Reference:** User-provided Zobaze POS screenshots and decisions confirmed in the project conversation  
**Scope:** Product creation/editing UX, category selection/management, quantity controls in product entry and billing  
**Out of scope:** Advanced mode implementation, production deployment, destructive data migration, paid integrations

---

## 1. Goal

Simplify KANAKKU's product creation experience by following the simple Add Item workflow shown in the user's Zobaze POS screenshots. Keep KANAKKU branding and existing tenant/security architecture.

The product model for this workflow is **Category → Item/Product**. Do not introduce a separate Subcategory level in this flow.

Examples:
- Category: `Western` → Item: `T-shirt`
- Category: `Umbrella` → Item: `Side Open`

## 2. Approved Simple Add Item experience

The Simple form should contain:

1. **Item Name** — required.
2. **Category** — required; choose an existing category and provide a convenient Add Category path.
3. **Quantity control** — stepper using `− 0 +`, defaulting to zero. Do not show a Sell by Unit dropdown in this approved design.
4. **Selling Price** — required.
5. **Change Image** — optional product image.
6. **Save** action.

Use a clean, mobile-friendly layout inspired by Zobaze's Add Item screen, while retaining KANAKKU's charcoal/black and gold visual identity. Do not copy Zobaze branding or assets.

### Quantity stepper behaviour

- `+` increases the displayed quantity by one.
- `−` decreases the displayed quantity by one, with a lower bound of zero.
- The control must be keyboard accessible and have clear accessible labels.
- Validate integer/non-negative behaviour according to the existing product quantity model.
- Do not silently convert or discard fractional quantities if the existing system supports them; confirm the supported precision during the audit and preserve compatibility.

## 3. Category management

Use a simple category-only structure:

- Add category by entering its name.
- Select a category while creating/editing an item.
- Provide edit/delete actions only if compatible with current category management and usage constraints.
- Prevent deletion or require a safe reassignment/confirmation when products already reference a category.
- No separate Subcategory form or Subcategory selector in the Simple product workflow.

Existing category records and product-category relationships must be preserved. If the current backend has Subcategory data, do not delete it or run a destructive migration as part of this UI simplification. Treat legacy fields/data safely and document any compatibility handling.

## 4. Billing quantity control

Use the same `− 0 +` interaction pattern for item quantity in the billing/POS cart.

- Quantity changes update the line total and bill totals using existing calculation logic.
- Enforce available-stock rules and existing permission/business rules.
- Prevent negative quantities.
- Keep cart behaviour, discounts, tax calculations, invoice persistence, and stock deduction consistent with the existing implementation.
- Do not introduce a second independent quantity calculation path.

## 5. Existing KANAKKU fields and backward compatibility

The current Product form has included fields such as SKU, barcode, HSN, category/subcategory, cost price, selling price, GST, stock quantity, low-stock threshold, and variants. Before changing the form:

1. Audit the current `ProductForm.jsx`, category management UI, product API serializers/validators/models, and POS cart quantity handling on the target branch.
2. Identify which fields are required by the backend, reports, inventory, billing, and existing records.
3. Keep fields not shown in Simple mode out of the primary form; do not fabricate values to satisfy validation.
4. Preserve existing values when editing a product, even when those fields are not displayed in Simple mode.
5. If a legacy required field must be supplied, implement a deliberate, documented compatibility/default strategy only after confirming backend semantics. Prefer backend support for optional fields where safe over fake data.
6. Do not remove database fields or existing product data merely to simplify the UI.
7. Do not implement Advanced mode in this phase; keep a clear extension point for a later phase.

**Important unresolved technical detail:** The approved quantity stepper is a user-interface decision. During the audit, determine whether the product form's quantity represents opening stock, current stock, or another quantity concept. Keep stock semantics distinct from the billing cart's per-sale quantity. Do not assume that adding a product with quantity zero should overwrite or reset existing inventory during edits.

## 6. Implementation phases

### Phase 1 — Read-only audit
- Confirm current branch/head and working tree before implementation.
- Inspect product form, category management, API contracts, backend validation, image upload handling, inventory/stock ledger, and billing cart.
- Record required fields, quantity semantics, and regression risks.

### Phase 2 — Simple Add/Edit Item UI
- Rework the product form to the approved Simple layout.
- Add category selection and safe Add Category interaction.
- Add the `− 0 +` quantity stepper.
- Retain optional image upload using existing supported storage/API flow.
- Ensure edit mode preserves hidden/advanced legacy values.

### Phase 3 — Category-only workflow
- Remove Subcategory from the primary product creation flow.
- Keep legacy data/API compatibility and avoid destructive migrations.
- Verify category creation, selection, editing, and deletion safeguards.

### Phase 4 — Billing quantity stepper
- Apply the same stepper interaction to cart line quantities.
- Reuse existing calculations, stock checks, and invoice logic.
- Verify totals and stock updates.

### Phase 5 — Verification
- Run relevant backend tests, frontend lint/build, and product/POS tests.
- Test create, edit, category selection, image upload, zero quantity, increment/decrement boundaries, and existing products with legacy fields.
- Test billing quantity changes, line totals, invoice totals, tax/discount behaviour, and stock deduction.
- Test mobile and desktop layouts, keyboard access, and validation/error states.
- Report any tests that cannot run locally or require staging infrastructure.

## 7. Acceptance criteria

- Product creation presents only the approved Simple fields: Item Name, Category, Quantity stepper, Selling Price, optional Image, and Save.
- No Sell by Unit dropdown appears in this Simple form.
- No Subcategory selection or creation is required in the product workflow.
- Quantity stepper starts at zero and cannot go below zero.
- Billing cart uses the same stepper interaction and existing totals/stock rules remain correct.
- Existing products can be edited without losing hidden legacy values.
- Existing product/category data remains intact; no destructive migration is introduced.
- The UI is responsive, accessible, and visually consistent with KANAKKU.
- Tests/build checks pass, or remaining failures are clearly documented.

## 8. Safety and delivery boundaries

- Planning document only at this stage; no application code changes are included in this commit.
- Do not modify production databases, perform destructive migrations, enable paid services, or deploy.
- After this plan is reviewed, implementation should be carried out on the approved development branch with tests and a review before any merge/deployment.
