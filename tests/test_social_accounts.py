#!/usr/bin/env python3
"""Tests for saved social accounts and posting from a chosen account."""

from __future__ import annotations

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

FB = {"platform": "facebook", "name": "Alpha Softball", "handle": "@alphasoftball", "creds": {"page_id": "1234567890", "token": "EAAB-secret"}}


class FakePublisher:
    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.fail = ""

    def publish(self, platform, creds, post, image):
        self.calls.append((platform, dict(creds), dict(post), image))
        if self.fail:
            raise ValueError(self.fail)
        return f"https://example.com/{platform}/1"


class SocialAccountStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.store.social_publisher = FakePublisher()
        self.gold = self.store.list_teams()[0]["id"]
        self.blue = self.store.add_team({"name": "14U Blue", "sport": "Softball"})["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def post(self, accounts, channels=("facebook", "instagram")) -> dict:
        return self.store.add_social_post(
            {"title": "Win", "body": "We won!", "hashtags": "#GoAlpha", "link": "https://example.com/recap",
             "channels": list(channels), "accounts": accounts}, None, "Coach")

    def test_keys_are_saved_but_never_shown(self) -> None:
        acct = self.store.add_social_account(FB, None)
        self.assertTrue(acct["connected"])
        self.assertEqual(acct["connected_as"], "1234567890")
        self.assertNotIn("creds", acct)
        self.assertNotIn("EAAB-secret", str(self.store.list_social_accounts(None)))
        kept = self.store.update_social_account(acct["id"], {"name": "Alpha Club", "creds": {"page_id": "", "token": ""}}, None)
        self.assertTrue(kept["connected"])
        gone = self.store.update_social_account(acct["id"], {"disconnect": True}, None)
        self.assertFalse(gone["connected"])
        ig = self.store.add_social_account({"platform": "instagram", "name": "Alpha IG", "creds": {"token": "x"}}, None)
        self.assertFalse(ig["can_connect"])
        self.assertFalse(ig["connected"])

    def test_partial_or_bad_keys_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.store.add_social_account({"platform": "x", "name": "Alpha X", "creds": {"api_key": "k"}}, None)
        with self.assertRaises(ValueError):
            self.store.add_social_account({"platform": "linkedin", "name": "Alpha", "creds": {"author": "12345", "token": "t"}}, None)
        with self.assertRaises(ValueError):
            self.store.add_social_account({"platform": "myspace", "name": "Alpha"}, None)

    def test_team_accounts_follow_staff_scope(self) -> None:
        blue = self.store.add_social_account({**FB, "team_id": self.blue}, None)
        club = self.store.add_social_account({"platform": "x", "name": "Club X"}, None)
        self.assertEqual({a["id"] for a in self.store.list_social_accounts({self.gold})}, {club["id"]})
        with self.assertRaises(PermissionError):
            self.store.add_social_account({**FB, "team_id": self.blue}, {self.gold})
        with self.assertRaises(KeyError):
            self.store.publish_social_post(self.post([])["id"], blue["id"], {self.gold}, "Coach")

    def test_post_keeps_only_accounts_for_ticked_sites(self) -> None:
        fb = self.store.add_social_account(FB, None)
        x = self.store.add_social_account({"platform": "x", "name": "Alpha X"}, None)
        post = self.post([fb["id"], x["id"], fb["id"]])
        self.assertEqual(post["accounts"], [fb["id"]])
        self.store.delete_social_account(fb["id"], None)
        self.assertEqual(self.store.list_social(None)[0]["accounts"], [])

    def test_publish_posts_and_records_the_link(self) -> None:
        fb = self.store.add_social_account(FB, None)
        post = self.post([fb["id"]], channels=("facebook",))
        done = self.store.publish_social_post(post["id"], fb["id"], None, "Coach")
        platform, creds, sent, image = self.store.social_publisher.calls[0]
        self.assertEqual((platform, creds["token"], sent["body"], image), ("facebook", "EAAB-secret", "We won!", None))
        share = done["account_shares"][fb["id"]]
        self.assertEqual((share["url"], share["mode"], share["by"]), ("https://example.com/facebook/1", "direct", "Coach"))
        self.assertEqual(done["status"], "sent")
        self.assertTrue(self.store.list_social_accounts(None)[0]["last_post_at"])

    def test_publish_errors_are_kept_on_the_account(self) -> None:
        fb = self.store.add_social_account(FB, None)
        post = self.post([fb["id"]])
        self.store.social_publisher.fail = "Invalid OAuth access token"
        with self.assertRaisesRegex(ValueError, "Facebook didn't take the post: Invalid OAuth"):
            self.store.publish_social_post(post["id"], fb["id"], None, "Coach")
        self.assertEqual(self.store.list_social_accounts(None)[0]["last_error"], "Invalid OAuth access token")
        manual = self.store.add_social_account({"platform": "facebook", "name": "Parents group"}, None)
        with self.assertRaisesRegex(ValueError, "Connect Parents group first"):
            self.store.publish_social_post(post["id"], manual["id"], None, "Coach")

    def test_manual_share_is_recorded_per_account(self) -> None:
        ig = self.store.add_social_account({"platform": "instagram", "name": "Alpha IG"}, None)
        post = self.post([ig["id"]])
        done = self.store.mark_social_shared(post["id"], {"channel": "instagram", "account_id": ig["id"]}, None, "Coach")
        self.assertEqual(done["account_shares"][ig["id"]]["mode"], "manual")
        with self.assertRaises(ValueError):
            self.store.mark_social_shared(post["id"], {"channel": "facebook", "account_id": ig["id"]}, None)


class SocialTextTests(unittest.TestCase):
    def test_oauth1_signature_matches_x_example(self) -> None:
        header = app.oauth1_header(
            "POST", "https://api.twitter.com/1.1/statuses/update.json",
            {"api_key": "xvz1evFS4wEEPTGEFPHBog", "api_secret": "kAcSOqF21Fu85e7zjz7ZN2U4ZRhfV3WpwPAoE3Z7kBw",
             "access_token": "370773112-GmHxMAgYyLbNEtIKZeRNFsMKPR9EyMZeS9weJAEb", "access_secret": "LswwdoUaIvS8ltyTt5jkRh4J50vUPVVHtR2YPi5kE"},
            extra={"include_entities": "true", "status": "Hello Ladies + Gentlemen, a signed OAuth request!"},
            nonce="kYjzVBB8Y0ZFabxSWbWovY3uYSQ2pTgmZeNu2VS4cg", stamp="1318622958",
        )
        self.assertIn('oauth_signature="hCtSmYh%2BiHYCEqBWrE7C7hYmtUk%3D"', header)

    def test_x_text_fits_with_link(self) -> None:
        text = app.social_post_text({"body": "a" * 400, "hashtags": "#Go", "link": "https://example.com/x"}, "x", with_link=True)
        self.assertLessEqual(len(text) - len("https://example.com/x") + app.X_LINK_LEN, app.X_TEXT_LIMIT)
        self.assertTrue(text.endswith("https://example.com/x"))
        self.assertEqual(app.social_post_text({"body": "Hi", "hashtags": "#Go"}, "facebook"), "Hi\n\n#Go")

    def test_error_text_reads_site_messages(self) -> None:
        self.assertEqual(app.social_error_text(b'{"error": {"message": "Bad token"}}'), "Bad token")
        self.assertEqual(app.social_error_text(b'{"detail": "Forbidden"}'), "Forbidden")


class SocialAccountHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    sign_out = test_app.HttpTests.sign_out

    def test_accounts_api(self) -> None:
        status, acct = self.call("POST", "/api/social/accounts", FB)
        self.assertEqual((status, acct["connected"]), (201, True), acct)
        status, listing = self.call("GET", "/api/social/accounts")
        self.assertEqual(status, 200)
        self.assertNotIn("EAAB-secret", str(listing))
        status, _ = self.call("PUT", f"/api/social/accounts/{acct['id']}", {"handle": "@alpha"})
        self.assertEqual(status, 200)
        _s, post = self.call("POST", "/api/social", {"title": "T", "body": "B", "channels": ["instagram"], "accounts": [acct["id"]]})
        status, out = self.call("POST", f"/api/social/{post['id']}/publish", {"account_id": acct["id"]})
        self.assertEqual(status, 400, out)
        status, _ = self.call("DELETE", f"/api/social/accounts/{acct['id']}")
        self.assertEqual(status, 200)


if __name__ == "__main__":
    unittest.main()
