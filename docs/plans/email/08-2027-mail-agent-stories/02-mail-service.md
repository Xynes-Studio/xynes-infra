# Mail service stories

Use the [assignment index](README.md) for scheduling. Read the [data and authorization contracts, adapter, and retry design](../06-2027-mail-system-design.md). Where several stories add routes, hand the action keys and handler references to MAIL-07 for coordinated registration.

## MAIL-05 Provision verified domains and mailboxes

**Owner** · Mail lifecycle  
**Start** · MAIL-01 and MAIL-04  
**Backlog** · EC-2 through EC-4 pilot lifecycle  
**Write scope** · Mail domain and mailbox lifecycle handlers, provisioning adapter, and operation worker. Coordinate Accounts changes through `xynes-accounts-service/src/actions/handlers/integrations/domains.ts` and the existing action registry. Deliver handler wiring to MAIL-07.

1. Use the Workspace Admin verified-domain record and the current active membership. Allow the owner to bind a mail domain, request one address for a member, and view provider-confirmed progress.
2. Publish provider DNS requirements and readiness separately from domain ownership. Stage the account before MX cutover. Treat an external send/receive proof and DNS checks as inputs to the final active state.
3. Reserve a normalized address and enqueue a job in one transaction. Lease work, use generation checks, and inspect provider account/domain ownership before retrying an uncertain create. Record closed-set errors and audit metadata.

**Accept when** · An authorized owner can configure a verified domain and provision an active member. Unverified domains and inactive memberships fail safely. Concurrent duplicate requests and a lost provider response leave one account and one reservation. A foreign provider account with the same address is rejected. Run the Mail service lifecycle tests with a fake provider and a disposable Stalwart mapping.

**Rollback** · Pause the pilot provisioning path and reconcile any pending jobs. Keep identity links and inbox data available for inspection. Hand off desired/observed states, generation rules, and test fixtures to MAIL-06 and MAIL-11.

**Agent brief** · Deliver a retry-safe path from a verified workspace domain and member to one provider mailbox. Show how the owner sees why setup is pending or failed.

## MAIL-06 Revoke, suspend, and resume

**Owner** · Mail lifecycle and Accounts  
**Start** · MAIL-05  
**Backlog** · EC-4 offboarding  
**Write scope** · The lifecycle/worker modules from MAIL-05 and the Accounts membership handoff. Use the existing current membership read path. Integrate new actions through MAIL-07.

1. On owner suspension or membership removal, make the mailbox unavailable in Xynes and persist suspension work. Add reconciliation for missed events. Advance a generation or equivalent guard so stale provisioning and resume work cannot reopen access.
2. Revoke or disable the tested provider credential and read back provider state. Treat provider downtime as pending suspension while local access remains denied. Record the measured provider-side delay and check which inbound behavior the provider actually applies.
3. Resume only for current members with an eligible domain and confirmed provider state. Retain message data and reservation during suspension. Avoid automatically deleting or recycling addresses during the pilot.

**Accept when** · A previously valid session is denied on its next read, send, or download after removal. A missed event is reconciled. A stale provisioning completion cannot reopen local access. A provider outage leaves a visible pending operation, then converges on suspension. An authorized resume works with current membership. Run lifecycle and current-membership tests, then repeat revoke in the disposable provider.

**Rollback** · Stop the affected worker operation if needed and keep access denied for suspended or inactive members. Resume only through the normal owner action after membership and provider checks. Share the offboarding evidence with MAIL-14 and MAIL-15.

**Agent brief** · Make offboarding reliable even when the provider or event handoff fails. Prove local access stops immediately on the next authorized request and measure provider revocation separately.

## MAIL-07 Enforce Gateway and mailbox access

**Owner** · Gateway and Authz  
**Start** · MAIL-04  
**Backlog** · EC-5 runtime boundary  
**Write scope** · `xynes-gateway/src/config/env.ts`, Gateway route/service registration, `xynes-authz-service/src/db/seed/permissions.config.ts`, Infra route seeds and Compose service wiring, and Mail's common trusted actor, access guard, and handler registry.

1. Register a Mail target and action keys through existing platform conventions. Gate experimental routes by environment and rollout state. Prove an installation with Mail disabled still starts cleanly and that enabled routes resolve a real target.
2. Bind request lookup to trusted user, workspace, current membership, role, and mailbox ownership. Deny workspace API-key actors for the pilot. Distinguish administrative lifecycle permissions from member-only content access. Apply the guard to nested and opaque IDs for draft, operation, thread, and attachment routes.
3. Verify a route and action inventory against the contract and normalize provider failures behind stable application errors. Configure secret references. Exercise binary transport requirements from MAIL-01 and publish the supported path to MAIL-10.

**Accept when** · Gateway, Authz and Mail service tests cover correct actors and roles, missing authentication, wrong workspace, same-workspace non-owner, owner without a content grant, stale membership, missing provider, disabled and enabled route configurations, and sensitive response/log redaction. Run affected backend test suites using their documented local `bun run test` or `bun test` entry points.

