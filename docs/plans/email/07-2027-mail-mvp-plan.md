# Xynes Mail MVP implementation plan

**Goal** · A workspace owner verifies a pilot domain and provisions a member mailbox. The member signs into Xynes Mail with their existing Xynes identity and can receive, find, reply to, and send mail from their workspace address. Offboarding blocks access and retains data under the pilot agreement.

**Architecture** · A Lumia web app calls the Xynes Gateway and a small Mail service. Workspace Admin owns the domain and membership, the Mail service owns provisioning, authorization and retries, and Stalwart owns mailbox contents and delivery. Prototype locally over JMAP while confirming the production hosting path. [Research and provider decision](05-2027-mail-provider-research.md), [system design](06-2027-mail-system-design.md)

**Stack** · Next.js, React, Lumia Design System, Xynes Auth SDK, Bun/TypeScript, Postgres, Drizzle and Supabase migrations, Gateway/Authz, and JMAP.

## Pilot scope

- One new mail domain per enabled workspace and one personal mailbox per active member. Start with one internal workspace plus a second isolated test workspace. Plan for up to two external opt-in workspaces and 25 active pilot mailboxes in total. These are proposed planning limits.
- Workspace owner can see DNS and provisioning status, provision, suspend, and resume. A user can see Inbox, Sent, and Drafts, read threads, search, mark read/unread, archive, compose and reply, and handle bounded attachments.
- Defer self-service cutover of live domains, account migration, shared inboxes, aliases, native clients, Gmail/Graph imports, calendar, contacts, campaigns, and CRM integration. Self-service domain-restricted joining and auto-provisioning are follow-up policies. For the pilot, a user can join with a reachable login address before their new mailbox exists.

## Agent assignments

Use the [2027 agent backlog](08-2027-mail-agent-stories/README.md) for story ownership, prerequisites, fixtures, acceptance checks, and rollout gates.

## Workstream and estimates

Estimates are engineer-days for the recommended Stalwart path, before vendor lead time, review, DNS control, and support sign-off. Allow **17–25 engineer-days** across the six work packages. An IMAP/SMTP fallback needs a fresh estimate after the protocol proof. Treat the initial packages as thin implementation slices. Earlier EC identifiers remain traceability labels for expanded stories, with the narrower pilot scope and sequencing below proposed for 2027.

| Work package | Owner | Effort | Depends on | Existing backlog |
| --- | --- | --- | --- | --- |
| 1. Provider and identity proof | Platform and mail engineering | 2–3 d | None | EC-1 and EC-6 feasibility |
| 2. Domain and mailbox lifecycle | Accounts, Infra and mail engineering | 3–4 d | Approved internal path and domain/identity decisions from 1 | EC-2 to EC-5 |
| 3. Mailbox API and safe submission | Mail and Gateway engineering | 4–6 d | 1 and core contracts from 2 | EC-5 to EC-7, EC-9 |
| 4. Webmail and Workspace Admin flows | Frontend engineering | 4–6 d | Draft contracts from 2 and 3 | EC-8 and EC-9 |
| 5. Internal integration and operations proof | Platform, mail and QA | 2–3 d | 2 to 4 | EC-7 and EC-9 verification |
| 6. External pilot | Product, platform and support | 2–3 d | 5 and signed-off hosting path | Pilot release |

### 1. Prove provider and identity

- [ ] Define the first design partner's need, confirm that hosted addresses are the primary outcome, and record a decision deadline against the pilot date.
- [ ] Run a pinned disposable Stalwart build. Use the Enterprise evaluation for the two-tenant proof if available. Show domain/account provisioning, JMAP folder and thread read, draft save, an external submission, inbound receipt, mailbox-scoped authorization, and provider-side revocation. Record tested build, API capabilities, and authentication requirements.
- [ ] Compare that exact credential and provisioning flow with managed Stalwart. Collect availability, allowed account operations, limits, regional and commercial terms, abuse escalation, and recovery/export answers. If timing makes OpenSRS a real option, witness both IMAP read and SMTP send with scoped credentials before budgeting an adapter.
- [ ] Capture the prototype result and production provider decision separately. Return to the prior EC-1 decision where formal license or commercial approval is needed. Production licensing, terms, and DNS changes require the accountable owner.

