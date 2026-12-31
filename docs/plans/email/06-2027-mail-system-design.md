# Xynes Mail system design for 2027

**Status** · Proposed implementation design for the hosted mailbox MVP.  
**Scope** · One personal mailbox per active workspace member under one verified domain per enabled pilot workspace. Exercise two isolated workspaces before onboarding a customer. Each mailbox can use the Lumia web app to send and receive Internet mail.

Mail hosting must be replaceable without changing the account lifecycle or web UI. Build the first adapter against Stalwart JMAP. Keep workspace authority in Xynes, mail content and search in the provider, and existing application notifications on Resend. The [provider decision](05-2027-mail-provider-research.md) controls deployment choice.

## Components and ownership

```mermaid
flowchart LR
    User["Workspace member"] --> Web["Xynes Mail web · Lumia DS"]
    Admin["Workspace owner"] --> AdminUI["Workspace Admin · Auth app"]
    Web --> GW["Xynes Gateway"]
    AdminUI --> GW
    GW --> Acct["Accounts service · membership and domain policy"]
    GW --> Authz["Authz service · actions and roles"]
    GW --> Mail["Mail service · mailbox workflows"]
    Mail --> Acct
    Mail --> DB[("Postgres · mailbox mapping, work queue, audit references")]
    Mail --> Data["Provider mail API · mailbox-scoped credential"]
    Mail --> Control["Provider management API · provisioning credential"]
    Data --> Provider["Mailbox host · storage, indexing, delivery"]
    Control --> Provider
    Provider <-->|SMTP| Internet["Other mail providers"]
    Acct --> Resend["Resend · existing application mail"]
```

| Component | Ownership and reuse |
| --- | --- |
| Workspace Admin and Accounts | Domain proof, member identity and membership, mail enablement and administrative controls. Extend the existing verified-domain binding using `app_key=mail` and `binding_type=mailbox_domain`. Keep routing and delivery readiness distinct from domain ownership. Internal architecture reference: `infra/architecture/epics/workspace-admin-integrations.md`. [Existing domain migration](../../../supabase/migrations/20260424090000_workspace_admin_integrations.sql) |
| Gateway and Authz | Existing session, trusted workspace context, DB-backed route registry, and action-key authorization. Register mail routes and deny platform API-key actors for this MVP. Mail service rechecks access to the specific mailbox. Cross-repository references: `xynes-gateway/src/data/postgresRouteRepository.ts` and `xynes-authz-service/src/db/seed/permissions.config.ts`. |
| Mail service | Proposed `xynes-mail-service`, using the platform's Bun/TypeScript conventions. Owns mailbox state, provider mapping, operations, adapter calls, and mail-specific audit events. Run the Postgres-backed worker from the same service artifact. Reuse an existing durable job primitive if it meets the requirements below. |
| Xynes Mail web | Proposed `xynes-mail-web` app using Next.js, Xynes Auth SDK, shared i18n, Lumia `DashboardShell`, and existing composer primitives where suitable. Keep message views in the Mail app and administration in the Auth app. Scope all frontend query caches by workspace and mailbox and clear mail views on workspace switch. Cross-repository references: `xynes-front-end/lumia-ds/packages/layout/README.md` and `xynes-front-end/lumia-ds/packages/editor/README.md`. |
| Mail provider | Authoritative mailboxes, messages, drafts, threads, attachment blobs, and search. The provider accepts SMTP and owns its transport queues and spam filtering. Store mail operations and references in Xynes Postgres. Fetch message content and attachments on demand. |
| Existing notifications | Supabase Auth and the Accounts service's current outbound workflow continue to handle auth email and invites. Future CRM links can reference authorized provider messages through the Mail service. Internal invite workflow: `infra/release/EMAIL.md`. Notification and CRM planning remains outside this standalone proposal. |

## Domain and mailbox lifecycle

**Domain setup.** Owner verifies domain control through Workspace Admin. The Mail service binds the domain to the selected provider tenant, gets the provider's mail DNS requirements, and exposes checklist status. The customer publishes the provider's verification and authentication records first. Record current MX and identify the incumbent mailbox host. Use a disposable domain for the prototype and a fresh domain or explicitly approved subdomain for the first pilot. An existing domain with mail traffic needs a separate migration and cutover plan. Publish MX only after accounts are ready. Confirm observed MX, SPF, DKIM, and DMARC and perform a real external round trip before marking the domain `active`. Monitor delivery readiness independently so transient DNS failures surface as degraded instead of starting an automatic destructive action.

