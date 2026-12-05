import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app  # noqa: E402
import test_app  # noqa: E402
import test_parents  # noqa: E402


class TryoutTests(unittest.TestCase):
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

    def make_tryout(self) -> dict:
        status, tryout = self.call("POST", "/api/tryouts", {"name": "Spring 12U tryouts", "date": "2027-02-06", "location": "Field 2"})
        self.assertEqual(status, 201, tryout)
        return tryout

    def test_public_signup_checkin_and_bibs(self) -> None:
        tryout = self.make_tryout()
        token = tryout["signup_token"]
        self.assertEqual([i["name"] for i in tryout["rubric"]][:2], ["Hitting", "Fielding"])
        self.sign_out()
        status, info = self.call("GET", f"/api/public/tryout?t={token}")
        self.assertEqual((status, info["name"], info["open"]), (200, "Spring 12U tryouts", True), info)
        status, _ = self.call("GET", "/api/public/tryout?t=not-a-real-token")
        self.assertEqual(status, 404)
        form = {"name": "Rae Lopez", "birth_year": 2014, "positions": "SS, P", "parent_name": "Ana Lopez", "email": "ana@example.com"}
        status, done = self.call("POST", f"/api/public/tryout?t={token}", form)
        self.assertEqual(status, 201, done)
        self.call("POST", f"/api/public/tryout?t={token}", form)
        status, _ = self.call("POST", f"/api/public/tryout?t={token}", {"name": "No Contact", "parent_name": "X"})
        self.assertEqual(status, 400)
        status, _ = self.call("GET", f"/api/tryouts/{tryout['id']}")
        self.assertIn(status, (401, 403))

        self.login_coach()
        _s, team = self.call("POST", "/api/teams", {"name": "12U"})
        pid = self.store.add_player({"name": "Ava Chen", "team_id": team["id"], "position": "Pitcher"})["id"]
        status, added = self.call("POST", f"/api/tryouts/{tryout['id']}/entries", {"player_ids": [pid]})
        self.assertEqual((status, added["added"]), (201, 1), added)
        status, detail = self.call("GET", f"/api/tryouts/{tryout['id']}")
        self.assertEqual(sorted((e["name"], e["source"]) for e in detail["entries"]), [("Ava Chen", "returning"), ("Rae Lopez", "signup")])
        first, second = detail["entries"]
        status, e1 = self.call("PUT", f"/api/tryouts/{tryout['id']}/entries/{first['id']}", {"checked_in": True})
        status, e2 = self.call("PUT", f"/api/tryouts/{tryout['id']}/entries/{second['id']}", {"checked_in": True})
        self.assertEqual(sorted([e1["bib"], e2["bib"]]), [1, 2])
        status, _ = self.call("PUT", f"/api/tryouts/{tryout['id']}/entries/{second['id']}", {"bib": e1["bib"]})
        self.assertEqual(status, 400)

        self.call("PUT", f"/api/tryouts/{tryout['id']}", {"signup_open": False})
        self.sign_out()
        status, _ = self.call("POST", f"/api/public/tryout?t={token}", {**form, "name": "Late Kid"})
        self.assertEqual(status, 400)

    def test_scores_average_flag_disagreement_and_keep_notes_private(self) -> None:
        tryout = self.make_tryout()
        tid = tryout["id"]
        hitting, fielding = tryout["rubric"][0]["id"], tryout["rubric"][1]["id"]
        sixty = tryout["rubric"][-1]["id"]
        _s, _ = self.call("POST", f"/api/tryouts/{tid}/entries", {"name": "Rae Lopez", "email": "ana@example.com"})
        entry = self.call("GET", f"/api/tryouts/{tid}")[1]["entries"][0]
        status, _ = self.call("PUT", f"/api/tryouts/{tid}/entries/{entry['id']}/score", {"scores": {hitting: 5, fielding: 4, sixty: 8.4}, "note": "Quick hands"})
        self.assertEqual(status, 200)
        status, _ = self.call("PUT", f"/api/tryouts/{tid}/entries/{entry['id']}/score", {"scores": {hitting: 7}})
        self.assertEqual(status, 400)

        self.make_staff("Morgan", "Manager", "manager-pass")
        self.make_staff("Robin", "Read-only", "robin-pass")
        self.sign_out()
        self.login_staff("Morgan", "manager-pass")
        status, mine = self.call("GET", f"/api/tryouts/{tid}")
        self.assertIsNone(mine["entries"][0]["mine"])
        self.call("PUT", f"/api/tryouts/{tid}/entries/{entry['id']}/score", {"scores": {hitting: 2, fielding: 4}})
        status, detail = self.call("GET", f"/api/tryouts/{tid}")
        row = detail["entries"][0]
        self.assertEqual((row["evaluators"], row["averages"][hitting], row["averages"][sixty], row["overall"]), (2, 3.5, 8.4, 3.75))
        self.assertEqual(row["disagree"], ["Hitting"])
        self.assertEqual(row["evaluations"][0]["note"], "Quick hands")

        self.sign_out()
        self.login_staff("Robin", "robin-pass")
        status, _ = self.call("GET", f"/api/tryouts/{tid}")
        self.assertEqual(status, 200)
        status, _ = self.call("PUT", f"/api/tryouts/{tid}/entries/{entry['id']}/score", {"scores": {hitting: 3}})
        self.assertEqual(status, 403)

        self.sign_out()
        self.login_coach()
        _s, team = self.call("POST", "/api/teams", {"name": "12U"})
        pid = self.store.add_player({"name": "Ava Chen", "team_id": team["id"], "position": "Pitcher"})["id"]
        user, password = self.give_player_login(pid, "ava1", "ava-pass-1")
        self.sign_out()
        self.login_player(user, password)
        status, _ = self.call("GET", "/api/tryouts")
        self.assertEqual(status, 403)
        status, _ = self.call("GET", f"/api/tryouts/{tid}")
        self.assertEqual(status, 403)

    def test_reports_include_tryout_analysis_without_notes(self) -> None:
        tryout = self.make_tryout()
        tid = tryout["id"]
        hitting = tryout["rubric"][0]["id"]
        self.call("POST", f"/api/tryouts/{tid}/entries", {"name": "Rae Lopez", "positions": "SS, P"})
        self.call("POST", f"/api/tryouts/{tid}/entries", {"name": "Dee Fox"})
        entries = self.call("GET", f"/api/tryouts/{tid}")[1]["entries"]
        rae = next(e for e in entries if e["name"] == "Rae Lopez")
        self.call("PUT", f"/api/tryouts/{tid}/entries/{rae['id']}", {"checked_in": True, "offer_status": "accepted"})
        self.call("PUT", f"/api/tryouts/{tid}/entries/{rae['id']}/score", {"scores": {hitting: 4}, "note": "Private note"})
        status, data = self.call("GET", "/api/reports?days=30")
        self.assertEqual(status, 200)
        found = next(t for t in data["tryouts"] if t["id"] == tid)
        row = next(e for e in found["entries"] if e["name"] == "Rae Lopez")
        self.assertEqual((row["overall"], row["checked_in"], row["offer"], row["evaluators"]), (4.0, True, "accepted", 1))
        self.assertEqual(len(found["entries"]), 2)
        self.assertNotIn("Private note", str(data))
        self.assertNotIn("evaluations", row)

    def test_rubric_is_custom(self) -> None:
        tryout = self.make_tryout()
        status, saved = self.call("PUT", f"/api/tryouts/{tryout['id']}", {"rubric": [{"name": "Pitch command", "kind": "score", "weight": 2}, {"name": "Pitch speed", "kind": "number", "unit": "mph"}]})
        self.assertEqual((status, [i["name"] for i in saved["rubric"]]), (200, ["Pitch command", "Pitch speed"]), saved)
        status, _ = self.call("PUT", f"/api/tryouts/{tryout['id']}", {"rubric": [{"name": "A"}, {"name": "a"}]})
        self.assertEqual(status, 400)
        status, _ = self.call("PUT", f"/api/tryouts/{tryout['id']}", {"rubric": []})
        self.assertEqual(status, 400)

    def test_offers_go_out_by_email_and_text(self) -> None:
        fake = test_parents.FakeNotifier()
        self.store.notifier = fake
        self.store.notify_async = False
        tryout = self.make_tryout()
        tid = tryout["id"]
        _s, team = self.call("POST", "/api/teams", {"name": "12U Gold"})
        self.call("POST", f"/api/tryouts/{tid}/entries", {"name": "Rae Lopez", "email": "ana@example.com", "phone": "555-123-4567"})
        self.call("POST", f"/api/tryouts/{tid}/entries", {"name": "Zed Kim"})
        entries = self.call("GET", f"/api/tryouts/{tid}")[1]["entries"]
        status, result = self.call("POST", f"/api/tryouts/{tid}/offers", {"entry_ids": [e["id"] for e in entries], "team_id": team["id"], "message": "Congratulations, {player} made {team}!"})
        self.assertEqual((status, result["sent"], result["skipped"]), (200, 1, ["Zed Kim"]), result)
        self.assertEqual(sorted(m[0] for m in fake.sent), ["email", "text"], fake.sent)
        self.assertIn("Rae made 12U Gold", next(m[2] for m in fake.sent if m[0] == "text"))
        rae = next(e for e in self.call("GET", f"/api/tryouts/{tid}")[1]["entries"] if e["name"] == "Rae Lopez")
        self.assertEqual((rae["offer"]["status"], rae["offer"]["team_name"]), ("offered", "12U Gold"))
        status, marked = self.call("PUT", f"/api/tryouts/{tid}/entries/{rae['id']}", {"offer_status": "accepted"})
        self.assertEqual(marked["offer"]["status"], "accepted")


if __name__ == "__main__":
    unittest.main()
