#!/usr/bin/env python3
"""MAIL-01 disposable Stalwart/JMAP proof. Python standard library only."""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import secrets
import smtplib
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from email.message import EmailMessage
from http.client import HTTPConnection
from pathlib import Path
from typing import Any

CORE = "urn:ietf:params:jmap:core"
MAIL = "urn:ietf:params:jmap:mail"
SUBMISSION = "urn:ietf:params:jmap:submission"
STALWART = "urn:stalwart:jmap"
STALWART_IMAGE = "stalwartlabs/stalwart:v1.4.0"
MAILPIT_IMAGE = "axllent/mailpit:v1.35.1"
PROXY_IMAGE = "alpine/socat:1.8.1.3"
ATTACHMENT_OUTBOUND = b"MAIL-01 synthetic outbound attachment\n"
ATTACHMENT_INBOUND = b"MAIL-01 synthetic inbound attachment\n"


class ProofError(RuntimeError):
    """A safe, expected proof failure. Messages must never contain credentials."""


@dataclass
class HttpResult:
    status: int
    body: bytes
    headers: dict[str, str]

    def json(self) -> dict[str, Any]:
        try:
            value = json.loads(self.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProofError(f"HTTP {self.status} returned non-JSON content") from exc
        if not isinstance(value, dict):
            raise ProofError("JSON response was not an object")
        return value


def http_request(
    method: str,
    url: str,
    *,
    username: str | None = None,
    password: str | None = None,
    payload: dict[str, Any] | None = None,
    content: bytes | None = None,
    content_type: str = "application/json",
    timeout: float = 15,
) -> HttpResult:
    if username is not None and password is not None:
        parsed = urllib.parse.urlsplit(url)
        if parsed.scheme != "https" and parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ProofError("Refused to send credentials to a non-loopback plaintext endpoint")
    body = content
    if payload is not None:
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    request = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        request.add_header("Content-Type", content_type)
    if username is not None and password is not None:
        token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
        request.add_header("Authorization", f"Basic {token}")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return HttpResult(
                response.status,
                response.read(),
                {key.lower(): value for key, value in response.headers.items()},
            )
    except urllib.error.HTTPError as exc:
        body = exc.read()
        return HttpResult(exc.code, body, {key.lower(): value for key, value in exc.headers.items()})
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ProofError(f"HTTP transport failed for {method} {urllib.parse.urlsplit(url).path}") from exc


def wait_until(description: str, operation, timeout: float = 60, interval: float = 0.5):
    deadline = time.monotonic() + timeout
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            value = operation()
            if value is not None and value is not False:
                return value
        except Exception as exc:  # Retry only bounded startup/polling operations.
            last_error = exc
        time.sleep(interval)
    if isinstance(last_error, ProofError):
        raise ProofError(f"Timed out: {description}; {last_error}") from last_error
    raise ProofError(f"Timed out: {description}")


def localized_url(url: str, loopback_base: str) -> str:
    """Map a discovered URL to this fixture's published loopback endpoint.

    The disposable provider advertises its Docker hostname, which intentionally has no
    public DNS record. Production adapters must instead validate discovery origins and
    must not apply this fixture-only rewrite.
    """
    candidate = urllib.parse.urlsplit(urllib.parse.urljoin(loopback_base + "/", url))
    base = urllib.parse.urlsplit(loopback_base)
    return urllib.parse.urlunsplit((base.scheme, base.netloc, candidate.path, candidate.query, ""))


class JmapClient:
    def __init__(self, base: str, username: str, password: str, session: dict[str, Any]):
        self.base = base
        self.username = username
        self.password = password
        self.session = session
        self.api_url = localized_url(session.get("apiUrl", "/jmap/"), base)

    @classmethod
    def discover(cls, base: str, username: str, password: str) -> "JmapClient":
        result = http_request(
            "GET", base + "/.well-known/jmap", username=username, password=password
        )
        if result.status != 200:
            raise ProofError(f"JMAP discovery returned HTTP {result.status}")
        return cls(base, username, password, result.json())

    def call_raw(
        self,
        calls: list[list[Any]],
        *,
        using: list[str],
        account_id: str | None = None,
    ) -> HttpResult:
        prepared: list[list[Any]] = []
        for name, arguments, tag in calls:
            if account_id is not None:
                arguments = dict(arguments)
                arguments["accountId"] = account_id
            prepared.append([name, arguments, tag])
        return http_request(
            "POST",
            self.api_url,
            username=self.username,
            password=self.password,
            payload={"using": using, "methodCalls": prepared},
        )

    def call(
        self,
        calls: list[list[Any]],
        *,
        using: list[str],
        account_id: str | None = None,
    ) -> dict[str, dict[str, Any]]:
        result = self.call_raw(calls, using=using, account_id=account_id)
        if result.status != 200:
            raise ProofError(f"JMAP call returned HTTP {result.status}")
        responses = result.json().get("methodResponses")
        if not isinstance(responses, list):
            raise ProofError("JMAP response omitted methodResponses")
        output: dict[str, dict[str, Any]] = {}
        for item in responses:
            if not isinstance(item, list) or len(item) != 3:
                raise ProofError("Malformed JMAP method response")
            name, arguments, tag = item
            if name == "error":
                error_type = arguments.get("type", "unknown") if isinstance(arguments, dict) else "unknown"
                raise ProofError(f"JMAP method failed: {error_type}")
            if not isinstance(arguments, dict):
                raise ProofError("JMAP method arguments were not an object")
            output[tag] = arguments
        return output

    def one(
        self,
        name: str,
        arguments: dict[str, Any],
        *,
        using: list[str],
        account_id: str | None = None,
        tag: str = "c0",
    ) -> dict[str, Any]:
        return self.call([[name, arguments, tag]], using=using, account_id=account_id)[tag]

    @property
    def mail_account_id(self) -> str:
        account = self.session.get("primaryAccounts", {}).get(MAIL)
        if not isinstance(account, str) or not account:
            raise ProofError("JMAP session omitted its primary mail account")
        return account

    def download_url(self, blob_id: str, name: str, media_type: str) -> str:
        template = self.session.get("downloadUrl")
        if not isinstance(template, str):
            raise ProofError("JMAP session omitted downloadUrl")
        url = template.replace("{accountId}", urllib.parse.quote(self.mail_account_id, safe=""))
        url = url.replace("{blobId}", urllib.parse.quote(blob_id, safe=""))
        url = url.replace("{name}", urllib.parse.quote(name, safe=""))
        url = url.replace("{type}", urllib.parse.quote(media_type, safe=""))
        return localized_url(url, self.base)


class ManagementClient:
    def __init__(self, base: str, username: str, password: str):
        self.base = base
        self.username = username
        self.password = password
        self.api_url = base + "/jmap/"

    def raw(self, name: str, arguments: dict[str, Any], tag: str = "c0") -> HttpResult:
        return http_request(
            "POST",
            self.api_url,
            username=self.username,
            password=self.password,
            payload={"using": [CORE, STALWART], "methodCalls": [[name, arguments, tag]]},
        )

    def call(self, name: str, arguments: dict[str, Any], tag: str = "c0") -> dict[str, Any]:
        result = self.raw(name, arguments, tag)
        if result.status != 200:
            raise ProofError(f"Management call returned HTTP {result.status}")
        responses = result.json().get("methodResponses", [])
        if not responses:
            raise ProofError("Management response omitted its method result")
        response_name, response, _ = responses[0]
        if response_name == "error":
            error_type = response.get("type", "unknown") if isinstance(response, dict) else "unknown"
            raise ProofError(f"Management method failed: {error_type}")
        if not isinstance(response, dict):
            raise ProofError("Management method arguments were not an object")
        return response


class Evidence:
    def __init__(self, run_id: str):
        self.run_id = run_id
        self.checks: list[dict[str, Any]] = []
        self.environment: dict[str, Any] = {}

    def record(self, name: str, passed: bool, **details: Any) -> None:
        item = {"name": name, "result": "pass" if passed else "fail"}
        if details:
            item["details"] = details
        self.checks.append(item)
        print(f"{'PASS' if passed else 'FAIL'}  {name}")

    def require(self, condition: bool, name: str, **details: Any) -> None:
        self.record(name, condition, **details)
        if not condition:
            raise ProofError(name)

    @property
    def failed(self) -> bool:
        return any(item["result"] == "fail" for item in self.checks)

    def document(self, completed: bool) -> dict[str, Any]:
        return {
            "schema": "xynes.mail01.proof.v1",
            "runId": self.run_id,
            "completed": completed,
            "failed": self.failed,
            "environment": self.environment,
            "checks": self.checks,
            "dataClassification": "synthetic-redacted-no-credentials-or-message-content",
        }


class ComposeFixture:
    def __init__(self, directory: Path, project: str, admin_a: str, admin_b: str):
        self.directory = directory
        self.project = project
        self.env = os.environ.copy()
        self.env["STALWART_RECOVERY_ADMIN_A"] = f"admin:{{PLAIN}}{admin_a}"
        self.env["STALWART_RECOVERY_ADMIN_B"] = f"admin:{{PLAIN}}{admin_b}"

    def run(self, *arguments: str, capture: bool = True) -> subprocess.CompletedProcess[str]:
        command = [
            "docker",
            "compose",
            "--ansi",
            "never",
            "--project-name",
            self.project,
            "--file",
            str(self.directory / "compose.yml"),
            *arguments,
        ]
        result = subprocess.run(
            command,
            cwd=self.directory,
            env=self.env,
            text=True,
            capture_output=capture,
            timeout=180,
            check=False,
        )
        if result.returncode != 0:
            raise ProofError(f"Docker Compose command failed: {' '.join(arguments[:2])}")
        return result

    def up(self) -> None:
        self.run("up", "--detach")

    def down(self) -> None:
        self.run("down", "--volumes", "--remove-orphans")

    def port(self, service: str, container_port: int) -> int:
        result = self.run("port", service, str(container_port))
        value = result.stdout.strip().rsplit(":", 1)
        if len(value) != 2 or not value[1].isdigit():
            raise ProofError(f"Could not resolve published port for {service}/{container_port}")
        return int(value[1])

    def version(self, service: str) -> str | None:
        try:
            result = self.run("exec", "-T", service, "stalwart", "--version")
        except ProofError:
            return None
        match = re.search(r"\d+\.\d+\.\d+", result.stdout)
        return match.group(0) if match else None


def created(response: dict[str, Any], key: str) -> dict[str, Any]:
    entries = response.get("created")
    if isinstance(entries, dict) and key in entries and isinstance(entries[key], dict):
        return entries[key]
    error_type = "missing-created-result"
    not_created = response.get("notCreated")
    if isinstance(not_created, dict) and key in not_created:
        detail = not_created[key]
        if isinstance(detail, dict):
            error_type = str(detail.get("type", error_type))
    shape = {
        key: sorted(value) if isinstance(value, dict) else type(value).__name__
        for key, value in response.items()
        if key in {"created", "notCreated", "updated", "notUpdated", "destroyed", "notDestroyed"}
    }
    raise ProofError(f"Object creation failed: {error_type}; response shape: {shape}")


def query_ids(response: dict[str, Any]) -> list[str]:
    ids = response.get("ids")
    if not isinstance(ids, list):
        raise ProofError("JMAP query omitted ids")
    return [item for item in ids if isinstance(item, str)]


def bootstrap_workspace(
    fixture: ComposeFixture,
    service: str,
    http_port: int,
    domain: str,
    recovery_password: str,
) -> tuple[ManagementClient, str, str]:
    base = f"http://127.0.0.1:{http_port}"
    management = ManagementClient(base, "admin", recovery_password)

    def ready_bootstrap() -> bool:
        try:
            return management.raw("x:Bootstrap/get", {"ids": ["singleton"]}).status == 200
        except ProofError:
            return False

    wait_until(f"{service} bootstrap API", ready_bootstrap, timeout=90)
    management.call(
        "x:Bootstrap/set",
        {
            "update": {
                "singleton": {
                    "defaultHostname": f"mail.{domain}",
                    "defaultDomain": domain,
                    "requestTlsCertificate": False,
                    "generateDkimKeys": False,
                    "directory": {"@type": "Internal"},
                    "dnsServer": {"@type": "Manual"},
                }
            }
        },
    )
    # Stalwart deliberately remains in bootstrap mode until restarted after Bootstrap/set.
    fixture.run("restart", service)

    def configured_domain() -> str | None:
        try:
            response = management.call("x:Domain/query", {"filter": {"name": domain}})
            ids = query_ids(response)
            return ids[0] if len(ids) == 1 else None
        except ProofError:
            return None

    domain_id = wait_until(f"{service} configured domain", configured_domain, timeout=90)
    wait_until(
        f"{service} readiness",
        lambda: http_request("GET", base + "/healthz/ready").status == 200,
        timeout=60,
    )
    return management, domain_id, base


def reload_settings(management: ManagementClient, negative_cache: bool = False) -> None:
    action = "InvalidateNegativeCaches" if negative_cache else "ReloadSettings"
    management.call("x:Action/set", {"create": {"action": {"@type": action}}})


def configure_sink(management: ManagementClient) -> None:
    management.call(
        "x:MtaRoute/set",
        {
            "create": {
                "smarthost": {
                    "@type": "Relay",
                    "name": "smarthost",
                    "host": "smtp-sink",
                    "port": 1025,
                    "protocol": "smtp",
                    "implicitTls": False,
                    "allowInvalidCerts": False,
                }
            }
        },
    )
    management.call(
        "x:MtaOutboundStrategy/set",
        {
            "update": {
                "singleton": {
                    "route": {
                        "match": {
                            "0": {"if": "is_local_domain(rcpt_domain)", "then": "'local'"}
                        },
                        "else": "'smarthost'",
                    }
                }
            }
        },
    )
    reload_settings(management)


def provision_user(
    management: ManagementClient,
    domain_id: str,
    local_part: str,
    password: str,
) -> str:
    response = management.call(
        "x:Account/set",
        {
            "create": {
                "member": {
                    "@type": "User",
                    "name": local_part,
                    "domainId": domain_id,
                    "description": "Synthetic Xynes User 001",
                    "credentials": {"0": {"@type": "Password", "secret": password}},
                    "aliases": {},
                    "memberGroupIds": {},
                    "roles": {"@type": "User"},
                    "permissions": {"@type": "Inherit"},
                    "quotas": {},
                    "encryptionAtRest": {"@type": "Disabled"},
                }
            }
        },
    )
    account = created(response, "member")
    account_id = account.get("id")
    if not isinstance(account_id, str) or not account_id:
        raise ProofError("Provisioned account omitted its provider id")
    reload_settings(management, negative_cache=True)
    return account_id


def permission_keys(value: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            if child is True:
                found.add(key)
            found.update(permission_keys(child))
    elif isinstance(value, list):
        for child in value:
            found.update(permission_keys(child))
    return found


def create_scoped_app_password(management: ManagementClient, account_id: str) -> tuple[str, list[str]]:
    roles_response = management.call("x:Role/query", {"filter": {}})
    role_ids = query_ids(roles_response)
    if not role_ids:
        raise ProofError("No provider roles found")
    roles = management.call("x:Role/get", {"ids": role_ids})
    available: set[str] = set()
    for role in roles.get("list", []):
        if isinstance(role, dict) and role.get("description") == "User":
            available.update(permission_keys(role.get("enabledPermissions")))
    selected = sorted(
        permission
        for permission in available
        if permission in {"authenticate", "emailSend"} or permission.startswith("jmap")
    )
    if not {"authenticate", "emailSend", "jmapMailboxGet", "jmapEmailGet"}.issubset(selected):
        raise ProofError("Could not derive required JMAP app-password permissions")
    response = management.call(
        "x:AppPassword/set",
        {
            "accountId": account_id,
            "create": {
                "credential": {
                    "description": "MAIL-01 scoped JMAP proof",
                    "permissions": {
                        "@type": "Replace",
                        "permissions": {permission: True for permission in selected},
                    },
                    "allowedIps": {},
                }
            },
        },
    )
    credential = created(response, "credential")
    secret = credential.get("secret")
    if not isinstance(secret, str) or not secret:
        raise ProofError("Provider did not return the one-time app password")
    return secret, selected


def folder_ids(client: JmapClient) -> dict[str, str]:
    response = client.one(
        "Mailbox/get",
        {"ids": None, "properties": ["id", "name", "role"]},
        using=[CORE, MAIL],
        account_id=client.mail_account_id,
    )
    output: dict[str, str] = {}
    for mailbox in response.get("list", []):
        if isinstance(mailbox, dict) and isinstance(mailbox.get("role"), str):
            output[mailbox["role"]] = mailbox["id"]
    if not {"inbox", "drafts", "sent"}.issubset(output):
        raise ProofError("Required Inbox, Drafts, and Sent folders were not discovered")
    return output


def upload_attachment(client: JmapClient) -> str:
    template = client.session.get("uploadUrl")
    if not isinstance(template, str):
        raise ProofError("JMAP session omitted uploadUrl")
    url = template.replace("{accountId}", urllib.parse.quote(client.mail_account_id, safe=""))
    url = localized_url(url, client.base)
    result = http_request(
        "POST",
        url,
        username=client.username,
        password=client.password,
        content=ATTACHMENT_OUTBOUND,
        content_type="application/octet-stream",
    )
    if result.status not in {200, 201}:
        raise ProofError(f"Attachment upload returned HTTP {result.status}")
    blob_id = result.json().get("blobId")
    if not isinstance(blob_id, str) or not blob_id:
        raise ProofError("Attachment upload omitted blobId")
    return blob_id


def identity_id(client: JmapClient, email: str) -> str:
    details = client.one(
        "Identity/get",
        {"ids": None, "properties": ["id", "email"]},
        using=[CORE, SUBMISSION],
        account_id=client.mail_account_id,
    )
    for identity in details.get("list", []):
        if isinstance(identity, dict) and identity.get("email") == email:
            return identity["id"]
    raise ProofError("Provider identity did not match the mailbox address")


def create_draft(
    client: JmapClient,
    folders: dict[str, str],
    sender: str,
    recipient: str,
    subject: str,
    *,
    attachment: bool = False,
    in_reply_to: list[str] | None = None,
    references: list[str] | None = None,
) -> str:
    draft: dict[str, Any] = {
        "mailboxIds": {folders["drafts"]: True},
        "keywords": {"$draft": True},
        "from": [{"email": sender, "name": "Synthetic MAIL-01 Sender"}],
        "to": [{"email": recipient}],
        "subject": subject,
        "textBody": [{"partId": "text", "type": "text/plain"}],
        "bodyValues": {"text": {"value": "Synthetic MAIL-01 message body."}},
    }
    if attachment:
        draft["attachments"] = [
            {
                "blobId": upload_attachment(client),
                "type": "text/plain",
                "name": "proof-outbound.txt",
                "disposition": "attachment",
            }
        ]
    if in_reply_to:
        draft["inReplyTo"] = in_reply_to
    if references:
        draft["references"] = references
    response = client.one(
        "Email/set",
        {"create": {"draft": draft}},
        using=[CORE, MAIL],
        account_id=client.mail_account_id,
    )
    email_id = created(response, "draft").get("id")
    if not isinstance(email_id, str):
        raise ProofError("Draft creation omitted email id")
    return email_id


def submit_draft(
    client: JmapClient,
    folders: dict[str, str],
    draft_id: str,
    sender: str,
) -> dict[str, Any]:
    response = client.one(
        "EmailSubmission/set",
        {
            "create": {"submission": {"emailId": draft_id, "identityId": identity_id(client, sender)}},
            "onSuccessUpdateEmail": {
                "#submission": {
                    "mailboxIds": {folders["sent"]: True},
                    "keywords/$draft": None,
                }
            },
        },
        using=[CORE, MAIL, SUBMISSION],
        account_id=client.mail_account_id,
    )
    created_submission = response.get("created", {}).get("submission")
    if isinstance(created_submission, dict):
        return created_submission
    # Stalwart can omit the completed submission object and return only the
    # onSuccessUpdateEmail result. That still confirms this draft was submitted.
    if draft_id in response.get("updated", {}):
        return {"id": None, "emailUpdated": True}
    raise ProofError("Submission response confirmed neither creation nor draft update")


def email_details(client: JmapClient, email_id: str) -> dict[str, Any]:
    response = client.one(
        "Email/get",
        {
            "ids": [email_id],
            "properties": [
                "id",
                "threadId",
                "subject",
                "mailboxIds",
                "keywords",
                "messageId",
                "inReplyTo",
                "references",
                "attachments",
            ],
        },
        using=[CORE, MAIL],
        account_id=client.mail_account_id,
    )
    emails = response.get("list", [])
    if len(emails) != 1 or not isinstance(emails[0], dict):
        raise ProofError("Email/get did not return the requested message")
    return emails[0]


def query_email_ids(
    client: JmapClient,
    *,
    text: str | None = None,
    mailbox_id: str | None = None,
) -> list[str]:
    filter_value: dict[str, Any] = {}
    if text is not None:
        filter_value["text"] = text
    if mailbox_id is not None:
        filter_value["inMailbox"] = mailbox_id
    response = client.one(
        "Email/query",
        {
            "filter": filter_value,
            "sort": [{"property": "receivedAt", "isAscending": False}],
            "limit": 20,
        },
        using=[CORE, MAIL],
        account_id=client.mail_account_id,
    )
    return query_ids(response)


def smtp_message(sender: str, recipient: str, subject: str, message_id: str, attachment: bool) -> EmailMessage:
    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = subject
    message["Message-ID"] = message_id
    message.set_content("Synthetic MAIL-01 message body.")
    if attachment:
        message.add_attachment(
            ATTACHMENT_INBOUND,
            maintype="text",
            subtype="plain",
            filename="proof-inbound.txt",
        )
    return message


def inject_smtp(
    port: int,
    sender: str,
    recipient: str,
    subject: str,
    message_id: str,
    *,
    attachment: bool = False,
) -> None:
    message = smtp_message(sender, recipient, subject, message_id, attachment)
    with smtplib.SMTP("127.0.0.1", port, timeout=15) as smtp:
        smtp.ehlo("mail01-probe.test")
        smtp.sendmail(sender, [recipient], message.as_string())


def sink_messages(api_port: int) -> list[dict[str, Any]]:
    result = http_request("GET", f"http://127.0.0.1:{api_port}/api/v1/messages?limit=100")
    if result.status != 200:
        raise ProofError(f"SMTP sink API returned HTTP {result.status}")
    messages = result.json().get("messages", [])
    return [message for message in messages if isinstance(message, dict)]


def sink_message_raw(api_port: int, message_id: str) -> bytes:
    result = http_request(
        "GET",
        f"http://127.0.0.1:{api_port}/api/v1/message/{urllib.parse.quote(message_id, safe='')}/raw",
    )
    if result.status != 200:
        raise ProofError(f"SMTP sink message returned HTTP {result.status}")
    return result.body


def permanent_dsn_status(raw: bytes, recipient: str, original_message_id: str) -> str | None:
    """Match a permanent DSN only when it identifies this recipient and probe."""
    if original_message_id.encode("ascii") not in raw or recipient.encode("utf-8").lower() not in raw.lower():
        return None
    match = re.search(rb"(?im)^Status:[ \t]*(5\.\d{1,3}\.\d{1,3})[ \t]*\r?$", raw)
    return match.group(1).decode("ascii") if match else None


def wait_for_sink(api_port: int, subject: str) -> dict[str, Any]:
    def find() -> dict[str, Any] | None:
        for message in sink_messages(api_port):
            if message.get("Subject") == subject:
                return message
        return None

    return wait_until("SMTP sink message", find, timeout=45)


def verify_attachment(client: JmapClient, email_id: str, filename: str, expected: bytes) -> int:
    details = email_details(client, email_id)
    attachments = details.get("attachments", [])
    for attachment in attachments:
        if isinstance(attachment, dict) and attachment.get("name") == filename:
            blob_id = attachment.get("blobId")
            media_type = attachment.get("type", "application/octet-stream")
            if not isinstance(blob_id, str):
                break
            result = http_request(
                "GET",
                client.download_url(blob_id, filename, media_type),
                username=client.username,
                password=client.password,
            )
            if result.status != 200:
                raise ProofError(f"Attachment download returned HTTP {result.status}")
            if result.body != expected:
                raise ProofError("Attachment bytes did not round-trip")
            return len(result.body)
    raise ProofError(f"Attachment not found: {filename}")


def dropped_submission(
    client: JmapClient,
    folders: dict[str, str],
    sender: str,
    subject: str,
) -> tuple[str, int, str]:
    draft_id = create_draft(client, folders, sender, "capture@sink.test", subject)
    arguments = {
        "accountId": client.mail_account_id,
        "create": {
            "uncertain": {
                "emailId": draft_id,
                "identityId": identity_id(client, sender),
                "envelope": {
                    "mailFrom": {"email": sender, "parameters": {"HOLDFOR": "600"}},
                    "rcptTo": [{"email": "capture@sink.test"}],
                },
            }
        },
    }
    body = json.dumps(
        {
            "using": [CORE, MAIL, SUBMISSION],
            "methodCalls": [["EmailSubmission/set", arguments, "uncertain"]],
        },
        separators=(",", ":"),
    ).encode("utf-8")
    parsed = urllib.parse.urlsplit(client.api_url)
    connection = HTTPConnection(parsed.hostname, parsed.port, timeout=15)
    path = parsed.path + (("?" + parsed.query) if parsed.query else "")
    token = base64.b64encode(f"{client.username}:{client.password}".encode("utf-8")).decode("ascii")
    connection.putrequest("POST", path)
    connection.putheader("Host", parsed.netloc)
    connection.putheader("Authorization", f"Basic {token}")
    connection.putheader("Content-Type", "application/json")
    connection.putheader("Content-Length", str(len(body)))
    connection.endheaders(body)
    time.sleep(0.5)
    connection.close()  # The client never observes whether the provider accepted the submission.

    def reconcile() -> list[str] | None:
        response = client.one(
            "EmailSubmission/query",
            {"filter": {}, "limit": 50},
            using=[CORE, SUBMISSION],
            account_id=client.mail_account_id,
        )
        ids = query_ids(response)
        if not ids:
            return None
        details = client.one(
            "EmailSubmission/get",
            {"ids": ids, "properties": ["id", "emailId"]},
            using=[CORE, SUBMISSION],
            account_id=client.mail_account_id,
        )
        matching = [
            item["id"]
            for item in details.get("list", [])
            if isinstance(item, dict) and item.get("emailId") == draft_id
        ]
        return matching or None

    ids = wait_until("EmailSubmission readback", reconcile, timeout=30)
    if len(ids) != 1:
        raise ProofError("Submission readback did not identify exactly one operation")
    submission = client.one(
        "EmailSubmission/get",
        {"ids": ids, "properties": ["id", "emailId", "deliveryStatus", "undoStatus"]},
        using=[CORE, SUBMISSION],
        account_id=client.mail_account_id,
    )
    records = submission.get("list", [])
    if len(records) != 1:
        raise ProofError("Submission/get did not return one record")
    record = records[0]
    observed_state = str(record.get("undoStatus", "missing"))
    update = client.one(
        "EmailSubmission/set",
        {"update": {ids[0]: {"undoStatus": "canceled"}}},
        using=[CORE, SUBMISSION],
        account_id=client.mail_account_id,
    )
    updated = update.get("updated", {})
    if ids[0] not in updated:
        raise ProofError("Delayed submission could not be canceled")
    return ids[0], len(ids), observed_state


def smtp_submission(port: int, username: str, password: str, recipient: str) -> smtplib.SMTP_SSL:
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    smtp = smtplib.SMTP_SSL("127.0.0.1", port, timeout=15, context=context)
    smtp.login(username, password)
    smtp.mail(username)
    smtp.rcpt(recipient)
    return smtp


def image_digests(image: str) -> list[str]:
    result = subprocess.run(
        ["docker", "image", "inspect", image, "--format", "{{json .RepoDigests}}"],
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
    if result.returncode != 0:
        return []
    try:
        values = json.loads(result.stdout)
    except json.JSONDecodeError:
        return []
    return [value for value in values if isinstance(value, str)]


def manual_cleanup_command(directory: Path, project: str) -> str:
    return (
        "STALWART_RECOVERY_ADMIN_A='admin:{PLAIN}cleanup' "
        "STALWART_RECOVERY_ADMIN_B='admin:{PLAIN}cleanup' "
        f"docker compose --project-name {project} --file {directory / 'compose.yml'} "
        "down --volumes --remove-orphans"
    )


def run(args: argparse.Namespace) -> int:
    directory = Path(__file__).resolve().parent
    run_id = f"mail01-{uuid.uuid4().hex[:12]}"
    project = f"xynes-{run_id}"
    recovery_a = secrets.token_urlsafe(24)
    recovery_b = secrets.token_urlsafe(24)
    password_a = secrets.token_urlsafe(24)
    password_b = secrets.token_urlsafe(24)
    evidence = Evidence(run_id)
    fixture = ComposeFixture(directory, project, recovery_a, recovery_b)
    cleanup_command = manual_cleanup_command(directory, project)
    started = False
    completed = False
    token = f"MAIL-01 {run_id}"

    try:
        # A partial startup still owns disposable resources and requires cleanup.
        started = True
        fixture.up()
        ports = {
            "a_http": fixture.port("host-proxy", 18080),
            "a_smtp": fixture.port("host-proxy", 18025),
            "a_submission": fixture.port("host-proxy", 18465),
            "b_http": fixture.port("host-proxy", 28080),
            "b_smtp": fixture.port("host-proxy", 28025),
            "b_submission": fixture.port("host-proxy", 28465),
            "sink_api": fixture.port("host-proxy", 38025),
        }
        evidence.environment.update(
            {
                "stalwartImage": STALWART_IMAGE,
                "stalwartImageDigests": image_digests(STALWART_IMAGE),
                "mailpitImage": MAILPIT_IMAGE,
                "mailpitImageDigests": image_digests(MAILPIT_IMAGE),
                "proxyImage": PROXY_IMAGE,
                "proxyImageDigests": image_digests(PROXY_IMAGE),
                "networkEgress": "Stalwart and Mailpit are internal-only; a loopback-only socat proxy bridges host access; all non-local recipients route to smtp-sink:1025",
                "tenantModel": "two independent Stalwart Community instances; Enterprise tenants not evaluated",
                "credentialModel": "provider-issued app password with Replace permissions",
                "identityMapping": "workspaceId + synthetic memberId + providerDeploymentId + providerAccountId; email is not a global key",
            }
        )
        version = fixture.version("stalwart-a")
        if version:
            evidence.environment["stalwartBinaryVersion"] = version

        management_a, domain_a, base_a = bootstrap_workspace(
            fixture, "stalwart-a", ports["a_http"], "workspace-a.test", recovery_a
        )
        management_b, domain_b, base_b = bootstrap_workspace(
            fixture, "stalwart-b", ports["b_http"], "workspace-b.test", recovery_b
        )
        configure_sink(management_a)
        configure_sink(management_b)
        evidence.require(True, "management bootstrap and SMTP sink routing")

        account_a = provision_user(management_a, domain_a, "member", password_a)
        account_b = provision_user(management_b, domain_b, "member", password_b)
        evidence.require(
            bool(account_a and account_b),
            "provision and inspect two mailbox identities",
            identityLinking="same synthetic Xynes member, separate workspace/provider deployments",
        )
        email_a = "member@workspace-a.test"
        email_b = "member@workspace-b.test"
        app_a, scope_a = create_scoped_app_password(management_a, account_a)
        app_b, _ = create_scoped_app_password(management_b, account_b)
        evidence.environment["appPasswordPermissionCount"] = len(scope_a)
        evidence.environment["appPasswordHasManagementPermissions"] = any(
            permission.startswith("sys") or permission == "impersonate" for permission in scope_a
        )
        client_a = JmapClient.discover(base_a, email_a, app_a)
        client_b = JmapClient.discover(base_b, email_b, app_b)
        evidence.require(
            bool(client_a.mail_account_id and client_b.mail_account_id),
            "provider-issued scoped credentials authenticate both mailboxes",
        )
        evidence.environment["jmapCoreCapabilities"] = client_a.session.get("capabilities", {}).get(CORE, {})
        evidence.environment["jmapMailCapabilities"] = client_a.session.get("accounts", {}).get(
            client_a.mail_account_id, {}
        ).get("accountCapabilities", {}).get(MAIL, {})
        evidence.environment["attachmentTransport"] = {
            "upload": "HTTP binary body to discovered uploadUrl; JSON blobId response",
            "download": "HTTP GET to discovered downloadUrl with accountId/blobId/name/type",
            "providerIdsExposedToProofOnly": True,
        }

        denied = client_a.call_raw(
            [[
                "x:Account/set",
                {
                    "create": {
                        "forbidden": {
                            "@type": "User",
                            "name": "forbidden",
                            "domainId": domain_a,
                            "credentials": {},
                            "roles": {"@type": "User"},
                        }
                    }
                },
                "denied",
            ]],
            using=[CORE, STALWART],
        )
        denied_ok = denied.status in {401, 403}
        if denied.status == 200:
            payload = denied.json()
            rendered = json.dumps(payload)
            denied_ok = "forbidden" in rendered or "notCreated" in rendered
        remaining = management_a.call("x:Account/query", {"filter": {"name": "forbidden"}})
        evidence.require(denied_ok and not query_ids(remaining), "mailbox credential cannot provision accounts")

        folders_a = folder_ids(client_a)
        folders_b = folder_ids(client_b)
        evidence.require(True, "list standard mailbox folders")

        inbound_subject = f"Inbound {token}"
        inbound_message_id = f"<{run_id}@sink.test>"
        inject_smtp(
            ports["a_smtp"], "external@sink.test", email_a, inbound_subject, inbound_message_id, attachment=True
        )

        def inbound_found() -> str | None:
            ids = query_email_ids(client_a, text=run_id)
            return ids[0] if ids else None

        inbound_id = wait_until("inbound local SMTP delivery", inbound_found, timeout=60)
        inbound = email_details(client_a, inbound_id)
        evidence.require(inbound.get("subject") == inbound_subject, "receive and read inbound message")
        evidence.require(
            inbound_id in query_email_ids(client_a, text="Synthetic MAIL-01"),
            "provider full-text search returns authorized message",
        )
        thread_id = inbound.get("threadId")
        if not isinstance(thread_id, str):
            raise ProofError("Inbound message omitted threadId")
        thread = client_a.one(
            "Thread/get",
            {"ids": [thread_id], "properties": ["id", "emailIds"]},
            using=[CORE, MAIL],
            account_id=client_a.mail_account_id,
        )
        evidence.require(inbound_id in thread.get("list", [{}])[0].get("emailIds", []), "read message thread")
        inbound_attachment_size = verify_attachment(
            client_a, inbound_id, "proof-inbound.txt", ATTACHMENT_INBOUND
        )
        evidence.require(True, "download inbound attachment byte-for-byte", bytes=inbound_attachment_size)

        outbound_subject = f"Outbound {token}"
        draft_id = create_draft(
            client_a,
            folders_a,
            email_a,
            "capture@sink.test",
            outbound_subject,
            attachment=True,
        )
        if email_details(client_a, draft_id).get("subject") != outbound_subject:
            raise ProofError("Saved draft did not read back")
        evidence.require(True, "save and inspect draft with attachment")
        submission = submit_draft(client_a, folders_a, draft_id, email_a)
        if not submission.get("id") and not submission.get("emailUpdated"):
            raise ProofError("Submission response omitted both id and draft update")
        wait_for_sink(ports["sink_api"], outbound_subject)
        evidence.require(True, "submit non-local mail to isolated SMTP sink")

        def sent_found() -> str | None:
            ids = query_email_ids(client_a, text=outbound_subject, mailbox_id=folders_a["sent"])
            return ids[0] if ids else None

        sent_id = wait_until("Sent mailbox readback", sent_found, timeout=30)
        evidence.require(True, "inspect submitted message in Sent")
        outbound_attachment_size = verify_attachment(
            client_a, sent_id, "proof-outbound.txt", ATTACHMENT_OUTBOUND
        )
        evidence.require(True, "download Sent attachment byte-for-byte", bytes=outbound_attachment_size)

        reply_subject = f"Re: {inbound_subject}"
        reply_draft = create_draft(
            client_a,
            folders_a,
            email_a,
            "external@sink.test",
            reply_subject,
            in_reply_to=[inbound_message_id],
            references=[inbound_message_id],
        )
        submit_draft(client_a, folders_a, reply_draft, email_a)
        wait_for_sink(ports["sink_api"], reply_subject)

        def reply_sent() -> str | None:
            ids = query_email_ids(client_a, text=reply_subject, mailbox_id=folders_a["sent"])
            return ids[0] if ids else None

        reply_id = wait_until("reply Sent readback", reply_sent, timeout=30)
        reply_thread_id = email_details(client_a, reply_id).get("threadId")
        evidence.require(reply_thread_id == thread_id, "reply remains in original thread")

        _, submission_count, observed_state = dropped_submission(
            client_a, folders_a, email_a, f"Uncertain {token}"
        )
        evidence.require(
            submission_count == 1,
            "reconcile dropped submission response without retry",
            observedOperations=submission_count,
            providerStateBeforeCancel=observed_state,
            duplicateSubmissionRetry=False,
        )

        cross_a = http_request(
            "GET", base_a + "/.well-known/jmap", username=email_b, password=app_b
        )
        cross_b = http_request(
            "GET", base_b + "/.well-known/jmap", username=email_a, password=app_a
        )
        evidence.require(
            cross_a.status in {401, 403} and cross_b.status in {401, 403},
            "workspace credentials are denied across provider instances",
            workspaceAStatus=cross_a.status,
            workspaceBStatus=cross_b.status,
        )
        evidence.require(bool(folders_b), "same synthetic Xynes user independently accesses second workspace")
        evidence.environment["sharedProviderTenantIsolationProven"] = False

        existing_smtp = smtp_submission(ports["a_submission"], email_a, app_a, "capture@sink.test")
        suspend_started = time.monotonic()
        management_a.call(
            "x:Account/set",
            {
                "update": {
                    account_a: {
                        "permissions": {
                            "@type": "Merge",
                            "enabledPermissions": {},
                            "disabledPermissions": {
                                "authenticate": True,
                                "emailReceive": True,
                                "emailSend": True,
                            },
                        }
                    }
                }
            },
        )
        post_suspend = client_a.call_raw(
            [["Mailbox/get", {"ids": None}, "after-suspend"]],
            using=[CORE, MAIL],
            account_id=client_a.mail_account_id,
        )
        revocation_ms = round((time.monotonic() - suspend_started) * 1000)
        evidence.require(
            post_suspend.status in {401, 403},
            "existing JMAP credential denied after suspension",
            elapsedMilliseconds=revocation_ms,
            httpStatus=post_suspend.status,
        )

        new_login_denied = False
        try:
            smtp_submission(ports["a_submission"], email_a, app_a, "capture@sink.test")
        except (smtplib.SMTPException, OSError):
            new_login_denied = True
        evidence.require(new_login_denied, "new SMTP login denied after suspension")

        existing_session_denied = False
        try:
            existing_smtp.data("Subject: suspended attempt\r\n\r\nSynthetic body.\r\n")
        except (smtplib.SMTPException, OSError):
            existing_session_denied = True
        finally:
            try:
                existing_smtp.quit()
            except (smtplib.SMTPException, OSError):
                pass
        evidence.require(existing_session_denied, "already authenticated SMTP session denied after suspension")

        # Recipient lookups can be negatively/positively cached independently of auth.
        reload_settings(management_a, negative_cache=True)
        suspended_subject = f"Suspended {token}"
        suspended_message_id = f"<suspended-{run_id}@sink.test>"
        baseline_sink_ids = {
            message["ID"] for message in sink_messages(ports["sink_api"]) if isinstance(message.get("ID"), str)
        }
        suspended_inbound_code: int | None = None
        try:
            inject_smtp(
                ports["a_smtp"],
                "external@sink.test",
                email_a,
                suspended_subject,
                suspended_message_id,
            )
        except smtplib.SMTPRecipientsRefused as exc:
            recipients = exc.recipients
            if recipients:
                code = next(iter(recipients.values()))[0]
                suspended_inbound_code = int(code)
        immediate_rejection = suspended_inbound_code is not None and 500 <= suspended_inbound_code < 600
        dsn_status: str | None = None
        if not immediate_rejection:
            def delivery_failure_notification() -> str | None:
                for message in sink_messages(ports["sink_api"]):
                    sink_id = message.get("ID")
                    if not isinstance(sink_id, str) or sink_id in baseline_sink_ids:
                        continue
                    raw = sink_message_raw(ports["sink_api"], sink_id)
                    status = permanent_dsn_status(raw, email_a, suspended_message_id)
                    if status:
                        return status
                return None

            dsn_status = wait_until("permanent delivery failure notification", delivery_failure_notification, timeout=45)
        evidence.require(
            immediate_rejection or dsn_status is not None,
            "suspended mailbox rejects inbound delivery permanently",
            smtpStatus=suspended_inbound_code,
            rejectionStage="SMTP RCPT" if immediate_rejection else "post-queue delivery with DSN",
            immediateRcptRejection=immediate_rejection,
            dsnStatus=dsn_status,
            dsnCorrelated=dsn_status is not None,
        )

        management_a.call(
            "x:Account/set",
            {"update": {account_a: {"permissions": {"@type": "Inherit"}}}},
        )
        reload_settings(management_a, negative_cache=True)

        def resumed_client() -> JmapClient | None:
            try:
                return JmapClient.discover(base_a, email_a, app_a)
            except ProofError:
                return None

        resumed = wait_until("resume app-password access", resumed_client, timeout=30)
        retained = email_details(resumed, inbound_id)
        evidence.require(retained.get("id") == inbound_id, "resume restores access and retains mailbox data")
        evidence.require(
            not query_email_ids(resumed, text=suspended_subject),
            "message rejected during suspension remains absent after resume",
        )
        completed = True
    except ProofError as exc:
        evidence.record("runner aborted", False, reason=str(exc))
    except Exception as exc:  # Do not serialize unknown exception text; it could contain sensitive data.
        evidence.record("runner aborted", False, reason=f"unexpected {type(exc).__name__}")
    finally:
        if started and not args.keep:
            try:
                fixture.down()
                print("Disposable Compose project and volumes removed.")
            except ProofError:
                evidence.record("cleanup", False)
                print(f"FAIL  cleanup required: {cleanup_command}")
        elif started:
            print(f"Fixture retained for debugging. Remove with: {cleanup_command}")
        # Evidence failures must not skip teardown, and cleanup failures belong in the JSON.
        if args.evidence:
            try:
                output = Path(args.evidence).resolve()
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_text(json.dumps(evidence.document(completed), indent=2) + "\n", encoding="utf-8")
                print(f"Redacted evidence: {output}")
            except OSError as exc:
                evidence.record("evidence output", False, reason=f"write failed ({type(exc).__name__})")
    return 1 if evidence.failed or not completed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", help="optional path for redacted JSON evidence")
    parser.add_argument("--keep", action="store_true", help="retain the fixture for debugging")
    args = parser.parse_args()
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
