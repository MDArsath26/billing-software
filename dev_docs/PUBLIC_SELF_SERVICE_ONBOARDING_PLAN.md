# Public Self-Service Registration & Autopilot Onboarding Plan

**Status:** Core self-service provisioning previously implemented; initial-launch registration policy updated 7 December 2026. Code alignment with the updated no-OTP policy is pending a separate implementation audit.  
**Scope:** Public account registration, shop setup, automatic tenant provisioning and trial activation  
**Canonical business rules:** [`docs/REGISTRATION.md`](../docs/REGISTRATION.md)  
**Related documents:** `landingpage.md`, `dev_docs/LANDING_PAGE_REQUIREMENTS.md`, `dev_docs/SHARED_PLATFORM_IMPLEMENTATION_PLAN.md`, `dev_docs/SUPER_ADMIN_IMPLEMENTATION_PLAN.md`, `docs/BUSINESS_POLICIES.md`

## 1. Product decision

Kanakku is an open, self-service SaaS for the initial launch. A shop owner can discover the product, create an account, set up a shop and begin using the product without invitation or manual Super Admin approval.

The Super Admin portal is for platform monitoring, configuration, support and exception handling. Routine shop provisioning is not a manual Super Admin task.

**Initial registration policy (V1.0):**
- Open registration; no invitation code or manual approval.
- Email + password is the only initial registration/login method.
- Mandatory email OTP/verification is disabled at signup.
- New accounts have email status `unverified`.
- Phone number is collected as a contact detail and validated; no phone OTP.
- Phone/password registration and Google sign-in are outside this initial V1.0 decision.
- One account may create one shop during initial registration. Multi-shop ownership is a later-phase capability.
- Full business rules and security requirements are maintained in [`docs/REGISTRATION.md`](../docs/REGISTRATION.md).

This policy supersedes the older multi-provider/mandatory-verification flow described in earlier versions of this plan.

## 2. Public journey

1. Visitor opens the public landing page at `/`.
2. Header exposes **Login**, **Register**, and **Start Free Trial**.
3. Register and Start Free Trial open the same registration/onboarding journey at `/register`.
4. User creates an account with:
   - Full name.
   - Email address.
   - Phone number.
   - Password and confirm password.
5. Backend validates fields, normalizes email, checks uniqueness, validates phone format and enforces password/abuse controls.
6. Account is created with email status `unverified`. No email OTP is generated or required for initial registration.
7. User completes shop setup.
8. Backend automatically creates the shop/Store/Tenant and OWNER membership in the existing data model.
9. Backend activates one 14-day Premium trial after successful provisioning. No payment method is requested and no automatic charge occurs.
10. User is authenticated and redirected into the existing Shop Owner application/dashboard with the new shop selected.
11. The new shop appears automatically in the existing Super Admin → Shops directory.

## 3. Shop setup fields

Reuse the existing canonical shop-creation fields and validation wherever possible; do not maintain a second, divergent shop schema.

Expected public fields:
- Shop name (required).
- Shop slug / unique shop URL identifier (generated automatically; allow editing only if current slug rules support it).
- Owner name (required).
- Email address and phone number from the account profile; email is initially unverified.
- City and address/contact details required by the existing Store/StoreProfile model.
- GST enabled toggle and GST details only when GST is enabled; GST remains optional.

Public users must not choose an internal subscription plan. Trial entitlements are assigned automatically by the backend.

## 4. Super Admin experience

- Keep the existing **Shops** page and all existing shop records.
- Every shop created through public registration must appear in the same Shops list and use the same Store/Tenant records as existing shops.
- Retain authorized operations such as search, view details, monitor owner, plan/trial/status, suspend/reactivate and support/audit review.
- Do not create a separate public-signup shop database, separate listing or alternate tenant model.
- Do not reintroduce the manual **Create New Shop** workflow or require routine registration approval.
- Existing shop records, memberships and business data must remain untouched.

## 5. Backend and data consistency

The current architecture stores Django auth identities separately from MongoDB business documents. Provisioning therefore crosses persistence boundaries.

Implementation must:
- Validate identity uniqueness and normalize email consistently.
- Hash passwords using Django's configured secure password hashers.
- Validate phone format; do not require phone OTP in this initial flow.
- Mark newly registered email addresses as `unverified`.
- Do not use an unverified email as proof of ownership or as the sole basis for password recovery.
- Enforce registration/login rate limits and CAPTCHA or equivalent bot protection before broad public promotion.
- Create the auth identity, Store/Tenant, OWNER membership, StoreProfile and trial assignment with a reliable transaction or recoverable saga.
- Enforce the one-shop-per-account V1.0 rule without introducing a separate tenant architecture.
- Use idempotency / deterministic duplicate protection so retries cannot create duplicate accounts, shops, memberships or trials.
- Handle partial failures with compensation or reconciliation; never leave an apparently successful user stranded without a usable shop.
- Audit signup, provisioning, trial activation and failure/recovery events without logging passwords, API keys or raw tokens.
- Enforce tenant isolation and server-side authorization from the first request.
- Ensure the trial starts once after successful provisioning and cannot be reset by repeated requests.
- Notification delivery failure must not undo a successfully provisioned shop.

