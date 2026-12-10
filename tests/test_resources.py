#!/usr/bin/env python3
"""Tests for the Resources page: documents, links, sharing and review flags."""

from __future__ import annotations

import io
from datetime import datetime, timedelta, timezone
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import test_app

PDF = b"%PDF-1.4\n% test rule book\n"


class ResourceStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.team = self.store.list_teams()[0]["id"]
        self.other = self.store.add_team({"name": "Other 14U"})["id"]
        self.ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": self.team})["id"]
        self.bea = self.store.add_player({"name": "Bea", "position": "Catcher", "team_id": self.team})["id"]
        self.zoe = self.store.add_player({"name": "Zoe", "position": "Shortstop", "team_id": self.other})["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def upload(self, name: str = "Rules 2027.pdf", data: bytes = PDF, **meta) -> dict:
        meta = {"category": "rulebook", "team_id": self.team, "file_name": name, **meta}
        return self.store.add_resource_file(meta, io.BytesIO(data), len(data), None, "Coach")

    def player_session(self, pid: str) -> dict:
        return {"role": "player", "player_id": pid}

    def test_upload_link_edit_and_delete(self) -> None:
        doc = self.upload()
        self.assertEqual((doc["title"], doc["kind"], doc["file_ext"], doc["file_size"]), ("Rules 2027", "file", "pdf", len(PDF)))
        self.assertNotIn("stored", doc)
        path, _info = self.store.resource_file(doc["id"], {"role": "coach"})
        self.assertEqual(path.read_bytes(), PDF)
        link = self.store.add_resource_link(
            {"title": "Pitching drills", "category": "training", "url": "youtube.com/watch?v=abc"}, None, "Coach"
        )
        self.assertEqual(link["url"], "https://youtube.com/watch?v=abc")
        self.assertEqual(link["team_id"], "")
        edited = self.store.update_resource(
            link["id"], {"title": "Pitching drills (new)", "category": "training", "url": "https://example.com/v"}, None
        )
        self.assertEqual((edited["title"], edited["url"]), ("Pitching drills (new)", "https://example.com/v"))
        self.store.delete_resource(doc["id"], None, "Coach")
        self.assertTrue(path.exists())
        self.assertEqual([r["id"] for r in self.store.list_resources({"role": "coach"})], [link["id"]])
        self.store.purge_resource(doc["id"], None)
        self.assertFalse(path.exists())

    def test_recently_deleted_restore_purge_and_expiry(self) -> None:
        doc = self.upload(category="waiver", name="Waiver.pdf")
        self.store.share_resource(doc["id"], {"audience": "team", "notify": False}, None, "Coach")
        path, _info = self.store.resource_file(doc["id"], {"role": "coach"})
        deleted = self.store.delete_resource(doc["id"], None, "Robin")
        self.assertEqual(deleted["deleted_by"], "Robin")
        # Players lose access straight away; staff can still open it from the bin.
        self.assertEqual(self.store.list_resources(self.player_session(self.ava)), [])
        with self.assertRaises(KeyError):
            self.store.resource_file(doc["id"], self.player_session(self.ava))
        self.store.resource_file(doc["id"], {"role": "coach"})
        with self.assertRaises(KeyError):
            self.store.flag_resource(doc["id"], {"flagged": True}, None, "Coach")
        with self.assertRaises(KeyError):
            self.store.purge_resource(self.upload()["id"], None)
        bin_ = self.store.list_deleted_resources({"role": "coach"})
        self.assertEqual([r["id"] for r in bin_], [doc["id"]])
        self.assertTrue(bin_[0]["purge_at"] > bin_[0]["deleted_at"])

        restored = self.store.restore_resource(doc["id"], None)
        self.assertNotIn("deleted_at", restored)
        self.assertEqual(restored["shared"], "team")
        self.assertEqual(len(self.store.list_resources(self.player_session(self.ava))), 1)
        with self.assertRaises(KeyError):
            self.store.restore_resource(doc["id"], None)

        self.store.delete_resource(doc["id"], None, "Coach")
        later = datetime.now(timezone.utc) + timedelta(days=app.RESOURCE_RETENTION_DAYS - 1)
        self.assertEqual(self.store.purge_expired_resources(later), 0)
        later = datetime.now(timezone.utc) + timedelta(days=app.RESOURCE_RETENTION_DAYS, minutes=1)
        self.assertEqual(self.store.purge_expired_resources(later), 1)
        self.assertFalse(path.exists())
        self.assertEqual(self.store.list_deleted_resources({"role": "coach"}), [])

        other = self.upload(name="Other.pdf")
        self.store.delete_resource(other["id"], None, "Coach")
        self.assertEqual(self.store.empty_deleted_resources(None), 1)
        self.assertEqual(self.store.list_deleted_resources({"role": "coach"}), [])

    def test_validation(self) -> None:
        for name in ("page.html", "logo.svg", "script.js", "noext"):
            with self.assertRaises(ValueError):
                self.upload(name)
        with self.assertRaises(ValueError):
            self.upload(category="nope")
        self.assertEqual(self.upload(name="Uniform order.pdf", category="equipment")["category"], "equipment")
        with self.assertRaises(ValueError):
            self.upload(data=b"")
        for url in ("javascript:alert(1)", "file:///etc/passwd", ""):
            with self.assertRaises(ValueError):
                self.store.add_resource_link({"title": "x", "category": "link", "url": url}, None, "Coach")
        self.assertFalse(list(self.store.resource_dir.glob("*.part")) if self.store.resource_dir.exists() else [])

    def test_custom_categories(self) -> None:
        added = self.store.add_resource_category({"library": "resources", "label": "Tournament info"}, "Coach")
        self.assertEqual(added["category"], {"id": "x-tournament-info", "label": "Tournament info"})
        again = self.store.add_resource_category({"label": "  tournament INFO "}, "Coach")
        self.assertEqual((again["category"]["id"], len(again["categories"])), ("x-tournament-info", 1))
        with self.assertRaises(ValueError):
            self.store.add_resource_category({"label": "rule book"}, "Coach")
        with self.assertRaises(ValueError):
            self.store.add_resource_category({"label": "  "}, "Coach")
        with self.assertRaises(ValueError):
            self.store.add_resource_category({"label": "x" * 41}, "Coach")
        drills = self.store.add_resource_category({"library": "drills", "label": "Baserunning"}, "Coach")
        self.assertEqual([c["id"] for c in drills["categories"]], ["x-baserunning"])
        self.assertEqual(self.store.list_resource_categories("resources"), [{**added["category"], "count": 0}])

        doc = self.upload(category="x-tournament-info")
        self.assertEqual(doc["category"], "x-tournament-info")
        with self.assertRaises(ValueError):
            self.upload(category="x-baserunning")
        reloaded = app.Store(Path(self.tmp.name) / "data.json")
        self.assertEqual(reloaded.list_resource_categories("drills"), [{"id": "x-baserunning", "label": "Baserunning", "count": 0}])

    def test_rename_custom_category(self) -> None:
        cat = self.store.add_resource_category({"label": "Tournament info"}, "Coach")["category"]
        self.store.add_resource_category({"label": "Travel"}, "Coach")
        doc = self.upload(category=cat["id"])
        renamed = self.store.rename_resource_category(cat["id"], {"library": "resources", "label": "  Tournaments "})
        self.assertEqual((renamed["category"], renamed["old_label"]), ({"id": cat["id"], "label": "Tournaments"}, "Tournament info"))
        self.assertEqual(self.store.list_resources({"role": "coach"})[0]["category"], doc["category"])
        self.assertEqual(self.store.list_resource_categories()[0], {"id": cat["id"], "label": "Tournaments", "count": 1})
        self.store.rename_resource_category(cat["id"], {"label": "TOURNAMENTS"})
        for label in ("travel", "Rule book", " "):
            with self.subTest(label=label), self.assertRaises(ValueError):
                self.store.rename_resource_category(cat["id"], {"label": label})
        with self.assertRaises(KeyError):
            self.store.rename_resource_category("x-missing", {"label": "Anything"})
        with self.assertRaises(KeyError):
            self.store.rename_resource_category(cat["id"], {"library": "drills", "label": "Anything"})

    def test_delete_custom_category_moves_its_resources(self) -> None:
        cat = self.store.add_resource_category({"label": "Tournament info"}, "Coach")["category"]
        other = self.store.add_resource_category({"label": "Travel"}, "Coach")["category"]
        keep = self.upload(category=cat["id"], name="Bracket.pdf")
        binned = self.upload(category=cat["id"], name="Old bracket.pdf")
        self.store.delete_resource(binned["id"], None, "Coach")
        self.assertEqual(self.store.list_resource_categories()[0]["count"], 2)
        for move_to in ("", cat["id"], "x-missing", "hitting"):
            with self.subTest(move_to=move_to), self.assertRaises(ValueError):
                self.store.delete_resource_category(cat["id"], {"move_to": move_to})
        result = self.store.delete_resource_category(cat["id"], {"move_to": other["id"]})
        self.assertEqual((result["deleted"], result["moved"], result["moved_to"]), ("Tournament info", 2, other["id"]))
        self.assertEqual([c["id"] for c in result["categories"]], [other["id"]])
        self.assertEqual(self.store.list_resources({"role": "coach"})[0]["id"], keep["id"])
        self.assertEqual({r["category"] for r in self.store.data["resources"] if r["id"] in (keep["id"], binned["id"])}, {other["id"]})
        empty = self.store.delete_resource_category(other["id"], {"move_to": "other"})
        self.assertEqual(empty["moved"], 2)
        lonely = self.store.add_resource_category({"label": "Empty"}, "Coach")["category"]
        self.assertEqual(self.store.delete_resource_category(lonely["id"], {})["moved"], 0)
        self.assertEqual(self.store.list_resource_categories(), [])

    def test_deleted_drill_category_cant_move_drills_into_plans(self) -> None:
        cat = self.store.add_resource_category({"library": "drills", "label": "Bunting"}, "Coach")["category"]
        self.store.add_resource_link({"library": "drills", "title": "Bunt ladder", "category": cat["id"], "url": "https://x.org/b"}, None, "Coach")
        for plan in app.PLAN_CATEGORIES:
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                self.store.delete_resource_category(cat["id"], {"library": "drills", "move_to": plan})
        self.assertEqual(self.store.delete_resource_category(cat["id"], {"library": "drills", "move_to": "hitting"})["moved"], 1)

    def test_custom_category_limit_and_unique_ids(self) -> None:
        first = self.store.add_resource_category({"label": "Team info!"}, "Coach")["category"]
        second = self.store.add_resource_category({"label": "Team info?"}, "Coach")["category"]
        self.assertEqual((first["id"], second["id"]), ("x-team-info", "x-team-info-2"))
        for n in range(app.MAX_CUSTOM_CATEGORIES - 2):
            self.store.add_resource_category({"label": f"Extra {n}"}, "Coach")
        with self.assertRaises(ValueError):
            self.store.add_resource_category({"label": "One too many"}, "Coach")

    def test_share_with_team_and_players_sends_messages(self) -> None:
        doc = self.upload(category="waiver", name="Medical waiver.pdf")
        self.assertEqual(self.store.list_resources(self.player_session(self.ava)), [])
        with self.assertRaises(KeyError):
            self.store.resource_file(doc["id"], self.player_session(self.ava))

        shared = self.store.share_resource(doc["id"], {"audience": "team", "message": "Due Friday"}, None, "Coach")
        self.assertEqual((shared["shared"], shared["notified"], shared["audience_count"]), ("team", 2, 2))
        message = self.store.data["messages"][-1]
        self.assertIn('"Medical waiver"', message["body"])
        self.assertIn("Due Friday", message["body"])
        self.assertEqual(len(self.store.messages_for_player(self.ava)), 1)
        self.assertEqual(self.store.messages_for_player(self.zoe), [])
        # A player on another team never sees a team-only resource.
        self.assertEqual(self.store.list_resources(self.player_session(self.zoe)), [])

        seen = self.store.list_resources(self.player_session(self.ava))[0]
        self.assertFalse(seen["seen"])
        self.assertNotIn("seen_by", seen)
        self.store.mark_resource_seen(doc["id"], self.ava)
        coach_view = self.store.list_resources({"role": "coach"})[0]
        self.assertEqual((coach_view["seen_count"], coach_view["seen_names"]), (1, ["Ava"]))

        self.store.share_resource(doc["id"], {"audience": "none"}, None, "Coach")
        self.assertEqual(self.store.list_resources(self.player_session(self.ava)), [])
        shared = self.store.share_resource(doc["id"], {"audience": "players", "player_ids": [self.bea], "notify": False}, None, "Coach")
        self.assertEqual((shared["audience_count"], shared["notified"]), (1, 0))
        self.assertEqual(len(self.store.list_resources(self.player_session(self.bea))), 1)
        self.assertEqual(self.store.list_resources(self.player_session(self.ava)), [])
        with self.assertRaises(ValueError):
            self.store.share_resource(doc["id"], {"audience": "players", "player_ids": [self.zoe]}, None, "Coach")
        with self.assertRaises(KeyError):
            self.store.mark_resource_seen(doc["id"], self.ava)

    def test_flag_pin_and_staff_scope(self) -> None:
        doc = self.upload()
        flagged = self.store.flag_resource(doc["id"], {"flagged": True, "note": "2026 version, check for 2027"}, None, "Robin")
        self.assertEqual((flagged["flagged"], flagged["flag_note"], flagged["flagged_by"]), (True, "2026 version, check for 2027", "Robin"))
        cleared = self.store.flag_resource(doc["id"], {"flagged": False, "note": "ignored"}, None, "Coach")
        self.assertEqual((cleared["flagged"], cleared["flag_note"]), (False, ""))
        link = self.store.add_resource_link({"title": "A league site", "category": "league", "url": "https://x.org"}, None, "Coach")
        self.store.pin_resource(doc["id"], {"pinned": True}, None)
        self.assertEqual([r["id"] for r in self.store.list_resources({"role": "coach"})], [doc["id"], link["id"]])

        other_doc = self.upload(team_id=self.other, name="Other.pdf")
        scope = {self.team}
        with self.assertRaises(KeyError):
            self.store.delete_resource(other_doc["id"], scope)
        with self.assertRaises(KeyError):
            self.store.resource_file(other_doc["id"], {"role": "staff", "staff_id": "nobody"})
        with self.assertRaises(PermissionError):
            self.store.add_resource_link({"title": "x", "category": "link", "url": "https://x.org"}, scope, "Robin")


class StarterResourceTests(unittest.TestCase):
    def test_starter_set_added_once_and_deletions_stick(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.json"
            store = app.Store(path)
            self.assertEqual(store.seed_starter_resources(), len(app.STARTER_RESOURCES))
            listed = store.list_resources({"role": "coach"})
            titles = [r["title"] for r in listed]
            self.assertIn("2026 USA Softball Official Rule Book", titles)
            self.assertIn("All Star Tournaments (AST) Fastpitch Rules 2026", titles)
            self.assertTrue(all(r["kind"] == "link" and r["url"].startswith("https://") for r in listed))
            self.assertTrue(all(r["shared"] == "none" and r["team_id"] == "" for r in listed))
            self.assertEqual([r["pinned"] for r in listed[:2]], [True, True])
            bats = next(r for r in listed if r["title"] == "USA Softball Certified Bats & Equipment")
            self.assertEqual(bats["category"], "equipment")
            self.assertEqual(store.seed_starter_resources(), 0)
            store.delete_resource(listed[0]["id"], None)
            reopened = app.Store(path)
            self.assertEqual(reopened.seed_starter_resources(), 0)
            self.assertEqual(len(reopened.list_resources({"role": "coach"})), len(app.STARTER_RESOURCES) - 1)


class ResourceHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    login_staff = test_app.HttpTests.login_staff
    give_player_login = test_app.HttpTests.give_player_login
    make_staff = test_app.HttpTests.make_staff
    sign_out = test_app.HttpTests.sign_out

    def test_rename_and_delete_categories_over_http(self) -> None:
        _s, added = self.call("POST", "/api/resources/categories", {"label": "Tournament info"})
        cat = added["category"]["id"]
        status, renamed = self.call("PUT", f"/api/resources/categories/{cat}", {"label": "Tournaments"})
        self.assertEqual((status, renamed["category"]["label"]), (200, "Tournaments"))
        status, missing = self.call("PUT", "/api/resources/categories/x-nope", {"label": "Anything"})
        self.assertEqual(status, 404, missing)
        status, listing = self.call("GET", "/api/resources")
        self.assertEqual(listing["categories"], [{"id": cat, "label": "Tournaments", "count": 0}])
        status, gone = self.call("POST", f"/api/resources/categories/{cat}/delete", {})
        self.assertEqual((status, gone["deleted"]), (200, "Tournaments"))
        status, overview = self.call("GET", "/api/support")
        actions = [(e.get("action"), e.get("subject")) for e in overview["activity"]]
        self.assertIn(("Renamed a resource category", "Tournament info → Tournaments"), actions)
        self.assertIn(("Deleted a resource category", "Tournaments"), actions)

        _s, teams = self.call("GET", "/api/teams")
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": teams["teams"][0]["id"]})
        _s, again = self.call("POST", "/api/resources/categories", {"label": "Travel"})
        self.give_player_login(ava["id"], "ava7", "player-pass")
        self.sign_out()
        self.login_player("ava7", "player-pass")
        travel = again["category"]["id"]
        status, _ = self.call("PUT", f"/api/resources/categories/{travel}", {"label": "Mine"})
        self.assertEqual(status, 403)
        status, _ = self.call("POST", f"/api/resources/categories/{travel}/delete", {})
        self.assertEqual(status, 403)

    def test_upload_share_download_and_permissions(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        team = teams["teams"][0]["id"]
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": team})
        query = f"?category=rulebook&team_id={team}&title={quote('Rule book')}&file_name={quote('Rules.pdf')}"
        status, doc = self.call("POST", "/api/resources/upload" + query, raw=PDF)
        self.assertEqual(status, 201, doc)
        status, bad = self.call("POST", "/api/resources/upload?category=other&file_name=x.html", raw=b"<script>")
        self.assertEqual(status, 400, bad)
        status, body = self.call("GET", f"/api/resources/{doc['id']}/file")
        self.assertEqual((status, body), (200, PDF.decode()))

        self.give_player_login(ava["id"], "ava7", "player-pass")
        self.sign_out()
        self.login_player("ava7", "player-pass")
        status, listing = self.call("GET", "/api/resources")
        self.assertEqual((status, listing["resources"]), (200, []))
        status, _ = self.call("GET", f"/api/resources/{doc['id']}/file")
        self.assertEqual(status, 404)
        status, _ = self.call("POST", "/api/resources", {"title": "x", "category": "link", "url": "https://x.org"})
        self.assertEqual(status, 403)
        status, _ = self.call("POST", f"/api/resources/{doc['id']}/share", {"audience": "team"})
        self.assertEqual(status, 403)

        self.sign_out()
        self.login_coach()
        status, shared = self.call("POST", f"/api/resources/{doc['id']}/share", {"audience": "team"})
        self.assertEqual((status, shared["notified"]), (200, 1))
        self.sign_out()
        self.login_player("ava7", "player-pass")
        status, listing = self.call("GET", "/api/resources")
        self.assertEqual([r["id"] for r in listing["resources"]], [doc["id"]])
        status, _ = self.call("GET", f"/api/resources/{doc['id']}/file")
        self.assertEqual(status, 200)
        status, _ = self.call("POST", f"/api/resources/{doc['id']}/seen", {})
        self.assertEqual(status, 200)
        status, inbox = self.call("GET", "/api/messages")
        self.assertIn("Rule book", inbox["messages"][0]["body"])
        status, _ = self.call("DELETE", f"/api/resources/{doc['id']}")
        self.assertEqual(status, 403)

        self.sign_out()
        self.login_coach()
        status, listing = self.call("GET", "/api/resources")
        self.assertEqual(listing["resources"][0]["seen_count"], 1)
        status, flagged = self.call("POST", f"/api/resources/{doc['id']}/flag", {"flagged": True, "note": "Old"})
        self.assertEqual((status, flagged["flagged"]), (200, True))
        status, _ = self.call("PUT", f"/api/resources/{doc['id']}", {"title": "Rules 2027", "category": "rulebook", "team_id": team})
        self.assertEqual(status, 200)
        status, _ = self.call("DELETE", f"/api/resources/{doc['id']}")
        self.assertEqual(status, 200)
        status, trash = self.call("GET", "/api/resources/deleted")
        self.assertEqual((status, [r["id"] for r in trash["resources"]], trash["retention_days"]), (200, [doc["id"]], 30))
        status, restored = self.call("POST", f"/api/resources/{doc['id']}/restore", {})
        self.assertEqual((status, restored["id"]), (200, doc["id"]))
        self.call("DELETE", f"/api/resources/{doc['id']}")
        status, _ = self.call("DELETE", f"/api/resources/{doc['id']}/permanent")
        self.assertEqual(status, 200)
        status, _ = self.call("POST", f"/api/resources/{doc['id']}/restore", {})
        self.assertEqual(status, 404)
        status, emptied = self.call("DELETE", "/api/resources/deleted")
        self.assertEqual((status, emptied["removed"]), (200, 0))

    def test_custom_category_endpoint(self) -> None:
        status, out = self.call("POST", "/api/resources/categories", {"library": "resources", "label": "Travel"})
        self.assertEqual((status, out["category"]["id"]), (201, "x-travel"), out)
        status, bad = self.call("POST", "/api/resources/categories", {"label": "Link"})
        self.assertEqual(status, 400, bad)
        status, doc = self.call("POST", "/api/resources", {"title": "Hotel list", "category": "x-travel", "url": "https://x.org"})
        self.assertEqual(status, 201, doc)
        status, listing = self.call("GET", "/api/resources")
        self.assertEqual(listing["categories"], [{"id": "x-travel", "label": "Travel", "count": 1}])

        _s, teams = self.call("GET", "/api/teams")
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": teams["teams"][0]["id"]})
        self.give_player_login(ava["id"], "ava7", "player-pass")
        self.sign_out()
        self.login_player("ava7", "player-pass")
        status, _ = self.call("POST", "/api/resources/categories", {"label": "Mine"})
        self.assertEqual(status, 403)

    def test_page_has_resource_dialogs(self) -> None:
        status, html = self.call("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn('id="resource-modal"', html)
        self.assertIn('id="resource-share-modal"', html)


if __name__ == "__main__":
    unittest.main()