**User onboarding.** A verified Xynes identity and active workspace membership precede mailbox creation. The owner can request a mailbox for that member, and the member keeps their existing Xynes sign-in and recovery path. A pilot onboarding address can therefore receive the workspace invite before the new mailbox exists. Domain-restricted joining and automatic creation remain follow-up policies unless a pilot contract requires them.

**Mailbox states.** `pending → active`, with `provision_failed` for errors that require correction, and `suspend_pending → suspended` for offboarding. Permit reactivation only after active membership, valid domain readiness, and provider confirmation. Deny Mail UI access as soon as membership ceases or the mailbox enters `suspend_pending`, including when an old Xynes session is still valid. The worker revokes any provider user access and reconciles provider suspension. Retain the mailbox and record the resulting inbound behavior. Choose and document that delivery behavior during the vendor proof. Deletion, address recycling, and automatic retention expiry remain out of the pilot until the applicable policy is agreed.

## Data and authorization contracts

| Record | Minimum fields and constraints |
| --- | --- |
| Existing workspace-domain binding | Workspace and verified domain IDs, mail app and binding type. Keep a single mail binding for a verified domain. Accounts/Infra own the platform schema. |
| `mail.hosted_domains` | Xynes ID, workspace and binding IDs, provider deployment/tenant/domain references, readiness and last check. Uniqueness on workspace plus binding, and on the provider-side domain mapping. Workspace IDs on references must agree. |
| `mail.mailboxes` | Opaque Xynes ID, workspace, domain and member references, normalized address, provider account ID, desired/observed state, generation counter, and credential reference. Unique workspace/member for the pilot, unique active provider account mapping within its deployment, and address reservation across pending and suspended state. Lock address reservation and mailbox creation together. Limit first-release local parts to a documented conservative ASCII rule. |
| `mail.operations` | Operation ID, scope, type, idempotency key, safe request fingerprint, opaque provider/draft references, state, attempts, next-attempt time, lease expiry, and safe error code. Restrict fingerprints to operation metadata or a digest of safe opaque identifiers. Keep credentials and message payloads out of this table. |
| Audit | Actor, workspace, mailbox, action key, operation/correlation ID, outcome and timestamp. Record privileged actions, suspension, send outcomes, and access failures. Redact subjects, recipients, bodies, credential fields, and raw query strings from general logs and metrics. |

Use service-owned migrations for the new `mail` schema and Infra migrations for platform-owned changes and route seeds. Apply the existing cross-schema and bootstrap conventions. The mail worker connects with a restricted DB identity. [Schema ownership and service bootstrap](../../../docs/DATABASE.md)

Each interactive request resolves the authenticated user and workspace against current Accounts membership through a trusted platform path. Apply the Mail capability and verify the resource belongs to that workspace and caller. Owners can manage mailbox lifecycle. Mail content stays owner-only for the assigned member during the pilot. A member in two workspaces receives access independently. Resolve JMAP IDs, capabilities and attachment handles from server-side account context. Bind any opaque paging/attachment reference to its workspace and mailbox.

