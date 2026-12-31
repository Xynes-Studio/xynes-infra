# Xynes Mail 2027 agent backlog

**Goal** · A workspace owner enables mail on a verified pilot domain and provisions a member mailbox. The member uses Xynes Auth and the Lumia inbox to receive, search, reply to, and send mail. Removing membership blocks access while the mailbox is retained under the pilot policy.

**Source** · [MVP scope and release criteria](../07-2027-mail-mvp-plan.md), [system design](../06-2027-mail-system-design.md), [provider decision](../05-2027-mail-provider-research.md).

Use the stories below to execute the proposed 2027 pilot. Earlier EC identifiers supply background and later-scope traceability without publishing the historical internal backlog. The disposable provider proof and contract work can start before selecting production hosting. Keep domain-restricted joining, automatic mailbox creation, client setup, shared inboxes, migration, and Gmail/Graph connectors in the later backlog. Use the assigned task and existing repository and deployment workflows when implementing or rolling out a story.

## Assignment index

The size column is a relative planning estimate. **S** is a focused change or evidence task. **M** is a single integration slice with more than one acceptance scenario. The parent estimate remains **17–25 engineer-days** for the Stalwart path, before vendor lead time and approvals.

| Story | Primary owner | Start after | Additional completion gate | Size | Status |
| --- | --- | --- | --- | --- | --- |
| [MAIL-01 · Prove Stalwart mailbox access](01-provider-and-foundation.md#mail-01-prove-stalwart-mailbox-access) | Mail engineering | Ready | — | M | Ready |
| [MAIL-02 · Qualify the production host](01-provider-and-foundation.md#mail-02-qualify-the-production-host) | Platform lead | Ready | Provider evidence and production decision | M | Ready |
| [MAIL-03 · Freeze pilot contracts and policy](01-provider-and-foundation.md#mail-03-freeze-pilot-contracts-and-policy) | Accounts and API lead | Ready | — | S | Ready |
| [MAIL-04 · Establish Mail service and schema](01-provider-and-foundation.md#mail-04-establish-mail-service-and-schema) | Mail service and Infra | 03 | — | M | Queued |
| [MAIL-05 · Provision verified domains and mailboxes](02-mail-service.md#mail-05-provision-verified-domains-and-mailboxes) | Mail lifecycle | 01, 04 | — | M | Queued |
| [MAIL-06 · Revoke, suspend, and resume](02-mail-service.md#mail-06-revoke-suspend-and-resume) | Mail lifecycle and Accounts | 05 | — | M | Queued |
| [MAIL-07 · Enforce Gateway and mailbox access](02-mail-service.md#mail-07-enforce-gateway-and-mailbox-access) | Gateway and Authz | 04 | — | M | Queued |
| [MAIL-08 · Read, search, and organize mail](02-mail-service.md#mail-08-read-search-and-organize-mail) | Mail reading | 01, 07 | — | M | Queued |
| [MAIL-09 · Save drafts and submit mail safely](02-mail-service.md#mail-09-save-drafts-and-submit-mail-safely) | Mail sending | 01, 07 | — | M | Queued |
| [MAIL-10 · Deliver bounded attachments](02-mail-service.md#mail-10-deliver-bounded-attachments) | Mail attachments | 01, 07 | 08, 09 for the integrated proof | M | Queued |
| [MAIL-11 · Add Workspace Admin mail settings](03-web-and-pilot.md#mail-11-add-workspace-admin-mail-settings) | Auth app frontend | 03 | 05, 06, 07 for integration | M | Queued |
| [MAIL-12 · Build the Lumia inbox and thread view](03-web-and-pilot.md#mail-12-build-the-lumia-inbox-and-thread-view) | Mail web frontend | 03 | 08, 10 for integration | M | Queued |
| [MAIL-13 · Build the composer and reply flow](03-web-and-pilot.md#mail-13-build-the-composer-and-reply-flow) | Mail web frontend | 03 and 12 shell checkpoint | 09, 10, 12 for integration | M | Queued |
| [MAIL-14 · Prove the internal user journeys](03-web-and-pilot.md#mail-14-prove-the-internal-user-journeys) | QA and platform | 05–13 | — | M | Queued |
| [MAIL-15 · Rehearse recovery and hand off operations](03-web-and-pilot.md#mail-15-rehearse-recovery-and-hand-off-operations) | Platform and support | 01, 03 | 05, 06, 07, 09 for the rehearsal | M | Queued |
| [MAIL-16 · Onboard and observe the external pilot](03-web-and-pilot.md#mail-16-onboard-and-observe-the-external-pilot) | Release owner and support | 02, 14, 15 | Approved release and first-week review | M | Queued |

A completion gate lets an agent build or test against fixtures while another story is in progress. The story closes once its integrated acceptance evidence exists. Use **Blocked** with the missing decision or input when the next step requires it. **In progress** and **Done** apply to a claimed story. The initial statuses show which stories are available to assign.

## Dispatch order

1. Assign **MAIL-01**, **MAIL-02**, and **MAIL-03** independently. Have MAIL-02 compare its candidate with MAIL-01 once the local credential findings are available. A vendor delay only holds the external pilot.
2. Land **MAIL-04** as the base for the Mail service. Assign **MAIL-05** and **MAIL-07** independently when their prerequisites are met. Give the same lifecycle owner **MAIL-06** next so generation, leases, and reconciliation stay coherent.
3. Use the contract fixtures from **MAIL-03** for frontend work. **MAIL-11** can start in the existing Auth app. **MAIL-12** publishes the minimal Mail web shell and package scripts first so **MAIL-13** can develop in separate composer files while the inbox is in progress.
4. Assign **MAIL-08**, **MAIL-09**, and **MAIL-10** in separate action and provider modules after the shared access path lands. Extend the agreed fixtures through the contract owner. Rehearse **MAIL-15** while the integrated journeys in **MAIL-14** are being prepared. Keep **MAIL-16** behind approved hosting, internal evidence, and operational readiness.

## Shared ownership and handoff

- **MAIL-03** owns the pilot contract, action keys, error cases, and fixtures. **MAIL-04** owns the initial service package and schema. **MAIL-07** owns Gateway service registration, route seeds, Authz grants, and shared authentication wiring. Feature owners supply additive handlers and registration entries for the MAIL-07 owner to integrate. Coordinate changes to shared files before editing them.
- **MAIL-05/06** share lifecycle and worker code sequentially. **MAIL-08/09/10** own reading, sending, and attachment modules respectively. **MAIL-11** owns Workspace Admin UI. **MAIL-12** owns the web shell, routes, workspace-scoped cache and message rendering. **MAIL-13** owns composer and reply views. **MAIL-14** owns the smoke suite and evidence. **MAIL-15** owns the operating runbook and rehearsal.
- Read the workspace instructions and target repo guides before editing. Work from the assigned base and preserve existing workspace changes. Use separate worktrees or branches for independently assigned repo changes where available. Follow existing Bun, pnpm, migration, and release conventions. Keep provider tokens, message data, and customer identities out of logs and committed evidence.
- Use one story per reviewable changeset where practical. Report changes for each repository separately for cross-repo stories. Follow existing authorization for any external send, vendor contact, production deploy, payment, or DNS change. Evidence from an isolated sandbox may advance the internal path.
- Close a story with the scope delivered, changed repos and paths, commands and results, redacted evidence, and remaining integration gates. The coordinator updates this index from the assignee's evidence so parallel agents can avoid editing the same status file.

### Copyable dispatch prompt

> Implement **MAIL-NN** from the Xynes Mail 2027 agent backlog. Read the story, its linked plan/design, workspace instructions, and target repository guides. Check its start conditions and write scope. Use the agreed fixtures until live dependencies land. Verify its acceptance criteria and report changed repos, exact commands and outcomes, and any remaining gate. Follow its rollback boundary and the repository's existing publication and deployment rules.

### Handoff format

```text
Story / state:
Repos and changed paths:
Dependencies used and integration gates still open:
Commands and results:
Redacted evidence or blocker:
Rollback and next consuming story:
```
