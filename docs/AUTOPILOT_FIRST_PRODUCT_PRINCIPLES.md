# Autopilot-First Product Principles

**Applies to:** All new Billing Software features, modules, workflows and future implementation plans  
**Status:** Approved product-wide design principle

## Core rule

Every new feature must be designed for **autopilot-first operation**: the normal customer journey should complete with minimal manual intervention. Super Admins should monitor, configure, support and resolve exceptions—not repeatedly perform routine work for customers.

## Required design checklist

For each new feature, explicitly define:

1. **Automatic happy path:** what completes without admin intervention?
2. **Trigger and state transitions:** what starts the workflow and what states can follow?
3. **Idempotency:** can retries or duplicate requests safely run without duplicate effects?
4. **Failure handling:** bounded retry/backoff, timeout, partial-failure recovery and reconciliation.
5. **Observability:** audit event, correlation ID, health/metrics and actionable logs.
6. **Notifications:** timely customer and admin alerts, with consent and delivery-failure handling.
7. **Security:** server-side authorization, tenant isolation, rate limits and secret protection.
8. **Recovery:** safe user self-service recovery where possible; admin escalation only for exceptional cases.
9. **Data safety:** preserve customer/business records and follow retention policies.
10. **Acceptance tests:** happy path, duplicate/replay, transient failure, permanent failure, recovery and unauthorized access.

## Super Admin operating model

Super Admin capabilities should focus on:
- Platform settings and policy configuration.
- Shop directory, health, lifecycle and usage monitoring.
- Plan and entitlement configuration.
- Audit, support and exception handling.
- Controlled suspend/reactivate and recovery operations.

Avoid routine manual operations such as creating every customer shop when the customer can self-register.

## Non-negotiable safeguards

Autopilot does not mean uncontrolled automation. No workflow may bypass user consent, payment approval, identity verification, role permissions, tenant isolation, auditability or legal/data-retention obligations. Financially sensitive actions require explicit authorization and clear state visibility.

## Current approved example

Public self-service onboarding automatically creates the user account, Store/Tenant and OWNER membership, activates a single 14-day Premium trial, and makes the shop visible in the existing Super Admin Shops directory. Super Admin does not manually create the shop.