**Provider credential design.** Use a dedicated service-side management identity per deployment with the minimum tested provisioning permissions. Use mailbox-scoped credentials for content and submission. First test provider-issued scoped OAuth or an OIDC integration through Xynes Auth, with explicit issuer, audience, scope and mailbox identity mapping in the chosen provider configuration. Use an immutable account link and verify same-user/different-workspace behavior. Treat current Supabase tokens as Xynes session material until the handshake proves explicit binding and revocation. A one-time provider authorization flow or provider-issued mailbox-scoped app credential is a fallback if it passes isolation and revoke tests. Store only an encrypted credential or secret reference server-side, rotate and revoke in the tested workflow, and keep provider passwords and tokens out of browser responses. Support must use a separately audited operational path. [Stalwart OIDC directory](https://stalw.art/docs/auth/directories/oidc/), [Stalwart authorization](https://www.stalwart.email/docs/auth/authorization/permissions/), [Supabase OAuth server](https://supabase.com/docs/guides/auth/oauth-server/getting-started). Internal secrets reference: `infra/release/SECRETS.md`.

## Adapter and application API

Keep two small internal interfaces. `MailboxProvisioner` ensures and inspects domain/account state, suspends or resumes an existing account, and manages the tested credential flow. `MailboxProvider` lists folders and threads, fetches messages, saves drafts, submits mail, applies read/archive changes, searches, and streams attachments. Scope every call to a resolved mailbox. Return a closed set of service errors such as `forbidden`, `not_found`, `invalid_input`, `conflict`, `rate_limited`, and `provider_unavailable`. Provider identifiers stay opaque to the UI. Resolve the provider implementation at service composition. Add capability flags only for behavior the app uses.

| Surface | Proposed action keys and behavior |
| --- | --- |
| Workspace settings | `mail.domains.configure`, `mail.domains.status`, `mail.accounts.provision`, `mail.accounts.suspend`, `mail.accounts.resume`. Mutations accept an idempotency key and return the operation ID and state. |
| Inbox and reading | `mail.accounts.list`, `mail.folders.list`, `mail.threads.list`, `mail.threads.read`, `mail.messages.markRead`, `mail.messages.archive`, `mail.search.query`. Cursor pages and provider search. |
| Composer | `mail.drafts.create`, `mail.drafts.update`, `mail.drafts.send`, `mail.operations.status`. Persist drafts with the provider. Bind send to a specific draft version and validate the server-resolved From address. |
| Attachments | `mail.attachments.upload` and `mail.attachments.get`. Bound input size, safe filenames, forced download for untrusted content, and access checked per request. Stream via the approved gateway path. Confirm binary support in the prototype before selecting the endpoint transport. |

First adapter methods use JMAP session discovery, `Mailbox/get`, `Email/query` and `Email/get`, `Thread/get`, `Email/set`, and `EmailSubmission/set`. The provider holds indexing and unread flags. Refetch the current view after mutation and on focus with a bounded refresh while the inbox is open. Add push only if pilot evidence shows refresh latency or load is inadequate. Use validated provider endpoints and URL templates. Derive destinations from server configuration or verified provider discovery. [JMAP Core](https://www.rfc-editor.org/info/rfc8620/), [JMAP Mail](https://www.rfc-editor.org/info/rfc8621/), [Stalwart JMAP mail](https://www.stalwart.email/docs/email/jmap/mail/)

## Retries, revocation, and delivery

- **Provisioning.** Reserve the address and enqueue work in one database transaction. Claim operations with a lease and compare the mailbox generation before changing observed state. Read back provider state before retrying an uncertain create, suspend, or resume. Verify the account belongs to the expected provider tenant and address before adopting a result. A stale provisioning response cannot re-open local access. If removal races a provider write, reconcile to suspension and alert on overdue operations.
- **Offboarding.** Use the Accounts membership change path as the trigger with durable handoff or reconciliation. Always check live membership at the Mail service boundary. Reconcile missed suspension work from authoritative membership on a schedule. Disable direct IMAP/SMTP client access for the first pilot if provider-level revocation cannot be demonstrated. Test revocation of both existing and newly requested credentials and document the measured delay.
- **Sending.** A unique send claim for a mailbox and draft version prevents parallel submissions even when requests have different idempotency keys. A definite pre-submission rejection may be retried according to the provider response. A timeout after the provider might have accepted the message enters `unknown`. Reconcile with provider submission/Sent evidence before deciding whether it can be sent again. Treat unresolved outcomes as operator review, and let the UI show the pending or uncertain state. Provider acceptance and recipient delivery are distinct outcomes.
- **Untrusted content.** Escape plaintext and sanitize HTML using an established sanitizer. Render mail in a sandboxed isolated view with remote resources disabled by default. Scope downloads to the requested message, cap and stream data, set download headers, and verify provider scanning or quarantine behavior for the pilot. Set cache policies for sensitive responses and avoid logging bodies, tokens, or attachment URLs. [OWASP HTML sanitization guidance](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html)
- **Operations.** Observe provider errors, queue age, retries, unknown sends, offboarding lag, bounce activity, and DNS drift with agreed alerts. For an operated pilot, place mail on dedicated infrastructure, verify network/port requirements, and assign patching, IP reputation, backup, and recovery owners. Confirm actual restores with disposable data. When the app rolls back, leave the mailbox provider and inbound routing in place. Treat DNS rollback as its own coordinated operation, accounting for caching and mail accepted by both endpoints. [Stalwart deployment prerequisites](https://www.stalwart.email/docs/install/), [Stalwart backup and restore](https://www.stalwart.email/docs/management/backup/). Internal recovery reference: `infra/release/BACKUP-RESTORE.md`.

## Scope after the pilot

Consider shared inboxes, aliases, client setup for IMAP/SMTP, mailbox migration, advanced retention, and one Gmail or Microsoft 365 connector after pilot usage identifies the next need. Calendar, contacts, campaigns, and CRM automation stay in their own product backlog. Keep the adapter contract grounded in the provider operations already proven.

See the [MVP implementation plan](07-2027-mail-mvp-plan.md) for rollout order and acceptance evidence.
