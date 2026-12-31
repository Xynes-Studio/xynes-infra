# MAIL-01 · Stalwart mailbox access proof

**Date** · 2026-12-30

**Story** · [MAIL-01 · Prove Stalwart mailbox access](08-2027-mail-agent-stories/01-provider-and-foundation.md#mail-01-prove-stalwart-mailbox-access)

**Result** · Local acceptance evidence passed twice, 23/23 checks in each run. Production hosting, shared-provider tenancy, OIDC, and Internet delivery remain open.

## 1. Scope and safety boundary

The fixture in [`stalwart-jmap-poc/`](stalwart-jmap-poc/) starts two independent Stalwart Community instances, representing two workspaces, plus a Mailpit sink. Both mailboxes represent the same synthetic Xynes member, linked independently to each workspace. No customer data, real domain, production credential, public DNS change, or external recipient was used.

- Stalwart and Mailpit attach only to a Docker network marked `internal: true`.
- Every non-local recipient is routed to `smtp-sink:1025`; no Gmail, Outlook, or other Internet delivery was attempted.
- A pinned `socat` container is the only fixture component on the separate host-access network. It publishes only ephemeral loopback ports so the host-side proof can reach the isolated providers. It does not select mail routes.
- Credentials are generated in memory. The runner does not emit passwords, authorization headers, message bodies, attachment contents, or raw provider logs.
- The Compose project and its volumes are removed in `finally`. `--keep` is available only for explicit debugging and is not the normal proof path.
- This is the **separate-instance fallback**, not an Enterprise tenant evaluation. `sharedProviderTenantIsolationProven=false`.

## 2. Tested build and limits

Observed locally:

- Docker server `28.1.1`; Docker Compose `v2.35.1-desktop.1`.
- Python `3.12.16`; the proof uses only the Python standard library.
- Stalwart binary reported `1.4.0`.

| Component | Pinned image | Observed repository digest |
| --- | --- | --- |
| Stalwart | `stalwartlabs/stalwart:v1.4.0` | `sha256:268bd7156574885e3ef61bda9875a3cf264210461a006930543af978854c1353` |
| Mailpit | `axllent/mailpit:v1.35.1` | `sha256:1f1a10999bb1ff72519f4d2693b1e08d878dd90f3beeb6abb5ecf1889f960721` |
| Host TCP proxy | `alpine/socat:1.8.1.3` | `sha256:c20bdf9720e300a0bf4995b28f795e45ff76ad1ad154a659e8e5f4e8e91e9ef6` |

The digests above are recorded as `repository@sha256:...` in the redacted JSON evidence.

Advertised Stalwart limits in this default disposable configuration:

| Setting | Advertised value |
| --- | ---: |
| `maxSizeUpload` | 50,000,000 bytes |
| `maxSizeAttachmentsPerEmail` | 50,000,000 bytes |
| `maxSizeRequest` | 10,000,000 bytes |
| `maxConcurrentUpload` | 4 |
| `maxConcurrentRequests` | 4 |
| `maxCallsInRequest` | 16 |
| `maxObjectsInGet` | 500 |
| `maxObjectsInSet` | 500 |
| `maxMailboxesPerEmail` | 100 |
| `maxMailboxDepth` | 10 |
| `maxSizeMailboxName` | 255 |
| `mayCreateTopLevelMailbox` | `true` |

Advertised email-query sort options were `receivedAt`, `size`, `from`, `to`, `subject`, `sentAt`, `hasKeyword`, `allInThreadHaveKeyword`, and `someInThreadHaveKeyword`.

These are provider advertisements, not Xynes-approved production limits and not stress-test results. Large-message behavior, quota enforcement, rate limiting, storage growth, and Gateway buffering still require separate verification.

## 3. Repeatable commands and results

Run from the owning directory:

```bash
cd /Users/archanray/xynes-erp/xynes/xynes-infra/docs/plans/email/stalwart-jmap-poc
python3 -m py_compile prove.py
python3 prove.py --evidence ../../../../.tmp/stalwart-jmap-poc/evidence.json
python3 prove.py --evidence ../../../../.tmp/stalwart-jmap-poc/evidence-repeat.json
```

Results:

- Compile check: passed.
- Run `mail01-a7c8d40f2754`: `completed=true`, `failed=false`, 23/23 checks passed; disposable resources removed.
- Repeat run `mail01-a4dc73b6bcfb`: `completed=true`, `failed=false`, 23/23 checks passed; disposable resources removed.
- The evidence files remain under `xynes-infra/.tmp/stalwart-jmap-poc/`, outside Git. They contain only synthetic, redacted metadata.

Cleanup was checked with:

```bash
docker ps -a --filter name=xynes-mail01 --format '{{.Names}} {{.Status}}'
docker volume ls --filter name=xynes-mail01 --format '{{.Name}}'
docker network ls --filter name=xynes-mail01 --format '{{.Name}}'
```

All three commands returned no matching resources after the successful runs.

### Redacted result matrix

| Check | Result in both runs |
| --- | --- |
| Management bootstrap and isolated SMTP sink routing | Pass |
| Provision and inspect two mailbox identities | Pass |
| Provider-issued scoped credentials authenticate both mailboxes | Pass |
| Mailbox credential cannot provision accounts | Pass |
| List Inbox, Drafts, and Sent folders | Pass |
| Receive and read inbound message | Pass |
| Full-text search returns authorized message | Pass |
| Read message thread | Pass |
| Download inbound attachment byte-for-byte | Pass; 37 synthetic bytes |
| Save and inspect draft with attachment | Pass |
| Submit non-local mail to isolated sink | Pass |
| Inspect submitted message in Sent | Pass |
| Download Sent attachment byte-for-byte | Pass; 38 synthetic bytes |
| Reply remains in original thread | Pass |
| Reconcile dropped submission response without retry | Pass; exactly one operation |
| Workspace credentials denied across provider instances | Pass; HTTP 401 in both directions |
| Same synthetic Xynes user accesses second workspace independently | Pass |
| Existing JMAP credential denied after suspension | Pass; HTTP 403 |
| New SMTP login denied after suspension | Pass |
| Already authenticated SMTP session denied after suspension | Pass |
| Suspended mailbox rejects inbound delivery permanently | Pass; post-queue delivery failure with DSN, not immediate RCPT rejection |
| Resume restores access and retains previous mailbox data | Pass |
| Message rejected during suspension remains absent after resume | Pass |

## 4. Management and mailbox protocol findings

### Bootstrap and provisioning

Management uses the JMAP endpoint `/jmap/` with `urn:stalwart:jmap`, not the removed legacy REST API. The fixture uses `x:Bootstrap/set`, `x:Domain/query`, `x:Account/set`, and `x:Account/query`.

Provider-specific details that matter for repeatability:

- The Stalwart 1.4.0 bootstrap fields are `generateDkimKeys` and `dnsServer`.
- Stalwart remains in bootstrap mode after `Bootstrap/set`; the instance must be restarted before ordinary management objects become available.
- The fixture disables bootstrap TLS-certificate acquisition, DKIM generation, and automatic DNS management because no public DNS or Internet recipient is involved.
- `x:Account/set` creates a user with a provider account ID. `x:AppPassword/set` returns the generated secret once; it is not read back or recorded.
- A mailbox-scoped credential could not create another account.

### Read, compose, and send

The scoped credential successfully exercised:

- JMAP discovery and `Mailbox/get` for Inbox, Drafts, and Sent.
- Local inbound SMTP receipt, `Email/query`, `Email/get`, and `Thread/get`.
- Draft creation with `Email/set`, binary attachment upload, and draft readback.
- `Identity/get` for the provider sending identity. `Identity/query` is not available in the tested build and returned `unknownMethod` during fixture development.
- `EmailSubmission/set` plus `onSuccessUpdateEmail` keyed by `#submission`, Sent readback, attachment download, and reply threading with `inReplyTo` and `references`.
- A completed submission may return only the `updated` result for `onSuccessUpdateEmail`, without a `created` submission object. The adapter must accept that confirmed shape rather than requiring a submission ID in every success response.

Provider acceptance of a submission is not evidence of recipient delivery. The external-delivery gate remains open.

### Uncertain submission reconciliation

The proof deliberately closed the HTTP connection after sending `EmailSubmission/set` without reading the response. It used `HOLDFOR=600` to keep the accepted submission pending, then:

1. Did **not** retry the submission.
2. Called `EmailSubmission/query` with an empty filter. Stalwart rejected the attempted `emailId` filter as `unsupportedFilter`, so the proof used `EmailSubmission/get` on returned IDs and matched `emailId` explicitly.
3. Found exactly one submission for the draft; `undoStatus` was `pending`.
4. Canceled that one operation through `EmailSubmission/set` with `undoStatus=canceled`.

This demonstrates a provider-supported reconciliation path for an uncertain response. Production code must persist its own send-operation and provider IDs, reconcile before any retry, and avoid blind duplicate submission. The test did not exercise process crashes, Gateway timeouts before the provider received the request, or a completed submission that can no longer be canceled.

## 5. Credential, identity, and revocation findings

| Property | Tested result |
| --- | --- |
| Credential issuer | Stalwart-issued opaque app password; no OAuth/OIDC issuer applies |
| Audience | Not applicable to the tested app-password credential; no OAuth audience was asserted |
| Scope | `Replace` permissions derived from the provider's User role: 120 permissions selected from `authenticate`, `emailSend`, and `jmap*` |
| Management privilege | No selected `sys*` or `impersonate` permission; account provisioning was denied |
| Xynes Auth OIDC | **Not tested**; issuer, audience, mail scope, token refresh, and token revocation remain open |
| Immutable identity link | Model recorded as `workspaceId + memberId + providerDeploymentId + providerAccountId`; email is not a global key |
| Cross-workspace access | App password from either instance received HTTP 401 at the other instance |
| Revocation mechanism | `x:Account/set` with `Merge.disabledPermissions` for `authenticate`, `emailReceive`, and `emailSend` |
| Existing JMAP request after suspension | HTTP 403; elapsed 394 ms in run one and 351 ms in the repeat run, measured around the management update and subsequent request |
| New SMTP login after suspension | Denied |
| Already authenticated SMTP session after suspension | Denied at the next `DATA` command |
| Resume | Restore `permissions` to `Inherit`, invalidate negative caches, and authenticate again; previous mailbox data remained readable |

The 120-permission proof scope is intentionally derived from the actual role to exercise the fallback, **not** a proposed least-privilege production grant. MAIL-07 must reduce and test the exact mail permissions required by the adapter. The tested app password is not a Xynes Auth token and does not prove OIDC revocation.

The same synthetic Xynes member could access two independently linked mailboxes without treating the email address as a global identity. Production persistence and migration of the immutable mapping were not implemented in this story.

### Inbound behavior during suspension

Stalwart accepted the SMTP recipient and then produced a post-queue delivery-status notification; `immediateRcptRejection=false`. The rejected message was absent after resume. Therefore:

- Do not claim that suspension alone rejects the recipient during `RCPT TO`.
- The default accept-then-bounce behavior has backscatter implications and needs an explicit pilot policy.
- Stalwart documents a system Sieve rule at the RCPT stage for immediate rejection using `account_id` and `has_permission`. That rule was not installed or verified in this proof.

References: [Stalwart account suspension](https://stalw.art/docs/auth/accounts/manage/) and [Stalwart send-only account example](https://stalw.art/docs/sieve/examples/).

## 6. Attachment transport requirements

The proof verified both inbound and outbound attachments byte-for-byte using synthetic 37-byte and 38-byte payloads.

- Upload: HTTP binary request body to the discovered `uploadUrl`, with the account ID substituted into the URL template. The response supplies a `blobId`; the JMAP draft references that blob. The transport is not a Base64 JSON field.
- Download: HTTP GET to the discovered `downloadUrl` with `accountId`, `blobId`, `name`, and `type` substituted into the template.
- Authentication: the mailbox app password is sent with HTTP Basic authentication over loopback in this fixture.
- The fixture rewrites advertised Docker hostnames to the loopback endpoint only for local testing. Production adapters must validate discovery/download origins and must not reuse this rewrite.
- Production TLS validation, streaming behavior, malware/content policy, download authorization, response size enforcement, and Gateway memory usage were not tested. Implicit-TLS SMTP in the fixture disabled certificate verification and is not production evidence.

## 7. Handoff and open gates

### MAIL-02 · Production host decision

- Test the actual managed or operated deployment, including shared-provider Enterprise tenant isolation. This proof intentionally leaves it unproven.
- Map the app-password fallback to the production deployment and test Xynes Auth OIDC issuer, audience, scope, refresh, and revocation if that path is selected.
- Verify production TLS, public DNS, DKIM/SPF/DMARC, Internet receive/send, and approved Gmail/Outlook round trips. None was attempted here.
- Qualify advertised provider limits, quotas, abuse handling, support, data region, licensing, backup/export, restore, monitoring, and recovery ownership.
- Reproduce account suspension and decide whether post-queue DSN behavior is acceptable or an RCPT-stage Sieve rule is required.

### MAIL-05 · Domain and mailbox lifecycle

- Use provider account IDs in the immutable workspace/member/deployment binding; never use email as a global identity key.
- Treat app-password secrets as one-time values and store only an approved secure reference. Separate management credentials from mailbox credentials.
- Preserve the tested suspend/resume mechanism and mailbox retention. Test lifecycle generations, retries, partial failures, cache invalidation, and duplicate provisioning in the Mail service.
- Implement and test the chosen inbound-suspension policy, including DSN/backscatter behavior; do not infer immediate RCPT rejection from permission suspension.
- Define pending/error cleanup when domain, mailbox, identity, or credential provisioning fails partway through.

### MAIL-07 · Gateway and Authz enforcement

- Enforce current workspace membership and binding ownership on every mailbox request. Do not accept an email address as authorization context.
- Reduce the proof's broad JMAP scope to the minimum required provider permissions and test denied management and cross-workspace actions through the real Gateway path.
- Keep provider credentials and discovered provider URLs server-side, redact authorization data, and validate permitted provider origins.
- Support binary upload/download transport with explicit size, concurrency, timeout, and memory bounds. The advertised 50 MB provider limit is not an automatic Xynes limit.
- Implement send-operation persistence and submission readback before retry. Handle both a returned submission object and an `onSuccessUpdateEmail`-only success response.
- Verify Gateway and Authz integration separately; this fixture does not exercise Xynes Gateway, Authz, Auth, Mail service, browser clients, or persistent Xynes schemas.

## 8. Explicitly unverified

- Shared Stalwart Enterprise tenant isolation.
- Xynes Auth OIDC/OAuth issuer, audience, scopes, refresh, and revocation.
- Public DNS, managed hosting, production TLS, Internet delivery, Gmail, and Outlook.
- Xynes Gateway/Authz and immutable-binding persistence.
- Production quotas, large attachments, rate limits, abuse controls, backup/restore, disaster recovery, and operational monitoring.
- Immediate RCPT rejection during suspension and the optional system Sieve mitigation.
