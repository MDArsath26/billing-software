# Public Self-Service Registration & Autopilot Onboarding Plan

**Status:** Implemented & verified (self-service registration, shop setup, 14-day trial, and manual admin provisioning retirement)  
**Scope:** Public account registration, shop setup, automatic tenant provisioning and trial activation  
**Related documents:** `landingpage.md`, `dev_docs/LANDING_PAGE_REQUIREMENTS.md`, `dev_docs/SHARED_PLATFORM_IMPLEMENTATION_PLAN.md`, `dev_docs/SUPER_ADMIN_IMPLEMENTATION_PLAN.md`, `dev_docs/BUSINESS_POLICIES.md`

## 1. Product decision

Billing Software is a self-service SaaS. A shop owner should be able to discover the product, create an account, set up a shop and begin using the product without waiting for a Super Admin to create the shop.

The Super Admin portal is for platform monitoring, configuration, support and exception handling. Routine shop provisioning is not a manual Super Admin task.

## 2. Public journey

1. Visitor opens the public landing page at `/`.
2. Header exposes **Login**, **Register**, and **Start Free Trial**.
3. Register and Start Free Trial open the same registration/onboarding journey (recommended public route: `/register`; confirm route conventions during frontend review).
4. User creates or accesses an account with one of:
   - Email + password.
   - Phone number + password.
   - Google sign-in (OAuth).
5. Verify email or phone ownership before enabling account recovery and sensitive account actions. Google identity must be validated server-side.
6. User completes the shop setup form.
7. Backend automatically creates the shop/Store/Tenant and OWNER membership in the existing data model.
8. Backend automatically activates one 14-day Premium trial for the newly provisioned shop. No payment method is requested and no automatic charge occurs.
9. User is redirected into the existing Shop Owner application/dashboard with the newly created shop selected.
10. The new shop appears automatically in the existing Super Admin → Shops directory.

## 3. Shop setup fields

Reuse the existing canonical shop-creation fields and validation wherever possible; do not maintain a second, divergent shop schema.

Expected public fields:
- Shop name (required).
- Shop slug / unique shop URL identifier (generated automatically; allow editing only if the current slug rules support it).
- Owner name (required).
- Email address and/or phone number (at least one verified login identifier).
- City and address/contact details required by the existing Store/StoreProfile model.
- GST enabled toggle and GST details only when GST is enabled (optional).

Public users must not choose an internal subscription plan or provide an initial password through an admin-only form. Trial entitlements are assigned automatically by the backend.

## 4. Super Admin experience

- Remove the manual **Create New Shop** button, form and manual shop-provisioning API action after public self-service provisioning is live and verified. Keep list/detail/lifecycle APIs needed for the Shops management page.
- Keep the existing **Shops** page and all existing shop records.
- Every shop created through public registration must appear in the same Shops list and use the same Store/Tenant records as existing shops.
- Retain authorized operations such as search, view details, monitor owner, plan/trial/status, suspend/reactivate and support/audit review.
- Do not create a separate public-signup shop database, separate listing or alternate tenant model.
- Existing shop records, memberships and business data must remain untouched during removal of the manual creation UI/API action.

## 5. Backend and data consistency

The current architecture stores Django auth identities separately from MongoDB business documents. Provisioning therefore crosses persistence boundaries.

Implementation must:
- Validate identity uniqueness and normalize email/phone consistently.
- Enforce verification, password hashing, rate limiting, abuse protection and secure OAuth token validation.
- Create the auth identity, Store/Tenant, OWNER membership, StoreProfile and trial assignment with a reliable transaction or recoverable saga.
- Use an idempotency key / deterministic duplicate protection so retries cannot create duplicate accounts, shops, memberships or trials.
- Handle partial failures with compensation or reconciliation; never leave an apparently successful user stranded without a usable shop.
- Audit signup, verification, provisioning, trial activation and failure/recovery events without logging secrets or raw tokens.
- Enforce tenant isolation and server-side authorization from the first request.
- Ensure the trial starts once after successful provisioning and cannot be reset by repeated requests.
- Send transactional verification and onboarding messages; notification failures must not undo a successful shop transaction.

