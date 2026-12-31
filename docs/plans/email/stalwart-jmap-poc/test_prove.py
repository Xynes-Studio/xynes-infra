#!/usr/bin/env python3
"""Failure-path regression tests for the disposable MAIL-01 runner."""

import argparse
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import prove


class CleanupTests(unittest.TestCase):
    def run_proof(self, fixture, evidence=None):
        args = argparse.Namespace(evidence=evidence, keep=False)
        with patch.object(prove, "ComposeFixture", return_value=fixture):
            with contextlib.redirect_stdout(io.StringIO()):
                return prove.run(args)

    def test_partial_startup_still_attempts_cleanup(self):
        fixture = Mock()
        fixture.up.side_effect = prove.ProofError("partial startup")

        result = self.run_proof(fixture)

        self.assertEqual(result, 1)
        fixture.down.assert_called_once_with()

    def test_evidence_write_failure_does_not_skip_cleanup(self):
        fixture = Mock()
        fixture.port.side_effect = prove.ProofError("stop after startup")
        with tempfile.TemporaryDirectory() as directory:
            blocked_parent = Path(directory) / "not-a-directory"
            blocked_parent.write_text("synthetic", encoding="utf-8")

            result = self.run_proof(fixture, str(blocked_parent / "evidence.json"))

        self.assertEqual(result, 1)
        fixture.down.assert_called_once_with()

    def test_keep_prints_cleanup_command_with_required_placeholders(self):
        fixture = Mock()
        fixture.up.side_effect = prove.ProofError("partial startup")
        args = argparse.Namespace(evidence=None, keep=True)
        output = io.StringIO()
        with patch.object(prove, "ComposeFixture", return_value=fixture):
            with contextlib.redirect_stdout(output):
                result = prove.run(args)

        self.assertEqual(result, 1)
        fixture.down.assert_not_called()
        command = output.getvalue()
        self.assertIn("STALWART_RECOVERY_ADMIN_A='admin:{PLAIN}cleanup'", command)
        self.assertIn("STALWART_RECOVERY_ADMIN_B='admin:{PLAIN}cleanup'", command)
        self.assertIn("down --volumes --remove-orphans", command)

    def test_cleanup_failure_is_recorded_in_evidence(self):
        fixture = Mock()
        fixture.port.side_effect = prove.ProofError("stop after startup")
        fixture.down.side_effect = prove.ProofError("cleanup failed")
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "evidence.json"

            result = self.run_proof(fixture, str(output))
            document = json.loads(output.read_text(encoding="utf-8"))

        self.assertEqual(result, 1)
        self.assertTrue(document["failed"])
        cleanup = next(check for check in document["checks"] if check["name"] == "cleanup")
        self.assertEqual(cleanup["result"], "fail")


class DeliveryStatusTests(unittest.TestCase):
    def dsn(self, status="5.1.1", recipient="member@workspace-a.test", message_id="<suspended-probe@sink.test>"):
        return (
            "Content-Type: multipart/report; report-type=delivery-status\r\n"
            f"Final-Recipient: rfc822; {recipient}\r\n"
            f"Status: {status}\r\n"
            f"Message-ID: {message_id}\r\n"
        ).encode("utf-8")

    def test_permanent_correlated_dsn_returns_status(self):
        self.assertEqual(
            prove.permanent_dsn_status(self.dsn(), "member@workspace-a.test", "<suspended-probe@sink.test>"),
            "5.1.1",
        )

    def test_delay_notification_is_not_permanent(self):
        self.assertIsNone(
            prove.permanent_dsn_status(
                self.dsn(status="4.4.1"), "member@workspace-a.test", "<suspended-probe@sink.test>"
            )
        )

    def test_unrelated_message_id_is_rejected(self):
        self.assertIsNone(
            prove.permanent_dsn_status(
                self.dsn(message_id="<unrelated@sink.test>"),
                "member@workspace-a.test",
                "<suspended-probe@sink.test>",
            )
        )

    def test_unrelated_recipient_is_rejected(self):
        self.assertIsNone(
            prove.permanent_dsn_status(
                self.dsn(recipient="other@workspace-a.test"),
                "member@workspace-a.test",
                "<suspended-probe@sink.test>",
            )
        )


if __name__ == "__main__":
    unittest.main()