**Working paths** · Earlier decision labels `EC-1` and `EC-6`. Proposed proof notes `xynes-infra/docs/plans/email/stalwart-jmap-poc-notes.md`.

**Pass evidence** · Two-workspace ownership and credential test results, one isolated mail round trip, demonstrable suspend/revoke behavior, and a proposed hosting decision with named owners. Proceed with internal development while external availability is pending.

### 2. Implement domain and mailbox lifecycle

- [ ] Add the mail binding and service-owned tables from the system design. Verify one active provider mapping per mailbox and atomic address reservation and operation creation. Confirm migrations and role/route seeds roll forward from an existing database and rebuild on clean local bootstrap.
- [ ] Add state-based provisioning with actual provider readback. Integrate Workspace Admin verification and current membership. Build suspend/resume and a repeatable path to reconcile failed or missed offboarding.
- [ ] Implement owner-only admin actions and access outcomes for enabled, unverified, pending, failed, active, and suspended states. Provide the pilot DNS checklist and retain old MX values for rollback.

**Working paths** · `xynes-infra/supabase/migrations/`, `xynes-infra/scripts/bootstrap-local-db.sh`, `xynes-accounts-service/src/actions/handlers/integrations/domains.ts`, `xynes-accounts-service/src/actions/registry.ts`, and the proposed `xynes-mail-service/drizzle/` and `xynes-mail-service/src/actions/mailboxes.ts`.

**Pass evidence** · Run `bash scripts/test/workspace-admin-integrations-migration.test.sh` from `xynes-infra`. Add focused checks for two concurrent requests for one address, a lost provider response, an inactive member, and membership removal while provisioning is in flight. A repeated request ends with one provisioned mailbox and a removed member never regains access through a stale job.

### 3. Implement mailbox API and submission

- [ ] Wire Gateway route registry, service registration, Authz actions, secret references, and Mail readiness. Prove requests deny missing auth, API keys, and cross-workspace or cross-mailbox access, including access to operation status and attachment IDs.
- [ ] Implement the JMAP adapter with provider search, authorized attachment streaming, and state handling for read/unread and archive. Validate the selected Gateway transport for bounded uploads/downloads. Handle provider timeouts, transient failures, lost responses, and pagination.
- [ ] Add draft save and the send operation. Test duplicate clicks, distinct keys targeting one draft version, provider acceptance followed by a lost response, rate limiting, and an unavailable mailbox. Make ambiguous sends visible and reconcile before retry.
- [ ] Bind From to the mailbox identity, sanitize HTML, and enforce attachment policy. Check that redaction covers error paths and monitoring stores only operational metadata.

**Working paths** · Existing `xynes-gateway/src/config/env.ts`, `xynes-gateway/src/data/postgresRouteRepository.ts`, `xynes-authz-service/src/db/seed/permissions.config.ts`, and `xynes-infra/docker-compose.dev.yml`. Proposed `xynes-mail-service/src/providers/stalwart.ts`, `xynes-mail-service/src/actions/messages.ts`, `xynes-mail-service/src/workers/mail-operations.ts`, with tests alongside the relevant modules.

**Pass evidence** · `bun test` in the new Mail service and affected backend repos. The contract tests cover one submission per draft version, permission enforcement on every route, correct mailbox search and pagination, and no credential or mail-content leakage in errors or logs.

### 4. Build the Lumia inbox and administration

- [ ] Use the shared workspace shell, authorization flows and localization. Build the inbox, thread, composer, search, and attachment states. Clear scoped UI data on workspace switch and show pending and uncertain sends explicitly.
- [ ] Extend the Workspace Admin integrations surface with enablement, DNS instructions, provisioning status, and suspend/resume. Identity activation comes before provisioning. Use provider session/link status feedback only if the credential proof requires it.
- [ ] Follow the existing shell scroll contract and keyboard patterns. Check tab order, focus restoration, screen-reader labels, empty/loading/error states and supported desktop and mobile widths.

