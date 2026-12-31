# Disposable Stalwart JMAP proof

This fixture implements **MAIL-01** without using customer data, public DNS, production infrastructure, or Internet recipients. It starts two independent Stalwart Community instances and a Mailpit SMTP sink on an **internal Docker network**. Each Stalwart instance routes non-local mail only to the sink. A pinned `socat` proxy is the only container on the separate host-access network; it publishes ephemeral loopback ports so the host-side proof can reach the isolated services. The Stalwart and Mailpit containers have no external network route.

## Requirements

- Docker with the Compose plugin.
- Python 3.11 or later; only the standard library is used.
- Network access for the initial image pulls. The provider containers themselves have no external network route.

The exact fixture images are pinned in `compose.yml`:

- `stalwartlabs/stalwart:v1.4.0`
- `axllent/mailpit:v1.35.1`
- `alpine/socat:1.8.1.3` (loopback host access only; no mail routing)

## Run

From this directory:

```bash
python3 prove.py
```

To write the redacted machine-readable result outside Git:

```bash
python3 prove.py --evidence ../../../../.tmp/stalwart-jmap-poc/evidence.json
```

The runner generates synthetic credentials in memory, prints only check names and safe outcomes, and runs `docker compose down --volumes --remove-orphans` in a `finally` block. It does not print message bodies, attachment contents, passwords, authorization headers, or raw provider logs.

For debugging only, `--keep` leaves the uniquely named Compose project running. Remove it afterward with the printed command. Do not use `--keep` for the normal proof or CI path.

Compile-check and exercise failure-path cleanup without starting Docker:

```bash
python3 -m py_compile prove.py test_prove.py
python3 -m unittest discover -s . -p 'test_*.py'
```

## Coverage

The proof exercises:

- JMAP bootstrap, domain and account provisioning, and provider account inspection.
- Two independent synthetic workspaces and two mailbox identities linked to the same synthetic Xynes user.
- A provider-issued app password narrowed to JMAP and send permissions, plus a denied provisioning attempt.
- Folder listing, inbound SMTP receipt, message/thread reads, search, draft save, attachment upload/download, submission, Sent readback, and reply threading.
- A dropped submission response followed by `EmailSubmission` readback and cancellation without retrying the send.
- Cross-instance credential denial, suspension of new and already authenticated access, inbound behavior while suspended, resume, and retained-message readback.

This is intentionally a **separate-instance fallback**. It does not prove shared-provider Enterprise tenant isolation, Xynes Auth OIDC integration, production DNS/authentication, Internet delivery to Gmail or Outlook, or managed-host recovery. Those limitations belong in `../stalwart-jmap-poc-notes.md` and the MAIL-02 handoff.
