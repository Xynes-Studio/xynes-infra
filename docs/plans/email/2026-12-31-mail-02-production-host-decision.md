# MAIL-02 · Production host decision and evidence

**Assessment date** · 2026-12-31

**Story** · [MAIL-02 · Qualify the production host](08-2027-mail-agent-stories/01-provider-and-foundation.md#mail-02-qualify-production-host)

**Decision status** · **Blocked for production approval. Stay internal while owner, quote, contract, and live-host evidence are pending.**

**Interim result** · The owner selected managed Stalwart Enterprise Cloud as the next proof priority on 2026-12-31; this is an evaluation preference, not production approval. Dedicated operated Stalwart Enterprise is the control-oriented fallback. OpenSRS is a credible managed fallback only after its mailbox credential and protocol proof. No production provider, license, budget, support owner, recovery owner, or external pilot date is approved by this note.

This is the documentation-only interim assessment permitted by MAIL-02. Public vendor pages were checked on 2026-12-31. No vendor was contacted, no quote or contract was obtained, no hosted account was provisioned, and no production infrastructure, customer data, external email, or DNS was used. Vendor statements below are claims to qualify, not Xynes test results or commitments.

## 1. Pilot need and decision timing

The [MVP plan](07-2027-mail-mvp-plan.md) assumes newly hosted addresses on one verified domain per enabled workspace, with one personal mailbox per active member. Its proposed planning envelope is one internal workspace plus a second isolated test workspace, followed by up to two external opt-in workspaces and 25 active pilot mailboxes in total. These are planning limits, not customer commitments.

| Decision or schedule item | Current record | Required owner action |
| --- | --- | --- |
| First pilot outcome | **Owner confirmed on 2026-12-31: the first external pilot should deliver newly hosted addresses.** Xynes will provision addresses on a verified workspace domain. Connecting an existing Microsoft 365 or Google mailbox is a different, later connector path. | Confirm the design partner, pilot domain, and mailbox enrollment list before external provisioning. |
| External pilot date | **Owner confirmed on 2026-12-31 that no committed date exists yet.** The 17–25 engineer-day estimate is effort, not a calendar commitment, and excludes vendor lead time and approvals. | Product/pilot owner must supply the intended external onboarding window when the pilot is scheduled. |
| Production-host decision date | **No committed decision date.** The proposed 2027-01-15 review checkpoint was not adopted because there is no committed pilot schedule yet. | Platform lead and product/pilot owner must set the selection deadline against the future external onboarding window, before MAIL-15/MAIL-16 rollout work depends on it. |
| Evaluation priority | **Owner selected managed Stalwart Enterprise Cloud as the next proof effort on 2026-12-31.** | Obtain availability, commercial terms, and a live proof before any production selection. This preference does not approve a provider or spend. |
| Interim hosting decision | **Remain on the isolated internal Stalwart prototype.** | No production approval or external DNS change is authorized. |

If a later design-partner requirement changes to existing mailboxes, record an explicit scope change, pause the hosting selection, and choose the connector with that partner. Do not buy a hosting service to solve that different requirement.

## 2. Evidence standard

This note distinguishes four kinds of statement:

- **Tested** — observed in the MAIL-01 local fixture. It applies only to that pinned fixture and its separate-instance topology.
- **Vendor-published** — current public product, documentation, pricing, or license material. It still requires the quote, test, or contract specified by MAIL-02 before production reliance.
- **Owner decision** — a product, commercial, legal, operational, or risk choice that this assessment cannot make.
- **Open proof** — evidence that must be collected on the actual candidate deployment before external rollout.

## 3. MAIL-01 evidence carried forward

The [MAIL-01 proof](stalwart-jmap-poc-notes.md) passed 23/23 checks in each of two runs against two independent Stalwart Community 1.4.0 instances and an isolated SMTP sink. It did not test a managed service, Enterprise tenants, public DNS, Internet delivery, or Xynes Auth OIDC.

| Area | Tested locally | Production consequence |
| --- | --- | --- |
| Provisioning and credentials | Management created accounts; `x:AppPassword/set` returned a one-time app-password secret. A mailbox credential could not provision accounts. | Re-test the exact management and app-password methods on the selected deployment. Do not infer Cloud API access from the local binary. |
| Authorization | The proof used a broad 120-permission `Replace` set derived from the User role. Cross-instance credentials received HTTP 401. | MAIL-07 must reduce this to the least required permissions. Separate-instance denial does not prove shared-provider tenant isolation. |
| Identity | The model linked `workspaceId + memberId + providerDeploymentId + providerAccountId`; email was not a global identity key. | Preserve this immutable binding for either Stalwart path and use the provider account ID in lifecycle reconciliation. |
| Suspension and revocation | Disabling `authenticate`, `emailReceive`, and `emailSend` denied subsequent JMAP and SMTP access. Existing JMAP requests returned HTTP 403 after approximately 394 ms and 351 ms in the two runs. | Measure equivalent behavior on the production candidate, including existing sessions and newly requested credentials. Individual app-password deletion was documented but not the mechanism tested by MAIL-01. |
| Inbound suspension | The fixture accepted the recipient and later emitted a delivery-status notification; the message was absent after resume. Immediate RCPT rejection was not proven. | The pilot owner must accept post-queue DSN behavior or approve and test an RCPT-stage policy before launch. |
| Submission recovery | Submission readback found one operation after a deliberately dropped response and avoided a blind retry. | Re-prove reconciliation and uncertain-send handling through the real Mail service and Gateway on the selected host. |
| Delivery and recovery | All external-looking traffic went to a local sink; attachments were synthetic. No backup, restore, or export was performed. | Production TLS, SPF/DKIM/DMARC, Gmail/Outlook round trips, quotas, malware policy, backup, restore, and export remain open. |

## 4. Candidate A · Managed Stalwart Enterprise Cloud

**Disposition** · Preferred candidate, **not qualified or approved**. Its public offering is materially better specified than the earlier shortlist, but availability and production commitments still require written evidence and a live proof.

| Requirement | Vendor-published evidence on 2026-12-31 | Qualification gap |
| --- | --- | --- |
| Availability and timing | The Cloud page says Stalwart Labs hosts and operates per-customer Stalwart clusters. It also says the service is launching in Europe and North America, with locations to be announced ahead of general availability and numeric commercial targets when the service launches. **S1** | Obtain a written pilot start date, GA status, provisioning lead time, and confirmation that Xynes can use the service for its workspace model. A product page is not an availability commitment. |
| Provisioning and mailbox access | JMAP and SMTP are included. Customers retain account/domain administration through web admin and CLI; the same code path as On-Premise is advertised. **S1** General Stalwart documentation supports management provisioning and administrator-created app passwords through `x:AppPassword/set`. **S2** | Confirm in writing and test whether Cloud customers receive the required management API/token access, not only interactive admin access. Provision two workspaces and prove that ordinary mailbox credentials cannot manage accounts. |
| Authentication | General Stalwart supports app passwords with permission, IP, and expiry restrictions, and supports OIDC directories with issuer, audience, and scope validation. **S2, S3** | Choose one production flow. For app passwords, test creation, storage, rotation, deletion, and suspension. For Xynes Auth OIDC, prove issuer, audience, mail scope, immutable account mapping, refresh, expiry, and revocation. Cloud enablement of either exact configuration is unverified. |
| Tenant isolation | Cloud says each customer runs on a cluster operated by Stalwart Labs. Enterprise documents tenants with separate administrators, domains, and quotas. **S1, S4** | Clarify whether Xynes workspaces map to separate Cloud customers/clusters or tenants within one Xynes cluster. Test two workspace boundaries on that actual topology; MAIL-01 does not satisfy this gate. |
| Data region and processing | Cloud advertises a customer-selected region, lifetime regional residency, a DPA before signing, and a subprocessors list in the legal pack. Exact data-centre locations/providers are not yet published. **S1** | Obtain and review the DPA, exact region, subprocessors, international-transfer terms, breach handling, retention/deletion, and support-access terms before contract approval. |
| Pricing and limits | Cloud follows the published Enterprise per-mailbox bands and bundles hosting, storage, bandwidth, Premium Support, and migration assistance. Multi-tenant/custom tiers are quoted separately. The public 25–499 mailbox band is €2 per mailbox per year with a 25-mailbox minimum. **S1, S5** | Obtain the Xynes quote, storage allotment, quotas/rate limits, minimum commitment, taxes, overage, migration, and SLA costs. The arithmetic reference of €50/year for 25 mailboxes is **not** an approved Cloud price or total pilot budget. |
| Support and escalation | `support.stalw.art` and `support@stalw.art` are published. Premium Support has no guaranteed response time; Incident Pack and SLA plans add response targets. **S6** | Select and budget the required support plan. Name the Xynes first-line support owner and escalation deputy; neither is assigned by this note. |
| Abuse and delivery ownership | Cloud includes anti-spam and says Stalwart Labs handles incident response. **S1** | Obtain written ownership for outbound reputation, complaints, compromised mailboxes, blocklist incidents, customer notifications, and appeal/restoration. Test suspension behavior and outbound limits. |
| Availability, backup, and recovery | Cloud says provisioning, upgrades, certificate renewal, backups, monitoring, and incident response are operated by Stalwart Labs, with an availability SLA and RTO/RPO in the commercial terms. Numeric targets are not yet published. **S1** | Obtain the actual availability, RTO, RPO, backup frequency, retention, encryption, failure-domain, restore-authorization, and service-credit terms. Witness a disposable-mailbox restore. |
| Export and exit | General Stalwart documents per-account export/import with Vandelay and offline data-store export. **S7, S8** | Confirm the Cloud-supported customer export path, format, timing, cost, and post-termination retrieval. Perform an export and independent readback; a software feature does not prove a managed-service commitment. |
| Service suspension and termination | The public Cloud page does not supply the Xynes-specific acceptable-use, suspension-notice, termination, or data-retrieval terms. | Review the actual Cloud service terms and contract. Record notice/cure periods and emergency abuse suspension handling before external onboarding. |

### Exact Stalwart account and revocation model to prove

This is the proposed contract for either managed or operated Stalwart; it is **not approved until the selected deployment passes it**.

1. Create one provider account for each workspace member mailbox. Persist the immutable `workspaceId + memberId + providerDeploymentId + providerAccountId` binding and never authorize by email address alone.
2. Use one dedicated service-side management identity per deployment with only the tested domain/account/credential permissions. Keep it separate from mailbox identities and out of browser responses and logs.
3. Issue one mailbox-scoped app password for Xynes Mail through `x:AppPassword/set`. Use `Replace` with the minimum permissions established by MAIL-07, not MAIL-01's broad 120-permission proof set. Store only an approved encrypted credential reference; the one-time raw secret must never be logged or returned to the browser.
4. On membership loss or suspension, deny Xynes access immediately at the application boundary. Revoke the mailbox app password and disable provider `authenticate`, `emailReceive`, and `emailSend`; read back provider state. Measure denial of new and already-established JMAP and SMTP access. Retain mailbox data under the pilot policy.
5. Record and approve inbound behavior while suspended. Either retain the observed accept-then-DSN behavior with its backscatter risk accepted, or install and prove an RCPT-stage rejection policy. Resume only after current membership and provider-state verification.
6. Keep OIDC as a separate candidate flow, not an implicit property of the app-password fallback. If selected, document and test its exact issuer, audience, scopes, token type, refresh behavior, immutable identity link, and revocation latency before replacing app passwords.

## 5. Candidate B · Dedicated operated Stalwart Enterprise

**Disposition** · Technically consistent with MAIL-01 and suitable for evaluation, but **not approved**. It trades vendor schedule risk for explicit Xynes operating, delivery, security, and recovery responsibility.

| Area | Current assessment and evidence | Required decision or evidence |
| --- | --- | --- |
| Operator and support | No operator or on-call owner has accepted the mail service. Stalwart Enterprise includes Premium Support; contractual response targets cost extra. **S5, S6** | Platform lead must name the accountable operator, on-call/escalation coverage, patch owner, delivery/abuse contact, and support-plan budget. |
| Environment | No production mail environment is approved. Stalwart's installation guidance calls out outbound/inbound port 25 and reverse DNS as hosting-provider prerequisites. **S9** | Provision an isolated, Internet-facing mail environment only after approval. Do not treat the existing application production stack as mail-host approval. Approve compute, storage, network, TLS, DNS, IP reputation, clustering/HA, and failure-domain design. |
| Edition and tenant model | Enterprise adds multi-tenancy, per-domain directories, SCIM, stored metrics/traces/alerts, and deleted-item recovery. Community was sufficient only for the separate local fixture. **S4** | Use an Enterprise trial for shared-tenant evaluation. Approve either isolated deployments or a shared Enterprise tenant topology after the two-workspace proof. |
| License and EC-1 decision | The current SELv3 agreement is dated 2026-12-08. Section 3.3 permits unlimited external organizations as tenants while prohibiting resale/redistribution of the Software itself. Enterprise keys are tied to server hostname domain and mailbox count. Cancellation reverts to Community; Enterprise tenant administration and quotas are disabled while data remains. **S4, S10** | The accountable owner and legal/commercial reviewer must accept SELv3, the hosted-service/resale distinction, key custody, renewal, expiry behavior, and continuity plan. Record the purchase or trial approval against EC-1; none is recorded here. |
| Monitoring | Enterprise documents stored metrics, traces, live telemetry, and alerts; basic logging and Prometheus remain available without a license. **S4** | Assign alert response and test provider availability, queue age, retries, unknown sends, suspension lag, bounce/complaint signals, DNS drift, storage, and certificate expiry. |
| Backup and recovery | Stalwart requires consistent data-store and blob-store copies. Its guide specifies data store first, blob store afterwards, a separate failure domain, administrator-owned retention, and restore testing on a separate host. **S8** | Name backup and restore owners; approve frequency, retention, encryption, RTO/RPO, and off-site failure domain. Witness mailbox and full-service restores before external rollout. |
| Export and exit | Per-account archives and offline export/import are documented. Exports can contain sensitive key material and require protection. **S7, S8** | Approve mailbox-export and deployment-exit procedures, access control, retention, encryption, and verification. |
| Cost | Public On-Premise Enterprise pricing starts at 25 mailboxes; 25 × €2 gives a **€50/year license reference**, excluding tax. **S5** | Add compute, storage, backups, bandwidth, monitoring, support/SLA, migration, security review, and ongoing operations. No infrastructure quote or total-cost budget exists. |

A dedicated deployment preserves the JMAP adapter path but is not an operational shortcut. Until named owners accept these duties and restore evidence exists, it cannot become the approved external host.

## 6. Candidate C · OpenSRS Hosted Email fallback

**Disposition** · Credible enough for a bounded proof, **not validated and not selected**. Do not replace the Stalwart adapter plan until the same identity, isolation, revocation, send-recovery, and external-delivery requirements pass.

### What public evidence establishes

- The OpenSRS Mail API (OMA) provisions domains, mailboxes, aliases, and related settings through authenticated JSON HTTP requests. **S11, S12**
- The documented mailbox client path uses the full email address and mailbox password for IMAP read and authenticated SMTP send. **S13** Login tokens are not a universal substitute: the token documentation explicitly excludes SMTP AUTH. **S14**
- OpenSRS documents app-specific passwords that a user creates and revokes in webmail, with a maximum of four per account. OMA can list app-password metadata, but this assessment did not establish an OMA method to create or revoke those secrets programmatically. **S15, S16**
- OpenSRS publishes Canadian data-centre hosting, 99.9% uptime, and 24/7 support as product claims. The public email agreement makes the reseller responsible for end-user support and acceptable-use compliance and permits service suspension in stated circumstances. A signed Xynes agreement and DPA were not reviewed. **S17, S18**
- The public base price is US$0.50 per 5 GB mailbox per month, with 35 MB message size advertised. At 25 mailboxes, base hosting arithmetic is **US$12.50/month or US$150/year**, before taxes, commercial requirements, support effort, and adapter cost. **S19, S20**
- Deleted-message restore is documented for up to 14 days when a backup exists, with backups approximately every six hours; deleted-account restore is documented for up to 30 days subject to conditions. These features are not a general disaster-recovery or customer-export commitment. **S21, S22**
- Newly created mailboxes have outbound limits that increase over roughly two weeks to a documented maximum of 500 messages per rolling 24 hours. This must be included in pilot timing and tests. **S23**

### Required credential and protocol proof

Use an approved OpenSRS production-test account and disposable domains/mailboxes. No such account was available for this assessment.

1. Prove OMA domain/mailbox provisioning with a least-privilege management identity and verify that mailbox credentials cannot call administrative methods.
2. Prove one mailbox-scoped secret can perform both IMAP read and authenticated SMTP send. Start with the documented mailbox password; do not use a login token as the proposed SMTP AUTH credential.
3. If app-specific passwords are preferred, establish an automatable, audited creation/revocation path. Otherwise record why the provisioned mailbox password is the selected model and how it is rotated without exposing it to users or logs.
4. Test two workspaces, cross-mailbox denial, From binding, existing and new IMAP/SMTP sessions after password change and suspension, reactivation, and inbound behavior during suspension. Record elapsed revocation time.
5. Prove folder discovery, Drafts/Sent behavior, flags, archive, search, threading/reply headers, attachment upload/download, pagination/change detection, sent-copy reconciliation, permanent failures, and uncertain SMTP outcomes.
6. Obtain and review the actual reseller/commercial terms, DPA, subprocessors, data region, abuse/reputation responsibilities, support escalation, availability terms, backup/restore scope, export/exit process, quotas, and total price.
7. Run public DNS/TLS, SPF/DKIM/DMARC, Gmail/Outlook, export, and restore proofs before external onboarding.

### Preliminary adapter allowance

This is a **conditional planning estimate, not an approved budget or schedule**. It is incremental to the common Xynes Mail service, Gateway, UI, and rollout work and assumes the credential proof succeeds.

| Adapter work | Engineer-days |
| --- | ---: |
| OMA provisioner, management authentication, secret lifecycle, and provider readback | 2–3 |
| IMAP folders, messages, flags, search, threads, pagination/change handling, and attachments | 2–4 |
| SMTP submission, draft/sent-copy handling, identity binding, and uncertain-outcome reconciliation | 1–2 |
| Isolation/revocation fixtures, retries, external delivery, restore/export evidence, and adapter documentation | 2–3 |
| **Conditional total** | **7–12** |

Re-baseline after the proof. Reject the fallback if it cannot provide a safe mailbox-scoped read/send and revocation model, regardless of hosting price.

## 7. Interim decision and approval gates

1. **Continue internal Stalwart/JMAP development.** Keep the MAIL-01 prototype isolated and preserve the provider-neutral Mail service boundaries.
2. **Prioritize managed Stalwart Enterprise Cloud for the next proof, as the owner directed on 2026-12-31.** Advance it only after written pilot availability, an exact Xynes topology and quote, legal/DPA review, named support/recovery owners, and a successful live proof.
3. **Use dedicated operated Stalwart Enterprise as the control-oriented fallback.** It requires explicit EC-1 license approval, an isolated production design, operating budget, named on-call and recovery owners, and witnessed restores.
4. **Retain OpenSRS as a conditional managed fallback.** Authorize a disposable proof before switching adapters; use the 7–12 day allowance only for planning until that proof completes.
5. **Stay internal now.** No production provider is selected, no hosting or license purchase is approved, no customer mailbox is enabled, and no external DNS or Internet-delivery change is authorized.

### Evidence required to close MAIL-02

- [x] Owner confirmed on 2026-12-31 that the first external pilot should deliver newly hosted addresses.
- [ ] Product/pilot owner supplies the external pilot window and approves the selection deadline.
- [ ] Accountable owner records the selected provider and topology, approved quote/budget, and any EC-1 license decision.
- [ ] Legal/commercial review records the applicable service terms, DPA, region, subprocessors, acceptable-use/suspension, export/exit, and recovery commitments.
- [ ] The exact management, mailbox authentication, least-privilege scope, immutable identity, suspension, revocation, and inbound-suspension models pass on the actual deployment.
- [ ] Two-workspace isolation, external send/receive, production TLS/DNS, SPF/DKIM/DMARC, quotas, attachments, uncertain sends, and revocation timing pass with redacted evidence.
- [ ] Named Xynes support, abuse/delivery, monitoring, backup, restore, and escalation owners accept the operating model and support plan.
- [ ] A disposable mailbox export and restore are witnessed, with RTO/RPO, backup frequency/retention, and recovery authorization recorded.

## 8. Handoff

- **MAIL-03** may freeze provider-neutral contracts but must not turn the proposed credential or suspension models into approved provider claims.
- **MAIL-05/MAIL-07** should preserve the immutable provider binding, separate management/mailbox credentials, least-privilege scopes, immediate Xynes-side denial, durable provider reconciliation, and uncertain-send readback.
- **MAIL-14** owns the integrated end-to-end proof, including two-workspace journeys, revocation lag, external delivery, permanent failure, and uncertain sends against the selected candidate.
- **MAIL-15** owns recovery rehearsal and operational handoff, including queue/alert response, restore/export evidence, inbound continuity during application rollback, and cutover preparation.
- **MAIL-16** must verify production-host approval and re-prove every release-critical capability that was demonstrated only locally. It owns staged customer-controlled DNS cutover, support handoff, and rollback coordination; this note authorizes none of them.

## 9. Source register

All external sources below were retrieved through public pages on 2026-12-31. “Vendor-published” means the source supports only the stated claim, not Xynes acceptance or performance.

| ID | Source | Evidence class and use |
| --- | --- | --- |
| S1 | [Stalwart Enterprise Cloud](https://www.stalwart.email/cloud/) | Vendor-published product, operations, region, support, SLA, compliance, and pricing claims; launch gaps noted above. |
| S2 | [Stalwart app passwords](https://www.stalwart.email/docs/auth/authentication/app-password/) | Vendor documentation for one-time secrets, permissions, protocols, and administrator management. |
| S3 | [Stalwart OIDC directory](https://stalw.art/docs/auth/directories/oidc/) | Vendor documentation for provisioning, token validation, identity mapping, and revocation limitations. |
| S4 | [Stalwart Enterprise features](https://www.stalwart.email/docs/server/enterprise/) | Vendor documentation for multi-tenancy, metrics, licensing, and feature behavior after expiry. |
| S5 | [Stalwart pricing](https://www.stalwart.email/pricing/) | Public On-Premise price bands, minimum mailbox count, trial, support inclusion, and subscription behavior. |
| S6 | [Stalwart support plans](https://www.stalwart.email/support/) | Published contacts, coverage, response targets, and support limitations. |
| S7 | [Stalwart export](https://www.stalwart.email/docs/migration/import-export/export/) | Vendor documentation for per-account archive/export behavior. |
| S8 | [Stalwart backup and restore](https://www.stalwart.email/docs/management/backup/) | Vendor documentation for consistent backup, retention, export, and tested-restore requirements. |
| S9 | [Stalwart installation](https://www.stalwart.email/docs/install/) | Vendor deployment guidance, including mail-network and reverse-DNS prerequisites. |
| S10 | [Stalwart Enterprise License 3.0](https://www.stalwart.email/legal/license/) | Public license text, last updated 2026-12-08; requires owner/legal review before acceptance. |
| S11 | [OpenSRS Mail API overview](https://email.opensrs.guide/docs/overview) | Vendor documentation for OMA provisioning scope. |
| S12 | [OpenSRS OMA requests](https://email.opensrs.guide/docs/sending-requests) | Vendor documentation for API authentication and environments. |
| S13 | [OpenSRS client configuration](https://support.opensrs.com/support/solutions/articles/201000063077-email-client-configuration-guide) | Vendor documentation for mailbox-password IMAP and authenticated SMTP. |
| S14 | [OpenSRS login tokens](https://support.opensrs.com/support/solutions/articles/201000063536) | Vendor documentation including the SMTP AUTH exclusion. |
| S15 | [OpenSRS app-specific passwords](https://support.opensrs.com/support/solutions/articles/201000063463-setting-up-app-specific-passwords-in-webmail) | Vendor documentation for webmail creation/revocation, one-time display, and four-password limit. |
| S16 | [OpenSRS `get_user`](https://email.opensrs.guide/docs/get_user) | Vendor documentation for app-password metadata and account status; not evidence of programmatic secret creation. |
| S17 | [OpenSRS Hosted Email product](https://opensrs.com/email/) | Vendor-published Canadian hosting, uptime, and support claims. |
| S18 | [OpenSRS Email Services Agreement](https://opensrs.com/email-contract/) | Public agreement text for reseller support, acceptable-use, suspension, and liability context; not a signed Xynes contract. |
| S19 | [OpenSRS pricing](https://opensrs.com/email/pricing) | Public per-storage pricing and included-feature claims. |
| S20 | [OpenSRS email billing](https://support.opensrs.com/support/solutions/articles/201000063410-opensrs-email-service-billing) | Public price tiers, monthly billing, quota, and message-size information. |
| S21 | [OpenSRS deleted-mail restore](https://support.opensrs.com/support/solutions/articles/201000063480-restore-deleted-mail) | Vendor-documented conditional restore window and backup cadence. |
| S22 | [OpenSRS account restore](https://support.opensrs.com/support/solutions/articles/201000063470) | Vendor-documented conditional deleted-account restoration. |
| S23 | [OpenSRS Hosted Email setup](https://support.opensrs.com/support/solutions/articles/201000063301-setting-up-hosted-email-services) | Vendor-documented setup and new-mailbox outbound-limit behavior. |
