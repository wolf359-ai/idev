#!/usr/bin/env python3
"""Tests for parent logins, the reworked messages and family email/text."""

from __future__ import annotations

import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import test_app


class FakeNotifier:
    email_ready = True
    text_ready = True

    def __init__(self) -> None:
        self.sent: list[tuple[str, str, str]] = []
        self.fail_for: set[str] = set()

    def send_email(self, to: str, subject: str, body: str, html_body: str = "", images: tuple = (), cc: tuple = (), bcc: tuple = (), message_id: str = "", reply_to: str = "", files: tuple = ()) -> None:
        if to in self.fail_for:
            raise OSError("bounce")
        self.sent.append(("email", to, subject))
        self.bodies = getattr(self, "bodies", []) + [(to, body, reply_to)]
        self.files = getattr(self, "files", []) + [(to, tuple(files))]
        self.copies = getattr(self, "copies", []) + [(to, tuple(cc), tuple(bcc))]

    def send_text(self, to: str, body: str) -> None:
        self.sent.append(("text", to, body))


class MessageStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.store.notifier = FakeNotifier()
        self.store.notify_async = False
        self.gold = self.store.list_teams()[0]["id"]
        self.blue = self.store.add_team({"name": "14U Blue", "sport": "Softball"})["id"]
        self.ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": self.gold})["id"]
        self.zoe = self.store.add_player({"name": "Zoe", "position": "Shortstop", "team_id": self.blue})["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def bodies(self, pid: str) -> list[str]:
        return [m["body"] for m in self.store.messages_for_player(pid)]

    def test_team_and_hand_picked_audiences(self) -> None:
        self.store.add_message({"audience": "team", "team_id": self.blue, "body": "Blue only"})
        self.store.add_message({"audience": "team", "body": "Everyone"})
        group = self.store.add_message({"audience": "players", "recipient_ids": [self.ava, self.zoe], "body": "Pitchers\n\nand catchers"})
        self.assertEqual(self.bodies(self.ava), ["Pitchers\n\nand catchers", "Everyone"])
        self.assertEqual(sorted(self.bodies(self.zoe)), ["Blue only", "Everyone", "Pitchers\n\nand catchers"])
        self.assertEqual(group["recipient_name"], "Ava, Zoe")
        with self.assertRaises(PermissionError):
            self.store.add_message({"audience": "team", "body": "x"}, {self.blue})
        with self.assertRaises(PermissionError):
            self.store.add_message({"audience": "player", "recipient_id": self.ava, "body": "x"}, {self.blue})
        self.store.add_message({"audience": "team", "team_id": self.gold, "body": "Gold only"})
        self.store.add_message({"audience": "player", "recipient_id": self.ava, "body": "Just Ava"})
        listed = [m["body"] for m in self.store.list_messages({self.blue})]
        self.assertIn("Everyone", listed)
        self.assertNotIn("Gold only", listed)
        self.assertNotIn("Just Ava", listed)
        blue = next(m for m in self.store.list_messages() if m["body"] == "Blue only")
        self.assertEqual((blue["recipient_count"], blue["read_count"]), (1, 0))
        self.store.mark_message_read(blue["id"], self.zoe)
        blue = next(m for m in self.store.list_messages() if m["body"] == "Blue only")
        self.assertEqual(blue["read_count"], 1)

    def test_private_reply_threads_and_pins(self) -> None:
        msg = self.store.add_message({"audience": "team", "body": "Practice moved to 6"})
        parent = {"role": "player", "player_id": self.ava, "parent_contact_id": "contact-x"}
        reply = self.store.add_message_reply(msg["id"], {"body": "Thanks!"}, parent, "Dana")
        self.assertEqual((reply["by_role"], reply["player_id"]), ("parent", self.ava))
        self.store.add_message_reply(msg["id"], {"body": "Zoe will be late"}, {"role": "player", "player_id": self.zoe}, "Zoe")
        self.store.mark_message_read(msg["id"], self.ava)
        coach = {"role": "coach"}
        self.store.add_message_reply(msg["id"], {"body": "No problem", "player_id": self.ava}, coach, "Coach")
        with self.assertRaises(ValueError):
            self.store.add_message_reply(msg["id"], {"body": "x", "player_id": "player-nobody"}, coach, "Coach")
        with self.assertRaises(PermissionError):
            self.store.add_message_reply(msg["id"], {"body": "x", "player_id": self.ava}, {"role": "staff", "access_level": "Assistant"}, "Al")
        mine = self.store.messages_for_player(self.ava)[0]
        self.assertEqual([r["body"] for r in mine["replies"]], ["Thanks!", "No problem"])
        self.assertFalse(mine["read"])
        self.assertEqual(len(self.store.list_messages()[0]["replies"]), 3)
        staff_only = self.store.add_message({"audience": "staff", "body": "Staff meeting"})
        with self.assertRaises(KeyError):
            self.store.add_message_reply(staff_only["id"], {"body": "x"}, parent, "Dana")
        later = self.store.add_message({"audience": "team", "body": "Newer"})
        self.store.set_message_pinned(msg["id"], True)
        self.assertEqual(self.bodies(self.ava)[0], "Practice moved to 6")
        self.assertEqual(self.store.list_messages()[0]["id"], msg["id"])
        self.assertNotEqual(later["id"], msg["id"])

    def test_family_email_replies_go_to_the_staff_author_and_link_the_app(self) -> None:
        self.store.add_contact({"name": "Dana", "email": "dana@example.com", "notify_email": True, "player_ids": [self.ava]})
        casey = self.store.add_staff({"name": "Casey Coach", "role": "Assistant coach", "access_level": "Full", "email": "casey@example.com"})
        self.store.link_origin = lambda: "https://foothill.cutnine.app"
        self.store.add_message({"audience": "team", "body": "Game at 9", "notify_family": True}, None, "Casey Coach", by_key=f"staff:{casey['id']}")
        to, body, reply_to = self.store.notifier.bodies[-1]
        self.assertEqual((to, reply_to), ("dana@example.com", "casey@example.com"))
        self.assertIn("Reply to this email to reach Casey Coach directly, or reply in the team app: https://foothill.cutnine.app/#messages", body)
        self.assertNotIn("created_by_key", self.store.messages_for_player(self.ava)[0])

        self.store.link_origin = lambda: ""
        self.store.add_message({"audience": "team", "body": "Bring water", "notify_family": True}, None, "Coach", by_key="coach")
        to, body, reply_to = self.store.notifier.bodies[-1]
        self.assertEqual(reply_to, "")
        self.assertTrue(body.endswith("Sign in to the team app to reply."))

    def test_family_email_and_text_delivery(self) -> None:
        self.store.add_contact({"name": "Dana", "email": "dana@example.com", "phone": "555-123-4567",
                                "notify_email": True, "notify_text": True, "player_ids": [self.ava, self.zoe]})
        self.store.add_contact({"name": "Chris", "email": "bounce@example.com", "notify_email": True, "player_ids": [self.ava]})
        self.store.add_contact({"name": "Quiet", "email": "quiet@example.com", "player_ids": [self.ava]})
        self.store.notifier.fail_for.add("bounce@example.com")
        msg = self.store.add_message({"audience": "team", "body": "Game at 9", "notify_family": True}, None, "Coach Casey")
        self.assertEqual((msg["delivery"]["email"], msg["delivery"]["text"]), (2, 1))
        sent = self.store.notifier.sent
        self.assertIn(("email", "dana@example.com", "My team: message from Coach Casey"), sent)
        self.assertIn(("text", "+15551234567", "My team: Game at 9"), sent)
        self.assertEqual(len(sent), 2)
        stored = next(m for m in self.store.list_messages() if m["id"] == msg["id"])
        self.assertEqual((stored["delivery"]["sent"], stored["delivery"]["failed"], stored["delivery"]["done"]), (2, 1, True))
        self.assertNotIn("delivery", self.store.messages_for_player(self.ava)[0])
        self.store.notifier.sent.clear()
        self.store.add_message({"audience": "team", "team_id": self.blue, "body": "Blue", "notify_family": True})
        self.assertEqual([s[1] for s in self.store.notifier.sent], ["dana@example.com", "+15551234567"])
        self.store.notifier.sent.clear()
        self.store.add_message({"audience": "team", "body": "No notify"})
        self.assertEqual(self.store.notifier.sent, [])

    def test_family_email_carries_message_attachment(self) -> None:
        self.store.add_contact({"name": "Dana", "email": "dana@example.com", "phone": "555-123-4567",
                                "notify_email": True, "notify_text": True, "player_ids": [self.ava]})
        front = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
        front += b"\xff\xc0\x00\x11\x08\x04\x1a\x02\xee\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01" + b"\x00" * 32 + b"\xff\xd9"
        msg = self.store.send_player_card(self.ava, front, front, "", True, None, "Coach")
        [(to, files)] = self.store.notifier.files
        self.assertEqual(to, "dana@example.com")
        [(data, name, ctype)] = files
        self.assertEqual((name, ctype), ("Ava-player-card.pdf", "application/pdf"))
        self.assertTrue(data.startswith(b"%PDF"))
        self.assertIn(("text", "+15551234567"), [s[:2] for s in self.store.notifier.sent])
        self.store.notifier.files = []
        path, _ = self.store.message_attachment(msg["id"], None, None)
        path.unlink()
        self.store.add_message({"audience": "player", "recipient_id": self.ava, "body": "Hi", "notify_family": True})
        self.assertEqual(self.store.notifier.files, [("dana@example.com", ())])

    def test_card_email_as_png_attachments_or_pictures_in_the_email(self) -> None:
        self.store.add_contact({"name": "Dana", "email": "dana@example.com", "phone": "555-123-4567",
                                "notify_email": True, "notify_text": True, "player_ids": [self.ava]})
        jpeg = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
        jpeg += b"\xff\xc0\x00\x11\x08\x04\x1a\x02\xee\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01" + b"\x00" * 32 + b"\xff\xd9"
        front_png, back_png = (b"\x89PNG\r\n\x1a\n" + side for side in (b"front", b"back"))
        mails = []
        self.store.notifier.send_email = lambda to, subject, body, html_body="", images=(), files=(), **_kw: mails.append(
            {"body": body, "html": html_body, "images": images, "files": files})

        msg = self.store.send_player_card(self.ava, jpeg, jpeg, "Great year", True, None, "Coach", "png", (front_png, back_png))
        [mail] = mails
        self.assertEqual([(n, t) for _d, n, t in mail["files"]], [("Ava-card-front.png", "image/png"), ("Ava-card-back.png", "image/png")])
        self.assertEqual(mail["files"][0][0], front_png)
        self.assertTrue(mail["body"].startswith("Here's Ava's player card. The front and back are attached as pictures"))
        self.assertIn("Great year", mail["body"])
        self.assertTrue(msg["body"].startswith("Here's Ava's player card. Download the PDF"))
        self.assertEqual(msg["attachment"]["type"], "application/pdf")

        mails.clear()
        self.store.send_player_card(self.ava, jpeg, jpeg, "", True, None, "Coach", "inline", (front_png, back_png))
        [mail] = mails
        self.assertEqual(mail["files"], ())
        self.assertIn((front_png, "png", "card-front"), mail["images"])
        self.assertIn((back_png, "png", "card-back"), mail["images"])
        self.assertIn('src="cid:card-front"', mail["html"])
        self.assertIn('src="cid:card-back"', mail["html"])
        self.assertTrue(mail["body"].startswith("Here's Ava's player card, front and back."))
        self.assertNotIn("[[pictures]]", mail["body"])
        self.assertLess(mail["html"].index('src="cid:card-front"'), mail["html"].index("Sign in to the team app"))

        mails.clear()
        self.store.send_player_card(self.ava, jpeg, jpeg, "", True, None, "Coach")
        self.assertEqual([(n, t) for _d, n, t in mails[0]["files"]], [("Ava-player-card.pdf", "application/pdf")])
        self.assertNotIn("cid:card-front", mails[0]["html"])

        for fmt, pngs, msg_re in (("gif", (), "how to email"), ("png", (), "PNG front and back"), ("inline", (jpeg, back_png), "front must be a PNG"),
                                  ("png", (front_png, b"\x89PNG\r\n\x1a\n" + b"\x00" * app.MAX_EMAIL_FILE_BYTES), "too big to email")):
            with self.assertRaisesRegex(ValueError, msg_re):
                self.store.send_player_card(self.ava, jpeg, jpeg, "", True, None, "Coach", fmt, pngs)

    def test_message_from_a_template_emails_each_family_a_letter(self) -> None:
        self.store.add_contact({"name": "Dana Lee", "email": "dana@example.com", "phone": "555-123-4567",
                                "notify_email": True, "notify_text": True, "player_ids": [self.ava]})
        self.store.add_contact({"name": "Sam Ray", "email": "sam@example.com", "notify_email": True, "player_ids": [self.zoe]})
        tpl = self.store.save_tryout_template({"name": "Equipment order", "kind": "general", "subject": "Gear for {player}",
                                               "body": "Body", "text": "Gear order is open for {team}.", "closing": "Thanks,", "sign_name": "Coach Tom"}, "Coach")
        mails = []
        self.store.notifier.send_email = lambda to, subject, body, html_body="", images=(), **_kw: mails.append((to, subject, body, html_body))
        msg = self.store.add_message({"audience": "player", "recipient_id": self.ava, "notify_family": True, "template_id": tpl["id"],
                                      "body": "Hi {family},\n\n{player} can order gear from {club} now."}, None, "Coach Casey")
        self.assertEqual(msg["body"], "Hi Dana and Ava,\n\nAva can order gear from Alpha now.")
        self.assertEqual((msg["template_id"], msg["template_name"]), (tpl["id"], "Equipment order"))
        [(to, subject, text, html_body)] = mails
        self.assertEqual((to, subject), ("dana@example.com", "Gear for Ava"))
        self.assertIn("Ava can order gear from Alpha now.", text)
        self.assertIn("Coach Tom", html_body)
        self.assertIn("Snell Roundhand", html_body)
        self.assertIn(("text", "+15551234567", "Alpha: Gear order is open for the team."), self.store.notifier.sent)

        mails.clear()
        self.store.add_message({"audience": "team", "notify_family": True, "template_id": tpl["id"], "body": "Dear {family}, {player} needs cleats."}, None, "Coach")
        self.assertEqual(sorted((m[0], m[1]) for m in mails), [("dana@example.com", "Gear for Ava"), ("sam@example.com", "Gear for Zoe")])
        self.assertIn("Dear Sam and Zoe, Zoe needs cleats.", next(m[2] for m in mails if m[0] == "sam@example.com"))
        team_msg = self.store.list_messages()[0]
        self.assertEqual(team_msg["body"], "Dear Family, your player needs cleats.")

        with self.assertRaisesRegex(ValueError, "Other club email"):
            self.store.add_message({"audience": "team", "template_id": "tpl-made-the-team", "body": "x"})
        with self.assertRaisesRegex(ValueError, "players and families"):
            self.store.add_message({"audience": "staff", "template_id": tpl["id"], "body": "x"})
        with self.assertRaises(KeyError):
            self.store.add_message({"audience": "team", "template_id": "tpl-nope", "body": "x"})
        with self.assertRaisesRegex(ValueError, "2000"):
            self.store.add_message({"audience": "team", "body": "x" * 2500})
        self.store.add_message({"audience": "team", "template_id": tpl["id"], "body": "x" * 2500})

    def test_notifier_attaches_files_beside_html(self) -> None:
        captured = []

        class FakeSmtp:
            def __init__(self, *args, **kwargs) -> None:
                pass

            def __enter__(self):
                return self

            def __exit__(self, *exc) -> None:
                pass

            def starttls(self, **kwargs) -> None:
                pass

            def login(self, *args) -> None:
                pass

            def send_message(self, msg):
                captured.append(msg)
                return {}

        notifier = app.Notifier({})
        notifier.smtp_host, notifier.smtp_port, notifier.smtp_from = "smtp.example.com", 587, "club@example.com"
        with mock.patch.object(app.smtplib, "SMTP", FakeSmtp):
            notifier.send_email("dana@example.com", "Card", "Plain", "<p>Hi</p>", ((b"png", "png", "logo"),),
                                files=((b"%PDF-1.4 card", "Ava-player-card.pdf", "application/pdf"),))
        [msg] = captured
        self.assertEqual(msg.get_content_type(), "multipart/mixed")
        [attached] = list(msg.iter_attachments())
        self.assertEqual((attached.get_filename(), attached.get_content_type()), ("Ava-player-card.pdf", "application/pdf"))
        self.assertEqual(attached.get_content(), b"%PDF-1.4 card")
        self.assertEqual(msg.get_body(("html",)).get_content().strip(), "<p>Hi</p>")

    def test_unconfigured_channels_send_nothing(self) -> None:
        self.store.notifier = app.Notifier({})
        self.assertFalse(self.store.notifier.email_ready or self.store.notifier.text_ready)
        self.store.add_contact({"name": "Dana", "email": "dana@example.com", "notify_email": True, "player_ids": [self.ava]})
        msg = self.store.add_message({"audience": "team", "body": "Hi", "notify_family": True})
        self.assertEqual(msg["delivery"], {"email": 0, "text": 0, "sent": 0, "failed": 0, "done": True})

    def test_sms_number_and_consent_flags(self) -> None:
        self.assertEqual(app.sms_number("(555) 123-4567 ext 9"), "+15551234567")
        self.assertEqual(app.sms_number("1-555-123-4567"), "+15551234567")
        self.assertEqual(app.sms_number("+44 20 7946 0958"), "+442079460958")
        self.assertEqual(app.sms_number("12345"), "")
        c = self.store.add_contact({"name": "No phone", "email": "", "notify_text": True, "notify_email": True, "player_ids": [self.ava]})
        self.assertEqual((c["notify_text"], c["notify_email"]), (False, False))


class ParentLoginStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        team = self.store.list_teams()[0]["id"]
        self.ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": team})["id"]
        self.mom = self.store.add_contact({"name": "Dana", "phone": "555-123-4567", "player_ids": [self.ava]})

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_login_lifecycle_and_hash_never_leaks(self) -> None:
        view = self.store.set_contact_login(self.mom["id"], "dana", "family-pass")
        self.assertTrue(view["has_login"])
        self.assertNotIn("password_hash", view)
        self.assertTrue(all("password_hash" not in c for c in self.store.list_contacts(None)))
        self.assertTrue(all("password_hash" not in c and "username" not in c for c in self.store.family_for_player(self.ava)))
        self.assertEqual(self.store.find_parent_by_login("DANA", "family-pass")["player_ids"], [self.ava])
        self.assertIsNone(self.store.find_parent_by_login("dana", "wrong"))
        with self.assertRaises(ValueError):
            self.store.set_player_login(self.ava, "dana", "player-pass")
        self.store.set_player_login(self.ava, "ava7", "player-pass")
        with self.assertRaises(ValueError):
            self.store.set_contact_login(self.mom["id"], "ava7", "family-pass")
        self.store.clear_contact_login(self.mom["id"])
        self.assertEqual(self.store.parent_players(self.mom["id"]), [])
        ump = self.store.add_contact({"kind": "outside", "name": "Ump", "category": "Umpire", "phone": "555-111-2222"})
        with self.assertRaises(ValueError):
            self.store.set_contact_login(ump["id"], "ump", "ump-pass")


    def test_parent_username_can_be_email_or_use_symbols(self) -> None:
        self.store.set_contact_login(self.mom["id"], "  Dana.Smith+ava@example.com ", "p@ss w0rd!")
        self.assertEqual(self.store.find_parent_by_login("dana.smith+ava@example.com", "p@ss w0rd!")["player_ids"], [self.ava])
        self.store.set_contact_login(self.mom["id"], "dana#1!$", "family-pass")
        self.assertIsNotNone(self.store.find_parent_by_login("DANA#1!$", "family-pass"))
        for bad in ("da", "dana smith", "x" * 255, "dana\tx"):
            with self.assertRaises(ValueError):
                self.store.set_contact_login(self.mom["id"], bad, "family-pass")
        with self.assertRaises(ValueError):
            self.store.set_player_login(self.ava, "ava@example.com", "player-pass")


class ParentHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    sign_out = test_app.HttpTests.sign_out

    def test_families_agree_to_terms_on_first_sign_in(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        gold = teams["teams"][0]["id"]
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": gold})
        _s, mom = self.call("POST", "/api/contacts", {"name": "Dana", "relationship": "Mom", "player_ids": [ava["id"]]})
        self.call("PUT", f"/api/contacts/{mom['id']}/login", {"username": "dana", "password": "family-pass"})
        self.call("PUT", f"/api/players/{ava['id']}/login", {"username": "ava", "password": "player-pass"})
        self.sign_out()

        status, session = self._login({"username": "dana", "password": "family-pass"}, agree_terms=False)
        self.assertEqual(status, 200, session)
        self.assertTrue(session["terms_needed"])
        status, body = self.call("GET", "/api/messages")
        self.assertEqual(status, 403)
        self.assertTrue(body["terms_needed"])
        self.assertTrue(self.call("GET", "/api/session")[1]["terms_needed"])
        status, session = self.call("POST", "/api/terms/accept", {})
        self.assertEqual(status, 200, session)
        self.assertNotIn("terms_needed", session)
        self.assertEqual(self.call("GET", "/api/messages")[0], 200)
        self.sign_out()
        # Agreeing once is enough, and the player's own login agrees separately.
        status, session = self._login({"username": "dana", "password": "family-pass"}, agree_terms=False)
        self.assertNotIn("terms_needed", session)
        self.sign_out()
        status, session = self._login({"username": "ava", "password": "player-pass"}, agree_terms=False)
        self.assertTrue(session["terms_needed"])
        self.call("POST", "/api/terms/accept", {})
        self.sign_out()

        self.login_coach()
        self.assertEqual(self.call("POST", "/api/terms/accept", {})[0], 403)
        _s, contacts = self.call("GET", "/api/contacts")
        dana = next(c for c in contacts["contacts"] if c["id"] == mom["id"])
        self.assertEqual(dana["terms_accepted"]["version"], app.TERMS_VERSION)
        self.assertTrue(dana["terms_accepted"]["at"])
        _s, player = self.call("GET", f"/api/players/{ava['id']}")
        self.assertTrue(player["terms_accepted_at"])
        # A new version of the terms asks again.
        self.sign_out()
        with mock.patch.object(app, "TERMS_VERSION", "2027-01-01"):
            status, session = self._login({"username": "dana", "password": "family-pass"}, agree_terms=False)
            self.assertTrue(session["terms_needed"])

    def test_legal_pages_are_public(self) -> None:
        self.sign_out()
        for page in ("privacy", "terms"):
            status, html = self.call("GET", f"/static/{page}.html")
            self.assertEqual(status, 200)
            self.assertIn("/static/legal.js", html)

    def test_parent_signs_in_switches_kids_and_replies(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        gold = teams["teams"][0]["id"]
        _s, blue = self.call("POST", "/api/teams", {"name": "14U Blue", "sport": "Softball"})
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": gold})
        _s, zoe = self.call("POST", "/api/players", {"name": "Zoe", "position": "Catcher", "team_id": blue["id"]})
        _s, mom = self.call("POST", "/api/contacts", {"name": "Dana", "relationship": "Mom", "phone": "555-123-4567", "player_ids": [ava["id"], zoe["id"]]})
        status, view = self.call("PUT", f"/api/contacts/{mom['id']}/login", {"username": "dana", "password": "family-pass"})
        self.assertEqual((status, view["has_login"]), (200, True), view)
        _s, msg = self.call("POST", "/api/messages", {"audience": "team", "team_id": blue["id"], "body": "Blue practice"})
        self.sign_out()

        status, session = self.login_player("dana", "family-pass")
        self.assertEqual(status, 200, session)
        self.assertEqual((session["role"], session["parent"]["name"]), ("player", "Dana"))
        self.assertEqual({p["name"] for p in session["parent"]["players"]}, {"Ava", "Zoe"})
        self.assertEqual(session["parent"]["relationship"], "Mom")
        _s, inbox = self.call("GET", "/api/messages")
        start = session["player"]["name"]
        status, switched = self.call("POST", "/api/session/player", {"player_id": zoe["id"] if start == "Ava" else ava["id"]})
        self.assertEqual(status, 200, switched)
        status, outsider = self.call("POST", "/api/session/player", {"player_id": "player-000000000000"})
        self.assertEqual(status, 404)
        self.call("POST", "/api/session/player", {"player_id": zoe["id"]})
        _s, inbox = self.call("GET", "/api/messages")
        self.assertEqual([m["body"] for m in inbox["messages"]], ["Blue practice"])
        status, reply = self.call("POST", f"/api/messages/{msg['id']}/replies", {"body": "Zoe will be there"})
        self.assertEqual((status, reply["by_name"], reply["by_role"]), (201, "Dana", "parent"))
        status, _ = self.call("PUT", f"/api/messages/{msg['id']}/pin", {"pinned": True})
        self.assertEqual(status, 403)
        status, _ = self.call("PUT", f"/api/messages/{msg['id']}/archive", {"archived": True})
        self.assertEqual(status, 403)
        status, _ = self.call("GET", "/api/contacts")
        self.assertEqual(status, 403)
        self.sign_out()

        self.login_coach()
        _s, out = self.call("GET", "/api/messages")
        self.assertIn("delivery", out)
        status, archived = self.call("PUT", f"/api/messages/{msg['id']}/archive", {"archived": True})
        self.assertEqual((status, archived["staff_archived"]), (200, True))
        self.call("PUT", f"/api/messages/{msg['id']}/archive", {"archived": False})
        thread = next(m for m in out["messages"] if m["id"] == msg["id"])
        self.assertEqual([r["body"] for r in thread["replies"]], ["Zoe will be there"])
        status, _ = self.call("POST", f"/api/messages/{msg['id']}/replies", {"body": "See you", "player_id": zoe["id"]})
        self.assertEqual(status, 201)
        self.call("DELETE", f"/api/contacts/{mom['id']}/login")
        self.sign_out()
        status, _ = self.login_player("dana", "family-pass")
        self.assertEqual(status, 401)

    def test_parent_acknowledges_reminder_and_coach_sees_it(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": teams["teams"][0]["id"]})
        _s, mom = self.call("POST", "/api/contacts", {"name": "Dana", "phone": "555-123-4567", "player_ids": [ava["id"]]})
        self.call("PUT", f"/api/contacts/{mom['id']}/login", {"username": "dana", "password": "family-pass"})
        _s, alarm = self.call("POST", "/api/alarms", {"text": "Bring water", "target": "all"})
        status, _ = self.call("POST", f"/api/alarms/{alarm['id']}/ack")
        self.assertEqual(status, 403)
        self.sign_out()

        self.login_player("dana", "family-pass")
        _s, mine = self.call("GET", "/api/alarms")
        self.assertEqual(mine["alarms"][0]["acknowledged_at"], "")
        self.assertNotIn("acks", mine["alarms"][0])
        status, saved = self.call("POST", f"/api/alarms/{alarm['id']}/ack")
        self.assertEqual(status, 200, saved)
        _s, again = self.call("POST", f"/api/alarms/{alarm['id']}/ack")
        self.assertEqual(again["acknowledged_at"], saved["acknowledged_at"])
        _s, mine = self.call("GET", "/api/alarms")
        self.assertEqual((mine["alarms"][0]["acknowledged_at"], mine["alarms"][0]["read"]), (saved["acknowledged_at"], True))
        status, _ = self.call("POST", "/api/alarms/acks/seen")
        self.assertEqual(status, 403)
        self.sign_out()

        self.login_coach()
        _s, out = self.call("GET", "/api/alarms")
        acks = out["alarms"][0]["acks"]
        self.assertEqual([(a["by_name"], a["by_role"], a["player_name"], a["new"]) for a in acks], [("Dana", "parent", "Ava", True)])
        self.assertNotIn("seen_by", acks[0])
        self.assertEqual(self.call("POST", "/api/alarms/acks/seen")[0], 200)
        _s, out = self.call("GET", "/api/alarms")
        self.assertFalse(out["alarms"][0]["acks"][0]["new"])

    def test_parent_archives_and_deletes_only_her_copy(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        gold = teams["teams"][0]["id"]
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": gold})
        _s, mom = self.call("POST", "/api/contacts", {"name": "Dana", "phone": "555-123-4567", "player_ids": [ava["id"]]})
        self.call("PUT", f"/api/contacts/{mom['id']}/login", {"username": "dana", "password": "family-pass"})
        _s, keep = self.call("POST", "/api/messages", {"audience": "team", "team_id": gold, "body": "Practice moved"})
        _s, gone = self.call("POST", "/api/messages", {"audience": "player", "recipient_id": ava["id"], "body": "Great game"})
        self.assertEqual(self.call("POST", f"/api/messages/{keep['id']}/family", {"action": "archive"})[0], 403)
        self.sign_out()

        self.login_player("dana", "family-pass")
        status, out = self.call("POST", f"/api/messages/{keep['id']}/family", {"action": "archive"})
        self.assertEqual((status, out["archived"]), (200, True), out)
        self.call("POST", f"/api/messages/{gone['id']}/replies", {"body": "Thanks coach"})
        self.assertEqual(self.call("POST", f"/api/messages/{gone['id']}/family", {"action": "delete"})[0], 200)
        self.assertEqual(self.call("POST", f"/api/messages/{gone['id']}/family", {"action": "archive"})[0], 404)
        self.assertEqual(self.call("POST", f"/api/messages/{keep['id']}/family", {"action": "shred"})[0], 400)
        _s, inbox = self.call("GET", "/api/messages")
        self.assertEqual([(m["body"], m["archived"], m["read"]) for m in inbox["messages"]], [("Practice moved", True, True)])
        self.assertNotIn("archived_by", inbox["messages"][0])
        self.call("POST", f"/api/messages/{keep['id']}/family", {"action": "unarchive"})
        _s, inbox = self.call("GET", "/api/messages")
        self.assertFalse(inbox["messages"][0]["archived"])
        self.sign_out()

        self.login_coach()
        _s, out = self.call("GET", "/api/messages")
        self.assertEqual({m["body"] for m in out["messages"]}, {"Practice moved", "Great game"})
        self.assertTrue(all("deleted_by" not in m for m in out["messages"]))
        self.call("POST", f"/api/messages/{gone['id']}/replies", {"body": "You earned it", "player_id": ava["id"]})
        self.sign_out()
        self.login_player("dana", "family-pass")
        _s, inbox = self.call("GET", "/api/messages")
        back = next(m for m in inbox["messages"] if m["id"] == gone["id"])
        self.assertEqual((back["archived"], back["read"]), (False, False))

    def test_removed_login_ends_live_session(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": teams["teams"][0]["id"]})
        _s, mom = self.call("POST", "/api/contacts", {"name": "Dana", "phone": "555-123-4567", "player_ids": [ava["id"]]})
        self.call("PUT", f"/api/contacts/{mom['id']}/login", {"username": "dana", "password": "family-pass"})
        self.sign_out()
        status, _ = self.login_player("dana", "family-pass")
        self.assertEqual(status, 200)
        status, _ = self.call("GET", "/api/family")
        self.assertEqual(status, 200)
        self.store.clear_contact_login(mom["id"])
        status, _ = self.call("GET", "/api/family")
        self.assertEqual(status, 401)


if __name__ == "__main__":
    unittest.main()
