#!/usr/bin/env python3
"""Tests for reading bounce reports and skipping addresses that bounced."""

from __future__ import annotations

import imaplib
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import bounce_check
import test_parents


def dsn(recipient: str, message_id: str, status: str = "5.1.1", action: str = "failed",
        diagnostic: str = "smtp; 550-5.1.1 The email account that you tried to reach does not exist.") -> bytes:
    """A bounce report shaped like the ones Gmail sends."""
    return f"""From: Mail Delivery Subsystem <mailer-daemon@googlemail.com>
To: coach@gmail.com
Subject: Delivery Status Notification (Failure)
MIME-Version: 1.0
Content-Type: multipart/report; report-type=delivery-status; boundary="b1"

--b1
Content-Type: text/plain; charset="UTF-8"

Address not found. Your message wasn't delivered to {recipient}.

--b1
Content-Type: message/delivery-status

Reporting-MTA: dns; googlemail.com

Final-Recipient: rfc822; {recipient}
Action: {action}
Status: {status}
Diagnostic-Code: {diagnostic}

--b1
Content-Type: message/rfc822

From: coach@gmail.com
To: {recipient}
Subject: My team: message from Coach Casey
Message-ID: {message_id}

Game at 9
--b1--
""".replace("\n", "\r\n").encode()


class FakeImap:
    """Just enough IMAP for fetch_bounces. Fails the test if the mailbox is
    opened for writing or a fetch would mark a message read."""

    def __init__(self, reports: dict[int, bytes], validity: str = "7", login_error: str = "") -> None:
        self.reports = reports
        self.validity = validity
        self.login_error = login_error
        self.searches: list[tuple] = []
        self.logged_out = False

    def login(self, user, password):
        if self.login_error:
            raise imaplib.IMAP4.error(self.login_error)
        return "OK", [b""]

    def select(self, mailbox, readonly=False):
        assert readonly, "the mailbox must be opened read-only"
        return "OK", [str(len(self.reports)).encode()]

    def response(self, code):
        return code, [self.validity.encode()]

    def uid(self, command, *args):
        if command == "SEARCH":
            self.searches.append(args)
            start = 0
            if args[0] == "UID":
                start = int(args[1].split(":")[0]) - 1
            return "OK", [" ".join(str(u) for u in sorted(self.reports) if u > start).encode()]
        if command == "FETCH":
            assert args[1] == "(BODY.PEEK[])", "fetching must leave messages unread"
            uid = int(args[0])
            return "OK", [(f"{uid} (UID {uid} BODY[] {{1}}".encode(), self.reports[uid]), b")"]
        raise AssertionError(command)

    def logout(self):
        self.logged_out = True


class BounceNotifier(test_parents.FakeNotifier):
    smtp_host = "smtp.gmail.com"
    smtp_user = "coach@gmail.com"
    smtp_password = "app-password"
    smtp_from = "coach@gmail.com"

    def __init__(self) -> None:
        super().__init__()
        self.ids: dict[str, str] = {}

    def send_email(self, to, subject, body, html_body="", images=(), cc=(), bcc=(), message_id="", reply_to=""):
        super().send_email(to, subject, body, html_body, images, cc, bcc, message_id, reply_to)
        self.ids[to] = message_id