### Unverified email and account recovery

Until email verification is available:
- Clearly mark and communicate the account's email as unverified.
- Do not allow password reset solely through the unverified email address.
- Use a secure, auditable support-assisted recovery process with identity checks unless another safe recovery channel is implemented.
- Enable email-based recovery only after the address has been verified.

## 6. Trial lifecycle

- Premium trial duration: 14 days.
- Starts automatically after successful shop setup/provisioning.
- No card or payment method required.
- No automatic charge at expiry.
- Notify the owner before expiry and at expiry when a reliable notification channel is available.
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

- A new user can register with email/password without email OTP.
- The account is marked `unverified` until the future verification flow is introduced.
- Duplicate/normalized email addresses are rejected safely.
- Phone format and password policy are validated server-side.
- A user can complete shop setup without Super Admin assistance or approval.
- Exactly one Store/Tenant, OWNER membership and one 14-day trial are created for a successful onboarding attempt.
- One account cannot create a second shop during the initial V1.0 registration flow.
- Signup-created shops appear in the existing Super Admin Shops page.
- Super Admin can inspect and suspend/reactivate shops/accounts.
- Unverified email alone cannot be used to reset a password or claim account ownership.
- No manual Create New Shop action is exposed for routine provisioning.
- Existing shops and all existing data remain intact.
- Repeated submissions and retries do not create duplicates or restart the trial.
- Partial failures recover safely and are observable.
- User lands in the existing Shop Owner dashboard with correct tenant context.
- Cross-tenant access, privilege-escalation, rate-limit and recovery tests pass.
- Existing login and Super Admin authentication continue to work.

## 9. Scope boundary

This document records the approved V1.0 business flow. It does not itself implement code changes, enable public registration in production, change production data, or authorize deployment.

The existing implementation summary below records the state reported by the previous implementation work. It must not be interpreted as proof that the newly approved no-OTP policy is already implemented. Audit and test the code against this updated policy before enabling or advertising the new flow.

## 10. Implementation sequence for policy alignment

1. Audit existing registration, challenge/OTP, password recovery, account identity, Store, StoreProfile, membership, trial/entitlement and Super Admin shop-list code.
2. Compare the current implementation with [`docs/REGISTRATION.md`](../docs/REGISTRATION.md); identify all OTP/verification dependencies.
3. Update registration to email + password without mandatory OTP; persist email status as `unverified`.
4. Ensure password recovery does not rely solely on an unverified email; implement or document a safe support-assisted recovery path.
5. Enforce one shop per account, idempotent provisioning and one-time trial activation.
6. Add/verify rate limiting, CAPTCHA or equivalent bot protection, audit events and abuse monitoring.
7. Confirm signup-created shops appear in the existing Super Admin Shops directory and suspension/reactivation works.
8. Run unit, security, duplicate-submission, failure-recovery, tenant-isolation and end-to-end tests.
9. Review results and obtain explicit approval before any production registration switch or deployment.

## 11. Previous implementation & verification record (reported 2026-12-06)

The following reflects the earlier implementation report and is retained as historical context; it does not verify the updated no-OTP policy:

- **Self-Service Auth & Recovery:** `/register`, `/login`, `/forgot-password`, `/reset-password` backed by `accounts/services/registration.py`, `challenges.py`, and `google_oauth.py` (Google OAuth requires runtime `GOOGLE_OAUTH_CLIENT_ID`).
- **Shop Provisioning & Single-Trial Guard:** `/shop-setup` (`ShopSetupWizard.jsx`) wired to `/api/onboarding/check-slug/` and `/api/onboarding/shop/` with an idempotent saga across Django Auth SQL + MongoDB (`UserIdentity.initial_trial_consumed`, `Store(TRIAL)`, `StoreMembership(OWNER)`, `StoreProfile`, `StoreNotification`).
- **Super Admin Alignment:** Self-service shops surface in `/super-admin/shops`; manual `Create New Shop` button removed from UI and `POST /api/admin/shops/` returns `405`.
- **Earlier verification report:** 67 Django tests passed and `scripts/verify_e2e_isolated.py` reported `ALL_E2E_FLOWS_PASSED`. These results predate the current policy update and must be rerun after implementation alignment.