**Working paths** · Existing `xynes-auth-app/src/app/dashboard/integrations/page.tsx` and `xynes-auth-app/src/app/dashboard/integrations/components/WorkspaceIntegrationsDashboard.tsx`. Proposed `xynes-mail-web/src/app/mail/page.tsx` and its shared layout and view components. Reuse `lumia-ds/packages/layout/`, `lumia-ds/packages/editor/` and `xynes-auth-sdk`.

**Pass evidence** · Run `pnpm test` and `pnpm lint` in the affected frontend apps after wiring their package scripts. Verify two workspace sessions, switching workspaces with mail open, and retry or reconnect UI with provider failures. Capture a browser pass for list, thread, compose, keyboard access, attachment and admin flows.

### 5. Prove the internal end-to-end and operating paths

- [ ] Use two isolated workspaces and disposable mail data. Test one external Gmail account and one Outlook account in both directions. Check header authentication, sender identity, replies, handling of attachment download and a permanent bounce.
- [ ] Exercise a delayed worker, suspended user with an existing session, provider outage and recovery, lost submit response, and wrong-workspace access. Document observed lags, queue alerts, and operator actions.
- [ ] Run a mailbox export or restore into a separate test location and sample message bodies, flags and attachments. Test rollback of the application paths without interrupting receipt. Set customer-facing limits, runbook contacts, backup/restore ownership, and agreed pilot operating targets.

**Working paths** · Proposed `xynes-infra/scripts/smoke-mail-pilot.sh` and `xynes-infra/infra/release/MAIL-PILOT.md`. Internal operational references: `infra/release/DEPLOY-RUNBOOK.md`, `infra/release/BACKUP-RESTORE.md`, and `infra/release/EMAIL.md`.

**Pass evidence** · Preserve a redacted end-to-end evidence record. Re-run the existing workspace-invite smoke checks in the selected environment and demonstrate functional Mail health. Run the new pilot script only with disposable accounts before external enablement.

### 6. Roll out to external pilot workspaces

- [ ] Capture current DNS records and agreed zone ownership, verify recovery email and support contact, and collect provider responsibilities, data region, restore/export terms, and escalation process. Confirm workspace entitlement and an independent test recipient.
- [ ] Stage the domain, verify sender authentication and create mailboxes before the owner switches MX. Then verify actual delivery both directions, mark the workspace active, and enable the Mail UI. Introduce the second customer workspace only after the first completes smoke and support handoff.
- [ ] Monitor bounce signals, queue age, DNS drift, complaints, failed provisioning and user access for the first week. Run an end-of-pilot review for the next product need, including whether early customers want existing mailbox connectors.

**Rollback** · Disable new provisioning and UI sends using a pilot flag while keeping inbound delivery live. Drain or inspect outstanding sends with ambiguous outcomes. If MX rollback is necessary, coordinate with the domain owner, retain access to both mail hosts through propagation, and reconcile messages that arrived on either side. Restore removed access only through an authorized reactivation.

## Pilot release criteria

| Check | Required evidence |
| --- | --- |
| End-to-end mailbox | Two isolated workspaces pass provisioning, inbox, thread, compose, search, attachments and suspension. Test users can send and receive against Gmail and Outlook. |
| Isolation and offboarding | Workspace A cannot read, search, send from or download from Workspace B. Replay with a previously valid session after removal. Xynes access is denied on the next request, and any enabled provider client access revokes within a measured and agreed interval. |
| Delivery safety | SPF, DKIM, and DMARC align on test submissions as appropriate for the domain configuration. Duplicate clicks and lost responses produce at most one observed submission in tests. Permanent failure and uncertain outcome are visible to the operator. |
| Recovery and support | Restore or export witnessed. Vendor/operations ownership, backup responsibility, incident contacts, open inbox delivery on app rollback, and change approval for DNS documented. |
| Product outcome | Each pilot owner can provision a member with the runbook and the member can complete a live send-and-reply loop. Track time to first working mailbox and support interventions. Proposed pilot targets are activation in one business day after correct DNS becomes observable and no critical isolation or data-loss issue. |

Vendor lead time, pricing, identity mapping, and recovery commitments remain open until the proof and commercial review are recorded. Implementation starts with the internal proof. External onboarding requires the release criteria above.
