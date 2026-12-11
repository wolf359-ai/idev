#!/usr/bin/env python3
"""Tests for Admin > Email & texting settings."""

from __future__ import annotations

import json
import smtplib
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import test_app

SID = "AC" + "0123456789abcdef" * 2


class RecordingNotifier(app.Notifier):
    def __init__(self, env=None, fail=None):
        super().__init__(env or {})
        self.sent = []
        self.fail = fail

    def send_email(self, to, subject, body, html_body="", images=(), message_id="", reply_to=""):
        if self.fail:
            raise self.fail
        self.sent.append(("email", to, self.smtp_host, self.smtp_user, self.smtp_password))

    def send_text(self, to, body):
        if self.fail:
            raise self.fail
        self.sent.append(("text", to, self.twilio_sid, self.twilio_from))


class NotifierConfigTests(unittest.TestCase):
    def test_saved_settings_replace_environment(self) -> None:
        n = app.Notifier({"IDEV_SMTP_HOST": "env.example.com", "IDEV_SMTP_USER": "env@example.com"})
        self.assertEqual((n.smtp_host, n.smtp_from, n.email_source), ("env.example.com", "env@example.com", "env"))
        n.configure({"email": {"host": "smtp.gmail.com", "port": 465, "user": "coach@gmail.com", "password": "abcd", "from": ""}})
        self.assertEqual((n.smtp_host, n.smtp_port, n.smtp_from, n.email_source), ("smtp.gmail.com", 465, "coach@gmail.com", "saved"))
        n.configure({})
        self.assertEqual(n.smtp_host, "env.example.com")
        self.assertFalse(n.text_ready)
        n.configure({"text": {"sid": SID, "token": "tok", "from": "+15551234567"}})
        self.assertTrue(n.text_ready)

    def test_error_text_is_plain(self) -> None:
        self.assertIn("app password", app.delivery_error_text(smtplib.SMTPAuthenticationError(535, b"bad")))
        self.assertIn("server name", app.delivery_error_text(ConnectionRefusedError()))


class DeliveryStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "data.json"
        self.store = app.Store(self.path)
        self.store.notifier = RecordingNotifier()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_save_hide_secrets_and_keep_blank_password(self) -> None:
        out = self.store.update_delivery_settings({
            "email": {"host": "smtp.gmail.com", "port": "587", "user": "coach@gmail.com", "password": "app-pass-1234"},
            "text": {"sid": SID, "token": "secret-token", "from": "(555) 123-4567"},
        })
        dumped = json.dumps(out)
        self.assertNotIn("app-pass-1234", dumped)
        self.assertNotIn("secret-token", dumped)
        self.assertTrue(out["email"]["ready"] and out["email"]["has_password"] and out["text"]["ready"])
        self.assertEqual(out["text"]["from"], "+15551234567")
        self.store.update_delivery_settings({"email": {"host": "smtp.gmail.com", "port": 465, "user": "coach@gmail.com", "password": ""}})
        self.assertEqual(self.store.data["delivery"]["email"]["password"], "app-pass-1234")
        self.assertEqual(self.store.notifier.smtp_port, 465)
        reloaded = app.Store(self.path)
        self.assertTrue(reloaded.notifier.email_ready and reloaded.notifier.text_ready)
        out = self.store.update_delivery_settings({"text": {"clear": True}})
        self.assertFalse(out["text"]["ready"])

    def test_validation(self) -> None:
        bad = [
            {"email": {"host": "not a host", "user": "a@b.co", "password": "x"}},
            {"email": {"host": "smtp.gmail.com", "port": "abc", "user": "a@b.co", "password": "x"}},
            {"email": {"host": "smtp.gmail.com", "user": "nobody", "password": "x"}},
            {"email": {"host": "smtp.gmail.com", "user": "a@b.co"}},
            {"text": {"sid": "AC123", "token": "t", "from": "+15551234567"}},
            {"text": {"sid": SID, "from": "+15551234567"}},
            {"text": {"sid": SID, "token": "t", "from": "12"}},
        ]
        for payload in bad:
            with self.assertRaises(ValueError, msg=payload):
                self.store.update_delivery_settings(payload)
        out = self.store.update_delivery_settings({"text": {"sid": SID, "token": "t", "from": "MG" + "a" * 32}})
        self.assertTrue(out["text"]["ready"])

    def test_test_sends_and_reports_failures(self) -> None:
        with self.assertRaisesRegex(ValueError, "Save the email settings first"):
            self.store.test_delivery({"channel": "email", "to": "me@example.com"})
        self.store.update_delivery_settings({"email": {"host": "smtp.gmail.com", "user": "coach@gmail.com", "password": "pw"},
                                             "text": {"sid": SID, "token": "t", "from": "+15551234567"}})
        self.assertEqual(self.store.test_delivery({"channel": "email", "to": "me@example.com"})["to"], "me@example.com")
        self.assertEqual(self.store.test_delivery({"channel": "text", "to": "555-123-9999"})["to"], "+15551239999")
        self.assertEqual([s[0] for s in self.store.notifier.sent], ["email", "text"])
        self.store.notifier.fail = smtplib.SMTPAuthenticationError(535, b"no")
        with self.assertRaisesRegex(ValueError, "didn't go through: .*app password"):
            self.store.test_delivery({"channel": "email", "to": "me@example.com"})
        with self.assertRaises(ValueError):
            self.store.test_delivery({"channel": "text", "to": "abc"})


class DeliveryHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    sign_out = test_app.HttpTests.sign_out

    def test_admin_only_routes(self) -> None:
        status, settings = self.call("GET", "/api/delivery")
        self.assertEqual(status, 200)
        self.assertFalse(settings["email"]["ready"])
        status, out = self.call("PUT", "/api/delivery", {"email": {"host": "smtp.gmail.com", "user": "coach@gmail.com", "password": "pw"}})
        self.assertEqual((status, out["email"]["ready"]), (200, True))
        self.assertNotIn("pw\"", json.dumps(out))
        status, out = self.call("POST", "/api/delivery/test", {"channel": "text", "to": "5551234567"})
        self.assertEqual(status, 400)
        self.assertIn("Save the texting settings first", out["error"])
