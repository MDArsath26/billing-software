# Shared Platform Implementation Plan

**Version:** 1.0 | **Date:** 11 November 2026  
**Estimate baseline:** 8 modules · 30 tasks · 34h 30m

## Scope
Shared services used by both Super Admin and Shop Owner portals. P0 work must be completed before onboarding real shops.

## SM1 — Store / Tenant Foundation
**Purpose:** establish the tenant boundary.
- Define Store document: id, name, slug, status, owner reference, contact, address, GST configuration, timestamps.
- Define user-to-store membership and role.
- Add tenant/store reference to every business document (products, categories, subcategories, customers, invoices and future stock movements).
- Replace global uniqueness with tenant-scoped compound indexes (for example tenant_id + SKU).
**Acceptance:** two stores can use the same SKU/customer phone without collision; ownership is validated.

## SM2 — Authentication & RBAC
- Define SUPER_ADMIN, OWNER, MANAGER and CASHIER roles.
- Separate platform authorization from shop membership.
- Add permission matrix for products, stock, invoices, reports, staff and settings.
- Enforce permissions in DRF permission classes and service layer.
**Acceptance:** cashier cannot access platform admin, staff management or restricted reports.

## SM3 — Tenant Isolation Middleware
- Resolve active tenant from authenticated user membership and trusted route/subdomain context.
- Attach validated tenant context to request.
- Scope every queryset and mutation to that tenant.
- Reject missing, suspended or unauthorized tenant context.
- Add cross-tenant access tests for list/detail/update/delete/export endpoints.
**Acceptance:** guessing another tenant's document ID never exposes or mutates it.

## SM4 — Feature Entitlements & Usage Limits
- Create configurable Plan and Feature definitions for future monetization.
- Resolve effective entitlements from plan plus shop-level override.
- Support feature flags and usage counters/limits.
- Keep Free core enabled at launch; paid subscription enforcement remains disabled until explicitly activated.
**Acceptance:** plan changes do not require code edits; launch behavior remains free-core.

## SM5 — Audit Log
- Record tenant, actor, role, action, entity type/id, timestamp, request correlation ID and safe metadata.
- Log login/security events, product/price changes, stock adjustments, invoice actions, staff changes and admin overrides.
- Prevent normal application roles from editing/deleting audit events.
**Acceptance:** privileged and financial actions can be traced to an actor.

## SM6 — Shared API Standards
- Standardize validation and error response format.
- Add pagination, filtering and sorting conventions.
- Add idempotency strategy for checkout and other retry-prone mutations.
- Keep API versioning and backwards compatibility documented.
**Acceptance:** frontend can handle validation, permission and conflict errors consistently.

## SM7 — Notifications & Support Hooks
- Provide notification event abstraction for in-app/email/SMS integrations.
- Notify owners about account status, payment status in future, and support updates.
- Do not send marketing messages without consent.
**Acceptance:** notification failure does not break billing or stock transactions.

## SM9 — Public Self-Service Registration & Provisioning
- Provide public registration using email + password, phone + password, and Google OAuth sign-in.
- Normalize and verify email/phone identities; prevent duplicate accounts and safely link Google identities only after provider verification and explicit account-match rules.
- Use secure password hashing, rate limiting, abuse protection, email/phone verification, password reset and recovery flows.
- After successful account creation/sign-in, collect the approved shop profile fields and optional GST details.
- Provision the Store/Tenant and OWNER membership in the existing tenant database/model; do not create a parallel tenant store.
- Make provisioning transactional or use a recoverable saga across Django auth storage and MongoDB. Add idempotency keys and compensating/reconciliation handling for partial failures.
- Automatically assign the 14-day Premium trial once per newly provisioned shop; retries must not restart or extend it. No card and no automatic charge.
- Publish signup-created shops into the existing Super Admin Shops directory automatically.
- Acceptance: a user can register, verify, create one shop, start one trial and reach the owner dashboard; duplicate/replayed requests create no duplicate user/shop/membership/trial; failures are recoverable and audited.

## SM8 — Reliability & Operations
- Add health/readiness endpoints, structured logs and error monitoring.
- Define scheduled backups and restoration procedures for SQLite and MongoDB.
- Document retention, incident response and deployment environment variables.
- Remove unsafe production defaults and keep secrets out of source control.
**Acceptance:** successful backup restore is demonstrated; secrets are not exposed.

## Task estimate
The original 30-task / 34h 30m baseline covered SM1–SM8 only. SM9 is newly approved scope and must be estimated separately before implementation. Break each module into implementation, migration, tests and documentation tickets during sprint planning.

## Dependencies
SM1 precedes tenant middleware. SM2, SM3, SM5 and SM8 are prerequisites for safely exposing SM9 to public users. SM9 must be completed and security-tested before Register / Start Free Trial CTAs are enabled publicly. SM2 and SM3 precede real multi-shop onboarding. SM5 should be integrated with stock, invoice and admin mutations from the start. SM4 can be implemented behind a disabled monetization switch.

## Completion Status (Updated 2026-12-06)
- **SM1 Tenant & Membership Foundation:** Completed (`Store`, `StoreMembership`, `TenantScopingMiddleware`, server-side `X-Tenant-ID` membership enforcement).
- **SM2 RBAC & Security Controls:** Completed (`ROLE_PERMISSION_MATRIX` across `OWNER`, `MANAGER`, `CASHIER` in `backend/accounts/permissions.py` + DRF permission classes + Super Admin strict separation).
- **SM3 Plans, Trials & Entitlements:** Completed (`GET /api/auth/entitlements/`, `GET /api/public/plans/`, 14-day trial policy, `ENFORCE_SUBSCRIPTION_LIMITS=False` free-core launch toggle).
- **SM4 Monetization Readiness:** Completed at schema/config level behind inactive payment collection.
- **SM5 Audit Logging, Correlation & Idempotency:** Completed (`RequestCorrelationMiddleware`, `correlation_id` on `PlatformAuditLog`, `IdempotencyRecord` 24h TTL unique composite index in `backend/config/idempotency.py`).
- **SM6 Data Architecture & Operations Docs:** Completed (`dev_docs/OPERATIONS_AND_BACKUP_RUNBOOK.md`).
- **SM7 Notifications & Communications:** Completed (`StoreNotification`, `/api/notifications/`, non-blocking `notify_store_owner` & `dispatch_verification_challenge`, frontend bell drawer).
- **SM8 Reliability & Operations:** Completed (`/api/health/`, `/api/health/ready/`, structured `LOGGING`, `backend/scripts/backup_restore.py` verified against isolated test DB).
- **SM9 Public Self-Service Registration & Provisioning:** Completed (`backend/accounts/services/registration.py`, `challenges.py`, `google_oauth.py`, `onboarding.py`, `views_onboarding.py`, `cleanup_expired_auth_challenges`, `process_trial_expiries`, frontend `/register`, `/shop-setup`, landing CTAs).
- **Deviation / Staging Note:** External SMS gateway and production Google OAuth client secrets remain environment-configured; PostgreSQL concurrency stress testing requires staging PostgreSQL.
