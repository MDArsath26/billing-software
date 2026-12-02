THE PLOT ONE — PROJECT OVERVIEW 

About The Portal 

*A unit of ABM Groups · Pondicherry, expanding across Tamil Nadu* 

WHAT THE PLOT ONE IS 

The Plot One is a real estate demand-generation platform — **not a listing portal**. Builders and layout promoters pay us to advertise their projects and generate buyers; those buyers are then routed either to the promoter directly, to our own in-house brokerage, or to subscribed property agents. The same lead can generate revenue at multiple points without ever being resold or shared between two people at once. 

**The one-line model:** *Promoters pay us to create buyers. Agents pay us to access those buyers. The same lead earns four times.* 

**The governing rule of the whole platform:** whoever paid for a lead owns it — permanently, exclusively, and enforced in the database, not just in policy. A lead tied to a promoter's paid campaign can never be shown to anyone else's project. A lead accepted by one agent can never be seen by a second agent. These two rules are treated as non-negotiable everywhere in the system. 

WHO USES THE PORTAL

| Role  | What they are  | What they do on the portal |
| :---- | :---- | :---- |
| **Promoter**  | Builders / layout owners who pay for campaigns | Post projects (free, unlimited), buy a campaign plan for one project at a time, receive leads on WhatsApp, track delivery vs. committed  minimum |
| **Agent**  | Subscribed property brokers  | Receive exclusive buyer offers, accept/decline within a timed window, manage their own free listings, post/respond to buyer requirements, track wallet and performance |
| **Telecaller**  | Internal staff  | Qualify every inbound lead (Tier 1/Tier 2), pitch in-house inventory during the hold window, verify site visits and closures, manage  callbacks |

| Role  | What they are  | What they do on the portal |
| :---- | ----- | :---- |
| **Admin**  | Internal staff, campaign operations  | Activate paid campaigns, import CSV lead batches, monitor delivery and pacing, manage promoters and subscription plans |
| **Super Admin**  | Senior internal role  | Everything Admin has, plus the six things only this role can touch: pricing, config, export, payouts, staff, and city gates |
| **Buyer**  | The actual property seeker  | Never logs into a portal — reached entirely through WhatsApp, the public website, ads, and calls |

THE CORE STRUCTURAL DECISION 

**One plan \= one campaign \= one project.** This replaced an earlier "subscription with project slots" model. A promoter can list every project they own for free, forever — but only pays to actively advertise the ones they choose, one committed-lead-count contract per project. Nothing pools between two campaigns on the same account; each has its own budget, minimum, go-live date, and expiry. 

This exists specifically so a delivery dispute is structurally impossible: each project has one number, and it either hit that number or it didn't. 

HOW A LEAD MOVES THROUGH THE PLATFORM 

Lead arrives (ad / reel / website / call / walk-in)   
 │   
 ▼   
Has a campaignId already? ──YES──► that promoter, WhatsApp, under 60s. Done.  │ 

 NO (organic lead)   
 ▼   
Telecaller qualifies it → Tier 1 (general) or Tier 2 (ready buyer)  │ 

 ▼   
Matches our own in-house inventory? ──YES──► HOLD (24h / 6h) → telecaller pitches  │ │ interested → closed, our brokerage 

 NO │ not interested → released immediately 

 ▼ ▼   
Matches an active paying campaign? ──YES──► that promoter (best-fit rules apply)  │ 

 NO   
 ▼   
Agent ladder: Tier 2 offered to one agent at a time (15 min each, by plan tier)  Tier 1 offered to 3–5 agents at once (4h, first accept wins, phone masked) 

 │   
 ▼  
Nobody accepts → falls back to our own telecaller (in-house brokerage, highest priority) 

THE FIVE REVENUE LINES 

1\. **Promoter campaign subscriptions** — the largest line (\~70% of revenue) 

2\. **Agent subscriptions** — zero commission taken, agents keep 100% of brokerage 

3\. **Wallet top-ups** — agents buying extra leads/boosts on demand; uncapped growth potential 4\. **Content & add-ons** — shoots, reels, featured listings, Boost My Listing 

5\. **Our own brokerage (2–3%)** — from in-house inventory and brokerage-only listings 

WHAT'S BEEN PLANNED SO FAR (in \`dev\_doc/\`) 

| Document  | Covers  | Modules  | Tasks  | Est. Time |
| :---- | :---- | :---- | :---- | :---- |
| **Promoter Module Development Plan** | Campaign posting, plan & payment,  CSV-delivered leads, promoter portal | 12  | 44  | 38h 35m |
| **Admin Module  Development Plan** | Campaign  activation, CSV  import (admin side), promoter oversight, audit log viewer | 10  | 24  | 23h 45m |
| **Agent Module  Development Plan** | Exclusive lead-offer engine, wallet, KYC, requirement board, co-brokerage,  performance score | 14  | 56  | 56h 00m |
| **Telecaller Module Development Plan** | Qualification,  in-house hold/pitch, verification,  callbacks,  invalid-lead claims | 12  | 38  | 39h 15m |

**Combined so far: 48 modules, 162 tasks, \~157h 35m of raw implementation time** (excludes testing, review, and integration — see the timeline note in each document). 

WHAT'S STILL PENDING (not yet planned) 

● **Super Admin Command Centre** — revenue dashboard, cost-per-lead by city, alert queue, live event feed, plus the modules named in the source spec that nothing currently plans for: Distribution Control, In-house Inventory, Partners, Requirement Board admin view, Content & Slots, Finance, Staff, Automation Monitor, Config, Cities.  
● **Sales Executive panel** — the field-sales tool (route, promoter DB, visit logging, quotations, incentives). Thin source material — only one bullet list exists in the spec, no full SOP document. 

● **Lead Routing Engine** — the organic-lead waterfall connecting Telecaller's output to the Agent ladder and to active-campaign matching. Both the Agent and Telecaller plans currently depend on this as a documented gap. 

● **WhatsApp delivery infrastructure** — the actual provider integration (Twilio / Wati / Meta Cloud) is an open decision across every plan that needs it. 

KNOWN ARCHITECTURAL DECISIONS MADE ALONG THE WAY 

● The codebase's existing SharedLead system (which broadcasts a lead to every agent on a plan tier, and lets multiple sellers accept the same buyer) is being **replaced**, not extended — it directly contradicts the one-buyer-one-agent rule. See the Agent plan's "SharedLead Decision" section. 

● A new RequirementPost model was created for the agent-facing "requirement board" feature, kept deliberately separate from the existing Requirement model (which serves as the Lead entity) to avoid collisions between developers working in parallel.   
● Contact masking (hiding a buyer's phone until an agent accepts) reuses the existing field-level masking pattern already in the codebase — no telephony/call-masking vendor involved. 

WHERE TO GO FOR MORE DETAIL 

● **Business model, pricing, and the rules behind every decision** → document/ folder (start with 0\. DEVELOPER HANDOVER BRIEF and 4\. Document Index and Launch Checklist) ● **Task-by-task build plans, one per role** → this dev\_doc/ folder 

*Prepared: 05 Sep 2026*  
THE PLOT ONE — AGENT MODULE DEVELOPMENT PLAN 

Complete Task-by-Task Plan 

**Based on confirmed flow discussions \+ existing codebase review** 

**Legend:** ✅ EXISTS \| �� MODIFY \| �� NEW 

SCOPE BOUNDARY — READ FIRST 

This plan starts **once a lead is already tiered (Tier 1 / Tier 2\) and has no campaign or in-house match** — i.e. the moment it enters the agent ladder. It does **not** cover: 

● The in-house conditional hold (24h/6h) or campaign matching — owned by a separate **Lead Routing Engine** plan, not yet written. 

● Telecaller qualification (the step that actually assigns Tier 1 vs Tier 2\) — owned by the **Telecaller panel** plan, not yet written. 

This plan assumes those upstream stages hand it a Requirement already carrying tier and an agentRoutingStatus of tier2\_ladder or tier1\_open. Building this module before the routing engine exists means the ladder has to be triggered manually (or by a temporary stub) until that plan lands — flagged again in STILL NEEDS CONFIRMATION. 

THE SHAREDLEAD DECISION (confirmed) 

The codebase already has a working lead-distribution system (SharedLead.js, leadController.js, requirementController.js) that broadcasts a lead to every seller on a plan tier and — for "exact match" leads — lets **multiple sellers simultaneously accept the same buyer**. This directly contradicts the exclusivity rule repeated across every source document (0\. Developer Handover Brief §3.2, 3\. Proposal \- Agents, 5\. SYSTEM BUILD v5.0), which the documents treat as non-negotiable. 

**This plan replaces that exact-match multi-accept path with a new exclusive offer engine (Module 3).** The one part of the old system worth keeping is the \*non-exact-match\* branch's atomic single-winner accept (findOneAndUpdate({status:'pending'})) — that logic is ported into the new LeadOffer accept flow rather than reused in place, since SharedLead has no concept of tier, campaignId, or timed windows. Cutover timing (big-bang vs. phased) is still an open operational decision — see STILL NEEDS CONFIRMATION. 

INDEX

| \#  | Module  | Tasks  | Phase  | Status Breakdown |
| :---- | ----- | :---- | :---- | :---- |
| M1  | Database / Models  | 7 tasks  | P0  | 0 EXISTS · 2 MODIFY · 5 NEW |
| M2  | Authentication & Roles | 2 tasks  | P0  | 0 EXISTS · 1 MODIFY · 1 NEW |
| M3  | Lead Distribution  Engine | 8 tasks  | P0  | 0 EXISTS · 2 MODIFY · 6 NEW |

| \#  | Module  | Tasks  | Phase  | Status Breakdown |
| :---- | ----- | :---- | :---- | :---- |
| M4  | Agent Plan &  Payment | 4 tasks  | P0/P1  | 0 EXISTS · 2 MODIFY · 2 NEW |
| M5  | Wallet & Add-ons  | 4 tasks  | P0/P1  | 0 EXISTS · 0 MODIFY · 4 NEW |
| M6  | Agent Lead  Management | 5 tasks  | P1  | 0 EXISTS · 0 MODIFY · 5 NEW |
| M7  | My Properties \+  Boost | 3 tasks  | P1  | 0 EXISTS · 1 MODIFY · 2 NEW |
| M8  | Requirement Board & Co-Brokerage | 5 tasks  | P1  | 0 EXISTS · 0 MODIFY · 5 NEW |
| M9  | Performance Score  | 2 tasks  | P1/P2  | 0 EXISTS · 0 MODIFY · 2 NEW |
| M10  | Notifications  (Agent) | 4 tasks  | P0/P2  | 0 EXISTS · 0 MODIFY · 4 NEW |
| M11  | Admin — Agent  Management | 4 tasks  | P1  | 0 EXISTS · 1 MODIFY · 3 NEW |
| M12  | Agent Portal Layout  | 3 tasks  | P1  | 0 EXISTS · 0 MODIFY · 3 NEW |
| M13  | Automation / Cron Jobs | 4 tasks  | P2  | 0 EXISTS · 0 MODIFY · 4 NEW |
| M14  | Audit Log  Integration | 1 task  | P0  | 0 EXISTS · 0 MODIFY · 1 NEW |

Summary 

|  | Count |
| :---- | :---- |
| **Total Modules**  | **14** |
| **Total Tasks**  | **56** |
| ✅ EXISTS — no change  | 0 |
| �� MODIFY — change existing code  | 9 |
| �� NEW — build from scratch  | 47 |

Phase Overview

| Phase  | Focus  | Modules Involved  | Task Count |
| :---- | :---- | :---- | :---- |
| **Phase 1 (P0)**  | Core backend — models, offer engine, quota/wallet debit correctness,  push-gate, audit log | M1, M2, M3, M4  (backend), M5 (wallet debit core), M14 | 27 tasks |
| **Phase 2 (P1)**  | UI complete — inbox,  properties, board,  co-brokerage, admin  views, portal | M4 (UI), M6, M7, M8, M9 (UI), M11, M12 | 23 tasks |
| **Phase 3 (P2)**  | Automation & polish — cron jobs, score calc,  reminders | M9 (calc), M10 (partial), M13 | 5 tasks |
| **Phase 4 (P3)**  | WhatsApp push-fallback  | M10 (remainder)  | 1 task |

CONFIRMED AGENT FLOW (Reference) 

1\. Lead reaches the agent ladder → tagged tier2\_ladder or tier1\_open (upstream, out of scope here) 

2\. Tier 2: engine offers to ONE eligible agent at a time, by plan-tier window, 15 min each → Tier 1: engine offers to 3–5 agents at once, 4h, first accept wins 

3\. Agent gets a push notification → opens Lead Detail → phone masked 

4\. Agent accepts → quota or wallet debited (never on offer) → contact revealed → all sibling offers for that lead voided 

5\. Agent calls within 2h → logs status → schedules site visit → OTP verifies the visit 

6\. Deal closes → co-brokerage split if applicable → Deal Registration Certificate issued 

7\. Agent's own listings and their enquiries never touch quota, unless the enquiry came from a paid ad 8\. Agent buys wallet top-ups / Boost My Listing / extra leads whenever they want — no admin approval step 

**Agent never sees:** which campaign (if any) produced a lead, ad spend, cost per lead, targeting, another agent's leads or performance, the unassigned lead pool. 

MODULE 1 — DATABASE / MODELS 

**Module Estimated Time: 5 hr 30 mins (7 tasks)** 

TASK 1.1 — Agent Profile / KYC Model �� NEW 

**Estimated Time:** 45 mins 

**File:** server/models/AgentProfile.js 

**Purpose:** Mirrors the existing BuilderProfile.js pattern (already used for promoters) for the agent side — System Build §6.5 lists "Profile & KYC" as an agent panel screen; none of it exists today. Fields: 

● user (ref: User, required, unique) 

● phonePrimary (String) 

● email (String) 

● reraAgentNumber (String) // ties to launch checklist "RERA agent registration position confirmed"  
● panNumber (String) // encrypted at rest — see Task 1.1 note below 

● experienceYears (Number) 

● languagesKnown \[String\] 

● kycStatus (enum: pending/submitted/approved/rejected, default: pending) 

● kycDocuments \[{ type: String, url: String }\] // e.g. aadhaar, pan, rera\_certificate, photo ● verifiedBy (ref: User) // admin who approved 

● verifiedAt (Date) 

● Timestamps 

**Encryption note:** panNumber must be encrypted at rest per Handover Brief §4 ("Phone and PAN encrypted at rest"). Use field-level encryption (e.g. mongoose-encryption or app-level AES before save), not just restricted API exposure. 

**Open item:** exact mandatory KYC document list isn't specified in the source docs — flagged in STILL NEEDS CONFIRMATION. 

TASK 1.2 — Wallet \+ WalletTransaction Models �� NEW 

**Estimated Time:** 45 mins 

**File:** server/models/Wallet.js, server/models/WalletTransaction.js 

**Purpose:** No wallet model exists anywhere in the codebase today. Pricing V7 §3 requires wallet top-ups, and per-transaction history for dispute resolution (same append-only philosophy as AuditLog). 

Wallet fields: 

● user (ref: User, required, unique) 

● balance (Number, default: 0\) 

● Timestamps 

WalletTransaction fields (append-only — no update/delete, same rule as AuditLog): 

● wallet (ref: Wallet, required) 

● user (ref: User, required) 

● type (enum: topup/debit/refund) 

● amount (Number, required) 

● reason (String) // "Extra Tier1 lead", "Boost My Listing", "Wallet top-up via Razorpay" ● relatedId (ObjectId) // linked LeadOffer / Boost / order id 

● relatedModel (String) 

● balanceAfter (Number) 

● razorpayPaymentId (String) // for top-ups 

● Timestamps (immutable) 

TASK 1.3 — Lead Offer Model �� NEW 

**Estimated Time:** 45 mins 

**File:** server/models/LeadOffer.js 

**Purpose:** The core record of the new exclusive offer engine. Tracks each individual offer of a Requirement to a specific agent, so history of who-was-offered-what survives even after one agent accepts. This is what replaces SharedLead's exact-match multi-accept path. 

Fields: 

● requirement (ref: Requirement, required) 

● agent (ref: User, required)  
● tier (enum: tier1/tier2) 

● offerType (enum: sequential/open) // tier2 \= sequential one-at-a-time, tier1 \= open to 3-5 ● planTierAtOffer (String) // which plan window this belongs to (3999/1999/999/free) ● status (enum: pending/accepted/declined/expired/expired\_by\_other, default: pending) ● offeredAt (Date, default: now) 

● expiresAt (Date) // offeredAt \+ 15min (tier2) or \+4h (tier1) 

● respondedAt (Date) 

● contactRevealed (Boolean, default: false) 

● Timestamps 

**Indexes:** { requirement: 1, status: 1 }, { agent: 1, status: 1 } 

**Critical — one active assignment per lead (Handover Brief §3.2):** 

// Partial unique index — at most ONE accepted offer may ever exist per requirement LeadOfferSchema.index( 

 { requirement: 1 },   
 { unique: true, partialFilterExpression: { status: 'accepted' } } ); 

