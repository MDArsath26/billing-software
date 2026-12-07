# Billing Software — Quick Notes

This file is the central backlog for sudden ideas, small requirements, UI/UX improvements, reminders, and future enhancements shared during development.

> Keep these notes as pending items until they are reviewed and approved. Do not treat an item as implemented merely because it is recorded here.

## UI / UX Improvements

- [ ] **Plan and implement responsive layouts across the application** (mobile-first).
  - [ ] Define and document the supported viewport breakpoints for mobile, tablet, laptop, and desktop; use consistent responsive rules across portals.
  - [ ] Review every screen in both the Super Admin and Shop Owner portals at mobile, tablet, and desktop widths.
  - [ ] Adapt navigation for smaller screens (e.g., collapsible sidebar/drawer or a suitable mobile navigation pattern) while keeping the active page and key actions clear.
  - [ ] Make dashboards, cards, charts, and summary panels reflow cleanly from multi-column desktop layouts to tablet and single-column mobile layouts.
  - [ ] Make data-heavy screens (products, inventory, customers, staff, invoices, reports) usable on small screens through responsive tables, carefully chosen horizontal scrolling, or mobile card/list layouts; avoid clipped critical actions.
  - [ ] Optimise POS/New Sale for touch use on phones and tablets, keeping product search, cart, quantity controls, totals, and checkout actions easy to reach.
  - [ ] Ensure forms, dialogs, dropdowns, date pickers, and validation messages fit the viewport and remain usable with the on-screen keyboard.
  - [ ] Check typography, spacing, buttons, icons, and touch targets for readability and comfortable interaction at each screen size.
  - [ ] Prevent unintended horizontal page overflow; handle long names, invoice numbers, and other large content gracefully.
  - [ ] Scale images and charts appropriately and preserve important information without overcrowding smaller screens.
  - [ ] Verify responsive behaviour on representative viewport sizes and real mobile browsers; include keyboard navigation and accessible labels/focus states.
  - **Acceptance:** No important content or action is inaccessible at supported screen sizes; layouts remain readable and functional without broken or overlapping elements.
  - **Status:** Planning pending — review and approve the responsive design approach before implementation.

- [ ] **Add show/hide password eye button** to all password input fields.
  - [ ] Super Admin login
  - [ ] Shop Owner login
  - [ ] Staff login
  - [ ] Password creation and password change/reset forms
  - Acceptance: the eye control toggles password visibility without clearing the entered value; use an accessible label and appropriate icon state.

## New Ideas & Future Enhancements

- [ ] **Add Help & Support to the Shop Owner Panel, connected to a Support Inbox in the Super Admin Panel.**
  - [ ] Let Shop Owners create support tickets with a subject, description, category (e.g. Billing, Technical, Account, Feature Request, Other), and priority.
  - [ ] Generate a unique ticket number and associate each ticket with the correct Store/Tenant and submitting user.
  - [ ] Show incoming tickets in a centralized Super Admin Support Inbox with filters for status, category, priority, and shop.
  - [ ] Let Super Admin view ticket details and conversation, reply, and update ticket status.
  - [ ] Show Super Admin replies and status updates in the Shop Owner Help & Support area; allow the Shop Owner to reply.
  - [ ] Define ticket statuses (New, Open, Waiting for Shop Owner, Resolved, Closed) and track timestamps/history.
  - [ ] Enforce tenant isolation so Shop Owners can only access their own shop's tickets; Super Admin access must follow admin permissions.
  - [ ] Consider in-app notifications for new replies and status changes; email/WhatsApp notifications can be added later.
  - [ ] Plan attachment handling, file type/size limits, and secure access if screenshots/files are supported.
  - **Status:** Idea captured — detailed workflow, permissions, and implementation scope pending review.
- [ ] **Add a Health feature to the Shop Owner Panel.**
  - [ ] Define the purpose, metrics, and information the Health section should display.
  - [ ] Plan the UI, access permissions, and any required backend/API support.
  - **Status:** Idea captured — requirements and scope pending review.
- Add new ideas here as they are shared.

## Review & Implementation

- Review pending notes before planning each relevant development phase.
- After approval, move detailed requirements into the relevant module implementation plan.
- Keep this file as the quick-capture backlog; it does not replace formal plans.
- Mark an item complete only after implementation and verification.
