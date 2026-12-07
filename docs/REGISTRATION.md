# Shop Owner Registration & Onboarding — V1.0

**Product:** Kanakku  
**Status:** Approved initial-launch business flow  
**Effective:** 7 December 2026  
**Scope:** Public Shop Owner registration, account creation, shop provisioning and first trial activation

## 1. Launch decision

Kanakku will use **open public registration** for the initial launch.

- Anyone may create a Shop Owner account from the public website.
- No invitation code or manual Super Admin approval is required.
- Registration uses **email address + password**.
- Mandatory email OTP or email verification is **disabled for the initial launch** because transactional email delivery is not yet reliably configured.
- The account email is stored as `unverified` until a future verification flow is introduced.
- Phone number is collected as a contact detail; phone OTP is not part of the initial registration flow.
- Google sign-in and phone/password registration are not part of this V1.0 registration decision.
- One account may create **one shop** during initial registration. Multi-shop ownership can be introduced in a later version.
- The Super Admin can monitor shops and suspend/reactivate accounts, but does not approve normal registrations.

## 2. Public registration journey

1. Visitor selects **Register** or **Start Free Trial** on the Kanakku website.
2. The visitor enters:
   - Full name
   - Email address
   - Phone number
   - Password
   - Confirm password
3. The backend validates the fields, checks email uniqueness, validates the phone format, and enforces password policy and abuse controls.
4. The account is created with email verification status `unverified`. No OTP is generated or required.
5. The user completes the Shop Setup form using the existing canonical shop fields:
   - Shop name
   - Business type, where supported by the existing model
   - Address/contact details required by the existing Store/StoreProfile model
   - GST enabled/disabled preference; GST remains optional
   - GST details only when GST is enabled
6. The backend provisions the Store/Tenant, OWNER membership and related shop profile using the existing data model.
7. After successful provisioning, the backend activates the one-time 14-day Premium trial. No card/payment method is requested and no automatic charge occurs.
8. The owner is authenticated and redirected to the Shop Owner dashboard with the new tenant selected.
9. The new shop appears automatically in the existing Super Admin → Shops directory.

## 3. Account and registration business rules

| Area | V1.0 rule |
|---|---|
| Public registration | Open to everyone |
| Login identifier | Email + password |
| Email uniqueness | Required; normalize consistently |
| Email verification | Not required at signup |
| Initial email status | `unverified` |
| Phone | Collected and format-validated; no OTP |
| Password | Required; enforce configured password policy |
| Invitation code | Not required |
| Super Admin approval | Not required |
| Shop creation | One shop per account during initial registration |
| Owner membership | Automatically assign `OWNER` |
| GST | Optional, shop-level setting |
| Trial | One 14-day Premium trial after successful shop provisioning |
| Payment details | Not required |
| Duplicate submissions | Must be idempotent; no duplicate account/shop/trial |
| Admin oversight | Super Admin can view, suspend and reactivate shops/accounts |

The one-shop rule is an initial product limit, not a separate tenant architecture. Preserve the existing Store/Tenant and membership model so multi-shop support can be added later without redesigning current records.

## 4. Security and abuse prevention

Open registration must not mean unrestricted or unprotected registration. The initial launch must include:

- Django's secure password hashing; never store plaintext passwords.
- Server-side email normalization and duplicate-account checks.
- Registration and login rate limiting, with sensible per-IP and per-identifier limits.
- CAPTCHA or equivalent bot protection before broad public promotion.
- Server-side validation for all account and shop fields.
- Secure JWT access/refresh token handling and refresh-token rotation/revocation according to the existing auth design.
- Idempotency and duplicate suppression across account creation, shop provisioning and trial activation.
- Audit events for signup, provisioning success/failure, login security events and Super Admin suspension/reactivation. Never log passwords, OTPs, API keys or raw tokens.
- Strict tenant isolation and server-side role authorization on every business-data request.
- Super Admin visibility into newly registered shops and the ability to suspend/reactivate suspicious accounts.

### Unverified email restrictions

Because an email address is not verified at signup:

- Do not treat the supplied email as proof of identity or ownership.
- Do not permit password reset solely by sending a link/code to that unverified address.
- Until verification is available, provide a secure, auditable account-recovery process that does not rely only on control of the unverified email. If no safe recovery method is configured, direct the user to a documented support-assisted recovery process with identity checks.
- Clearly communicate that the email is unverified and should be verified when the feature becomes available.

## 5. Shop provisioning and trial rules

- Reuse the existing canonical Store/Tenant, StoreMembership, StoreProfile and trial/entitlement models.
- Create the registering user as the shop's `OWNER`.
- Provisioning must be idempotent and recoverable across Django auth storage and MongoDB business storage.
- A retry must not create a second account, shop, membership or trial.
- The 14-day Premium trial starts only after successful shop provisioning.
- Repeated registration or onboarding attempts must not restart or extend the initial trial.
- Trial expiry does not trigger an automatic charge; the shop falls back to the applicable Free experience and business data is retained.
- Notification delivery failure must not roll back a successfully provisioned shop.

## 6. Super Admin controls

The existing Super Admin Shops directory remains the platform oversight point. Authorized Super Admin users can:

- View shops, owner details, registration date, account/shop status and email verification status.
- Search and inspect shop records.
- Suspend/reactivate a shop/account with an auditable reason.
- Monitor trial and entitlement status.
- Enable or disable public registration through the existing platform configuration/feature switch, if supported.

Routine registrations must not require manual shop creation or approval. Do not reintroduce a manual Create New Shop workflow.

## 7. Future email verification upgrade

When Kanakku has a verified sending domain and a reliable transactional email provider:

1. Add an email verification link or OTP flow.
2. Allow existing `unverified` users to verify their current email after login.
3. Set email status to `verified` only after successful token validation.
4. Enable email-based password recovery only for verified addresses.
5. Keep existing accounts, passwords, shops, memberships and trial history unchanged; users must not register again.

This future upgrade does not change the initial open-registration decision.

## 8. Acceptance criteria

- A visitor can register with email + password without email OTP.
- The created account is marked `unverified`.
- Duplicate/normalized email addresses are rejected safely.
- Phone format and password policy are validated server-side.
- A user can complete shop setup without Super Admin approval.
- Exactly one shop, OWNER membership and one 14-day trial are created for a successful initial onboarding.
- Repeated requests and retries do not create duplicates or restart the trial.
- The new shop appears in the existing Super Admin Shops directory.
- Super Admin can inspect and suspend/reactivate accounts/shops.
- Unverified email alone cannot be used to reset a password or claim account ownership.
- Tenant-isolation, authorization, rate-limit, abuse and provisioning-recovery tests pass.
- Existing login, Super Admin authentication and existing shop data continue to work.

## 9. Scope boundary

This document finalizes the **business flow and policy**. It does not authorize an implementation change, production registration enablement, deployment, or changes to production data. Those require a separate implementation review and explicit approval.
