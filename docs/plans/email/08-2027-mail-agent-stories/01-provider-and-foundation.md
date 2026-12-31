# Provider and foundation stories

Use the [assignment index](README.md) for scheduling. Read the [MVP plan](../07-2027-mail-mvp-plan.md) and [system design](../06-2027-mail-system-design.md) for the pilot boundaries.

## MAIL-01 Prove Stalwart mailbox access

**Owner** · Mail engineering  
**Start** · Ready  
**Backlog** · EC-1 and EC-6 feasibility  
**Write scope** · A disposable pinned Stalwart fixture and `xynes-infra/docs/plans/email/stalwart-jmap-poc-notes.md`. Keep the proof outside the future Mail service's production entry points.

1. Provision a disposable domain and two test mailbox identities. Test two workspace boundaries using Enterprise tenants when the evaluation is available. If the fallback uses separate local instances, label the result and leave shared-provider tenant isolation open for MAIL-02. Use a local SMTP sink for repeatable CI and approved test inboxes for an external round trip when available.
2. Prove management access can provision and inspect mailboxes. Prove the user credential can list folders, read a thread, save a draft, submit a message, inspect Sent, and read an attachment within its mailbox. Check access from a second mailbox credential and attempt access with the old credential after suspension.
3. Compare scoped OAuth/OIDC and the feasible provider-issued mailbox credential fallback. Record the tested issuer, audience, scope, immutable identity link, revocation mechanism and elapsed time. Test the same Xynes user linked to two workspaces without treating the email address as a global identity key.
4. Record provider build and limits, JMAP submission readback after an uncertain response, and attachment upload/download transport requirements for Gateway. List findings MAIL-02, MAIL-05, and MAIL-07 need, with failed or unverified cases clearly identified.

**Accept when** · The notes give repeatable commands and redacted results for local send/receive and isolation. They record which read/send credential and revoke path worked, how provider submission can be reconciled, and which evidence is still needed on the production host. If the credential model fails the smoke tests, mark the dependent implementation blocked with the failing interface and observed result.

**Rollback** · Stop the fixture and remove disposable resources created by the story. Follow the agreed retention of test evidence. Share the supported capabilities and remaining questions with MAIL-02, MAIL-05, and MAIL-07.

**Agent brief** · Prove that one scoped mailbox identity can read and send, then show that another identity and a revoked credential are denied. Publish the smallest reproducible fixture and the observed limits.

## MAIL-02 Qualify the production host

**Owner** · Platform lead  
**Start** · Ready. Gather vendor terms and timing while MAIL-01 runs.  
**Backlog** · EC-1 production decision  
**Write scope** · A dated decision/evidence note under `xynes-infra/docs/plans/email/`. Record any required license decision against the existing EC-1 story.

1. Confirm whether the first pilot needs newly hosted addresses or a connection to an existing mailbox. Establish a decision date against the pilot schedule.
2. Check managed Stalwart availability, scoped provisioning and authentication, tenant isolation, data region and processing terms, pricing, support contacts, abuse ownership, and backup/export commitments. Map MAIL-01's credential flow to the actual deployment. If OpenSRS is a credible fallback, validate both mailbox-scoped IMAP read and SMTP send and estimate the adapter work before switching.
3. For an operated Stalwart fallback, confirm the operator, environment, licensing, monitoring and recovery ownership, and cost. Capture the approved provider, or record the decision to stay internal while vendor evidence is pending.

**Accept when** · The decision records approved hosting, the exact account and revocation model, a support and recovery owner, and the remaining evidence for external rollout. Qualify vendor claims with a quote, test or contract. A documentation-only vendor assessment can be shared as an interim result while the decision remains blocked.

**Rollback** · Leave the internal prototype isolated and keep external DNS untouched while the decision is open. Hand the decision and operational limits to MAIL-15 and MAIL-16.

**Agent brief** · Convert the research shortlist into an evidence-backed production decision. Preserve the local implementation path until the launch host is approved.

## MAIL-03 Freeze pilot contracts and policy

**Owner** · Accounts and API lead  
**Start** · Ready  
**Backlog** · EC-2 and the pilot subset of EC-3 through EC-5  
**Write scope** · Proposed `xynes-infra/docs/plans/email/mail-pilot-contract.md` and linked provider-neutral fixture definitions. Coordinate reusable types with the existing platform contracts repo if its conventions apply.

1. Define the verified-domain binding, one mailbox per member, pilot allowlist, and membership-first provisioning. Specify owner actions versus member actions, current membership checks, permitted state transitions, and the role of the existing login and recovery address.
2. Fix action keys, route shapes, request and response examples, status codes, pagination, attachment and send-operation IDs, and closed-set error semantics. Define the semantics for `pending`, `unknown`, provider accepted, and failed. Keep the API from claiming delivery to the recipient on submission acceptance.
3. Publish fake-provider fixtures for two workspaces, owner/member role differences, missing or denied resources, provisioning and suspension, inbox and search, compose and reply, attachment errors, and delayed/uncertain send outcomes. Include separate shapes for DNS ownership verification and mail routing readiness.
4. Flag provider-specific questions to MAIL-01. Mark decisions that require a pilot owner before external enrollment, including inbound behavior during suspension and retention. Document who owns migrations, route grants, and handler registration.

**Accept when** · A frontend and backend agent can independently wire their stories against the same examples. A reviewer can follow the first request from owner action through mailbox access and offboarding. Record stable contract names and fixture locations for MAIL-04, MAIL-07, and MAIL-11 through MAIL-13.

**Rollback** · Revise the versioned contract and notify downstream owners before they depend on the changed shape. Keep unresolved provider details in the adapter proof.

**Agent brief** · Freeze the narrow pilot API and states in one place. Give downstream agents realistic fixtures and explicit owners for remaining decisions.

## MAIL-04 Establish Mail service and schema

**Owner** · Mail service and Infra  
**Start** · MAIL-03  
**Backlog** · EC-2 and EC-5 foundation  
**Write scope** · Proposed `xynes-mail-service` package, initial test and Drizzle configuration, service-owned migrations, platform mail binding migration, and the Infra bootstrap integration. Coordinate initial repo creation or use the approved target if it differs from the proposal.

1. Establish the service's Bun test entry point, minimal readiness, database connection, and service-owned `mail` schema. Reuse the platform workspace-domain binding through an additive platform migration if schema changes are needed.
2. Add mailbox, hosted-domain and operation records with workspace-consistent references, one member-mailbox mapping, address reservation, provider account constraints, state/generation fields, and only secure credential references. Define the transaction shape that will persist reservations and pending operations together. Add support for the send operation uniqueness rule without exposing message payloads.
3. Wire local bootstrap and migrations. Return the base branch or changesets, schema interfaces, migration order, and test entry points to MAIL-05 and MAIL-07.

**Accept when** · Clean local bootstrap and an upgrade from the prior schema pass. The migration test rejects wrong-workspace references and duplicate active mappings. The address reservation and enqueue transaction can roll back as a unit. Run `bash scripts/test/workspace-admin-integrations-migration.test.sh` from `xynes-infra` and the new Mail schema/health tests.

**Rollback** · Keep Mail disabled and preserve the additive schema. Use a corrective migration for any shared schema issue. Hand off the merge base before the gateway or lifecycle work starts.

**Agent brief** · Establish a runnable Mail service and reliable storage constraints. Leave provider workflows and public Gateway wiring to their owning stories.