class ParseTests(unittest.TestCase):
    def test_standard_report(self) -> None:
        [b] = bounce_check.parse_bounce(dsn("Dad@Example.com", "<idev.1@gmail.com>"))
        self.assertEqual((b.recipient, b.status, b.permanent), ("dad@example.com", "5.1.1", True))
        self.assertEqual(b.message_ids, ("<idev.1@gmail.com>",))
        self.assertIn("does not exist", b.reason)

    def test_delayed_report_is_ignored_and_full_mailbox_is_not_permanent(self) -> None:
        self.assertEqual(bounce_check.parse_bounce(dsn("a@example.com", "<x@y>", "4.2.2", "delayed")), [])
        [b] = bounce_check.parse_bounce(dsn("a@example.com", "<x@y>", "4.2.2", diagnostic=""))
        self.assertFalse(b.permanent)
        self.assertEqual(b.reason, "the mail server couldn't deliver it")

    def test_plain_text_bounce_with_failed_recipients_header(self) -> None:
        raw = (
            "From: MAILER-DAEMON@yahoo.com\r\nSubject: Failure Notice\r\nX-Failed-Recipients: mom@example.org\r\n\r\n"
            "Sorry, we were unable to deliver your message.\r\n<mom@example.org>: 554 delivery error: dd This user doesn't have an account\r\n"
            "Message-ID: <idev.2@yahoo.com>\r\n"
        ).encode()
        [b] = bounce_check.parse_bounce(raw)
        self.assertEqual((b.recipient, b.message_ids), ("mom@example.org", ("<idev.2@yahoo.com>",)))
        self.assertIn("554", b.reason)

    def test_ordinary_mail_is_not_a_bounce(self) -> None:
        raw = b"From: friend@example.com\r\nSubject: Undeliverable jokes\r\n\r\nhi dad@example.com\r\n"
        self.assertEqual(bounce_check.parse_bounce(raw), [])

    def test_mailbox_server_for_each_provider(self) -> None:
        self.assertEqual(bounce_check.imap_host_for("smtp.gmail.com"), "imap.gmail.com")
        self.assertEqual(bounce_check.imap_host_for("smtp.mail.yahoo.com"), "imap.mail.yahoo.com")
        self.assertEqual(bounce_check.imap_host_for("smtp.mail.me.com"), "imap.mail.me.com")
        self.assertEqual(bounce_check.imap_host_for("smtp.aol.com"), "imap.aol.com")
        self.assertIsNone(bounce_check.imap_host_for("smtp-mail.outlook.com"))
        self.assertIsNone(bounce_check.imap_host_for("smtp.office365.com"))
        self.assertIsNone(bounce_check.imap_host_for(""))


class StoreBounceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.store.notifier = BounceNotifier()
        self.store.notify_async = False
        self.ava = self.store.add_player({"name": "Ava", "position": "Pitcher"})["id"]
        self.store.add_contact({"name": "Dana", "email": "dana@example.com", "notify_email": True, "player_ids": [self.ava]})
        self.store.add_contact({"name": "Chris", "email": "chris@example.com", "notify_email": True, "player_ids": [self.ava]})

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def send(self) -> dict:
        msg = self.store.add_message({"audience": "team", "body": "Game at 9", "notify_family": True}, None, "Coach Casey")
        return next(m for m in self.store.list_messages() if m["id"] == msg["id"])

    def use_mailbox(self, box: FakeImap) -> None:
        self.store.imap_connect = lambda: box

    def test_bounce_marks_the_message_flags_the_contact_and_skips_later_sends(self) -> None:
        first = self.send()
        self.assertEqual((first["delivery"]["sent"], first["delivery"]["failed"]), (2, 0))
        mid = self.store.notifier.ids["chris@example.com"]
        self.assertTrue(mid.startswith("<") and mid.endswith(".cutnine@gmail.com>"))
        box = FakeImap({11: dsn("chris@example.com", mid), 12: b"From: friend@example.com\r\nSubject: hi\r\n\r\nhi\r\n"})
        self.use_mailbox(box)
        result = self.store.check_bounces()
        self.assertEqual(result["found"], 1)
        self.assertTrue(box.logged_out)
        stored = next(m for m in self.store.list_messages() if m["id"] == first["id"])
        self.assertEqual((stored["delivery"]["sent"], stored["delivery"]["failed"]), (1, 1))
        self.assertEqual(stored["delivery"]["problems"][0]["to"], "chris@example.com")
        self.assertTrue(stored["delivery"]["problems"][0]["error"].startswith("bounced: "))
        status = self.store.bounce_status()
        self.assertEqual([b["address"] for b in status["skipping"]], ["chris@example.com"])
        self.assertEqual(status["found"][0]["subject"], "My team: message from Coach Casey")
        self.assertEqual(status["host"], "imap.gmail.com")
        flagged = {c["email"]: c.get("email_bounced") for c in self.store.list_contacts(None)}
        self.assertIsNone(flagged["dana@example.com"])
        self.assertIn("does not exist", flagged["chris@example.com"]["reason"])

        self.store.notifier.sent.clear()
        later = self.send()
        self.assertEqual([s[1] for s in self.store.notifier.sent], ["dana@example.com"])
        self.assertEqual((later["delivery"]["sent"], later["delivery"]["failed"]), (1, 1))
        self.assertIn("bounced", later["delivery"]["problems"][0]["error"])

        # The same report read again (next check) changes nothing.
        self.assertEqual(self.store.check_bounces()["found"], 0)
        self.assertEqual(box.searches[-1][:2], ("UID", "13:*"))

        self.store.allow_bounced_address({"address": "Chris@Example.com"})
        self.store.notifier.sent.clear()
        self.send()
        self.assertIn("chris@example.com", [s[1] for s in self.store.notifier.sent])
        with self.assertRaises(KeyError):
            self.store.allow_bounced_address({"address": "chris@example.com"})

    def test_bounces_for_mail_idev_did_not_send_are_ignored(self) -> None:
        self.send()
        self.use_mailbox(FakeImap({5: dsn("chris@example.com", "<someone-else@gmail.com>"), 6: dsn("stranger@example.com", "<x@y>")}))
        self.assertEqual(self.store.check_bounces()["found"], 0)
        self.assertEqual(self.store.bounce_status()["skipping"], [])

    def test_temporary_bounce_marks_the_send_but_keeps_the_address(self) -> None:
        self.send()
        mid = self.store.notifier.ids["dana@example.com"]
        self.use_mailbox(FakeImap({3: dsn("dana@example.com", mid, "4.2.2", diagnostic="smtp; 452 mailbox full")}))
        self.assertEqual(self.store.check_bounces()["found"], 1)
        status = self.store.bounce_status()
        self.assertEqual(status["skipping"], [])
        self.assertFalse(status["found"][0]["permanent"])

    def test_tryout_letter_bounce_marks_its_row(self) -> None:
        tryout = self.store.save_tryout({"name": "Fall tryouts", "date": "2027-02-06"}, None, "Coach")
        self.store.add_tryout_entries(tryout["id"], {"name": "Mia Lopez", "email": "mia.family@example.com"}, None, "Coach")
        with self.store.lock:
            entry = next(e for e in self.store._tryout_entries_unlocked() if e["name"] == "Mia Lopez")
        self.store.send_tryout_offers(tryout["id"], {
            "kind": "cut", "template_id": "tpl-not-selected", "entry_ids": [entry["id"]], "channels": ["email"],
        }, None, "Coach")
        mid = self.store.notifier.ids["mia.family@example.com"]
        self.use_mailbox(FakeImap({9: dsn("mia.family@example.com", mid)}))
        self.assertEqual(self.store.check_bounces()["found"], 1)
        with self.store.lock:
            stored = next(e for e in self.store._tryout_entries_unlocked() if e["id"] == entry["id"])
        row = stored["history"][-1]["deliveries"][0]
        self.assertEqual(row["status"], "failed")
        self.assertTrue(row["error"].startswith("bounced: "))
        self.assertEqual((stored["delivery"]["sent"], stored["delivery"]["failed"]), (0, 1))

    def test_sign_in_failure_is_reported_plainly(self) -> None:
        self.send()
        self.use_mailbox(FakeImap({}, login_error="[AUTHENTICATIONFAILED] Invalid credentials"))
        with self.assertRaises(ValueError) as caught:
            self.store.check_bounces()
        self.assertIn("didn't accept the username or app password", str(caught.exception))
        self.assertIn("imap.gmail.com", self.store.bounce_status()["error"])

    def test_outlook_is_not_available_yet(self) -> None:
        self.store.notifier.smtp_host = "smtp.office365.com"
        with self.assertRaises(ValueError) as caught:
            self.store.check_bounces()
        self.assertIn("isn't available yet", str(caught.exception))
        self.assertFalse(self.store.bounce_status()["supported"])

    def test_hourly_check_runs_only_when_due_and_after_mail_was_sent(self) -> None:
        box = FakeImap({})
        self.use_mailbox(box)
        self.assertIsNone(self.store.run_due_bounce_check())
        self.send()
        self.assertIsNotNone(self.store.run_due_bounce_check())
        self.assertIsNone(self.store.run_due_bounce_check())
        self.assertEqual(box.searches[0][0], "SINCE")
        with self.store.lock:
            self.store.data["bounce_check"]["checked_at"] = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
        self.assertIsNotNone(self.store.run_due_bounce_check())

    def test_new_mailbox_starts_over_from_the_first_tracked_send(self) -> None:
        self.send()
        self.use_mailbox(FakeImap({}, validity="7"))
        self.store.check_bounces()
        box = FakeImap({}, validity="8")
        self.use_mailbox(box)
        self.store.check_bounces()
        self.assertEqual(box.searches[0][0], "SINCE")


if __name__ == "__main__":
    unittest.main()