**Rollback** · Disable Mail routes and pilot access through the environment's release settings. Preserve the inspectable route actions and service state. Hand the access guard, registration procedure, and transport contract to feature owners.

**Agent brief** · Build the shared access boundary once. Give feature agents a trusted mailbox context, route registration contract, and working tests they can extend.

## MAIL-08 Read, search, and organize mail

**Owner** · Mail reading  
**Start** · MAIL-01 and MAIL-07  
**Backlog** · EC-7 and EC-9  
**Write scope** · JMAP mailbox read/search/mutation adapter and read action modules. Use the common access guard and route registration path from MAIL-07.

1. Discover the mailbox's supported JMAP capabilities through approved provider endpoints. List Inbox, Sent, and Drafts and return paged threads with minimal list metadata. Fetch bodies and attachment descriptors on demand for an authorized thread.
2. Implement provider-backed search, archive, and read/unread. Keep cursors bound to mailbox and query and handle invalid or stale cursors, missing thread IDs, and provider outage using stable errors. Scope any cached metadata to the mailbox.
3. Exercise mutation and refetch behavior in both test workspaces. Include content and query redaction in failure-path checks. Pass the thread/attachment association and descriptor fixture to MAIL-10 and MAIL-12.

**Accept when** · Focused Mail service tests and a disposable-provider check prove list, paging, search, thread reads, archive/read transitions, and isolation within and across workspaces. Same-looking provider IDs from different accounts remain isolated. No message bodies or raw search terms appear in logs.

**Rollback** · Disable the affected actions with the Mail route rollout controls while preserving the provider as mailbox authority.

**Agent brief** · Deliver the read side of webmail with provider search and bounded pagination. Keep data scoped to the current authenticated mailbox.

## MAIL-09 Save drafts and submit mail safely

**Owner** · Mail sending  
**Start** · MAIL-01 and MAIL-07  
**Backlog** · EC-7 send contract and EC-9 audit  
**Write scope** · Draft, submission, and operation-status actions, JMAP send adapter, and send reconciliation worker module. Coordinate shared operation schema and action registration through MAIL-04 and MAIL-07.

1. Persist drafts in the provider, use its confirmed version or the agreed application version, and resolve From through the authorized mailbox. Validate reply linkage and the allowed recipient and content limits. Scope operation status to its mailbox.
2. Claim a single send per mailbox and draft version atomically, even when requests use different idempotency keys. Recheck current membership and active mailbox state before handing queued work to the provider. Report state transitions with safe audit metadata.
3. Classify definite pre-submission rejection and transport failure after possible acceptance separately. Reconcile uncertain sends against provider submission/Sent evidence. Keep unresolved results visible for operator review. Report provider acceptance and recipient delivery as distinct states.

**Accept when** · Tests cover concurrent clicks and distinct keys for the same version, rate limiting, revoked membership while queued, an unauthorized From identity, successful replies, and a simulated provider acceptance with a lost response. The provider shows at most one observed submission in the retry tests. The status returned to MAIL-13 matches the agreed contract.

**Rollback** · Disable new submissions and preserve drafts and operation records. Review pending and uncertain sends before attempting any resubmission.

**Agent brief** · Ship provider-backed drafts and a retry-safe send path. Treat an unknown provider outcome as its own state and prove that the client cannot issue a duplicate submission from it.

## MAIL-10 Deliver bounded attachments

**Owner** · Mail attachments  
**Start** · MAIL-01 and MAIL-07. Build against fixtures while MAIL-08 and MAIL-09 land.  
**Complete after** · MAIL-08 and MAIL-09 supply integrated message and draft checks.  
**Backlog** · EC-9 binary handling  
**Write scope** · Mail attachment actions, provider upload/download adapter, and binary transport coverage through the MAIL-07 registration path.

1. Implement a bounded upload to a provider draft and an authorized, streamed download for a message attachment. Resolve the association through the authorized message or draft and the current mailbox scope. Use the agreed Gateway binary transport.
2. Enforce limits and timeouts, set safe filename and download headers, and prevent sensitive caching. Confirm the pilot's provider scanning or quarantine behavior and expose a safe, actionable error for a rejected file.
3. Check wrong-workspace and wrong-message references, expired/revoked access, file size limits, odd filenames, and partial provider transfers. Use inert fixture files. Hand the API examples and expected failure states to MAIL-12 and MAIL-13.

**Accept when** · A user can attach a bounded file to a draft and round-trip it through a real test message. The same opaque attachment ID is denied outside the authorized mailbox. Provider failure returns a readable UI state without exposing provider URLs or credentials. Focused Mail and Gateway tests prove streaming and size enforcement.

**Rollback** · Gate uploads and downloads independently where supported. Preserve attachment references and access policy in the provider for later recovery.

**Agent brief** · Implement the authorized attachment round trip. Verify size, content-handling, and identity checks through the same Gateway path the browser will use.
