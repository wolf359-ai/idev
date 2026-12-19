#!/usr/bin/env python3
"""Saved locations: fields and venues picked on events and tryouts."""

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

PARK = {
    "name": "Central Park",
    "address": "1200 Park Ave, Springfield",
    "fields": ["Field 1", "Field 3", " field 3 ", ""],
    "phone": "(555) 201-4410",
    "directions": "Lot B is closest to Field 3.",
    "staff_notes": "Shed code 4417.",
}


def practice(team_id: str, **extra) -> dict:
    return {"team_id": team_id, "type": "practice", "title": "Practice", "date": "2027-01-05", "start_time": "18:00", "end_time": "20:00", **extra}


def game(uid: str, location: str) -> dict:
    return {
        "external_uid": uid, "type": "game", "title": "vs. Hawks", "date": "2027-01-09", "end_date": "2027-01-09",
        "all_day": False, "start_time": "10:00", "end_time": "12:00", "location": location, "notes": "", "cancelled": False,
    }


class LocationStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.team = self.store.data["teams"][0]["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def add_park(self) -> dict:
        return self.store.save_location(dict(PARK))["location"]

    def test_saves_a_location_with_tidy_fields(self) -> None:
        loc = self.add_park()
        self.assertEqual(loc["fields"], ["Field 1", "Field 3"])
        self.assertEqual((loc["staff_notes"], loc["uses"]), ("Shed code 4417.", 0))
        with self.assertRaisesRegex(ValueError, "already a location called"):
            self.store.save_location(dict(PARK, name="central  park"))
        with self.assertRaisesRegex(ValueError, "Name is required"):
            self.store.save_location(dict(PARK, name=" "))
        with self.assertRaisesRegex(ValueError, "at most"):
            self.store.save_location(dict(PARK, name="Big complex", fields=[f"Field {n}" for n in range(40)]))

    def test_event_picks_a_saved_place_and_field(self) -> None:
        loc = self.add_park()
        event = self.store.add_event(practice(self.team, location_id=loc["id"], field="field 3"), None)
        self.assertEqual((event["location"], event["location_id"], event["field"]), ("Central Park · Field 3", loc["id"], "Field 3"))
        with self.assertRaisesRegex(ValueError, "Pick one of the fields"):
            self.store.add_event(practice(self.team, location_id=loc["id"], field="Field 9"), None)
        with self.assertRaisesRegex(ValueError, "was deleted"):
            self.store.update_event(event["id"], practice(self.team, location_id="place-gone12345"), None)
        self.assertEqual(self.store._event_unlocked(event["id"])["location"], "Central Park · Field 3")

        typed = self.store.update_event(event["id"], practice(self.team, location="1200 Park Ave, Springfield"), None)
        self.assertEqual((typed["location"], typed["location_id"]), ("Central Park", loc["id"]))
        self.assertNotIn("field", typed)
        plain = self.store.update_event(event["id"], practice(self.team, location="Somewhere else"), None)
        self.assertEqual(plain["location"], "Somewhere else")
        self.assertNotIn("location_id", plain)

    def test_typed_place_can_be_saved_from_the_event_form(self) -> None:
        event = self.store.add_event(practice(self.team, location="Oak Grove Park", save_location=True, location_address="9 Oak St"), None)
        [loc] = self.store.list_locations(None, True)
        self.assertEqual((loc["name"], loc["address"], loc["uses"]), ("Oak Grove Park", "9 Oak St", 1))
        self.assertEqual(event["location_id"], loc["id"])

    def test_rename_updates_events_and_delete_keeps_their_text(self) -> None:
        loc = self.add_park()
        event = self.store.add_event(practice(self.team, location_id=loc["id"], field="Field 1"), None)
        self.store.save_location(dict(PARK, name="Memorial Park"), loc["id"])
        self.assertEqual(self.store._event_unlocked(event["id"])["location"], "Memorial Park · Field 1")
        result = self.store.delete_location(loc["id"])
        self.assertEqual(result, {"name": "Memorial Park", "unlinked": 1})
        kept = self.store._event_unlocked(event["id"])
        self.assertEqual(kept["location"], "Memorial Park · Field 1")
        self.assertNotIn("location_id", kept)
        self.assertEqual(self.store.list_locations(None, True), [])

    def test_gamechanger_games_link_by_name_and_keep_their_wording(self) -> None:
        loc = self.add_park()
        with self.store.lock:
            self.store._apply_calendar_unlocked(self.team, [game("g1", "central park"), game("g2", "Twin Creeks, 4500 Creek Pkwy")], False)
        games = {e["external_uid"]: e for e in self.store.data["events"]}
        self.assertEqual((games["g1"]["location"], games["g1"]["location_id"]), ("central park", loc["id"]))
        self.assertNotIn("location_id", games["g2"])

        saved = self.store.save_location({"name": "Twin Creeks", "address": "4500 Creek Pkwy", "link": "Twin Creeks, 4500 Creek Pkwy"})
        self.assertEqual(saved["linked"], 1)
        self.assertEqual(games["g2"]["location"], "Twin Creeks, 4500 Creek Pkwy")
        with self.store.lock:
            self.store._apply_calendar_unlocked(self.team, [game("g2", "Twin Creeks, 4500 Creek Pkwy"), game("g3", "Twin Creeks, 4500 Creek Pkwy")], False)
        self.assertEqual({e["external_uid"]: e.get("location_id") for e in self.store.data["events"]}["g3"], saved["location"]["id"])

    def test_tryouts_use_the_same_list(self) -> None:
        loc = self.add_park()
        tryout = self.store.save_tryout({"name": "Spring tryouts", "location_id": loc["id"]}, None, "Coach")
        self.assertEqual((tryout["location"], tryout["location_id"]), ("Central Park", loc["id"]))
        public = self.store.public_tryout(self.store._tryouts_unlocked()[0]["signup_token"])
        self.assertEqual((public["location"], public["address"]), ("Central Park", "1200 Park Ave, Springfield"))
        self.store.save_location(dict(PARK, name="Memorial Park"), loc["id"])
        self.assertEqual(self.store._tryouts_unlocked()[0]["location"], "Memorial Park")

    def test_families_only_get_places_their_events_use_without_staff_notes(self) -> None:
        loc = self.add_park()
        self.store.save_location(dict(PARK, name="Lincoln High"))
        self.store.add_event(practice(self.team, location_id=loc["id"]), None)
        [view] = self.store.list_locations(None, False, {loc["id"]})
        self.assertEqual(view["phone"], "(555) 201-4410")
        self.assertNotIn("staff_notes", view)
        self.assertNotIn("uses", view)

    def test_locations_survive_a_reload(self) -> None:
        loc = self.add_park()
        again = app.Store(self.store.path)
        self.assertEqual([x["id"] for x in again.list_locations(None, True)], [loc["id"]])


class LocationHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_staff = test_app.HttpTests.login_staff
    login_player = test_app.HttpTests.login_player
    make_staff = test_app.HttpTests.make_staff
    give_player_login = test_app.HttpTests.give_player_login
    sign_out = test_app.HttpTests.sign_out

    def test_staff_manage_locations_and_families_see_them_on_events(self) -> None:
        status, created = self.call("POST", "/api/locations", dict(PARK))
        self.assertEqual(status, 201, created)
        loc = created["location"]
        _s, teams = self.call("GET", "/api/teams")
        team_id = teams["teams"][0]["id"]
        status, event = self.call("POST", "/api/events", practice(team_id, location_id=loc["id"], field="Field 3"))
        self.assertEqual(status, 201, event)
        status, changed = self.call("PUT", f"/api/locations/{loc['id']}", dict(PARK, phone=""))
        self.assertEqual((status, changed["location"]["uses"]), (200, 1), changed)
        self.assertEqual(app.support_action("POST", "/api/locations"), "Added a location")

        _s, player = self.call("POST", "/api/players", {"name": "Alex Rivera", "position": "Shortstop", "team_id": team_id})
        self.give_player_login(player["id"], "alexr", "player-pass")
        status, _ = self.call("POST", "/api/locations", dict(PARK, name="Lincoln High"))
        self.assertEqual(status, 201)

        self.sign_out()
        self.login_player("alexr", "player-pass")
        status, events = self.call("GET", "/api/events?from=2027-01-01&to=2027-01-31")
        self.assertEqual(status, 200, events)
        self.assertEqual([x["name"] for x in events["locations"]], ["Central Park"])
        self.assertNotIn("staff_notes", events["locations"][0])
        status, listed = self.call("GET", "/api/locations")
        self.assertEqual((status, [x["name"] for x in listed["locations"]]), (200, ["Central Park"]))
        self.assertEqual(self.call("POST", "/api/locations", dict(PARK, name="Sneaky"))[0], 403)
        self.assertEqual(self.call("DELETE", f"/api/locations/{loc['id']}")[0], 403)

    def test_read_only_staff_see_notes_but_cannot_change_places(self) -> None:
        status, created = self.call("POST", "/api/locations", dict(PARK))
        self.assertEqual(status, 201, created)
        self.make_staff("Robin", "Read-only", "robin-pass")
        self.sign_out()
        self.login_staff("Robin", "robin-pass")
        status, listed = self.call("GET", "/api/locations")
        self.assertEqual((status, listed["locations"][0]["staff_notes"]), (200, "Shed code 4417."))
        self.assertEqual(self.call("PUT", f"/api/locations/{created['location']['id']}", dict(PARK))[0], 403)


if __name__ == "__main__":
    unittest.main()
