# Web experience and pilot stories

Use the [assignment index](README.md) for scheduling. Read the [pilot release criteria](../07-2027-mail-mvp-plan.md#pilot-release-criteria) and [system design](../06-2027-mail-system-design.md).

## MAIL-11 Add Workspace Admin mail settings

**Owner** · Auth app frontend  
**Start** · MAIL-03 and its fixtures  
**Complete after** · MAIL-05, MAIL-06 and MAIL-07 for live integration  
**Backlog** · EC-3 and EC-4 admin UI slice  
**Write scope** · `xynes-auth-app/src/app/dashboard/integrations/` and its existing i18n and test patterns. Keep the member inbox in the Mail web app.

1. Extend the existing integrations surface with pilot enablement, verified-domain selection, provider DNS checklist, and readiness status. Use Lumia components and the existing workspace context.
2. Show eligible members and mailbox states. Wire provision, suspend, and resume with progress/state refresh and safe actionable error handling. Confirm the use of a verified login/recovery address before provisioning. The owner manages lifecycle independently of mailbox content access.
3. Verify keyboard and screen-reader states, role visibility, DNS pending and degraded states, and provider failure. Use contract fixtures first and then connect the approved Gateway actions.

**Accept when** · From Workspace Admin, the owner can stage a verified domain and provision, suspend, and resume an eligible member. A member lacking admin permission cannot trigger those actions directly or through the UI. The same settings show a failed DNS or provider state without falsely reporting the mailbox active. Run `pnpm test`, `pnpm typecheck`, and `pnpm lint` in the Auth app.

**Rollback** · Gate the Mail settings section by pilot entitlement. Keep lifecycle handling with the service so in-flight operations can be inspected.

**Agent brief** · Add the smallest admin flow that lets an owner provision and offboard a member and understand what is holding up domain setup.

## MAIL-12 Build the Lumia inbox and thread view

**Owner** · Mail web frontend  
**Start** · MAIL-03 and its fixtures  
**Complete after** · MAIL-08 and MAIL-10 for live integration  
**Backlog** · EC-8 read experience  
**Write scope** · Proposed `xynes-mail-web` package, route/layout, mailbox list, thread reading, search, message rendering and workspace-scoped query cache.

1. Land the minimum Mail web package and shell first. Publish its test scripts, route mount and composer slot, and fixtures to MAIL-13 as the **shell checkpoint**. Use the shared Auth SDK, Lumia shell, and localization.
2. Build Inbox, Sent, Drafts, thread view, author/recipient display according to mailbox permissions, read/unread, archive, and provider search. Use loading, empty, denied, suspended and unavailable states. Clear mailbox state and cancel or ignore stale requests on workspace switches.
3. Render plaintext and sanitized HTML in an isolated view and keep remote resources off by default. Escape sender text and attachment filenames. Wire authorized downloads and verify accessibility, layout and eager/late response behavior.

**Accept when** · Package test, typecheck, and lint commands pass. A browser session can search, open, archive and download in one mailbox and switch to another without displaying stale content. Test safe message rendering with inert fixtures, keyboard navigation, focus restoration, and representative mobile and desktop viewport widths.

**Rollback** · Hide the inbox route through the pilot flag while keeping inbound receipt at the provider. Tell MAIL-13 where the stable composer mount lives before changing it.

**Agent brief** · Deliver a Lumia-native inbox and a safe thread reader. Merge the bare shell early so the composer work can proceed independently.

## MAIL-13 Build the composer and reply flow

**Owner** · Mail web frontend  
**Start** · MAIL-03 and MAIL-12 shell checkpoint  
**Complete after** · MAIL-09, MAIL-10 and MAIL-12 for live integration  
**Backlog** · EC-8 compose experience  
**Write scope** · Composer and reply modules and tests inside the Mail web app. Integrate via the agreed composer slot. Coordinate shell and shared cache edits with MAIL-12.

1. Build compose and reply using the existing Lumia editor where suitable. Support To, Cc, Bcc, subject, safe body input, bounded attachment, saving and reopening drafts, and clearing unsaved compose text. Display the mailbox address supplied by the server as the From identity.
2. Save edits against the current draft version and surface conflicts without discarding unsaved text. Keep the same operation identity for retries of the same send intent and show pending, accepted, definite failure, and unknown states. Provide the status refresh path so a timeout does not encourage a duplicate send.
3. Use the contract fixtures for draft conflicts, attachment rejection, and delayed/uncertain submission. Verify keyboard interactions, recipient validation and focus, then integrate with the pending/accepted send flow and the Sent view.

**Accept when** · The browser can compose, reopen and reply from a saved draft, upload an allowed file, and show a provider-accepted submission in Sent. Duplicate clicks or refreshes keep one operation. An unknown result keeps a trackable status and avoids prompting blind resend. Package test, typecheck, and lint commands pass.

**Rollback** · Gate compose and send actions while preserving provider drafts and operation status.

**Agent brief** · Build the user-facing draft and reply experience, including safe attachment handling and an honest status after an uncertain send.

## MAIL-14 Prove the internal user journeys

**Owner** · QA and platform  
**Start** · MAIL-05 through MAIL-13 complete  
**Backlog** · EC-7 through EC-9 integrated verification  
**Write scope** · Proposed `xynes-infra/scripts/smoke-mail-pilot.sh` and a redacted evidence file under the existing evidence conventions. Report defects to the owning story and return through its test scope.

1. Create a repeatable disposable two-workspace run. Test owner domain setup and member provisioning, browser sign-in, inbox and thread, drafts, compose and reply, search, read/archive, and round-trip attachment. Test external Gmail and Outlook in both directions with approved test recipients. Record SPF, DKIM and DMARC results and one permanent bounce.
2. Replay old session and opaque IDs across isolation boundaries. Exercise simultaneous sends, a lost submit response, a delayed worker, provider outage and recovery, failed provisioning, and member removal while jobs are pending.
3. Re-run invitation delivery smoke in the chosen environment. Record test commands, pass/fail outcomes and observed delays. Track any accepted limitation on direct external client access, and record an explicit blocker for missing test access or unusable vendor behavior.

**Accept when** · An independent reviewer can rerun the smoke script with disposable inputs. Required MVP journeys and isolation checks pass, and the redacted evidence links to specific scenarios. The record distinguishes failed, skipped and passed external checks. Resolve affected release blockers before MAIL-16.

**Rollback** · Remove or reset test fixtures in the agreed environment. Keep redacted evidence and use the appropriate owner story for any code corrections.

**Agent brief** · Prove that the whole hosted-mail product works through its normal entry points. Capture the evidence another agent or operator needs to reproduce failures.

## MAIL-15 Rehearse recovery and hand off operations

**Owner** · Platform and support  
**Start** · MAIL-01 and MAIL-03 for runbook preparation  
**Complete after** · MAIL-05, MAIL-06, MAIL-07 and MAIL-09 for the integrated rehearsal  
**Backlog** · EC-9 operations and pilot readiness  
**Write scope** · Proposed `xynes-infra/infra/release/MAIL-PILOT.md`, minimal pilot monitoring and redacted rehearsal evidence. Internal operational references: `infra/release/DEPLOY-RUNBOOK.md` and `infra/release/BACKUP-RESTORE.md`.

1. Record operational owners, alert signals and responses for queues, bounces, DNS drift, unknown sends, suspension lag, and provider outage. Document environment permissions, test and acceptance thresholds, retained records and provider incident contacts.
2. Rehearse export or restore into an isolated destination. Verify usable message bodies, flags, and attachments. Exercise rollback of UI and send controls while inbound mail continues. Record the recovery evidence and reconcile any uncertain operations.
3. Write a pilot cutover checklist covering the current DNS snapshot, staged account readiness, customer-controlled MX change, post-cutover delivery, and DNS rollback with reconciliation across both endpoints. Identify what must be re-proven on the selected managed host if the rehearsal used local Stalwart.

**Accept when** · An assigned operator can execute the runbook, demonstrate restore/export and inbound continuity on the test path, and state the escalation and rollback conditions. Record recovery time and any unmet production-host obligation for MAIL-16.

**Rollback** · Restore the isolated rehearsal environment or remove its test copies as appropriate. Keep the validated runbook and evidence.

**Agent brief** · Convert the rollout and failure cases into an executable runbook. Witness recovery and application rollback before the first customer domain is enabled.

## MAIL-16 Onboard and observe the external pilot

**Owner** · Release owner and support  
**Start** · MAIL-02, MAIL-14 and MAIL-15, plus approved rollout for the first pilot workspace.  
**Backlog** · 2027 pilot release  
**Write scope** · Existing release and rollout controls, support handoff and pilot evidence. Customer DNS is changed by the authorized zone owner using the agreed checklist.

1. Confirm the production host's approval and re-prove any release-critical capability previously tested only in the local fixture. Record the workspace entitlement, named owners, test recipient, recovery contact, current DNS and fallback, recovery terms, and approved scope.
2. Stage accounts and provider verification records. After the domain owner updates MX, confirm DNS and inbound/outbound delivery, then enable the workspace. Add the second workspace after the first completes smoke and support handoff. Observe the MVP's proposed limit of 25 active pilot mailboxes in total.
3. Monitor the first week for delivery, complaints, DNS drift, failed provisioning, suspended-user access, and uncertain sends. Record time to working mailbox and support interventions. Close with a decision on continuing the pilot and the next customer need.

**Accept when** · The owner provisions one real member mailbox and the member completes a live send-and-reply loop. Support, recovery, and operating contacts are confirmed. Complete the agreed observation window with redacted outcomes and resolve or explicitly hold on any critical isolation or data-loss finding.

**Rollback** · Stop new provisioning and UI sends using the pilot controls. Keep inbound receipt available. Ask the authorized zone owner to execute DNS rollback where required and reconcile messages accepted by both hosts.

**Agent brief** · Execute the approved pilot in order, confirm mail actually flows, and report first-week outcomes and any decision required for wider rollout.