TASK 1.4 — Modify Requirement Model — Agent Routing Fields �� MODIFY **Estimated Time:** 30 mins   
**File:** server/models/Requirement.js (already touched by the Promoter plan's Task 1.3 — this is additive) **Add:** 

● agentRoutingStatus (enum: 

not\_started/in\_house\_hold/campaign\_matched/tier2\_ladder/tier1\_open/agent\_assigned/inhouse\_closed /expired\_no\_taker, default: not\_started) 

● assignedAgent (ref: User) // denormalized pointer to the currently accepted agent, kept in sync with LeadOffer 

● ladderStartedAt (Date) 

**No forward/share/transfer function:** no field or endpoint may set assignedAgent to anyone other than the one agent recorded on the matching LeadOffer(status: 'accepted'). Decline or expiry only ever advances the SAME requirement to the next offer — it never duplicates it to two agents at once (Tier 1's simultaneous 3–5 is the one designed exception, and even there only one can end up accepted). 

**Reminder:** a campaignId\-bearing requirement may never reach tier2\_ladder/tier1\_open unless project.releaseToAgents \= true (Task 1.5). 

TASK 1.5 — Modify Property Model — Release-to-Agents Toggle �� MODIFY **Estimated Time:** 30 mins   
**File:** server/models/Property.js 

**Add:** 

● releaseToAgents (Boolean, default: false) // System Build Part 1: "default OFF, requested as a service. Never automatic." 

● agentNetworkSize (Number) // 5 / 15 / 30 by promoter's campaign plan 

TASK 1.6 — Requirement Board Post Model �� NEW 

**Estimated Time:** 1 hr 30 mins  
**File:** server/models/RequirementPost.js 

**Purpose:** The agent-facing "post a wanted-property, others respond with properties" feature (System Build §6.5; Agent Proposal). **Deliberately a separate model from \`Requirement.js\`** (the Lead entity) — confirmed decision, since the Promoter branch is developing in parallel on Requirement.js and this avoids any merge collision or semantic confusion between "a lead" and "a board post." 

Fields: 

● postedBy (ref: User, required) // agent 

● area, minBudget, maxBudget, propertyType, usageType, notes 

● status (enum: open/fulfilled/closed, default: open) 

● responses: \[{ respondedBy: ref User, property: ref Property, message: String, respondedAt: Date }\] ● Timestamps 

**Rule (Agent Proposal):** "Builders and other agents respond with properties, never asking for your buyer. Your client stays yours." Enforce: a response may only ever link a Property, never a counter-requirement or the poster's buyer contact. 

TASK 1.7 — Co-Brokerage Model �� NEW 

**Estimated Time:** 45 mins 

**File:** server/models/CoBrokerage.js 

**Purpose:** "Work a deal with another agent, register it together, split it however you agree. We take nothing." (Agent Proposal) 

Fields: 

● requirement (ref: Requirement) 

● agents: \[{ agent: ref User, splitPercent: Number }\] 

● registeredAt (Date) 

● dealStatus (enum: registered/site\_visit/closed\_won/closed\_lost) 

● certificateIssued (Boolean, default: false) 

● Timestamps 

MODULE 2 — AUTHENTICATION & ROLES 

**Module Estimated Time: 1 hr 30 mins (2 tasks)** 

TASK 2.1 — Agent Role Guard Middleware �� NEW 

**Estimated Time:** 1 hr 

**File:** server/middleware/agentMiddleware.js 

Mirrors the existing promoterMiddleware.js pattern exactly: 

const isAgent \= async (req, res, next) \=\> {   
 const user \= await User.findById(req.user.\_id).populate('businessType');  if (\!user.businessType \|\| user.businessType.name \!== 'Agent') {  return res.status(403).json({ message: 'Agent access only' });  } 

 next();   
}; 

**Use on:** all agent-specific API routes. 

TASK 2.2 — Push Permission Mandatory Before Paid Plan Activation �� MODIFY  
**Estimated Time:** 30 mins 

**File:** server/controllers/subscriptionController.js (verifyPayment — already generic across business types) 

**Add validation:** for businessType \=== 'Agent' and a non-free plan, block activation unless a PushSubscription already exists for req.user.\_id. Handover Brief §5: "An agent cannot activate a paid plan without granting it." Return a clear error directing the agent to grant push permission first. 

MODULE 3 — LEAD DISTRIBUTION ENGINE 

**Module Estimated Time: 9 hr 30 mins (8 tasks)** 

TASK 3.1 — Tier 2 Sequential Offer Job �� NEW 

**Estimated Time:** 2 hr 

**File:** server/utils/agentLadderEngine.js 

**Trigger:** Requirement.agentRoutingStatus \= 'tier2\_ladder' and no accepted LeadOffer exists yet. 

// Window order per Pricing V7 §3: "Tier 2 window \| 4th \| 3rd \| 2nd \| 1st" const windowOrder \= \['3999', '1999', '999', 'free'\]; // 1st crack \-\> last crack 

// Pick ONE eligible agent in the current window:   
// \- active subscription at that plan tier   
// \- monthly quota not exhausted (or has wallet-purchased Tier2 credit) // \- daily accept cap not exhausted (Task 3.6) 

// \- AgentProfile.kycStatus \=== 'approved' 

createLeadOffer({ requirement, agent, tier: 'tier2', offerType: 'sequential',  planTierAtOffer: currentWindow, expiresAt: now \+ 15\*60\*1000 }); sendPushNotification(agent, { title: 'New Ready-Buyer Lead', ... }); 

On expiry with no accept → advance to next eligible agent in the same window, then the next window, per Task 3.5. 

TASK 3.2 — Tier 1 Open Offer Job �� NEW 

**Estimated Time:** 45 mins 

**File:** server/utils/agentLadderEngine.js 

**Trigger:** Requirement.agentRoutingStatus \= 'tier1\_open'. 

Select 3–5 eligible agents (priority order per plan's Tier1 window field, but offered **simultaneously**, not sequentially) → create one LeadOffer per agent, all status: 'pending', expiresAt: now \+ 4h, phone masked in every one. First accept wins (Task 3.3); the rest are voided automatically. 

TASK 3.3 — Accept Lead Offer API �� NEW 

**Estimated Time:** 2 hr 

**File:** server/controllers/leadOfferController.js 

**Route:** PUT /api/agent/leads/offers/:offerId/accept 

Step 1: Atomically claim the offer:   
 LeadOffer.findOneAndUpdate(   
 { \_id: offerId, agent: req.user.\_id, status: 'pending', expiresAt: { \$gt: new Date() } }, 

 { status: 'accepted', respondedAt: new Date(), contactRevealed: true }  ) 

 // If null \-\> 409 "This lead is no longer available" (covers race \+ expiry)  
Step 2: Requirement.assignedAgent \= agent; agentRoutingStatus \= 'agent\_assigned' Step 3: Daily accept cap check (Task 3.6) — BEFORE Step 1, reject early if exceeded 

Step 4: Debit — ONLY here, never on offer (Handover Brief §3.3):  \- "other lead" (Tier1) \-\> decrement agent's monthly quota, unless using a wallet-purchased 

 lead credit, then debit wallet instead   
 \- "guaranteed requirement lead" (Tier2) \-\> decrement guaranteedRequirementLeads counter 

Step 5: Void all sibling pending LeadOffers for the same requirement \-\> 'expired\_by\_other' 

Step 6: Write AuditLog: LEAD\_OFFER\_ACCEPTED 

Step 7: Return full requirement contact details (now unmasked) 

TASK 3.4 — Decline Lead Offer API �� NEW 

**Estimated Time:** 1 hr 

**File:** server/controllers/leadOfferController.js 

**Route:** PUT /api/agent/leads/offers/:offerId/decline 

Sets status: 'declined'. **Never** touches quota or wallet — declines are free. Immediately triggers the next step of the ladder (advance Tier 2 window, or simply remove this agent from the Tier 1 pool — the others keep racing). 

TASK 3.5 — Offer Expiry Sweeper (Cron) �� NEW 

**Estimated Time:** 1 hr 

**File:** server/utils/cronJobs.js 

**Frequency:** every 1 minute (Tier 2 windows are only 15 minutes — needs finer granularity than the campaign-pacing cron's daily cycle). 

Finds LeadOffer{status:'pending', expiresAt \<= now} → marks expired. Tier 2 → advances to next agent/window. Tier 1 → if all 3–5 expire with no accept, agentRoutingStatus \= 'expired\_no\_taker', which hands the requirement back to the (out-of-scope) in-house fallback. 

TASK 3.6 — Daily Accept Cap Enforcement �� NEW 

**Estimated Time:** 45 mins 

**File:** part of the accept API (Task 3.3), before Step 1 

const acceptedToday \= await LeadOffer.countDocuments({   
 agent: req.user.\_id, status: 'accepted',   
 respondedAt: { \$gte: startOfToday }   
});   
if (acceptedToday \>= plan.dailyAcceptCap) {   
 return res.status(403).json({ message: \`Daily accept limit (\${plan.dailyAcceptCap}) reached.\` }); 

} 

Caps per plan (Pricing V7 §3): Free \= 1, ₹999 \= 3, ₹1,999 \= 6, ₹3,999 \= 10\. 

TASK 3.7 — Own-Listing Enquiry Free/Paid-Ad Exception �� MODIFY  
**Estimated Time:** 1 hr 15 mins 

**File:** server/models/Enquiry.js, server/controllers/enquiryController.js 

**Add to Enquiry model:** 

● paidAdSourced (Boolean, default: false) // mirrors leads.paidAdSourced from Pricing V7 §3 **Logic:** an enquiry on an agent's own listing never touches quota — **except** when paidAdSourced \= true (the promoter/platform ran a paid ad for that listing), in which case it debits quota exactly like Task 3.3 Step 4\. 

TASK 3.8 — Deprecate SharedLead Exact-Match Path �� MODIFY / DEPRECATE **Estimated Time:** 45 mins   
**File:** server/controllers/leadController.js, server/controllers/requirementController.js 

Retire once the new engine is verified in production: 

● getSharedLeads, acceptLead (exact-match branch), rejectLead, updateLeadStatus ● shareRequirement, internalShareLeadWithPlanName, triggerLeadSharingTimer, stopLeadSharingTimer, checkRequirementExpiry 

The non-exact-match branch's atomic single-winner accept pattern is ported into Task 3.3 rather than reused in place — SharedLead has no tier, campaignId, or timed-window concept to build on. **Cutover timing (hard replace vs. phased) is not decided — see STILL NEEDS CONFIRMATION.** 

MODULE 4 — AGENT PLAN & PAYMENT 

**Module Estimated Time: 3 hr 30 mins (4 tasks)** 

TASK 4.1 — Agent Plan Selection — Frontend �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/agent/pages/plans/SelectPlan.jsx 

┌──────┬──────────┬──────────┬──────────┐   
│ FREE │ ₹999 │ ₹1,999 ⭐│ ₹3,999 ��│   
└──────┴──────────┴──────────┴──────────┘   
Guaranteed requirement leads: 0 / 0 / 2 / 5   
Daily accept cap: 1 / 3 / 6 / 10   
Free listings: 0 / 2 / 5 / 10 

TASK 4.2 — Extend createOrder/verifyPayment for Agent Business Type �� MODIFY **Estimated Time:** 30 mins   
**File:** server/controllers/subscriptionController.js 

Already generic across business types. Add: on first-ever Agent subscription for a user, create their Wallet document if one doesn't exist. Wire in the push-permission-mandatory gate from Task 2.2. 

TASK 4.3 — Agent Plan Fields on SubscriptionPlan �� MODIFY **Estimated Time:** 30 mins   
**File:** server/models/SubscriptionPlan.js 

**Add** (alongside the promoter-side committedMinimum/tier2Minimum from the Admin plan's Task 7.1): ● guaranteedRequirementLeads (Number) // 0/0/2/5   
● dailyAcceptCap (Number) // 1/3/6/10  
● tier2WindowOrder (Number) // 4/3/2/1, lower \= earlier in the ladder 

● freeListingsAllowed (Number) // 0/2/5/10 

● browseInventoryLimit (Number) // 3/8/15/-1 (unlimited) 

● networkConnectionsLimit (Number) // 0/1/3/-1 

● postRequirementsPerMonth (Number) // 0/0/2/-1 

● coBrokerageEnabled (Boolean) 

TASK 4.4 — Agent Billing Page — Frontend �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/agent/pages/plans/Billing.jsx 

Plan status, payment history, quota used/remaining, wallet balance summary link. 

MODULE 5 — WALLET & ADD-ONS 

**Module Estimated Time: 5 hr (4 tasks)** 

TASK 5.1 — Wallet Top-up API �� NEW 

**Estimated Time:** 1 hr 

**File:** server/controllers/walletController.js 

Razorpay order \+ verify for a top-up amount → credits Wallet.balance → writes 

WalletTransaction(type: 'topup'). 

TASK 5.2 — Wallet-Funded Purchases �� NEW 

**Estimated Time:** 2 hr 

**File:** server/controllers/walletController.js 

Extra Tier 1 ₹549 · 5-pack ₹2,499 · Tier 2 ₹1,499 · 3-pack ₹3,999 · area priority ₹1,500/mo. Each debits the wallet and writes a WalletTransaction. Lead-packs grant wallet lead credits **separate from plan quota — these never expire** (Agent Proposal: "Wallet leads never expire"). 

TASK 5.3 — Boost My Listing Purchase �� NEW 

**Estimated Time:** 45 mins 

**File:** server/controllers/walletController.js or a dedicated boostController.js 

₹2,999, 7-day commitment of 10–15 enquiries on ONE of the agent's own properties. Per the Visibility Rules doc's "Agent with a Boost" exception, the agent must see outcomes for this specific boost (enquiries delivered vs. 10–15 committed, days remaining, views) but no mechanics — same split as a promoter campaign, just scoped to one listing. 

**Open item:** reuse the Campaign model (agent-as-promoter) or build a lighter BoostRecord model — flagged in STILL NEEDS CONFIRMATION. 

TASK 5.4 — Wallet Balance & Transaction History — Frontend �� NEW **Estimated Time:** 1 hr 15 mins   
**File:** client/src/modules/agent/pages/wallet/Wallet.jsx 

MODULE 6 — AGENT LEAD MANAGEMENT  
**Module Estimated Time: 5 hr (5 tasks)** 

TASK 6.1 — Lead Inbox API �� NEW 

**Estimated Time:** 1 hr 

**File:** server/controllers/leadOfferController.js 

**Route:** GET /api/agent/leads?view=offers\|mine\|closed 

TASK 6.2 — Lead Detail API (masked until accept) �� NEW 

**Estimated Time:** 1 hr 

**File:** server/controllers/leadOfferController.js 

Reuses the exact masking pattern already working in leadController.js's getSharedLeads (fullName: "Contact Masked", phoneNumber: "XXXXXXXXXX" until contactRevealed), confirmed as the approach to follow — field-level only, no telephony vendor. 

TASK 6.3 — Update Lead Status (Agent) �� NEW 

**Estimated Time:** 45 mins 

**File:** server/controllers/leadOfferController.js 

Same status-transition pattern already built for promoters (pending → contacted → site\_visit\_scheduled → visited → interested/not\_interested → closed\_won/lost), scoped to the agent's own accepted leads only. 

TASK 6.4 — Site Visit OTP Verification �� NEW 

**Estimated Time:** 45 mins 

**File:** server/controllers/leadOfferController.js 

Reuses the existing OTP mechanism already on User.js (otp/otpExpires fields, currently used for login) — applied to the **buyer's** phone instead, to verify a site visit actually happened. 

TASK 6.5 — Lead Inbox & Detail — Frontend �� NEW 

**Estimated Time:** 1 hr 30 mins 

**File:** client/src/modules/agent/pages/leads/LeadInbox.jsx, LeadDetail.jsx 

MODULE 7 — MY PROPERTIES \+ BOOST 

**Module Estimated Time: 3 hr (3 tasks)** 

TASK 7.1 — Post Property (Agent, plan-limited) �� MODIFY 

**Estimated Time:** 30 mins 

**File:** server/controllers/propertyController.js 

**Note — opposite of the Promoter change:** the Promoter plan removed the listing limit entirely (unlimited, free). For agents, the limit is **not** unlimited — it's SubscriptionPlan.freeListingsAllowed (0/2/5/10). Restore a limit check here, but source the number from the plan field instead of a hardcoded constant. 

TASK 7.2 — My Properties Page (Agent) — Frontend �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/agent/pages/properties/MyProperties.jsx  
TASK 7.3 — Boost My Listing — Frontend Flow �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/agent/pages/properties/BoostListing.jsx 

MODULE 8 — REQUIREMENT BOARD & CO-BROKERAGE **Module Estimated Time: 7 hr (5 tasks)** 

TASK 8.1 — Post Requirement API �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** server/controllers/requirementPostController.js 

Uses the RequirementPost model (Task 1.6). Enforces postRequirementsPerMonth plan limit. 

TASK 8.2 — Respond to Requirement API �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** server/controllers/requirementPostController.js 

A response links only a Property — never the poster's buyer contact. 

TASK 8.3 — Requirement Board — Frontend �� NEW 

**Estimated Time:** 1 hr 30 mins 

**File:** client/src/modules/agent/pages/requirements/RequirementBoard.jsx 

TASK 8.4 — Co-Brokerage Registration API �� NEW 

**Estimated Time:** 1 hr 

**File:** server/controllers/coBrokerageController.js 

Uses the CoBrokerage model (Task 1.7). 

TASK 8.5 — Deal Registration Certificate Generator �� NEW **Estimated Time:** 2 hr   
**File:** server/utils/certificateGenerator.js 

On dealStatus: 'closed\_won', generates a certificate naming the agent, buyer and property. Writes AuditLog: DEAL\_CLOSED / CERTIFICATE\_ISSUED. 

MODULE 9 — PERFORMANCE SCORE 

**Module Estimated Time: 2 hr 15 mins (2 tasks)** 

TASK 9.1 — Performance Score Calculation (Cron) �� NEW 

**Estimated Time:** 1 hr 

**File:** server/utils/cronJobs.js 

Nightly. Inputs: offer response speed, visit-log completion rate, close rate. Feeds back into Task 3.1's agent-selection logic as the tie-break among agents in the same plan-tier window — Agent Proposal: "score decides who gets first refusal on ready buyers."  
TASK 9.2 — Performance Score — Frontend �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/agent/pages/Performance.jsx 

Agent sees their own score and what drives it — never another agent's score (Visibility Rules doc). MODULE 10 — NOTIFICATIONS (AGENT)   
**Module Estimated Time: 3 hr 15 mins (4 tasks)** 

TASK 10.1 — New Lead Offer Push Notification �� NEW 

**Estimated Time:** 1 hr 

**File:** server/utils/notificationService.js 

Reuses the existing ✅ sendPushNotification utility (server/utils/pushNotification.js) — already functional, VAPID-configured, handles legacy \+ new subscription models. 

TASK 10.2 — Offer Expiring Soon Reminder �� NEW 

**Estimated Time:** 45 mins 

Push at the halfway point of the 15-min (Tier 2\) / 4h (Tier 1\) window. 

TASK 10.3 — Push-Down WhatsApp Fallback (after 10 min) �� NEW **Estimated Time:** 45 mins   
Per System Build Part 4.1/Part 8\. **Blocked on the same WhatsApp provider decision already open in the Promoter plan** (Twilio / Wati / Meta Cloud) — Phase 4, later. 

TASK 10.4 — Quota / Wallet Low-Balance Alerts �� NEW 

**Estimated Time:** 45 mins 

MODULE 11 — ADMIN: AGENT MANAGEMENT **Module Estimated Time: 2 hr 45 mins (4 tasks)** 

TASK 11.1 — Agent KYC Review Queue (Admin) �� NEW 

**Estimated Time:** 45 mins 

**File:** client/src/modules/admin/pages/agents/KycQueue.jsx 

Approve/reject AgentProfile.kycStatus. 

TASK 11.2 — Agent List & Detail (Admin) �� MODIFY 

**Estimated Time:** 30 mins 

**File:** client/src/modules/admin/pages/SellerList.jsx (extend, mirroring the promoter-side pattern) or a new AgentList.jsx 

Shows plan, wallet balance, quota used, performance score, accepted leads. 

TASK 11.3 — Manual Quota/Wallet Adjustment (Admin) �� NEW **Estimated Time:** 45 mins  
**File:** server/controllers/agentController.js 

For goodwill credits and dispute resolution — every adjustment writes to AuditLog. 

TASK 11.4 — Agent Ladder Monitor (Admin) �� NEW 

**Estimated Time:** 45 mins 

**File:** client/src/modules/admin/pages/agents/LadderMonitor.jsx 

Live view of pending LeadOffers, which window each is in, expiry countdowns. This is the "Distribution Control" panel named in System Build §6.1's Super Admin module list. 

MODULE 12 — AGENT PORTAL LAYOUT 

**Module Estimated Time: 3 hr 45 mins (3 tasks)** 

TASK 12.1 — Agent Portal Layout �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/agent/layout/AgentLayout.jsx 

THE PLOT ONE   
──────────────   
�� Lead Inbox   
�� My Properties   
�� Requirement Board   
�� Co-Brokerage   
�� Performance   
�� Plan & Wallet   
�� Profile & KYC   
──────────────   
�� Notifications   
�� Logout 

TASK 12.2 — Agent Home Dashboard �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/agent/pages/Dashboard.jsx 

TASK 12.3 — Agent Routes Setup �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/agent/AgentRoutes.jsx 

/agent/dashboard   
/agent/leads/inbox   
/agent/leads/:offerId   
/agent/properties   
/agent/properties/add   
/agent/requirements   
/agent/requirements/post   
/agent/co-brokerage   
/agent/performance   
/agent/wallet   
/agent/plans   
/agent/profile  
MODULE 13 — AUTOMATION / CRON JOBS 

**Module Estimated Time: 3 hr 15 mins (4 tasks)** 

TASK 13.1 — Ladder Engine Cron �� NEW 

**Estimated Time:** 1 hr 

Consolidates Tasks 3.1/3.2/3.5 into the scheduled runner — every 1 minute. 

TASK 13.2 — Daily Accept Cap Reset �� NEW 

**Estimated Time:** 45 mins 

Midnight — implicit via the respondedAt \>= startOfToday query in Task 3.6, but worth a lightweight audit sweep to confirm no stale counters. 

TASK 13.3 — Monthly Quota Reset �� NEW 

**Estimated Time:** 45 mins 

On each agent's own subscription renewal date (not calendar month) — ties to the existing endDate\-based Subscription cycle already used for promoters. 

TASK 13.4 — Performance Score Nightly Recompute �� NEW 

**Estimated Time:** 45 mins 

Consolidates Task 9.1 into the scheduled runner. 

MODULE 14 — AUDIT LOG INTEGRATION 

**Module Estimated Time: 45 mins (1 task)** 

TASK 14.1 — Audit Events (Agent Module) �� NEW 

**Estimated Time:** 45 mins 

**File:** uses the existing ✅ writeAudit utility (server/utils/auditLogger.js, built in the Promoter plan) Events to log:   
LEAD\_OFFERED → when an offer is created   
LEAD\_OFFER\_EXPIRED → offer times out   
LEAD\_OFFER\_ACCEPTED → agent accepts   
LEAD\_OFFER\_DECLINED → agent declines   
QUOTA\_DEBITED → on accept   
WALLET\_TOPUP → Razorpay top-up verified   
WALLET\_DEBIT → wallet-funded purchase   
BOOST\_PURCHASED → Boost My Listing bought   
KYC\_SUBMITTED / KYC\_APPROVED / KYC\_REJECTED   
CO\_BROKERAGE\_REGISTERED   
DEAL\_CLOSED / CERTIFICATE\_ISSUED   
REQUIREMENT\_POSTED 

PHASE PLAN 

PHASE 1 — Core Backend (Build First)

| Module  | Tasks  | Priority |
| :---- | :---- | :---- |
| Database Models  | 1.1 to 1.7  | �� P0 |
| Auth Guard \+ Push Gate  | 2.1, 2.2  | �� P0 |
| Lead Distribution Engine (full)  | 3.1 to 3.8  | �� P0 |
| Plan & Payment (backend)  | 4.2, 4.3  | �� P0 |
| Wallet Core (top-up \+ debit)  | 5.1, 5.2  | �� P0 |
| Audit Log Events  | 14.1  | �� P0 |

PHASE 2 — UI Complete 

| Module  | Tasks  | Priority |
| ----- | :---- | :---- |
| Plan Selection \+ Billing UI  | 4.1, 4.4  | �� P1 |
| Boost \+ Wallet UI  | 5.3, 5.4  | �� P1 |
| Agent Lead Management (full)  | 6.1 to 6.5  | �� P1 |
| My Properties \+ Boost flow  | 7.1 to 7.3  | �� P1 |
| Requirement Board & Co-Brokerage  | 8.1 to 8.5  | �� P1 |
| Performance UI  | 9.2  | �� P1 |
| Admin — Agent Management  | 11.1 to 11.4  | �� P1 |
| Agent Portal Layout  | 12.1 to 12.3  | �� P1 |

PHASE 3 — Automation & Polish 

| Module  | Tasks  | Priority |
| :---- | :---- | :---- |
| Performance Score Calc  | 9.1  | �� P2 |
| Offer-expiring / low-balance alerts  | 10.2, 10.4  | �� P2 |
| Cron consolidation  | 13.1 to 13.4  | �� P2 |

PHASE 4 — Later

| Module  | Tasks  | Priority |
| :---- | :---- | :---- |
| WhatsApp push-fallback  | 10.3  | �� P3 |

COMPLETE TASK COUNT 

| Status  | Count |
| :---- | :---- |
| ✅ EXISTS — no change  | 0 |
| �� MODIFY — existing code changes  | 9 |
| �� NEW — build from scratch  | 47 |
| **Total**  | **56 tasks** |

STILL NEEDS CONFIRMATION 

| Question  | Blocks Task |
| :---- | :---- |
| Exact mandatory KYC document list for agent onboarding | 1.1, 11.1 |
| Boost My Listing — reuse Campaign model  (agent-as-promoter) or a lighter BoostRecord model? | 5.3 |
| WhatsApp API provider (Twilio / Wati / Meta Cloud) — same open item as the Promoter plan | 10.3 |
| SharedLead cutover timing — hard replace on go-live, or a phased/dual-run window for in-flight  subscriptions? | 3.8 |
| Lead Routing Engine / Telecaller plan not yet written — this module assumes leads already arrive tiered. Until that plan exists, Tier 1/2 assignment needs a manual/stub trigger for testing | 3.1, 3.2 |
| Is a lightweight version of Module 3 needed for launch before the full multi-window ladder (e.g. just Tier 1 open-offer, no Tier 2 sequencing) to match a "sell manually first" timeline like the Promoter plan's CSV-first approach? | 3.1–3.6 |

*Development Plan prepared: 05 Sep 2026* 

*Flow confirmed through discussion — ready for schema review*  
THE PLOT ONE — TELECALLER MODULE DEVELOPMENT PLAN 

Complete Task-by-Task Plan 

**Based on confirmed flow discussions \+ existing codebase review** 

**Legend:** ✅ EXISTS \| �� MODIFY \| �� NEW 

SCOPE BOUNDARY — READ FIRST 

Confirmed with you before drafting: 

● **Inbound Queue works off \`Requirement\` only.** WhatsappLead, Enquiry and RequestCall stay separate collections for now — not unified into one queue in this plan. That's a known gap for a later lead-unification task, not solved here. 

● **In-house inventory CRUD/sourcing is a separate, not-yet-written module.** This plan adds the minimum needed on Property (a flag) so the pitch queue can match against existing in-house listings — it does not build admin tooling to create/track/source that inventory (owner mandates, brokerage-only listings, lapsed subscribers, block deals, resale, bank auction). 

● **Organic-lead-to-active-campaign matching is out of scope here too** — same boundary the Agent plan drew around its "Lead Routing Engine" dependency. This plan covers qualification (assigning Tier 1/Tier 2), the in-house hold/pitch/release cycle, the Tier 2 in-house catch-all, verification, and callbacks. Once a lead is released from telecaller (no in-house match, or pitched-and-declined), the next step — matching it against an active paying campaign, or handing it to the Agent ladder — belongs to that still-unwritten Lead Routing Engine, not here. 

● **The WhatsApp bot's role in "Qualify (bot \+ telecaller)"** (Business Flow doc) isn't built anywhere in this plan — the qualification form here assumes a human telecaller does the qualifying call. If a bot pre-qualification step is wanted before this, it's a separate scope addition — flagged again in STILL NEEDS CONFIRMATION. 

WHAT'S NEW IN THE CODEBASE FOR THIS ROLE 

Telecaller doesn't exist as a role at all yet — seeded roles are agent, builder, owner, admin, user, seller (seedRoles.js). Unlike Promoter/Agent, Telecaller is **internal staff**, not a businessType\-driven external account — no self-registration, an admin creates the account. 

INDEX

| \#  | Module  | Tasks  | Phase  | Status Breakdown |
| :---- | ----- | :---- | :---- | :---- |
| M1  | Database / Models  | 5 tasks  | P0  | 0 EXISTS · 3 MODIFY · 2 NEW |
| M2  | Authentication & Roles | 2 tasks  | P0  | 0 EXISTS · 0 MODIFY · 2 NEW |
| M3  | Qualification &  In-House Engine | 6 tasks  | P0  | 0 EXISTS · 1 MODIFY · 5 NEW |

| \#  | Module  | Tasks  | Phase  | Status Breakdown |
| :---- | :---- | :---- | :---- | :---- |
| M4  | Tier 2 In-House  Catch-All | 2 tasks  | P1  | 0 EXISTS · 0 MODIFY · 2 NEW |
| M5  | Verification &  Invalid-Lead  Handling | 3 tasks  | P1  | 0 EXISTS · 0 MODIFY · 3 NEW |
| M6  | Callbacks  | 3 tasks  | P1  | 0 EXISTS · 0 MODIFY · 3 NEW |
| M7  | Telecaller Panel UI  | 6 tasks  | P1  | 0 EXISTS · 0 MODIFY · 6 NEW |
| M8  | Notifications  (Telecaller) | 3 tasks  | P2  | 0 EXISTS · 0 MODIFY · 3 NEW |
| M9  | Admin — Telecaller Management | 3 tasks  | P1  | 0 EXISTS · 0 MODIFY · 3 NEW |
| M10  | Telecaller Portal  Layout | 2 tasks  | P1  | 0 EXISTS · 0 MODIFY · 2 NEW |
| M11  | Automation / Cron Jobs | 2 tasks  | P2  | 0 EXISTS · 0 MODIFY · 2 NEW |
| M12  | Audit Log  Integration | 1 task  | P0  | 0 EXISTS · 0 MODIFY · 1 NEW |

Summary 

|  | Count |
| :---- | :---- |
| **Total Modules**  | **12** |
| **Total Tasks**  | **38** |
| ✅ EXISTS — no change  | 0 |
| �� MODIFY — change existing code  | 4 |
| �� NEW — build from scratch  | 34 |

Phase Overview

| Phase  | Focus  | Modules Involved  | Task Count |
| :---- | :---- | :---- | :---- |
| **Phase 1 (P0)**  | Core backend — models, role guard, qualification \+ in-house hold engine, audit log | M1, M2, M3, M12  | 14 tasks |

| Phase  | Focus  | Modules Involved  | Task Count |
| :---- | :---- | :---- | :---- |
| **Phase 2 (P1)**  | UI complete — catch-all, verification, callbacks, panel screens, admin  management, portal | M4, M5, M6, M7, M9, M10 | 19 tasks |
| **Phase 3 (P2)**  | Automation & polish — reminders, stale-queue alerts | M8, M11  | 5 tasks |

CONFIRMED TELECALLER FLOW (Reference) 

1\. Lead arrives (ad/reel/website/call/walk-in) → created as a Requirement, appears in Inbound Queue, oldest first 

2\. Telecaller opens Qualification Form → system auto-suggests Tier 1/Tier 2, telecaller confirms or overrides with a reason 

3\. If the Requirement already carries a campaignId (CSV-imported) → telecaller still calls and appends qualification notes, but routing is already locked to that promoter — no hold, no in-house pitch 

4\. Otherwise (organic) → check in-house inventory match: no match → skip hold, release immediately for the next stage (out of scope here); match found → HOLD (Tier 1 \= 24h, Tier 2 \= 6h), matching listing shown on the same screen 

5\. Telecaller pitches the in-house listing → interested → closes as an in-house deal (2–3% brokerage) → not interested / no answer → **RELEASE IMMEDIATELY**, never wait out the clock 

6\. If a lead comes back later having exhausted the entire Agent ladder with no acceptance → surfaces in the Tier 2 In-House queue, highest priority, telecaller's own brokerage 

7\. Verification tasks: confirm site visits happened, confirm closures with the buyer directly, review invalid-lead claims from promoters (48h window) 

8\. Callbacks scheduled with reminders; My Stats shows calls, qualified, converted vs target MODULE 1 — DATABASE / MODELS   
**Module Estimated Time: 3 hr (5 tasks)** 

TASK 1.1 — Modify Requirement — Qualification & In-House Hold Fields �� MODIFY 

**Estimated Time:** 30 mins 

**File:** server/models/Requirement.js (already touched by the Promoter and Agent plans — additive here) **Add:** 

● qualifiedTier (enum: tier1/tier2) // set here for organic leads; CSV-imported campaign leads already default to tier1 per the Promoter plan and aren't re-tiered 

● qualificationNotes (String) 

● qualifiedBy (ref: User) // telecaller 

● qualifiedAt (Date) 

● inHouseHoldStatus (enum: 

not\_applicable/holding/pitched\_interested/pitched\_not\_interested/released, default: not\_applicable)  
● inHouseHoldExpiresAt (Date) 

● matchedInHouseProperty (ref: Property) 

● routingStage (enum: 

awaiting\_qualification/in\_house\_hold/awaiting\_campaign\_match/closed\_in\_house, default: awaiting\_qualification) 

**Handoff point:** when routingStage becomes awaiting\_campaign\_match, this module's job on that lead is done — the (not-yet-written) Lead Routing Engine picks it up from there. 

TASK 1.2 — Telecaller Role \+ Staff Target Fields �� MODIFY 

**Estimated Time:** 30 mins 

**File:** server/scripts/seedRoles.js, server/models/User.js 

Add "telecaller" to the seeded roles list. Add to User.js: 

● dailyCallTarget (Number) 

● dailyQualifyTarget (Number) 

● dailyConvertTarget (Number) 

Admin-settable per telecaller (Task 9.2) — feeds "My Stats vs target" (Task 7.6). No target numbers are specified anywhere in the source docs, so these are configurable fields rather than hardcoded constants. 

TASK 1.3 — Callback Model �� NEW 

**Estimated Time:** 45 mins 

**File:** server/models/Callback.js 

Fields: 

● requirement (ref: Requirement, required) 

● telecaller (ref: User, required) 

● scheduledAt (Date, required) 

● status (enum: scheduled/completed/missed, default: scheduled) 

● notes (String) 

● Timestamps 

TASK 1.4 — Invalid Lead Claim Model �� NEW 

**Estimated Time:** 45 mins 

**File:** server/models/InvalidLeadClaim.js 

**Purpose:** backs the promoter commitment "replacement of any invalid lead reported within 48 hours" (Proposal \- Promoters). 

Fields: 

● requirement (ref: Requirement, required) 

● campaign (ref: Campaign) 

● claimedBy (ref: User, required) // promoter 

● reason (String, required) 

● status (enum: pending/approved/rejected, default: pending) 

● reviewedBy (ref: User) // telecaller or admin 

● reviewedAt (Date) 

● Timestamps  
TASK 1.5 — In-House Inventory Flag on Property �� MODIFY 

**Estimated Time:** 30 mins 

**File:** server/models/Property.js 

**Add (minimum only — full sourcing/CRUD is the deferred separate module):** 

● isInHouseInventory (Boolean, default: false) 

MODULE 2 — AUTHENTICATION & ROLES 

**Module Estimated Time: 1 hr 45 mins (2 tasks)** 

TASK 2.1 — Telecaller Role Guard Middleware �� NEW 

**Estimated Time:** 1 hr 

**File:** server/middleware/telecallerMiddleware.js 

Unlike promoterMiddleware.js/agentMiddleware.js (which check businessType), Telecaller is staff — checked via role\_id: 

const isTelecaller \= async (req, res, next) \=\> {   
 const user \= await User.findById(req.user.\_id).populate('role\_id');  if (\!user.role\_id \|\| user.role\_id.role\_name \!== 'telecaller') {  return res.status(403).json({ message: 'Telecaller access only' });  } 

 next();   
}; 

TASK 2.2 — Admin: Create Telecaller Staff Account �� NEW 

**Estimated Time:** 45 mins 

**File:** server/controllers/userController.js (extend existing staff-creation path, or add one if none exists) Admin-only. No OTP self-registration for this role — an admin creates the account directly with role\_id: 'telecaller'. 

MODULE 3 — QUALIFICATION & IN-HOUSE ENGINE **Module Estimated Time: 8 hr 15 mins (6 tasks)** 

TASK 3.1 — Qualification Submit API �� NEW 

**Estimated Time:** 2 hr 

**File:** server/controllers/telecallerController.js 

**Route:** PUT /api/telecaller/requirements/:id/qualify 

Body: { qualifiedTier: 'tier1'\|'tier2', qualificationNotes, overrideReason? } 

Auto-suggestion shown to the telecaller before they submit:   
 \- budget confirmed AND needTimeframe \<= 30 days \-\> suggest tier2  \- otherwise \-\> suggest tier1 

 (telecaller can override; if overriding the suggestion, overrideReason is required) 

On submit:   
 requirement.qualifiedTier \= body.qualifiedTier   
 requirement.qualifiedBy \= req.user.\_id   
 requirement.qualifiedAt \= now  
 \-\> proceed to Task 3.2 (in-house match check) 

**Exact auto-suggestion thresholds aren't specified in the source docs** — this is a proposed default, flagged in STILL NEEDS CONFIRMATION. 

TASK 3.2 — In-House Match Check �� NEW 

**Estimated Time:** 2 hr 

**File:** server/utils/inHouseMatchCheck.js 

Reuses the existing getPropertyMatchQuery helper already built in requirementController.js, with an added filter: isInHouseInventory: true. 

if campaignId is already set on this requirement:   
 routingStage \= 'awaiting\_campaign\_match' immediately // no hold, no pitch — see Task 3.6 

 return 

const match \= await Property.findOne({ ...matchQuery, isInHouseInventory: true }); if (\!match) { 

 // "skip the hold entirely when no in-house listing matches"   
 requirement.routingStage \= 'awaiting\_campaign\_match';   
} else {   
 requirement.matchedInHouseProperty \= match.\_id;   
 requirement.inHouseHoldStatus \= 'holding';   
 requirement.routingStage \= 'in\_house\_hold';   
 requirement.inHouseHoldExpiresAt \= now \+ (qualifiedTier \=== 'tier2' ? 6\*60\*60\*1000 : 24\*60\*60\*1000); 

} 

TASK 3.3 — In-House Hold Timer �� NEW 

**Estimated Time:** 45 mins 

Covered inline in Task 3.2 (inHouseHoldExpiresAt set at match time) — this task is the sweeper that acts on it once it passes; see Task 11.1. 

TASK 3.4 — In-House Pitch Outcome API �� NEW 

**Estimated Time:** 2 hr 

**File:** server/controllers/telecallerController.js 

**Route:** PUT /api/telecaller/requirements/:id/pitch-outcome 

Body: { outcome: 'interested' \| 'not\_interested' \| 'no\_answer' } 

if outcome \=== 'interested':   
 requirement.inHouseHoldStatus \= 'pitched\_interested'   
 requirement.routingStage \= 'closed\_in\_house'   
 requirement.status \= 'Closed'   
 // 2-3% brokerage — ties to Finance module (Phase 3), out of scope here  writeAudit('IN\_HOUSE\_DEAL\_CLOSED', ...) 

else: // not\_interested or no\_answer   
 requirement.inHouseHoldStatus \= 'pitched\_not\_interested'   
 requirement.routingStage \= 'awaiting\_campaign\_match'   
 // RELEASE IMMEDIATELY — never wait out the remaining hold clock  writeAudit('IN\_HOUSE\_HOLD\_RELEASED', ...)  
TASK 3.5 — Hold Expiry Sweeper (Cron) �� NEW 

**Estimated Time:** 1 hr 

**File:** server/utils/cronJobs.js 

**Frequency:** every 15 minutes (matches the inhouseHoldExpiry job named in System Build Part 7). 

Finds Requirement{inHouseHoldStatus: 'holding', inHouseHoldExpiresAt \<= now} with no telecaller action yet → auto-releases: routingStage \= 'awaiting\_campaign\_match', inHouseHoldStatus \= 'released'. Write AuditLog: IN\_HOUSE\_HOLD\_RELEASED (reason: expired). 

TASK 3.6 — Campaign-Lead Parallel Qualification �� MODIFY 

**Estimated Time:** 30 mins 

**File:** server/controllers/telecallerController.js 

For Requirements that already carry campaignId (CSV-imported per the Promoter plan): they still appear in the Inbound Queue and can be qualified/noted by a telecaller, but qualification here **never** changes routingStage or inHouseHoldStatus — the campaign already locked the destination. This is a lighter code path than Tasks 3.1–3.5, note-only. 

MODULE 4 — TIER 2 IN-HOUSE CATCH-ALL 

**Module Estimated Time: 3 hr (2 tasks)** 

TASK 4.1 — Tier 2 In-House Queue API �� NEW 

**Estimated Time:** 1 hr 

**File:** server/controllers/telecallerController.js 

**Route:** GET /api/telecaller/requirements/tier2-catchall 

Surfaces Requirements where agentRoutingStatus \= 'expired\_no\_taker' (set by the Agent module's offer-expiry sweeper when the entire Tier 1/Tier 2 ladder has been exhausted with nobody accepting) — highest priority, telecaller's own brokerage. 

TASK 4.2 — Tier 2 In-House Pitch Outcome �� NEW 

**Estimated Time:** 2 hr 

Reuses the same outcome mechanics as Task 3.4, scoped to this queue. 

MODULE 5 — VERIFICATION & INVALID-LEAD HANDLING **Module Estimated Time: 2 hr 15 mins (3 tasks)** 

TASK 5.1 — Site Visit Verification Task List �� NEW 

**Estimated Time:** 45 mins 

**File:** server/controllers/telecallerController.js 

**Route:** GET /api/telecaller/verification/site-visits 

Surfaces Requirements with promoterStatus: 'site\_visit\_scheduled' (Promoter plan) or an accepted LeadOffer awaiting the buyer-side OTP (Agent plan) — read-only cross-module view, for telecaller follow-up confirmation calls. 

TASK 5.2 — Closure Verification Task �� NEW  
**Estimated Time:** 45 mins 

**File:** server/controllers/telecallerController.js 

Telecaller calls the buyer directly to confirm a claimed closure before it's marked verified — System Build Part 5: "verified by buyer feedback." 

TASK 5.3 — Invalid Lead Claim Review �� NEW 

**Estimated Time:** 45 mins 

**File:** server/controllers/telecallerController.js 

**Routes:** 

POST /api/promoter/leads/:id/claim-invalid (promoter submits, within 48h — creates InvalidLeadClaim) PUT /api/telecaller/invalid-claims/:id/review (telecaller/admin approves or rejects) 

On approve: decrement Campaign.deliveredCount / Property.deliveredLeads — it no longer counts against the committed minimum. Write AuditLog: INVALID\_LEAD\_CLAIM\_APPROVED. 

MODULE 6 — CALLBACKS 

**Module Estimated Time: 3 hr (3 tasks)** 

TASK 6.1 — Schedule Callback API �� NEW 

**Estimated Time:** 1 hr 

**File:** server/controllers/telecallerController.js 

Uses the Callback model (Task 1.3). 

TASK 6.2 — Callback Reminder Push �� NEW 

**Estimated Time:** 45 mins 

**File:** server/utils/notificationService.js 

Reuses the existing ✅ sendPushNotification utility. 

TASK 6.3 — Callbacks — Frontend �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/telecaller/pages/Callbacks.jsx 

MODULE 7 — TELECALLER PANEL UI 

**Module Estimated Time: 7 hr 45 mins (6 tasks)** 

TASK 7.1 — Inbound Queue — Frontend �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/telecaller/pages/InboundQueue.jsx 

Oldest first, age badge on each row. 

TASK 7.2 — Qualification Form — Frontend �� NEW 

**Estimated Time:** 1 hr 15 mins  
**File:** client/src/modules/telecaller/pages/QualificationForm.jsx 

Shows the auto-suggested tier (Task 3.1) with an override control and a required reason field when overridden. 

TASK 7.3 — In-House Pitch Queue — Frontend �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/telecaller/pages/InHousePitchQueue.jsx 

**Non-negotiable per the source doc:** the matching in-house property must be shown **on the same screen** — "a telecaller switching tabs to find what to pitch will not pitch it." 

TASK 7.4 — Tier 2 In-House Queue — Frontend �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/telecaller/pages/Tier2InHouseQueue.jsx 

TASK 7.5 — Verification Tasks — Frontend �� NEW 

**Estimated Time:** 1 hr 30 mins 

**File:** client/src/modules/telecaller/pages/VerificationTasks.jsx 

Visit confirmations, closure checks, invalid-lead claims — three tabs on one screen. 

TASK 7.6 — My Stats — Frontend �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/telecaller/pages/MyStats.jsx 

Calls made, leads qualified, converted — each against the admin-set daily target (Task 1.2/9.2). MODULE 8 — NOTIFICATIONS (TELECALLER)   
**Module Estimated Time: 2 hr 15 mins (3 tasks)** 

TASK 8.1 — New Inbound Lead Alert �� NEW 

**Estimated Time:** 45 mins 

Push on new Requirement creation, reusing ✅ sendPushNotification. 

TASK 8.2 — Hold Expiring Soon Reminder �� NEW 

**Estimated Time:** 45 mins 

Push at the halfway point of the 24h/6h hold window, so a hold doesn't silently expire unpitched. 

TASK 8.3 — Tier 2 In-House Catch-All Alert �� NEW 

**Estimated Time:** 45 mins 

High-priority ping the moment a lead lands in the catch-all queue (Task 4.1) — it's the telecaller's own brokerage on the line. 

MODULE 9 — ADMIN: TELECALLER MANAGEMENT **Module Estimated Time: 3 hr (3 tasks)**  
TASK 9.1 — Telecaller Performance Overview �� NEW 

**Estimated Time:** 1 hr 30 mins 

**File:** client/src/modules/admin/pages/telecaller/PerformanceOverview.jsx 

Calls, qualified, converted per telecaller, vs target. 

TASK 9.2 — Set Daily Targets �� NEW 

**Estimated Time:** 45 mins 

**File:** client/src/modules/admin/pages/telecaller/PerformanceOverview.jsx 

Admin sets dailyCallTarget/dailyQualifyTarget/dailyConvertTarget per telecaller (Task 1.2 fields). 

TASK 9.3 — Invalid Lead Claims Overview (Admin) �� NEW **Estimated Time:** 45 mins   
**File:** client/src/modules/admin/pages/telecaller/InvalidClaims.jsx 

All InvalidLeadClaims across all telecallers, with review status. 

MODULE 10 — TELECALLER PORTAL LAYOUT **Module Estimated Time: 2 hr 30 mins (2 tasks)** 

TASK 10.1 — Telecaller Portal Layout �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/telecaller/layout/TelecallerLayout.jsx 

THE PLOT ONE   
──────────────   
�� Inbound Queue   
�� In-House Pitch Queue   
�� Tier 2 In-House   
✅ Verification Tasks   
�� Callbacks   
�� My Stats   
──────────────   
�� Notifications   
�� Logout 

TASK 10.2 — Telecaller Routes Setup �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/telecaller/TelecallerRoutes.jsx 

/telecaller/inbound   
/telecaller/inbound/:id/qualify   
/telecaller/in-house-pitch   
/telecaller/tier2-catchall   
/telecaller/verification   
/telecaller/callbacks   
/telecaller/stats  
MODULE 11 — AUTOMATION / CRON JOBS 

**Module Estimated Time: 1 hr 45 mins (2 tasks)** 

TASK 11.1 — In-House Hold Expiry Sweeper �� NEW 

**Estimated Time:** 1 hr 

Consolidates Task 3.5 into the scheduled runner — every 15 minutes. 

TASK 11.2 — Stale Inbound Queue Alert �� NEW 

**Estimated Time:** 45 mins 

Leads sitting unqualified past a threshold get flagged — covers the "Telecaller absent" failure mode from System Build Part 8 ("leads still deliver raw to promoters; queue ages visibly"). 

MODULE 12 — AUDIT LOG INTEGRATION 

**Module Estimated Time: 45 mins (1 task)** 

TASK 12.1 — Audit Events (Telecaller Module) �� NEW 

**Estimated Time:** 45 mins 

**File:** uses the existing ✅ writeAudit utility 

LEAD\_QUALIFIED   
IN\_HOUSE\_HOLD\_STARTED   
IN\_HOUSE\_HOLD\_RELEASED   
IN\_HOUSE\_DEAL\_CLOSED   
TIER2\_INHOUSE\_ASSIGNED   
INVALID\_LEAD\_CLAIM\_APPROVED / INVALID\_LEAD\_CLAIM\_REJECTED   
CALLBACK\_SCHEDULED / CALLBACK\_COMPLETED 

PHASE PLAN 

PHASE 1 — Core Backend (Build First) 

| Module  | Tasks  | Priority |
| :---- | :---- | :---- |
| Database Models  | 1.1 to 1.5  | �� P0 |
| Auth Guard \+ Staff Account  Creation | 2.1, 2.2  | �� P0 |
| Qualification & In-House Engine  | 3.1 to 3.6  | �� P0 |
| Audit Log Events  | 12.1  | �� P0 |

PHASE 2 — UI Complete

| Module  | Tasks  | Priority |
| :---- | :---- | :---- |
| Tier 2 In-House Catch-All  | 4.1, 4.2  | �� P1 |

| Module  | Tasks  | Priority |
| ----- | :---- | :---- |
| Verification & Invalid-Lead Handling  | 5.1 to 5.3  | �� P1 |
| Callbacks  | 6.1 to 6.3  | �� P1 |
| Telecaller Panel UI (all 6 screens)  | 7.1 to 7.6  | �� P1 |
| Admin — Telecaller Management  | 9.1 to 9.3  | �� P1 |
| Telecaller Portal Layout  | 10.1, 10.2  | �� P1 |

PHASE 3 — Automation & Polish 

| Module  | Tasks  | Priority |
| :---- | :---- | :---- |
| Notifications (reminders, catch-all alert) | 8.1 to 8.3  | �� P2 |
| Cron consolidation  | 11.1, 11.2  | �� P2 |

COMPLETE TASK COUNT 

| Status  | Count |
| :---- | :---- |
| ✅ EXISTS — no change  | 0 |
| �� MODIFY — existing code changes  | 4 |
| �� NEW — build from scratch  | 34 |
| **Total**  | **38 tasks** |

STILL NEEDS CONFIRMATION

| Question  | Blocks Task |
| :---- | :---- |
| Exact auto-suggested-tier thresholds (budget confirmed \+ timeframe rule proposed here is a guess, not sourced from the documents) | 3.1 |
| Daily call/qualify/convert target numbers — no figures given anywhere in the source docs; made  admin-configurable instead | 1.2, 9.2 |
| Is a WhatsApp bot pre-qualification step ("Qualify: bot \+ telecaller" per the Business Flow doc) in scope anywhere, or does every lead reach a human telecaller first? | Scope boundary — affects 3.1, 7.1 |

| Question  | Blocks Task |
| :---- | :---- |
| Lead unification across  Requirement/WhatsappLead/Enquiry/RequestCall — confirmed out of scope for this plan, but still an open gap for the platform overall | Scope boundary |
| In-house inventory sourcing/CRUD — confirmed out of scope for this plan (separate module), this plan only reads the isInHouseInventory flag | 1.5, 3.2 |
| 2–3% in-house brokerage invoicing — ties to the Phase 3 Finance/GST module, not planned anywhere yet | 3.4 |

*Development Plan prepared: 05 Sep 2026* 

*Flow confirmed through discussion — ready for schema review*  
THE PLOT ONE — TELECALLER MODULE DEVELOPMENT PLAN 

Complete Task-by-Task Plan 

**Based on confirmed flow discussions \+ existing codebase review** 

**Legend:** ✅ EXISTS \| �� MODIFY \| �� NEW 

SCOPE BOUNDARY — READ FIRST 

Confirmed with you before drafting: 

● **Inbound Queue works off \`Requirement\` only.** WhatsappLead, Enquiry and RequestCall stay separate collections for now — not unified into one queue in this plan. That's a known gap for a later lead-unification task, not solved here. 

● **In-house inventory CRUD/sourcing is a separate, not-yet-written module.** This plan adds the minimum needed on Property (a flag) so the pitch queue can match against existing in-house listings — it does not build admin tooling to create/track/source that inventory (owner mandates, brokerage-only listings, lapsed subscribers, block deals, resale, bank auction). 

● **Organic-lead-to-active-campaign matching is out of scope here too** — same boundary the Agent plan drew around its "Lead Routing Engine" dependency. This plan covers qualification (assigning Tier 1/Tier 2), the in-house hold/pitch/release cycle, the Tier 2 in-house catch-all, verification, and callbacks. Once a lead is released from telecaller (no in-house match, or pitched-and-declined), the next step — matching it against an active paying campaign, or handing it to the Agent ladder — belongs to that still-unwritten Lead Routing Engine, not here. 

● **The WhatsApp bot's role in "Qualify (bot \+ telecaller)"** (Business Flow doc) isn't built anywhere in this plan — the qualification form here assumes a human telecaller does the qualifying call. If a bot pre-qualification step is wanted before this, it's a separate scope addition — flagged again in STILL NEEDS CONFIRMATION. 

WHAT'S NEW IN THE CODEBASE FOR THIS ROLE 

Telecaller doesn't exist as a role at all yet — seeded roles are agent, builder, owner, admin, user, seller (seedRoles.js). Unlike Promoter/Agent, Telecaller is **internal staff**, not a businessType\-driven external account — no self-registration, an admin creates the account. 

INDEX

| \#  | Module  | Tasks  | Phase  | Status Breakdown |
| :---- | ----- | :---- | :---- | :---- |
| M1  | Database / Models  | 5 tasks  | P0  | 0 EXISTS · 3 MODIFY · 2 NEW |
| M2  | Authentication & Roles | 2 tasks  | P0  | 0 EXISTS · 0 MODIFY · 2 NEW |
| M3  | Qualification &  In-House Engine | 6 tasks  | P0  | 0 EXISTS · 1 MODIFY · 5 NEW |

| \#  | Module  | Tasks  | Phase  | Status Breakdown |
| :---- | :---- | :---- | :---- | :---- |
| M4  | Tier 2 In-House  Catch-All | 2 tasks  | P1  | 0 EXISTS · 0 MODIFY · 2 NEW |
| M5  | Verification &  Invalid-Lead  Handling | 3 tasks  | P1  | 0 EXISTS · 0 MODIFY · 3 NEW |
| M6  | Callbacks  | 3 tasks  | P1  | 0 EXISTS · 0 MODIFY · 3 NEW |
| M7  | Telecaller Panel UI  | 6 tasks  | P1  | 0 EXISTS · 0 MODIFY · 6 NEW |
| M8  | Notifications  (Telecaller) | 3 tasks  | P2  | 0 EXISTS · 0 MODIFY · 3 NEW |
| M9  | Admin — Telecaller Management | 4 tasks  | P1  | 0 EXISTS · 1 MODIFY · 3 NEW |
| M10  | Telecaller Portal  Layout | 2 tasks  | P1  | 0 EXISTS · 0 MODIFY · 2 NEW |
| M11  | Automation / Cron Jobs | 2 tasks  | P2  | 0 EXISTS · 0 MODIFY · 2 NEW |
| M12  | Audit Log  Integration | 1 task  | P0  | 0 EXISTS · 0 MODIFY · 1 NEW |

Summary 

|  | Count |
| :---- | :---- |
| **Total Modules**  | **12** |
| **Total Tasks**  | **39** |
| ✅ EXISTS — no change  | 0 |
| �� MODIFY — change existing code  | 5 |
| �� NEW — build from scratch  | 34 |

Phase Overview

| Phase  | Focus  | Modules Involved  | Task Count |
| :---- | :---- | :---- | :---- |
| **Phase 1 (P0)**  | Core backend — models, role guard, qualification \+ in-house hold engine, audit log | M1, M2, M3, M12  | 14 tasks |

| Phase  | Focus  | Modules Involved  | Task Count |
| :---- | :---- | :---- | :---- |
| **Phase 2 (P1)**  | UI complete — catch-all, verification, callbacks, panel screens, admin  management, portal | M4, M5, M6, M7, M9, M10 | 20 tasks |
| **Phase 3 (P2)**  | Automation & polish — reminders, stale-queue alerts | M8, M11  | 5 tasks |

CONFIRMED TELECALLER FLOW (Reference) 

1\. Lead arrives (ad/reel/website/call/walk-in) → created as a Requirement, appears in Inbound Queue, oldest first 

2\. Telecaller opens Qualification Form → system auto-suggests Tier 1/Tier 2, telecaller confirms or overrides with a reason 

3\. If the Requirement already carries a campaignId (CSV-imported) → telecaller still calls and appends qualification notes, but routing is already locked to that promoter — no hold, no in-house pitch 

4\. Otherwise (organic) → check in-house inventory match: no match → skip hold, release immediately for the next stage (out of scope here); match found → HOLD (Tier 1 \= 24h, Tier 2 \= 6h), matching listing shown on the same screen 

5\. Telecaller pitches the in-house listing → interested → closes as an in-house deal (2–3% brokerage) → not interested / no answer → **RELEASE IMMEDIATELY**, never wait out the clock 

6\. If a lead comes back later having exhausted the entire Agent ladder with no acceptance → surfaces in the Tier 2 In-House queue, highest priority, telecaller's own brokerage 

7\. Verification tasks: confirm site visits happened, confirm closures with the buyer directly, review invalid-lead claims from promoters (48h window) 

8\. Callbacks scheduled with reminders; My Stats shows calls, qualified, converted vs target MODULE 1 — DATABASE / MODELS   
**Module Estimated Time: 3 hr (5 tasks)** 

TASK 1.1 — Modify Requirement — Qualification & In-House Hold Fields �� MODIFY 

**Estimated Time:** 30 mins 

**File:** server/models/Requirement.js (already touched by the Promoter and Agent plans — additive here) **Add:** 

● qualifiedTier (enum: tier1/tier2) // set here for organic leads; CSV-imported campaign leads already default to tier1 per the Promoter plan and aren't re-tiered 

● qualificationNotes (String) 

● qualifiedBy (ref: User) // telecaller 

● qualifiedAt (Date) 

● inHouseHoldStatus (enum: 

not\_applicable/holding/pitched\_interested/pitched\_not\_interested/released, default: not\_applicable)  
● inHouseHoldExpiresAt (Date) 

● matchedInHouseProperty (ref: Property) 

● routingStage (enum: 

awaiting\_qualification/in\_house\_hold/awaiting\_campaign\_match/closed\_in\_house, default: awaiting\_qualification) 

**Handoff point:** when routingStage becomes awaiting\_campaign\_match, this module's job on that lead is done — the (not-yet-written) Lead Routing Engine picks it up from there. 

TASK 1.2 — Telecaller Role \+ Staff Target Fields �� MODIFY 

**Estimated Time:** 30 mins 

**File:** server/scripts/seedRoles.js, server/models/User.js 

Add "telecaller" to the seeded roles list. Add to User.js: 

● dailyCallTarget (Number) 

● dailyQualifyTarget (Number) 

● dailyConvertTarget (Number) 

Admin-settable per telecaller (Task 9.2) — feeds "My Stats vs target" (Task 7.6). No target numbers are specified anywhere in the source docs, so these are configurable fields rather than hardcoded constants. 

TASK 1.3 — Callback Model �� NEW 

**Estimated Time:** 45 mins 

**File:** server/models/Callback.js 

Fields: 

● requirement (ref: Requirement, required) 

● telecaller (ref: User, required) 

● scheduledAt (Date, required) 

● status (enum: scheduled/completed/missed, default: scheduled) 

● notes (String) 

● Timestamps 

TASK 1.4 — Invalid Lead Claim Model �� NEW 

**Estimated Time:** 45 mins 

**File:** server/models/InvalidLeadClaim.js 

**Purpose:** backs the promoter commitment "replacement of any invalid lead reported within 48 hours" (Proposal \- Promoters). 

Fields: 

● requirement (ref: Requirement, required) 

● campaign (ref: Campaign) 

● claimedBy (ref: User, required) // promoter 

● reason (String, required) 

● status (enum: pending/approved/rejected, default: pending) 

● reviewedBy (ref: User) // telecaller or admin 

● reviewedAt (Date) 

● Timestamps  
TASK 1.5 — In-House Inventory Flag on Property �� MODIFY 

**Estimated Time:** 30 mins 

**File:** server/models/Property.js 

**Add (minimum only — full sourcing/CRUD is the deferred separate module):** 

● isInHouseInventory (Boolean, default: false) 

MODULE 2 — AUTHENTICATION & ROLES 

**Module Estimated Time: 1 hr 45 mins (2 tasks)** 

TASK 2.1 — Telecaller Role Guard Middleware �� NEW 

**Estimated Time:** 1 hr 

**File:** server/middleware/telecallerMiddleware.js 

Unlike promoterMiddleware.js/agentMiddleware.js (which check businessType), Telecaller is staff — checked via role\_id: 

const isTelecaller \= async (req, res, next) \=\> {   
 const user \= await User.findById(req.user.\_id).populate('role\_id');  if (\!user.role\_id \|\| user.role\_id.role\_name \!== 'telecaller') {  return res.status(403).json({ message: 'Telecaller access only' });  } 

 next();   
}; 

TASK 2.2 — Admin: Create Telecaller Staff Account �� NEW 

**Estimated Time:** 45 mins 

**File:** server/controllers/userController.js (extend existing staff-creation path, or add one if none exists) Admin-only. No OTP self-registration for this role — an admin creates the account directly with role\_id: 'telecaller'. 

MODULE 3 — QUALIFICATION & IN-HOUSE ENGINE **Module Estimated Time: 8 hr 15 mins (6 tasks)** 

TASK 3.1 — Qualification Submit API �� NEW 

**Estimated Time:** 2 hr 

**File:** server/controllers/telecallerController.js 

**Route:** PUT /api/telecaller/requirements/:id/qualify 

Body: { qualifiedTier: 'tier1'\|'tier2', qualificationNotes, overrideReason? } 

Auto-suggestion shown to the telecaller before they submit:   
 \- budget confirmed AND needTimeframe \<= 30 days \-\> suggest tier2  \- otherwise \-\> suggest tier1 

 (telecaller can override; if overriding the suggestion, overrideReason is required) 

On submit:   
 requirement.qualifiedTier \= body.qualifiedTier   
 requirement.qualifiedBy \= req.user.\_id   
 requirement.qualifiedAt \= now  
 \-\> proceed to Task 3.2 (in-house match check) 

**Exact auto-suggestion thresholds aren't specified in the source docs** — this is a proposed default, flagged in STILL NEEDS CONFIRMATION. 

TASK 3.2 — In-House Match Check �� NEW 

**Estimated Time:** 2 hr 

**File:** server/utils/inHouseMatchCheck.js 

Reuses the existing getPropertyMatchQuery helper already built in requirementController.js, with an added filter: isInHouseInventory: true. 

if campaignId is already set on this requirement:   
 leave the requirement unchanged // no hold, no pitch — see Task 3.6  // do NOT change routingStage, inHouseHoldStatus, matchedInHouseProperty or inHouseHoldExpiresAt 

 return 

const match \= await Property.findOne({ ...matchQuery, isInHouseInventory: true }); if (\!match) { 

 // "skip the hold entirely when no in-house listing matches"   
 requirement.routingStage \= 'awaiting\_campaign\_match';   
} else {   
 requirement.matchedInHouseProperty \= match.\_id;   
 requirement.inHouseHoldStatus \= 'holding';   
 requirement.routingStage \= 'in\_house\_hold';   
 requirement.inHouseHoldExpiresAt \= now \+ (qualifiedTier \=== 'tier2' ? 6\*60\*60\*1000 : 24\*60\*60\*1000); 

} 

TASK 3.3 — In-House Hold Timer �� NEW 

**Estimated Time:** 45 mins 

Covered inline in Task 3.2 (inHouseHoldExpiresAt set at match time) — this task is the sweeper that acts on it once it passes; see Task 11.1. 

TASK 3.4 — In-House Pitch Outcome API �� NEW 

**Estimated Time:** 2 hr 

**File:** server/controllers/telecallerController.js 

**Route:** PUT /api/telecaller/requirements/:id/pitch-outcome 

Body: { outcome: 'interested' \| 'not\_interested' \| 'no\_answer' } 

if outcome \=== 'interested':   
 requirement.inHouseHoldStatus \= 'pitched\_interested'   
 requirement.routingStage \= 'closed\_in\_house'   
 requirement.status \= 'Closed'   
 // 2-3% brokerage — ties to Finance module (Phase 3), out of scope here  writeAudit('IN\_HOUSE\_DEAL\_CLOSED', ...) 

else: // not\_interested or no\_answer   
 requirement.inHouseHoldStatus \= 'pitched\_not\_interested'   
 requirement.routingStage \= 'awaiting\_campaign\_match'   
 // RELEASE IMMEDIATELY — never wait out the remaining hold clock  writeAudit('IN\_HOUSE\_HOLD\_RELEASED', ...)  
TASK 3.5 — Hold Expiry Sweeper (Cron) �� NEW 

**Estimated Time:** 1 hr 

**File:** server/utils/cronJobs.js 

**Frequency:** every 15 minutes (matches the inhouseHoldExpiry job named in System Build Part 7). 

Finds Requirement{inHouseHoldStatus: 'holding', inHouseHoldExpiresAt \<= now} with no telecaller action yet → auto-releases: routingStage \= 'awaiting\_campaign\_match', inHouseHoldStatus \= 'released'. Write AuditLog: IN\_HOUSE\_HOLD\_RELEASED (reason: expired). 

TASK 3.6 — Campaign-Lead Parallel Qualification �� MODIFY 

**Estimated Time:** 30 mins 

**File:** server/controllers/telecallerController.js 

For Requirements that already carry campaignId (CSV-imported per the Promoter plan): they still appear in the Inbound Queue and can be qualified/noted by a telecaller, but qualification here **never** changes routingStage or inHouseHoldStatus — the campaign already locked the destination. This is a lighter code path than Tasks 3.1–3.5, note-only. 

MODULE 4 — TIER 2 IN-HOUSE CATCH-ALL 

**Module Estimated Time: 3 hr (2 tasks)** 

TASK 4.1 — Tier 2 In-House Queue API �� NEW 

**Estimated Time:** 1 hr 

**File:** server/controllers/telecallerController.js 

**Route:** GET /api/telecaller/requirements/tier2-catchall 

Surfaces Requirements where agentRoutingStatus \= 'expired\_no\_taker' (set by the Agent module's offer-expiry sweeper when the entire Tier 1/Tier 2 ladder has been exhausted with nobody accepting) — highest priority, telecaller's own brokerage. 

TASK 4.2 — Tier 2 In-House Pitch Outcome �� NEW 

**Estimated Time:** 2 hr 

Reuses the same outcome mechanics as Task 3.4, scoped to this queue. 

MODULE 5 — VERIFICATION & INVALID-LEAD HANDLING **Module Estimated Time: 2 hr 15 mins (3 tasks)** 

TASK 5.1 — Site Visit Verification Task List �� NEW 

**Estimated Time:** 45 mins 

**File:** server/controllers/telecallerController.js 

**Route:** GET /api/telecaller/verification/site-visits 

Surfaces Requirements with promoterStatus: 'site\_visit\_scheduled' (Promoter plan) or an accepted LeadOffer awaiting the buyer-side OTP (Agent plan) — read-only cross-module view, for telecaller follow-up confirmation calls. 

TASK 5.2 — Closure Verification Task �� NEW  
**Estimated Time:** 45 mins 

**File:** server/controllers/telecallerController.js 

Telecaller calls the buyer directly to confirm a claimed closure before it's marked verified — System Build Part 5: "verified by buyer feedback." 

TASK 5.3 — Invalid Lead Claim Review �� NEW 

**Estimated Time:** 45 mins 

**File:** server/controllers/telecallerController.js 

**Routes:** 

POST /api/promoter/leads/:id/claim-invalid (promoter submits, within 48h — creates InvalidLeadClaim) PUT /api/telecaller/invalid-claims/:id/review (telecaller/admin approves or rejects) 

On approve: decrement Campaign.deliveredCount / Property.deliveredLeads — it no longer counts against the committed minimum. Write AuditLog: INVALID\_LEAD\_CLAIM\_APPROVED. 

MODULE 6 — CALLBACKS 

**Module Estimated Time: 3 hr (3 tasks)** 

TASK 6.1 — Schedule Callback API �� NEW 

**Estimated Time:** 1 hr 

**File:** server/controllers/telecallerController.js 

Uses the Callback model (Task 1.3). 

TASK 6.2 — Callback Reminder Push �� NEW 

**Estimated Time:** 45 mins 

**File:** server/utils/notificationService.js 

Reuses the existing ✅ sendPushNotification utility. 

TASK 6.3 — Callbacks — Frontend �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/telecaller/pages/Callbacks.jsx 

MODULE 7 — TELECALLER PANEL UI 

**Module Estimated Time: 7 hr 45 mins (6 tasks)** 

TASK 7.1 — Inbound Queue — Frontend �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/telecaller/pages/InboundQueue.jsx 

Oldest first, age badge on each row. 

TASK 7.2 — Qualification Form — Frontend �� NEW 

**Estimated Time:** 1 hr 15 mins  
**File:** client/src/modules/telecaller/pages/QualificationForm.jsx 

Shows the auto-suggested tier (Task 3.1) with an override control and a required reason field when overridden. 

TASK 7.3 — In-House Pitch Queue — Frontend �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/telecaller/pages/InHousePitchQueue.jsx 

**Non-negotiable per the source doc:** the matching in-house property must be shown **on the same screen** — "a telecaller switching tabs to find what to pitch will not pitch it." 

TASK 7.4 — Tier 2 In-House Queue — Frontend �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/telecaller/pages/Tier2InHouseQueue.jsx 

TASK 7.5 — Verification Tasks — Frontend �� NEW 

**Estimated Time:** 1 hr 30 mins 

**File:** client/src/modules/telecaller/pages/VerificationTasks.jsx 

Visit confirmations, closure checks, invalid-lead claims — three tabs on one screen. 

TASK 7.6 — My Stats — Frontend �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/telecaller/pages/MyStats.jsx 

Calls made, leads qualified, converted — each against the admin-set daily target (Task 1.2/9.2). MODULE 8 — NOTIFICATIONS (TELECALLER)   
**Module Estimated Time: 2 hr 15 mins (3 tasks)** 

TASK 8.1 — New Inbound Lead Alert �� NEW 

**Estimated Time:** 45 mins 

Push on new Requirement creation, reusing ✅ sendPushNotification. 

TASK 8.2 — Hold Expiring Soon Reminder �� NEW 

**Estimated Time:** 45 mins 

Push at the halfway point of the 24h/6h hold window, so a hold doesn't silently expire unpitched. 

TASK 8.3 — Tier 2 In-House Catch-All Alert �� NEW 

**Estimated Time:** 45 mins 

High-priority ping the moment a lead lands in the catch-all queue (Task 4.1) — it's the telecaller's own brokerage on the line. 

MODULE 9 — ADMIN: TELECALLER MANAGEMENT **Module Estimated Time: 4 hr 15 mins (4 tasks)**  
TASK 9.1 — Telecaller Performance Overview �� NEW 

**Estimated Time:** 1 hr 30 mins 

**File:** client/src/modules/admin/pages/telecaller/PerformanceOverview.jsx 

Calls, qualified, converted per telecaller, vs target. 

TASK 9.2 — Set Daily Targets �� NEW 

**Estimated Time:** 45 mins 

**File:** client/src/modules/admin/pages/telecaller/PerformanceOverview.jsx 

Admin sets dailyCallTarget/dailyQualifyTarget/dailyConvertTarget per telecaller (Task 1.2 fields). 

TASK 9.3 — Invalid Lead Claims Overview (Admin) �� NEW 

**Estimated Time:** 45 mins 

**File:** client/src/modules/admin/pages/telecaller/InvalidClaims.jsx 

All InvalidLeadClaims across all telecallers, with review status. 

TASK 9.4 — Add Telecaller from Admin Panel (Staff Creation UI) �� MODIFY **Estimated Time:** 1 hr 15 mins   
**File:** client/src/modules/admin/pages/AdminList.jsx 

**Depends on:** Task 2.2 (backend unchanged — no new API, no change to its authorization) **Current:** Admin Management has "Add New Admin" (Super Admin only), which posts to POST /api/users/create-user-by-admin with the admin role\_id. There is no way to create a Telecaller from the Admin Panel — Task 2.2 is API-only. 

**Change:** extend the existing Add New Admin flow into a generic staff-creation flow rather than building a separate Telecaller page. 

┌──────────────── Add New Staff ─────────────────┐   
│ Full Name \* \[ \] │   
│ Phone Number \* \+91 \[ 10-digit number \] │   
│ Role \* \[ Admin / Telecaller ▼ \] │   
│ │   
│ Role \= Admin → Role & Access Control │   
│ (Super Admin \+ permissions,│   
│ exactly as today) │   
│ Role \= Telecaller → no access-control section │   
│ │   
│ \[ Cancel \] \[ Create Staff \]│   
└────────────────────────────────────────────────┘ 

● Rename the button and modal from "Add New Admin" to "Add New Staff". The page title, sidebar entry and /admin/admins route stay as they are (the route is stored as a permission key on existing sub-admins). 

● Add a Role selector: Admin (default) / Telecaller. 

● Role \= Admin: behaves exactly as the current flow — same request, same Super Admin checkbox and permission selection. 

● Role \= Telecaller: hide Super Admin access and the permission selection; submit { name, phone, role: "telecaller" } to POST /api/users/create-user-by-admin.  
● Add a **Telecallers** tab next to Super Admins / Support Teams, listing users whose role is telecaller (existing GET /api/users/get-all-users?role=telecaller): Name, Phone, Created By, Status. 

● Add a separate **Telecallers** summary count on the page \= number of users whose role is telecaller. Telecallers are NOT included in Total Admins. 

● Server errors (for example "User already exists with this phone number") are shown as in the current flow. **Security rules:** 

● The "Add New Staff" button stays Super Admin only — sub-admins do not see it. (Task 2.2's backend authorization is not changed by this task.) 

● The Telecaller request never sends isSuperAdmin, permissions or a client-chosen role\_id, including when those were ticked before switching Role to Telecaller. 

● Task 2.2's server rules remain the source of truth: isSuperAdmin: false, no permissions, createdBy \= acting admin, isVerified: true. 

● Telecaller rows do not show the admin-specific "Edit Access" / "Revoke Admin" actions. **Not included — Delete on Telecaller rows:** the existing DELETE /api/users/delete-user-by-id/:id is a generic hard delete (removes the user record and profile image only, no role-specific handling, no clean-up of related records). Once a telecaller has activity, Callback.telecaller, Requirement.qualifiedBy and InvalidLeadClaim.reviewedBy would point at a missing user and the telecaller's history would drop out of the Task 9.1 performance figures. No task in this plan requires deleting a telecaller, so no delete (or deactivate) action is added here. See STILL NEEDS CONFIRMATION. 

**Acceptance criteria:** 

● Super Admin creates a staff member with Role \= Telecaller → user has the telecaller role, isSuperAdmin: false, no permissions, createdBy \= that admin, isVerified: true, and passes the Task 2.1 guard. 

● Super Admin creates a staff member with Role \= Admin → identical to the current Add New Admin behaviour, including Super Admin access and permissions. 

● The new telecaller appears in the Telecallers tab and the Telecallers count increases; Total Admins does not change. 

● A sub-admin does not see the "Add New Staff" button. 

● Telecaller rows offer no Edit Access, Revoke Admin or Delete action. 

MODULE 10 — TELECALLER PORTAL LAYOUT 

**Module Estimated Time: 2 hr 30 mins (2 tasks)** 

TASK 10.1 — Telecaller Portal Layout �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/telecaller/layout/TelecallerLayout.jsx 

THE PLOT ONE   
──────────────   
�� Inbound Queue   
�� In-House Pitch Queue   
�� Tier 2 In-House   
✅ Verification Tasks   
�� Callbacks   
�� My Stats   
──────────────   
�� Notifications   
�� Logout  
TASK 10.2 — Telecaller Routes Setup �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/telecaller/TelecallerRoutes.jsx 

/telecaller/inbound   
/telecaller/inbound/:id/qualify   
/telecaller/in-house-pitch   
/telecaller/tier2-catchall   
/telecaller/verification   
/telecaller/callbacks   
/telecaller/stats 

MODULE 11 — AUTOMATION / CRON JOBS 

**Module Estimated Time: 1 hr 45 mins (2 tasks)** 

TASK 11.1 — In-House Hold Expiry Sweeper �� NEW 

**Estimated Time:** 1 hr 

Consolidates Task 3.5 into the scheduled runner — every 15 minutes. 

TASK 11.2 — Stale Inbound Queue Alert �� NEW 

**Estimated Time:** 45 mins 

Leads sitting unqualified past a threshold get flagged — covers the "Telecaller absent" failure mode from System Build Part 8 ("leads still deliver raw to promoters; queue ages visibly"). 

MODULE 12 — AUDIT LOG INTEGRATION 

**Module Estimated Time: 45 mins (1 task)** 

TASK 12.1 — Audit Events (Telecaller Module) �� NEW 

**Estimated Time:** 45 mins 

**File:** uses the existing ✅ writeAudit utility 

LEAD\_QUALIFIED   
IN\_HOUSE\_HOLD\_STARTED   
IN\_HOUSE\_HOLD\_RELEASED   
IN\_HOUSE\_DEAL\_CLOSED   
TIER2\_INHOUSE\_ASSIGNED   
INVALID\_LEAD\_CLAIM\_APPROVED / INVALID\_LEAD\_CLAIM\_REJECTED   
CALLBACK\_SCHEDULED / CALLBACK\_COMPLETED 

PHASE PLAN 

PHASE 1 — Core Backend (Build First)

| Module  | Tasks  | Priority |
| :---- | :---- | :---- |
| Database Models  | 1.1 to 1.5  | �� P0 |
| Auth Guard \+ Staff Account  Creation | 2.1, 2.2  | �� P0 |
| Qualification & In-House Engine  | 3.1 to 3.6  | �� P0 |
| Audit Log Events  | 12.1  | �� P0 |

PHASE 2 — UI Complete 

| Module  | Tasks  | Priority |
| ----- | :---- | :---- |
| Tier 2 In-House Catch-All  | 4.1, 4.2  | �� P1 |
| Verification & Invalid-Lead Handling  | 5.1 to 5.3  | �� P1 |
| Callbacks  | 6.1 to 6.3  | �� P1 |
| Telecaller Panel UI (all 6 screens)  | 7.1 to 7.6  | �� P1 |
| Admin — Telecaller Management  | 9.1 to 9.4  | �� P1 |
| Telecaller Portal Layout  | 10.1, 10.2  | �� P1 |

PHASE 3 — Automation & Polish 

| Module  | Tasks  | Priority |
| :---- | :---- | :---- |
| Notifications (reminders, catch-all alert) | 8.1 to 8.3  | �� P2 |
| Cron consolidation  | 11.1, 11.2  | �� P2 |

COMPLETE TASK COUNT 

| Status  | Count |
| :---- | :---- |
| ✅ EXISTS — no change  | 0 |
| �� MODIFY — existing code changes  | 5 |
| �� NEW — build from scratch  | 34 |
| **Total**  | **39 tasks** |

STILL NEEDS CONFIRMATION

| Question  | Blocks Task |
| :---- | :---- |
| Exact auto-suggested-tier thresholds (budget confirmed \+ timeframe rule proposed here is a guess, not sourced from the documents) | 3.1 |
| Daily call/qualify/convert target numbers — no figures given anywhere in the source docs; made  admin-configurable instead | 1.2, 9.2 |
| Is a WhatsApp bot pre-qualification step ("Qualify: bot \+ telecaller" per the Business Flow doc) in scope anywhere, or does every lead reach a human telecaller first? | Scope boundary — affects 3.1, 7.1 |
| Lead unification across  Requirement/WhatsappLead/Enquiry/RequestCall — confirmed out of scope for this plan, but still an open gap for the platform overall | Scope boundary |
| In-house inventory sourcing/CRUD — confirmed out of scope for this plan (separate module), this plan only reads the isInHouseInventory flag | 1.5, 3.2 |
| 2–3% in-house brokerage invoicing — ties to the Phase 3 Finance/GST module, not planned anywhere yet | 3.4 |
| How should a telecaller account be removed or deactivated? The existing delete-user API is a hard delete with no clean-up of callbacks/qualifications, so Task 9.4 adds no delete action | 9.4 |

*Development Plan prepared: 05 Sep 2026* 

*Flow confirmed through discussion — ready for schema review*  
THE PLOT ONE — PROMOTER MODULE DEVELOPMENT PLAN 

Complete Task-by-Task Plan 

**Based on confirmed flow discussions** 

**Legend:** ✅ EXISTS \| �� MODIFY \| �� NEW 

**Timeline note:** every estimate below is raw hands-on-keyboard implementation time for that task alone — it does not include testing, code review, integration debugging, or meetings. Treat these totals as a floor on effort, not a calendar delivery date. 

INDEX

| \#  | Module  | Tasks  | Phase  | Status  Breakdown | Est. Time |
| :---- | ----- | :---- | :---- | :---- | :---- |
| M1  | Database /  Models | 6 tasks  | P0  | 0 EXISTS · 3  MODIFY · 3  NEW | 5h 00m |
| M2  | Authentication & Roles | 2 tasks  | P0  | 1 EXISTS · 0  MODIFY · 1  NEW | 30m |
| M3  | Project Listing  | 5 tasks  | P0/P1  | 0 EXISTS · 4  MODIFY · 1  NEW | 3h 20m |
| M4  | Plan & Payment  | 5 tasks  | P0/P1  | 0 EXISTS · 2  MODIFY · 3  NEW | 6h 35m |
| M5  | Lead  Management  (Promoter) | 4 tasks  | P0/P1  | 0 EXISTS · 0  MODIFY · 4  NEW | 3h 30m |
| M6  | Notifications  | 5 tasks  | P0  | 1 EXISTS · 0  MODIFY · 4  NEW | 1h 50m |
| M7  | Admin —  Campaign  Management | 5 tasks  | P0/P1  | 0 EXISTS · 0  MODIFY · 5  NEW | 5h 40m |
| M8  | Admin — CSV  Lead Import | 3 tasks  | P0/P1  | 0 EXISTS · 0  MODIFY · 3  NEW | 5h 10m |

| \#  | Module  | Tasks  | Phase  | Status  Breakdown | Est. Time |
| :---- | :---- | :---- | :---- | :---- | :---- |
| M9  | Admin —  Promoter  Management | 2 tasks  | P1  | 0 EXISTS · 2  MODIFY · 0  NEW | 1h 40m |
| M10  | Promoter Portal Layout | 3 tasks  | P1  | 0 EXISTS · 0  MODIFY · 3  NEW | 2h 05m |
| M11  | Automation /  Cron Jobs | 3 tasks  | P2  | 0 EXISTS · 0  MODIFY · 3  NEW | 2h 45m |
| M12  | Audit Log  Integration | 1 task  | P0  | 0 EXISTS · 0  MODIFY · 1  NEW | 30m |

Summary 

|  | Count |
| :---- | :---- |
| **Total Modules**  | **12** |
| **Total Tasks**  | **44** |
| ✅ EXISTS — no change  | 2 |
| �� MODIFY — change existing code  | 11 |
| �� NEW — build from scratch  | 31 |
| **Total Estimated Time**  | **38h 35m** |

Phase Overview

| Phase  | Focus  | Modules Involved  | Task Count |
| :---- | :---- | :---- | :---- |
| **Phase 1 (P0)**  | Core backend — DB, API, Admin activation, CSV import | M1, M2, M5, M6, M7, M8, M12 | 21 tasks |
| **Phase 2 (P1)**  | UI complete — all  frontend pages | M3, M4, M9, M10  | 15 tasks |
| **Phase 3 (P2)**  | Automation — cron jobs, pacing, expiry | M11  | 3 tasks |
| **Phase 4 (P3)**  | WhatsApp delivery  | —  | Later |

CONFIRMED PROMOTER FLOW (Reference) 

1\. Promoter posts project → Free, unlimited, no expiry 

2\. Promoter selects plan \+ pays → Razorpay inside portal 

3\. Admin activates campaign → Backend only, invisible to promoter 

4\. Admin uploads CSV leads → Matched to project (area \+ budget \+ type) 5\. Leads appear in portal → Portal notification sent to promoter 

6\. Promoter calls buyer → Updates lead status in portal 

7\. Lead limit reached → Promoter \+ Admin both notified 

**Campaign \= Admin tool only. Promoter never sees the word "Campaign".** MODULE 1 — DATABASE / MODELS   
**Module Estimated Time: 5h 00m (6 tasks)** 

TASK 1.1 — Campaign Model �� NEW 

**Estimated Time:** 1h 00m 

**File:** server/models/Campaign.js 

**Purpose:** Internal admin tool — links a promoter's project to a plan with committed lead count. Fields: 

● promoter (ref: User, required) 

● project (ref: Property, required) // 1:1 with a listing 

● plan (ref: SubscriptionPlan, required) 

● committedMinimum (Number, required) // 22 / 50 / 85 by plan ● deliveredCount (Number, default: 0\) // leads uploaded so far ● status (enum: draft/active/paused/completed/expired) 

● discountTier (Number, enum: 1/2/3/4) // volume discount position ● goLiveAt (Date) 

● expiresAt (Date) 

● paceStatus (enum: on\_track/behind/ahead/completed) 

● activatedBy (ref: User) // admin who activated 

● cityId (String) 

● notes (String) // admin internal notes 

● Timestamps 

**Indexes:** promoter, project, status 

TASK 1.2 — Modify Subscription Model �� MODIFY **Estimated Time:** 30m   
**File:** server/models/Subscription.js 

**Current:** One subscription per account 

**Change:** One subscription per campaign (project-specific) 

Add: 

● campaign (ref: Campaign) // links subscription to one campaign ● project (ref: Property) // which project this plan was bought for  
● invoiceNo (String, unique) // billing reference 

Remove: 

● leadsUsed (moved to Campaign.deliveredCount) 

TASK 1.3 — Modify Lead / Requirement Model �� MODIFY **Estimated Time:** 1h 15m   
**File:** server/models/Requirement.js 

**Current:** Generic buyer requirement, no campaign linkage 

**Add fields:** 

● campaignId (ref: Campaign, immutable) // set once, NEVER changes ● matchedProject (ref: Property) // project this lead is matched to ● csvImportBatch (ref: CsvImport) // which upload batch ● tier (enum: tier1/tier2) // general / ready-buyer ● source (enum: meta\_ad/reel/website/walkin/call) 

// Promoter-side status tracking 

● promoterStatus (enum: pending/contacted/site\_visit\_scheduled/ visited/interested/not\_interested/ 

closed\_won/closed\_lost, default: pending) 

● promoterStatusUpdatedAt (Date) 

● promoterNotes (String) 

● deliveredAt (Date) // when lead appeared in promoter portal ● notifiedAt (Date) // when portal notification was sent **Critical — campaignId immutability:** 

// Pre-save middleware in Requirement model 

RequirementSchema.pre('save', function(next) { 

if (\!this.isNew && this.isModified('campaignId')) { 

return next(new Error('campaignId is immutable once set')); 

} 

next(); 

}); 

**Matching fields (used during CSV import to validate lead relevance):** Lead field ↔ Project field 

preferredLocation ↔ city \+ locality 

minBudget-maxBudget ↔ sell.minPrice \- sell.maxPrice 

propertyType ↔ propertyType 

usageType ↔ usageType 

TASK 1.4 — CSV Import Batch Model �� NEW **Estimated Time:** 45m   
**File:** server/models/CsvImportBatch.js 

**Purpose:** Track each admin CSV upload for audit and deduplication.  
Fields: 

● campaign (ref: Campaign, required) 

● uploadedBy (ref: User, required) // admin 

● fileName (String) 

● totalRows (Number) 

● imported (Number) // successfully added 

● duplicates (Number) // skipped as duplicate 

● failed (Number) // validation failed rows 

● status (enum: processing/completed/failed) 

● errorLog (Array of Strings) 

● Timestamps 

TASK 1.5 — Modify Property / Listing Model �� MODIFY **Estimated Time:** 45m   
**File:** server/models/Property.js 

**Changes:** 

Add: 

● isCampaignActive (Boolean, default: false) 

● activeCampaign (ref: Campaign) 

● committedLeads (Number, default: 0\) // from plan 

● deliveredLeads (Number, default: 0\) // uploaded so far 

● totalUnits (Number) // optional: total plots in layout ● availableUnits (Number) // optional: remaining plots Remove logic: 

● expiresAt tied to subscription plan → listings never expire now ● propertyLimit check → listings are free and unlimited 

TASK 1.6 — Audit Log Model �� NEW 

**Estimated Time:** 45m 

**File:** server/models/AuditLog.js 

**Purpose:** Append-only log of every state change. Ships in Phase 1\. 

Fields: 

● actor (ref: User, required) 

● actorRole (String) // promoter/admin/system 

● action (String, required) // CAMPAIGN\_CREATED, LEAD\_DELIVERED etc. ● entity (String, required) // Campaign/Lead/Subscription/Property ● entityId (ObjectId, required) 

● before (Mixed) 

● after (Mixed) 

● reason (String) 

● timestamp (Date, default: now, immutable) 

// NO update, NO delete ever allowed on this collection  
MODULE 2 — AUTHENTICATION & ROLES 

**Module Estimated Time: 30m (2 tasks)** 

TASK 2.1 — Promoter Role Guard Middleware �� NEW 

**Estimated Time:** 20m 

**File:** server/middleware/promoterMiddleware.js 

// Verify user is a promoter (businessType \= Builder) 

const isPromoter \= async (req, res, next) \=\> { 

const user \= await User.findById(req.user.\_id).populate('businessType'); 

if (\!user.businessType \|\| user.businessType.name \!== 'Builder') { 

return res.status(403).json({ message: 'Promoter access only' }); 

} 

next(); 

}; 

**Use on:** All promoter-specific API routes 

TASK 2.2 — Promoter Onboarding Check ✅ EXISTS (minor check) **Estimated Time:** 10m   
Current OTP-based auth works fine. Just verify businessType is set to "Builder" when promoter registers. No major change needed. 

MODULE 3 — PROJECT LISTING 

**Module Estimated Time: 3h 20m (5 tasks)** 

TASK 3.1 — Remove Subscription Gate from Property Creation �� MODIFY **Estimated Time:** 20m   
**File:** server/controllers/propertyController.js 

**Current logic to REMOVE:** 

// DELETE THIS ENTIRE BLOCK: 

const propertyCount \= await Property.countDocuments({ seller: req.user.\_id }); 

if (propertyCount \>= propertyLimit) { 

return res.status(403).json({ message: 'Property limit reached' }); 

} 

**New logic:** 

// Listings are FREE and UNLIMITED for promoters 

// No limit check — just create it 

TASK 3.2 — Remove Listing Expiry Tied to Subscription �� MODIFY **Estimated Time:** 20m   
**File:** server/controllers/propertyController.js  
**Current:** expiresAt calculated from subscription.plan.propertyValidity **Change:** Listings never expire. Remove expiresAt calculation for promoters. // Remove: 

const validityDays \= plan?.propertyValidity \|\| FREE\_TIER\_VALIDITY; 

const expiresAt \= new Date(Date.now() \+ validityDays \* 86400000); 

// Replace with: 

const expiresAt \= null; // listings are permanent 

TASK 3.3 — My Projects API — Add Campaign Status �� MODIFY **Estimated Time:** 40m   
**File:** server/controllers/propertyController.js 

**Route:** GET /api/properties/my-listings 

**Add to response per listing:** 

{ 

...existingFields, 

isCampaignActive: true/false, 

campaignPlan: "Growth", // plan name if campaign active 

committedLeads: 50, // from plan 

deliveredLeads: 23, // uploaded so far 

remainingLeads: 27, // committedLeads \- deliveredLeads 

} 

TASK 3.4 — Post Property Form — Frontend Update �� MODIFY **Estimated Time:** 45m   
**File:** client/src/modules/promoter/pages/properties/PostProperty.jsx **Remove:** 

\* Subscription limit warning message 

\* "You can add X more properties" counter 

\* Expiry countdown 

**Add (optional fields):** 

\* Total Units / Plots in project 

\* Available Units / Plots 

**Keep everything else as-is** (form fields are comprehensive already) 

TASK 3.5 — My Projects Page — Frontend �� MODIFY **Estimated Time:** 1h 15m   
**File:** client/src/modules/promoter/pages/properties/MyProjects.jsx 

**Remove:** 

\* Subscription expiry alert 

\* Property limit counter  
**Add per project card:** 

┌─────────────────────────────────────────────┐ │ Villianur Layout �� Villianur │ 

│ │ 

│ Plan: Growth Leads: 23 / 50 ████████░░ │ 

│ │ 

│ \[View Leads\] \[Edit\] \[Mark Sold Out\] │ 

└─────────────────────────────────────────────┘ ┌─────────────────────────────────────────────┐ │ Bahour Layout �� Bahour │ 

│ │ 

│ No Active Plan │ 

│ │ 

│ \[View Project\] \[Edit\] \[Buy a Plan\] │ 

└─────────────────────────────────────────────┘ MODULE 4 — PLAN & PAYMENT   
**Module Estimated Time: 6h 35m (5 tasks)** 

TASK 4.1 — Plan Selection — Project Specific �� MODIFY **Estimated Time:** 2h 00m   
**File:** client/src/modules/promoter/pages/plans/SelectPlan.jsx 

**Current:** Generic plan selection for account 

**New:** Promoter selects WHICH PROJECT the plan is for first 

**Flow:** 

Step 1: Select project from My Projects list 

"Which project do you want to run leads for?" 

Step 2: Select plan 

┌──────────┬──────────┬──────────┐ 

│ STARTER │ GROWTH ⭐│ PRO │ 

│ ₹9,999 │ ₹24,999 │ ₹39,999 │ 

│ 22 leads │ 50 leads │ 85 leads │ 

└──────────┴──────────┴──────────┘ 

If 2nd campaign: 

→ Starter is DISABLED (grey) 

→ Volume discount shown: "20% off — ₹19,999" 

If 5th campaign: 

→ All plans DISABLED 

→ "Contact admin for Enterprise plan" 

Step 3: Review & Pay via Razorpay  
Project: Villianur Layout 

Plan: Growth — ₹24,999 

\[Pay Now\] 

Step 4: Success page 

"Payment received\! Admin will activate your 

leads within 24 hours." 

X 

**TASK 4.2 — Create Campaign Order API** �� **MODIFY** 

**Estimated Time:** 1h 30m   
**File:** server/controllers/subscriptionController.js   
**Route:** POST /api/campaigns/create-order   
**Changes from current createOrder:**   
// New validations to add:   
1\. Validate projectId belongs to this promoter   
2\. Check no active campaign already exists for this project   
3\. Count active campaigns for this promoter 

● If 4 active → block, return Enterprise message 

4\. If 2nd+ campaign: 

● Block Starter plan   
● Calculate discountTier (2→20%, 3→25%, 4→30%)   
● Apply discount to price 

5\. Create Razorpay order with project \+ plan metadata   
6\. Create Campaign with status: 'draft'   
7\. Create Subscription linked to campaign (status: pending) 

TASK 4.3 — Verify Payment & Create Pending Campaign �� MODIFY **Estimated Time:** 1h 15m   
**File:** server/controllers/subscriptionController.js 

**Route:** POST /api/campaigns/verify-payment 

**Changes from current verifyPayment:** 

// After Razorpay signature verified: 

1\. Update Campaign.status \= 'payment\_received' (NOT active yet) 

2\. Update Subscription.status \= 'active' 

3\. Set Property.committedLeads \= plan.committedMinimum 

4\. Create PaymentHistory record linked to campaign \+ project 

5\. Write to AuditLog: PAYMENT\_RECEIVED 

6\. Notify admin: "New payment received — activate campaign for \[Promoter Name\] / \[Project\]" 7\. Return success to promoter: "Payment received, admin activating soon"  
// Campaign stays in 'payment\_received' status until admin activates 

// Admin activation is SEPARATE step (Task 7.2) 

TASK 4.4 — Volume Discount Logic �� NEW 

**Estimated Time:** 20m 

**File:** server/utils/discountUtils.js 

const getVolumeDiscount \= (activeCampaignCount) \=\> { 

// activeCampaignCount \= number of CURRENTLY ACTIVE campaigns 

switch(activeCampaignCount) { 

case 0: return { tier: 1, discount: 0 }; // 1st campaign — full price 

case 1: return { tier: 2, discount: 20 }; // 2nd campaign — 20% off 

case 2: return { tier: 3, discount: 25 }; // 3rd campaign — 25% off 

case 3: return { tier: 4, discount: 30 }; // 4th campaign — 30% off 

default: return null; // 5th+ — Enterprise only 

} 

}; 

TASK 4.5 — Billing Page — Frontend �� NEW 

**Estimated Time:** 1h 30m 

**File:** client/src/modules/promoter/pages/plans/Billing.jsx 

Active Plans: 

┌─────────────────────────────────────────────┐ │ Villianur Layout │ 

│ Growth Plan — ₹24,999 │ 

│ Leads: 23/50 \| Status: Active │ 

│ \[Download Invoice\] │ 

└─────────────────────────────────────────────┘ Payment History: 

┌────────────┬──────────────────┬────────┬───────────┐ │ Date │ Project │ Plan │ Amount │ 

├────────────┼──────────────────┼────────┼───────────┤ │ 01 Aug 26 │ Villianur Layout │ Growth │ ₹24,999 │ 

│ 15 Jul 26 │ Bahour Layout │ Growth │ ₹19,999 │ 

└────────────┴──────────────────┴────────┴───────────┘ MODULE 5 — LEAD MANAGEMENT (PROMOTER SIDE) **Module Estimated Time: 3h 30m (4 tasks)** 

TASK 5.1 — My Leads API �� NEW 

**Estimated Time:** 45m  
**File:** server/controllers/leadController.js 

**Route:** GET /api/leads/my-leads 

// Returns all leads for this promoter across all their projects Query params: 

● projectId (optional — filter by specific project) ● status (optional — filter by promoterStatus) ● page, limit 

Response per lead: 

{ 

\_id, 

fullName, 

phoneNumber, 

email, 

preferredLocation, 

minBudget, 

maxBudget, 

propertyType, 

usageType, 

message, 

source, 

tier, 

deliveredAt, 

promoterStatus, 

promoterNotes, 

matchedProject: { title, locality } 

} 

TASK 5.2 — Update Lead Status API �� NEW **Estimated Time:** 45m   
**File:** server/controllers/leadController.js 

**Route:** PUT /api/leads/:leadId/status 

Body: { 

promoterStatus: 'contacted' \| 'site\_visit\_scheduled' \| 'visited' \| 'interested' \| 

'not\_interested' \| 'closed\_won' \| 'closed\_lost', 

promoterNotes: 'Called, interested in 30x40 plot' } 

Validation: 

● Lead must belong to this promoter's project ● Status must follow allowed transitions  
Write to AuditLog: LEAD\_STATUS\_UPDATED 

**Status Transitions:** 

pending 

→ contacted 

→ site\_visit\_scheduled 

→ visited 

→ interested → closed\_won 

→ not\_interested → closed\_lost 

→ not\_interested → closed\_lost 

TASK 5.3 — My Leads Page — Frontend �� NEW **Estimated Time:** 1h 30m   
**File:** client/src/modules/promoter/pages/leads/MyLeads.jsx 

**Layout:** 

Filter: \[All Projects ▼\] \[All Status ▼\] \[Date Range\] 

Lead Card: 

┌──────────────────────────────────────────────┐ │ Ramesh Kumar Today, 2:14 PM │ 

│ �� Villianur �� ₹25L–35L �� Plot │ 

│ �� \+91 98765 43210 �� ramesh@gmail.com │ 

│ "Looking for 30x40 corner plot near school" │ 

│ │ 

│ Status: \[Pending ▼\] \[Add Notes\] │ 

└──────────────────────────────────────────────┘ Status Dropdown Options: 

● Pending 

● Contacted 

● Site Visit Scheduled 

● Visited 

● Interested 

● Not Interested 

● Closed (Won) 

● Closed (Lost) 

TASK 5.4 — Lead Count Display Per Project �� NEW **Estimated Time:** 30m   
**File:** client/src/modules/promoter/pages/properties/MyProjects.jsx **Per project:** 

Leads: 23 / 50 ████████░░░░ 46% 

When 50/50 reached: 

Leads: 50 / 50 ██████████ 100% — Limit Reached  
MODULE 6 — NOTIFICATIONS 

**Module Estimated Time: 1h 50m (5 tasks)** 

TASK 6.1 — New Lead Portal Notification (Promoter) �� NEW **Estimated Time:** 30m   
**File:** server/utils/notificationService.js 

**Trigger:** When admin confirms CSV import → leads assigned to project // Send portal notification to promoter 

await sendPortalNotification({ 

userId: promoter.\_id, 

title: 'New Lead Received', 

message: You have a new lead for \${project.title}, type: 'new\_lead', 

link: '/promoter/my-leads', 

leadId: lead.\_id 

}); 

**Frontend:** Bell icon in promoter portal header with unread count badge 

TASK 6.2 — Lead Limit Reached Notification (Promoter) �� NEW **Estimated Time:** 20m   
**Trigger:** When deliveredCount \>= committedMinimum after CSV import // Notify promoter 

await sendPortalNotification({ 

userId: promoter.\_id, 

title: 'Lead Limit Reached', 

message: \`Your \${plan.name} plan for \${project.title} has reached 

its limit of \${committedMinimum} leads. 

Contact admin to extend your plan.\`, 

type: 'lead\_limit\_reached', 

link: '/promoter/plans' 

}); 

TASK 6.3 — Lead Limit Reached Notification (Admin) �� NEW **Estimated Time:** 20m   
**Trigger:** Same — when limit is reached 

// Notify admin 

await sendPortalNotification({ 

userId: adminUser.\_id, 

title: 'Promoter Lead Limit Reached', 

message: \`\${promoter.name} — \${project.title} has reached  
\${deliveredCount}/\${committedMinimum} leads.\`, 

type: 'admin\_lead\_limit', 

link: /admin/campaigns/\${campaign.\_id} 

}); 

TASK 6.4 — New Payment Notification (Admin) �� NEW 

**Estimated Time:** 20m 

**Trigger:** After Razorpay payment verified for a campaign 

// Notify admin to activate campaign 

await sendPortalNotification({ 

userId: adminUser.\_id, 

title: 'New Campaign Payment — Action Required', 

message: \`\${promoter.name} paid ₹\${amount} for 

\${plan.name} plan on \${project.title}. 

Please activate the campaign.\`, 

type: 'campaign\_activation\_required', 

link: /admin/campaigns/pending 

}); 

TASK 6.5 — Notification Bell Component ✅ EXISTS (minor update) **Estimated Time:** 20m   
Push notification infrastructure exists. Add portal/in-app notification type alongside existing push notifications. MODULE 7 — ADMIN: CAMPAIGN MANAGEMENT **Module Estimated Time: 5h 40m (5 tasks)** 

TASK 7.1 — Campaign Management Page �� NEW 

**Estimated Time:** 1h 30m 

**File:** client/src/modules/admin/pages/CampaignManagement.jsx 

**Admin sees:** 

Campaigns Overview: 

Filter: \[All Status ▼\] \[Promoter ▼\] \[Plan ▼\] 

┌──────────────────────────────────────────────────────────────┐ │ Promoter │ Project │ Plan │ Leads │ Status │ 

├──────────────────────────────────────────────────────────────┤ │ Ravi Builder │ Villianur Layout │ Growth │ 23/50 │ Active │ 

│ Kumar Dev │ Bahour Layout │ Starter │ 20/22 │ Active │ 

│ Priya Builders │ ECR Layout │ Pro │ 0/85 │ Draft │ 

└──────────────────────────────────────────────────────────────┘ TASK 7.2 — Activate Campaign (Admin) �� NEW  
**Estimated Time:** 1h 00m 

**File:** server/controllers/campaignController.js 

**Route:** PUT /api/admin/campaigns/:id/activate 

Logic: 

1\. Find campaign with status: 'payment\_received' 

2\. Set campaign.status \= 'active' 

3\. Set campaign.goLiveAt \= now 

4\. Set campaign.expiresAt \= now \+ plan.duration days 

5\. Set campaign.activatedBy \= req.user.\_id 

6\. Update Property.isCampaignActive \= true 

7\. Update Property.activeCampaign \= campaign.\_id 

8\. Write to AuditLog: CAMPAIGN\_ACTIVATED 

9\. Notify promoter: "Your plan is active\! Leads for \[Project\] will start arriving." 

TASK 7.3 — Campaign Detail View (Admin) �� NEW **Estimated Time:** 1h 15m   
**Route:** GET /api/admin/campaigns/:id 

**Admin sees (full mechanics visible to admin only):** 

Campaign: Villianur Layout — Growth Plan 

Promoter: Ravi Builder \| \+91 98765 43210 

Status: Active \| GoLive: 01 Aug 2026 \| Expires: 31 Aug 2026 

DELIVERY: 

Leads Delivered 23 / 50 Days Remaining: 18 

Tier 1 (General) 18 

Tier 2 (Ready) 5 

CSV IMPORTS: 

Batch 1 — 10 leads — 15 Aug 2026 — by Admin Arshad 

Batch 2 — 13 leads — 22 Aug 2026 — by Admin Arshad 

ACTIONS: 

\[Upload Leads CSV\] \[Pause Campaign\] \[Extend Campaign\] \[Mark Complete\] 

TASK 7.4 — Pause / Extend / Complete Campaign (Admin) �� NEW **Estimated Time:** 1h 15m   
**Routes:** 

PUT /api/admin/campaigns/:id/pause 

PUT /api/admin/campaigns/:id/extend Body: { extraDays: 7 } 

PUT /api/admin/campaigns/:id/complete 

Each action: 

\* Updates campaign status 

\* Writes to AuditLog  
\* Notifies promoter 

TASK 7.5 — Pending Campaigns Queue (Admin) �� NEW **Estimated Time:** 40m   
**Route:** GET /api/admin/campaigns/pending 

**Shows all campaigns with status: 'payment\_received' waiting for activation** Pending Activation (2): 

┌─────────────────────────────────────────────────────┐ │ Priya Builders — ECR Layout — Pro — ₹39,999 paid │ 

│ Paid: 28 Aug 2026 Plan: Pro Leads: 85 │ 

│ \[Activate Campaign\] │ 

└─────────────────────────────────────────────────────┘ MODULE 8 — ADMIN: CSV LEAD IMPORT **Module Estimated Time: 5h 10m (3 tasks)** 

TASK 8.1 — CSV Import API �� NEW 

**Estimated Time:** 2h 30m 

**File:** server/controllers/csvImportController.js 

**Route:** POST /api/admin/campaigns/:id/import-leads 

**Process:** 

Step 1: Receive CSV file (multer) 

Step 2: Parse CSV rows 

Step 3: Map columns to system fields: 

CSV Column → System Field 

"full\_name" → fullName (required) 

"phone\_number" → phoneNumber (required) 

"email" → email 

"preferred\_area" → preferredLocation 

"min\_budget" → minBudget 

"max\_budget" → maxBudget 

"property\_type" → propertyType 

"usage\_type" → usageType 

"message" → message 

Step 4: Validate each row: 

● phoneNumber must be 10 digits (required) 

● fullName must exist (required) 

Step 5: Deduplication check: 

● Check if phoneNumber already exists in this campaign 

● Check if phoneNumber exists in system (same project) 

● Mark duplicates, don't create  
Step 6: Create CsvImportBatch record 

Step 7: Create Requirement records for valid rows: 

● Set campaignId \= campaign.\_id (IMMUTABLE) 

● Set matchedProject \= campaign.project 

● Set promoterStatus \= 'pending' 

● Set deliveredAt \= now 

● Set source \= 'meta\_ad' 

Step 8: Update Campaign.deliveredCount \+= importedCount Update Property.deliveredLeads \+= importedCount 

Step 9: Check if deliveredCount \>= committedMinimum 

→ If yes: trigger lead limit notifications (Task 6.2 \+ 6.3) 

Step 10: Send portal notification to promoter for each new lead (Task 6.1) Step 11: Write to AuditLog: LEADS\_IMPORTED 

Step 12: Return summary: 

{ imported: 17, duplicates: 2, failed: 1, total: 20 } 

TASK 8.2 — CSV Column Mapping UI (Admin) �� NEW **Estimated Time:** 2h 00m   
**File:** client/src/modules/admin/pages/campaigns/ImportLeads.jsx **Step 1 — Upload:** 

Campaign: Villianur Layout — Growth (23/50 leads delivered) Remaining: 27 leads 

\[Choose CSV File\] or Drag & Drop 

Supported: Meta Lead Center export format 

**Step 2 — Map Columns:** 

CSV Column → System Field 

full\_name → \[Full Name ▼\] 

phone\_number → \[Phone Number ▼\] 

email\_address → \[Email ▼\] 

city → \[Preferred Location ▼\] 

budget → \[Budget ▼\] 

message → \[Message ▼\] 

**Step 3 — Preview:** 

✅ 17 new leads ready to import 

⚠️ 2 duplicates (already in system — will be skipped) 

❌ 1 invalid (missing phone number — will be skipped) 

\[Confirm Import\] \[Cancel\] 

**Step 4 — Success:** 

✅ Import Complete 

17 leads added to Villianur Layout  
Promoter has been notified 

Leads delivered: 40/50 

TASK 8.3 — Deduplication Logic �� NEW 

**Estimated Time:** 40m 

**File:** server/utils/deduplication.js 

const checkDuplicate \= async (phoneNumber, campaignId) \=\> { 

// Check 1: Same phone in same campaign 

const inCampaign \= await Requirement.findOne({ 

phoneNumber, 

campaignId 

}); 

// Check 2: Same phone in same project (any campaign) 

const inProject \= await Requirement.findOne({ 

phoneNumber, 

matchedProject: campaign.project 

}); 

return inCampaign \|\| inProject ? true : false; 

}; 

MODULE 9 — ADMIN: PROMOTER MANAGEMENT **Module Estimated Time: 1h 40m (2 tasks)** 

TASK 9.1 — Promoter Detail View �� MODIFY 

**Estimated Time:** 1h 00m 

**File:** client/src/modules/admin/pages/SellerList.jsx 

**Add to existing promoter/seller detail:** 

Promoter: Ravi Builder 

PROJECTS: 

┌────────────────────────────────────────────────────┐ │ Project │ Plan │ Leads │ Status │ 

├────────────────────────────────────────────────────┤ │ Villianur Layout │ Growth │ 23/50 │ Active │ 

│ Bahour Layout │ Starter │ 22/22 │ Limit Reached│ 

│ ECR Layout │ — │ — │ No Plan │ 

└────────────────────────────────────────────────────┘ PAYMENT HISTORY: 

\[Table of payments linked to projects\] 

TASK 9.2 — Campaign Status in Admin Dashboard �� MODIFY  
**Estimated Time:** 40m 

**File:** client/src/modules/admin/pages/Dashboard.jsx 

**Add to existing admin stats:** 

Active Campaigns : 12 

Pending Activation : 2 ← Action required 

Leads Uploaded Today: 34 

Campaigns at Limit : 1 

MODULE 10 — PROMOTER PORTAL LAYOUT **Module Estimated Time: 2h 05m (3 tasks)** 

TASK 10.1 — Promoter Portal Layout �� NEW **Estimated Time:** 45m   
**File:** client/src/modules/promoter/layout/PromoterLayout.jsx 

**Sidebar navigation:** 

THE PLOT ONE 

────────────── 

�� My Projects 

�� My Leads 

�� Plans & Billing 

�� Profile 

────────────── 

�� Notifications (badge count) 

�� Logout 

**No campaign section visible anywhere.** 

TASK 10.2 — Promoter Home Dashboard �� NEW **Estimated Time:** 1h 00m   
**File:** client/src/modules/promoter/pages/Dashboard.jsx 

Welcome back, Ravi\! 

YOUR PROJECTS: 

┌─────────────────────────────────────────┐ │ Villianur Layout Growth Plan │ 

│ Leads: 23/50 ████████░░ 46% │ 

│ New today: 3 │ 

│ \[View Leads\] │ 

└─────────────────────────────────────────┘ ┌─────────────────────────────────────────┐ │ Bahour Layout │ 

│ No active plan │  
│ \[Buy a Plan\] │ 

└─────────────────────────────────────────┘ 

TASK 10.3 — Promoter Routes Setup �� NEW **Estimated Time:** 20m   
**File:** client/src/modules/promoter/PromoterRoutes.jsx 

Routes: 

/promoter/dashboard 

/promoter/my-projects 

/promoter/my-projects/add 

/promoter/my-projects/:id/edit 

/promoter/my-leads 

/promoter/my-leads/:projectId 

/promoter/plans 

/promoter/plans/select/:projectId 

/promoter/billing 

/promoter/profile 

MODULE 11 — AUTOMATION / CRON JOBS **Module Estimated Time: 2h 45m (3 tasks)** 

TASK 11.1 — Campaign Pacing Check �� NEW **Estimated Time:** 1h 00m   
**File:** server/utils/cronJobs.js 

**Frequency:** Daily at 7:00 AM 

// Per active campaign: 

const dailyTarget \= (committedMinimum \- deliveredCount) / daysRemaining; const actualDailyAvg \= deliveredCount / daysElapsed; 

if (actualDailyAvg \< dailyTarget \* 0.85) { 

// Behind by 15% — alert admin 

campaign.paceStatus \= 'behind'; 

notifyAdmin(\`\${project.title} is behind pace. 

Target: \${dailyTarget}/day \| Actual: \${actualDailyAvg}/day\`); } 

if (actualDailyAvg \> dailyTarget \* 1.30) { 

// Ahead by 30% 

campaign.paceStatus \= 'ahead'; 

notifyAdmin(\${project.title} is ahead of pace.); }  
TASK 11.2 — Campaign Expiry Check �� NEW 

**Estimated Time:** 1h 00m 

**File:** server/utils/cronJobs.js 

**Frequency:** Daily at midnight 

// Find campaigns expiring today 

const expiring \= await Campaign.find({ 

expiresAt: { \$lte: new Date() }, 

status: 'active' 

}); 

for (const campaign of expiring) { 

if (campaign.deliveredCount \< campaign.committedMinimum) { 

// Minimum not met — extend by 7 days 

campaign.expiresAt \= addDays(campaign.expiresAt, 7); 

campaign.paceStatus \= 'behind'; 

notifyPromoter('Your plan has been extended. We will complete your leads.'); 

notifyAdmin(\${project.title} extended — \${deliveredCount}/\${committedMinimum} leads); 

} else { 

// Minimum met — mark expired 

campaign.status \= 'expired'; 

notifyPromoter('Your plan is complete. Contact admin to renew.'); 

notifyAdmin(\${project.title} campaign completed.); 

} 

await campaign.save(); 

writeAuditLog('CAMPAIGN\_EXPIRY\_PROCESSED', campaign); 

} 

TASK 11.3 — 7AM Self-Audit Job �� NEW 

**Estimated Time:** 45m 

**File:** server/utils/cronJobs.js 

**Frequency:** Daily at 7:00 AM 

// Check all cron jobs ran successfully 

// Check no orphaned leads (campaignId set but not delivered) 

// Check no campaign over-delivered 

// Send summary to admin portal notification 

"Daily Audit ✅ 

Active Campaigns : 12 

Leads imported today: 34 

Pending activation : 2 

Behind pace : 1  
Orphaned leads : 0" 

MODULE 12 — AUDIT LOG INTEGRATION 

**Module Estimated Time: 30m (1 task)** 

TASK 12.1 — Audit Log Writer Utility �� NEW 

**Estimated Time:** 30m 

**File:** server/utils/auditLogger.js 

const writeAudit \= async ({ actor, actorRole, action, entity, entityId, before, after, reason }) \=\> { await AuditLog.create({ 

actor, actorRole, action, entity, entityId, before, after, reason, 

timestamp: new Date() 

}); 

}; 

**Events to log:** 

CAMPAIGN\_CREATED → when admin creates campaign 

PAYMENT\_RECEIVED → when Razorpay payment verified 

CAMPAIGN\_ACTIVATED → when admin activates campaign 

LEADS\_IMPORTED → when CSV import completes 

LEAD\_STATUS\_UPDATED → when promoter updates lead status 

LEAD\_LIMIT\_REACHED → when deliveredCount hits committedMinimum 

CAMPAIGN\_PAUSED → admin pauses campaign 

CAMPAIGN\_EXTENDED → admin extends campaign 

CAMPAIGN\_COMPLETED → campaign marked complete 

CAMPAIGN\_EXPIRED → auto-expiry by cron 

PHASE PLAN 

PHASE 1 — Core (Build First)

| Module  | Tasks  | Priority |
| :---- | :---- | :---- |
| Database Models  | 1.1 to 1.6  | �� P0 |
| Auth Guard  | 2.1  | �� P0 |
| Remove Subscription Gate  | 3.1, 3.2  | �� P0 |
| Plan & Payment (project-specific)  | 4.1 to 4.4  | �� P0 |
| Admin Campaign Activation  | 7.2, 7.5  | �� P0 |
| CSV Lead Import (API)  | 8.1, 8.3  | �� P0 |
| My Leads (promoter)  | 5.1, 5.2  | �� P0 |

| Module  | Tasks  | Priority |
| :---- | :---- | :---- |
| Lead Status Update  | 5.2  | �� P0 |
| Notifications (basic)  | 6.1, 6.2, 6.3, 6.4  | �� P0 |
| Audit Log  | 12.1  | �� P0 |

PHASE 2 — UI Complete 

| Module  | Tasks  | Priority |
| :---- | :---- | :---- |
| Promoter Portal Layout  | 10.1, 10.2, 10.3  | �� P1 |
| My Projects Page  | 3.4, 3.5  | �� P1 |
| My Leads Page (frontend)  | 5.3, 5.4  | �� P1 |
| Select Plan Flow (frontend)  | 4.1  | �� P1 |
| Billing Page  | 4.5  | �� P1 |
| CSV Import UI (admin)  | 8.2  | �� P1 |
| Campaign Management UI  | 7.1, 7.3, 7.4  | �� P1 |
| Admin Promoter View  | 9.1, 9.2  | �� P1 |
| My Projects API update  | 3.3  | �� P1 |

PHASE 3 — Automation & Polish 

| Module  | Tasks  | Priority |
| :---- | :---- | :---- |
| Campaign Pacing Cron  | 11.1  | �� P2 |
| Campaign Expiry Cron  | 11.2  | �� P2 |
| 7AM Self-Audit  | 11.3  | �� P2 |
| Volume Discount Logic  | 4.4  | �� P2 |
| WhatsApp Lead Delivery  | Later phase  | �� P3 |

COMPLETE TASK COUNT

| Status  | Count |
| :---- | :---- |
| ✅ EXISTS — no change  | 2 |
| �� MODIFY — existing code changes  | 11 |

| Status  | Count |
| :---- | :---- |
| �� NEW — build from scratch  | 31 |
| **Total**  | **44 tasks** |

COMPLETE TIME ESTIMATE 

| Module  | Est. Time |
| :---- | :---- |
| M1 — Database / Models  | 5h 00m |
| M2 — Authentication & Roles  | 30m |
| M3 — Project Listing  | 3h 20m |
| M4 — Plan & Payment  | 6h 35m |
| M5 — Lead Management (Promoter)  | 3h 30m |
| M6 — Notifications  | 1h 50m |
| M7 — Admin — Campaign Management  | 5h 40m |
| M8 — Admin — CSV Lead Import  | 5h 10m |
| M9 — Admin — Promoter Management  | 1h 40m |
| M10 — Promoter Portal Layout  | 2h 05m |
| M11 — Automation / Cron Jobs  | 2h 45m |
| M12 — Audit Log Integration  | 30m |
| **GRAND TOTAL**  | **38h 35m** |

**Reminder:** this is raw implementation time only — no testing, review, or integration buffer. Use it as a floor when building your own delivery estimate, not as the delivery date itself. 

STILL NEEDS CONFIRMATION

| Question  | Blocks Task |
| :---- | :---- |
| Which fields does promoter see per lead (exact CSV column mapping) | 5.1, 8.1, 8.2 |
| How does promoter select project when buying plan — from My Projects page or plan page? | 4.1 |
| WhatsApp API provider (Twilio / Wati / Meta Cloud)  | Phase 3 |
| Trial plan (Lead Proof / Full Proof) — is this in scope for Phase 1? | 4.1 |

*Development Plan prepared: 28 Aug 2026* 

*Flow confirmed through discussion — ready for schema review*  
THE PLOT ONE — ADMIN MODULE DEVELOPMENT PLAN 

Complete Task-by-Task Plan 

**Based on confirmed flow discussions \+ existing codebase review** 

**Legend:** ✅ EXISTS \| �� MODIFY \| �� NEW 

INDEX 

| \#  | Module  | Tasks  | Phase  | Status Breakdown |
| :---- | ----- | :---- | :---- | :---- |
| M1  | Dashboard  Enhancements | 2 tasks  | P1  | 0 EXISTS · 2 MODIFY · 0 NEW |
| M2  | Campaign  Management —  Backend | 3 tasks  | P0  | 0 EXISTS · 1 MODIFY · 2 NEW |
| M3  | Campaign  Management — UI | 5 tasks  | P1  | 0 EXISTS · 0 MODIFY · 5 NEW |
| M4  | CSV Lead Import  | 3 tasks  | P0/P1  | 0 EXISTS · 0 MODIFY · 3 NEW |
| M5  | Admin Lead  Management | 2 tasks  | P1  | 0 EXISTS · 0 MODIFY · 2 NEW |
| M6  | Promoter  Management | 2 tasks  | P1  | 0 EXISTS · 2 MODIFY · 0 NEW |
| M7  | Subscription Plan Manager | 2 tasks  | P0/P1  | 0 EXISTS · 1 MODIFY · 1 NEW |
| M8  | Audit Log Viewer  | 2 tasks  | P2  | 0 EXISTS · 0 MODIFY · 2 NEW |
| M9  | Admin Notifications  | 2 tasks  | P0  | 0 EXISTS · 1 MODIFY · 1 NEW |
| M10  | Sidebar Navigation  | 1 task  | P1  | 0 EXISTS · 1 MODIFY · 0 NEW |

Summary

|  | Count |
| :---- | :---- |
| **Total Modules**  | **10** |
| **Total Tasks**  | **24** |

|  | Count |
| :---- | :---- |
| ✅ EXISTS — no change  | 0 |
| �� MODIFY — change existing code  | 8 |
| �� NEW — build from scratch  | 16 |

Phase Overview 

| Phase  | Focus  | Modules  | Tasks |
| :---- | ----- | :---- | :---- |
| **Phase 1 (P0)**  | Core backend APIs — campaign CRUD, CSV  import API, notification model, plan updates | M2, M4, M7, M9  | 8 tasks |
| **Phase 2 (P1)**  | All admin UI pages  | M1, M3, M5, M6, M10 \+ M4 UI | 14 tasks |
| **Phase 3 (P2)**  | Audit log viewer \+ export  | M8  | 2 tasks |

CONFIRMED ADMIN FLOW (Reference) 

1\. Promoter pays online → Campaign created with status: payment\_received 

2\. Admin sees pending queue → Notification \+ badge in admin panel 

3\. Admin reviews \+ activates → Campaign goes active, promoter notified 

4\. Admin uploads CSV leads → Matched to project, leads assigned to campaign 

5\. Admin imports & confirms → Promoter portal gets leads \+ notification 

6\. Admin monitors delivery → Campaign list shows progress per campaign 

7\. Campaign pacing alert → Admin notified if behind/ahead of pace 

8\. Lead limit reached → Both admin and promoter notified 

9\. Campaign expires → Auto-checked by cron; admin notified 

**Campaign \= Admin's primary tool. Admin sees ALL mechanics. Promoter sees outcomes only.** MODULE 1 — DASHBOARD ENHANCEMENTS   
**Module Estimated Time: 2 hr 30 mins (2 tasks)** 

TASK 1.1 — Dashboard Stats API �� MODIFY 

**Estimated Time:** 1 hr 15 mins 

**File:** server/controllers/userController.js (or dashboard API) 

**Current fetch-notification-counts returns:** 

badgeRequests, sellerProperties, enquiries, requirements, 

callRequests, contactMessages, marketingRequests, supportTickets 

**Add to response:**  
activeCampaigns: await Campaign.countDocuments({ status: 'active' }), 

pendingActivation: await Campaign.countDocuments({ status: 'payment\_received' }), leadsUploadedToday: await Requirement.countDocuments({ 

campaignId: { \$exists: true }, 

deliveredAt: { \$gte: startOfToday } 

}), 

campaignsAtLimit: await Campaign.countDocuments({ 

\$expr: { \$gte: \['\$deliveredCount', '\$committedMinimum'\] }, 

status: 'active' 

}), 

campaignsBehindPace: await Campaign.countDocuments({ paceStatus: 'behind' }), 

TASK 1.2 — Dashboard UI — Campaign Stats Cards �� MODIFY **Estimated Time:** 1 hr 15 mins   
**File:** client/src/modules/admin/pages/dashboard/Dashboard.jsx 

**Add campaign metric cards alongside existing stats:** 

┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐ 

│ Active │ │ Pending │ │ Leads Today │ │ At Limit │ 

│ Campaigns │ │ Activation │ │ │ │ │ 

│ 12 │ │ 2 ⚠️ │ │ 34 │ │ 1 �� │ 

│ │ │ Action required │ │ │ │ │ 

└─────────────────┘ └─────────────────┘ └─────────────────┘ └─────────────────┘ 

**Clicking "Pending Activation" card → navigates to \`/admin/campaigns/pending\`** MODULE 2 — CAMPAIGN MANAGEMENT BACKEND **Module Estimated Time: 4 hr (3 tasks)** 

TASK 2.1 — Campaign Controller (Admin APIs) �� NEW **Estimated Time:** 2 hr   
**File:** server/controllers/campaignController.js 

Routes to implement: 

GET /api/admin/campaigns → getAllCampaigns (with filters) 

GET /api/admin/campaigns/pending → getPendingCampaigns (status: payment\_received) GET /api/admin/campaigns/:id → getCampaignDetail 

PUT /api/admin/campaigns/:id/activate → activateCampaign 

PUT /api/admin/campaigns/:id/pause → pauseCampaign 

PUT /api/admin/campaigns/:id/extend → extendCampaign (body: { extraDays }) PUT /api/admin/campaigns/:id/complete → completeCampaign 

**activateCampaign logic:**  
1\. Find campaign with status: 'payment\_received' 

2\. Set campaign.status \= 'active' 

3\. Set campaign.goLiveAt \= now 

4\. Set campaign.expiresAt \= now \+ plan.duration days 

5\. Set campaign.activatedBy \= req.user.\_id 

6\. Update Property.isCampaignActive \= true 

7\. Update Property.activeCampaign \= campaign.\_id 

8\. Write AuditLog: CAMPAIGN\_ACTIVATED 

9\. Notify promoter (portal): "Your plan is active\! Leads will start arriving." 10\. Decrement pending count in admin notification 

**extendCampaign logic:** 

1\. campaign.expiresAt \+= extraDays 

2\. Write AuditLog: CAMPAIGN\_EXTENDED 

3\. Notify promoter: "Your plan has been extended by X days." **completeCampaign logic:** 

1\. campaign.status \= 'completed' 

2\. campaign.paceStatus \= 'completed' 

3\. Property.isCampaignActive \= false 

4\. Write AuditLog: CAMPAIGN\_COMPLETED 

5\. Notify promoter: "Your plan is complete. Contact admin to renew." 

TASK 2.2 — Campaign Routes �� NEW 

**Estimated Time:** 1 hr 

**File:** server/routes/campaignRoutes.js 

const router \= express.Router(); 

const { protect, isAdmin } \= require('../middleware/authMiddleware'); const ctrl \= require('../controllers/campaignController'); 

// Admin routes — all protected \+ admin guard 

router.get('/', protect, isAdmin, ctrl.getAllCampaigns); 

router.get('/pending', protect, isAdmin, ctrl.getPendingCampaigns); router.get('/:id', protect, isAdmin, ctrl.getCampaignDetail); 

router.put('/:id/activate', protect, isAdmin, ctrl.activateCampaign); router.put('/:id/pause', protect, isAdmin, ctrl.pauseCampaign); router.put('/:id/extend', protect, isAdmin, ctrl.extendCampaign); router.put('/:id/complete', protect, isAdmin, ctrl.completeCampaign); module.exports \= router; 

TASK 2.3 — Register Routes in server/index.js �� MODIFY **Estimated Time:** 1 hr   
**File:** server/index.js  
**Add:** 

const campaignRoutes \= require('./routes/campaignRoutes'); 

app.use('/api/admin/campaigns', campaignRoutes); 

MODULE 3 — CAMPAIGN MANAGEMENT UI 

**Module Estimated Time: 7 hr 15 mins (5 tasks)** 

TASK 3.1 — Pending Campaigns Page �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/admin/pages/campaigns/PendingCampaigns.jsx 

**Route:** /admin/campaigns/pending 

Pending Activation (2) 

┌───────────────────────────────────────────────────────────────── ────┐ 

│ Priya Builders Paid: 28 Aug 2026 │ 

│ ECR Layout Plan: Pro │ 

│ ₹39,999 received via Razorpay 85 leads committed│ 

│ │ 

│ \[View Campaign Details\] \[Activate Campaign\] │ 

└───────────────────────────────────────────────────────────────── ────┘ 

┌───────────────────────────────────────────────────────────────── ────┐ 

│ Ravi Builders Paid: 27 Aug 2026 │ 

│ Villianur Layout Plan: Growth │ 

│ ₹24,999 received via Razorpay 50 leads committed│ 

│ │ 

│ \[View Campaign Details\] \[Activate Campaign\] │ 

└───────────────────────────────────────────────────────────────── ────┘ 

**Activate Campaign → confirmation modal → calls PUT /api/admin/campaigns/:id/activate** 

TASK 3.2 — Campaign List Page �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/admin/pages/campaigns/CampaignList.jsx 

**Route:** /admin/campaigns 

All Campaigns 

Filter: \[All Status ▼\] \[All Promoters ▼\] \[All Plans ▼\] 

┌───────────────────────────────────────────────────────────────── ───────────┐ 

│ Promoter │ Project │ Plan │ Leads │ Pace │ Status │  
├───────────────────────────────────────────────────────────────── ───────────┤ 

│ Ravi Builder │ Villianur Layout │ Growth │ 23/50 │ On Track │ Active │ 

│ Kumar Dev │ Bahour Layout │ Starter │ 20/22 │ Ahead │ Active │ 

│ Priya Builders │ ECR Layout │ Pro │ 0/85 │ — │ Pending │ 

│ Anand Const │ Auro Layout │ Growth │ 50/50 │ Limit │ Completed │ 

└───────────────────────────────────────────────────────────────── ───────────┘ 

Status badges: 

Active → green 

Pending → amber (payment received, not yet activated) 

Paused → grey 

Completed → blue 

Expired → red 

TASK 3.3 — Campaign Detail Page �� NEW 

**Estimated Time:** 2 hr 

**File:** client/src/modules/admin/pages/campaigns/CampaignDetail.jsx 

**Route:** /admin/campaigns/:id 

Campaign Detail — Admin View 

─── CAMPAIGN INFO ────────────────────────────────────────────── Promoter: Ravi Builder �� 98765 43210 

Project: Villianur Layout �� Villianur, Pondicherry 

Plan: Growth (₹24,999) 

Status: Active 

Discount: 20% off — 2nd campaign (Tier 2\) 

GoLive: 01 Aug 2026 

Expires: 31 Aug 2026 (18 days remaining) 

Activated by: Admin Arshad 

─── DELIVERY PROGRESS ───────────────────────────────────────── Leads Delivered 23 / 50 ████████░░░ 46% 

Tier 1 (General) 18 

Tier 2 (Ready) 5 

Pace Status: On Track 

─── CSV IMPORT HISTORY ──────────────────────────────────────── ┌──────────────────────────────────────────────────────────────┐ │ Batch │ Date │ Imported │ Duplicates │ Failed │ By │ 

├──────────────────────────────────────────────────────────────┤ │ \#1 │ 15 Aug 2026 │ 10 │ 0 │ 0 │ Arsh │ 

│ \#2 │ 22 Aug 2026 │ 13 │ 2 │ 1 │ Arsh │  
└──────────────────────────────────────────────────────────────┘ ─── ACTIONS ──────────────────────────────────────────────────── \[Upload Leads CSV\] \[Pause Campaign\] \[Extend Campaign\] \[Mark Complete\] 

TASK 3.4 — Campaign Action Modals �� NEW 

**Estimated Time:** 1 hr 30 mins 

**File:** Inside CampaignDetail.jsx 

**Activate Confirmation Modal:** 

Are you sure you want to activate this campaign? 

Project: Villianur Layout 

Plan: Growth — 50 leads committed 

This will notify the promoter immediately. 

\[Cancel\] \[Activate\] 

**Extend Campaign Modal:** 

Extend Campaign Duration 

Current expiry: 31 Aug 2026 

Extend by: \[7\] days (input field) 

New expiry: 07 Sep 2026 

Reason (optional): \[\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\] 

\[Cancel\] \[Confirm Extension\] 

**Pause/Complete Modal:** 

Pause Campaign? 

This will pause lead delivery. The promoter will be notified. 

\[Cancel\] \[Pause\] 

TASK 3.5 — Admin Campaign Routes (Frontend) �� NEW 

**Estimated Time:** 1 hr 15 mins 

**File:** client/src/modules/admin/AdminRoute.jsx (or wherever routes are defined) 

**Add routes:** 

/admin/campaigns → CampaignList 

/admin/campaigns/pending → PendingCampaigns 

/admin/campaigns/:id → CampaignDetail 

MODULE 4 — CSV LEAD IMPORT 

**Module Estimated Time: 5 hr 30 mins (3 tasks)** 

TASK 4.1 — CSV Import Controller �� NEW 

**Estimated Time:** 2 hr 

**File:** server/controllers/csvImportController.js 

**Route:** POST /api/admin/campaigns/:id/import-leads