## 6. Trial lifecycle

- Premium trial duration: 14 days.
- Starts automatically after successful shop setup/provisioning.
- No card or payment method required.
- No automatic charge at expiry.
- Notify the owner before expiry and at expiry.
- At expiry, automatically transition to the applicable Free entitlement state; preserve shop and business data.
- Paid subscription checkout and recurring collection remain a separately approved phase.

## 7. Autopilot-first quality requirements

Every normal-path workflow should complete automatically. Admin intervention is reserved for exceptional cases.

Required for every automated workflow:
- Idempotency and duplicate protection.
- Retry with bounded backoff for transient failures.
- Failure state visibility and actionable logs.
- Safe recovery/reconciliation for partial completion.
- Audit trail and correlation IDs.
- User-facing status and clear recovery guidance.
- Admin alerts for unresolved operational failures.
- No bypass of consent, authorization, tenant isolation or business policy.

## 8. Acceptance criteria

- A new user can register with email/password, phone/password or Google sign-in.
- Email/phone verification and password recovery are secure and tested.
- A user can complete shop setup without Super Admin assistance.
- Exactly one Store/Tenant, OWNER membership and trial are created for a successful onboarding attempt.
- Signup-created shops appear in the existing Super Admin Shops page.
- No manual Create New Shop action remains in the Super Admin UI or exposed manual provisioning API.
- Existing shops and all existing data remain intact.
- Repeated submissions and retries do not create duplicates or restart the trial.
- Partial failures recover safely and are observable.
- User lands in the existing Shop Owner dashboard with correct tenant context.
- Cross-tenant access and privilege-escalation tests pass.
- Existing login and Super Admin authentication continue to work.

## 9. Out of scope for this planning update

- Implementing the registration UI or backend endpoints.
- Enabling live payment collection or automatic paid renewals.
- Deleting existing shops or migrating existing tenant data.
- Changing the existing Super Admin authentication model.
- Replacing the existing Shop Owner dashboard.
- Making Google OAuth live before provider credentials and redirect URLs are configured.

## 10. Implementation sequence

1. Audit existing auth, Store, StoreProfile, membership, trial/entitlement and admin shop-list code.
2. Define account identity and verification rules for email, phone and Google.
3. Implement secure registration/sign-in and recovery.
4. Implement idempotent shop provisioning and trial activation.
5. Integrate the same Store/Tenant data into the existing Shops directory.
6. Remove only the Super Admin manual Create New Shop UI and manual provisioning API entry point after parity and regression tests are complete; retain read/list/detail and lifecycle APIs.
7. Wire landing-page Register and Start Free Trial CTAs.
8. Run security, failure-recovery, duplicate-submission, tenant-isolation and end-to-end tests.
9. Deploy behind a controlled registration feature switch; monitor signup and provisioning failures before broad release.

## 11. Implementation & Verification Summary (Updated 2026-12-06)

- **Self-Service Auth & Recovery:** `/register`, `/login`, `/forgot-password`, `/reset-password` backed by `accounts/services/registration.py`, `challenges.py`, and `google_oauth.py` (Google OAuth requires runtime `GOOGLE_OAUTH_CLIENT_ID`).
- **Shop Provisioning & Single-Trial Guard:** `/shop-setup` (`ShopSetupWizard.jsx`) wired to `/api/onboarding/check-slug/` and `/api/onboarding/shop/` with idempotent saga across Django Auth SQL + MongoDB (`UserIdentity.initial_trial_consumed`, `Store(TRIAL)`, `StoreMembership(OWNER)`, `StoreProfile`, `StoreNotification`).
- **Super Admin Alignment:** Self-service shops automatically surface in `/super-admin/shops`; manual `Create New Shop` button removed from UI and `POST /api/admin/shops/` returns `405`.
- **Verification:** Verified via Django unit tests (`67` tests passing) and live isolated MongoDB E2E run (`scripts/verify_e2e_isolated.py` -> `ALL_E2E_FLOWS_PASSED`), confirming duplicate suppression, `process_trial_expiries` transition to `FREE`, and `405` on manual admin creation.
