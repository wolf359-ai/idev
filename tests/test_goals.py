import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app  # noqa: E402
import test_app  # noqa: E402


class GoalTests(unittest.TestCase):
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

    def seed(self) -> None:
        status, team = self.call("POST", "/api/teams", {"name": "13U Gold"})
        self.team = team["id"]
        self.ava = self.store.add_player({"name": "Ava Chen", "team_id": self.team, "position": "Pitcher", "exit_velo": 55})["id"]
        self.skill = self.store.add_skill("Hitting")["id"]
        self.call("POST", f"/api/players/{self.ava}/ratings", {"skill_id": self.skill, "score": 3})

    def as_player(self) -> None:
        user, password = self.give_player_login(self.ava, "ava1", "ava-pass-1")
        self.sign_out()
        self.login_player(user, password)

    def test_coach_goals_track_progress(self) -> None:
        self.seed()
        status, goal = self.call("POST", f"/api/players/{self.ava}/goals", {"kind": "metric", "metric_key": "exit_velo", "target": 65})
        self.assertEqual(status, 201, goal)
        self.assertEqual((goal["title"], goal["start"], goal["approval"], goal["pct"]), ("Exit Velo 65 MPH", 55, "approved", 0))
        self.store.update_player(self.ava, {"exit_velo": 60})
        status, data = self.call("GET", f"/api/players/{self.ava}/goals")
        self.assertEqual(data["goals"][0]["pct"], 50)

        status, goal = self.call("POST", f"/api/players/{self.ava}/goals", {"kind": "skill", "skill_id": self.skill, "target": 4})
        self.assertEqual((status, goal["start"], goal["reached"]), (201, 3, False), goal)
        status, goal = self.call("POST", f"/api/players/{self.ava}/goals", {"kind": "free", "title": "Learn a changeup", "steps": [{"text": "Grip"}, {"text": "Throw 20 in a bullpen"}]})
        self.assertEqual((status, len(goal["steps"]), goal["pct"]), (201, 2, 0))
        status, goal = self.call("PUT", f"/api/players/{self.ava}/goals/{goal['id']}", {"steps": [{"id": goal["steps"][1]["id"], "done": True}]})
        self.assertEqual((status, [s["done"] for s in goal["steps"]], goal["pct"]), (200, [False, True], 50))

    def test_player_suggests_and_coach_approves(self) -> None:
        self.seed()
        status, coach_goal = self.call("POST", f"/api/players/{self.ava}/goals", {"kind": "free", "title": "Bunt for a hit", "steps": [{"text": "Square early"}]})
        self.as_player()
        status, mine = self.call("POST", f"/api/players/{self.ava}/goals", {"kind": "free", "title": "Steal 5 bases", "steps": [{"text": "Work on my lead"}]})
        self.assertEqual((status, mine["approval"], mine["origin"]), (201, "suggested", "player"), mine)
        step = coach_goal["steps"][0]
        status, done = self.call("PUT", f"/api/players/{self.ava}/goals/{coach_goal['id']}", {"steps": [{"id": step["id"], "done": True}]})
        self.assertEqual((status, done["pct"]), (200, 100), done)
        status, _ = self.call("PUT", f"/api/players/{self.ava}/goals/{coach_goal['id']}", {"title": "Something else"})
        self.assertEqual(status, 403)
        status, _ = self.call("PUT", f"/api/players/{self.ava}/goals/{coach_goal['id']}", {"steps": [{"id": step["id"], "text": "Rewritten"}]})
        self.assertEqual(status, 403)
        status, _ = self.call("PUT", f"/api/players/{self.ava}/goals/{mine['id']}", {"approval": "approved"})
        self.assertEqual(status, 403)
        status, _ = self.call("DELETE", f"/api/players/{self.ava}/goals/{coach_goal['id']}")
        self.assertEqual(status, 403)

        self.sign_out()
        self.login_coach()
        status, overview = self.call("GET", "/api/goals")
        self.assertEqual([g["title"] for g in overview["suggestions"]], ["Steal 5 bases"])
        status, ok = self.call("PUT", f"/api/players/{self.ava}/goals/{mine['id']}", {"approval": "approved", "title": "Steal 5 bases by May"})
        self.assertEqual((status, ok["approval"], ok["title"]), (200, "approved", "Steal 5 bases by May"))

    def test_self_rating_and_privacy_from_family(self) -> None:
        self.seed()
        self.as_player()
        status, entry = self.call("POST", f"/api/players/{self.ava}/self-ratings", {"skills": {self.skill: 5}, "checkin": {"effort": 4, "confidence": 3, "practice": 5, "note": "Felt good"}})
        self.assertEqual(status, 201, entry)
        status, _ = self.call("POST", f"/api/players/{self.ava}/self-ratings", {"skills": {self.skill: 9}})
        self.assertEqual(status, 400)
        status, data = self.call("GET", f"/api/players/{self.ava}/goals")
        self.assertEqual(data["self_ratings"][0]["skills"], {self.skill: 5})

        self.sign_out()
        self.login_coach()
        status, overview = self.call("GET", "/api/goals")
        row = overview["rows"][0]
        self.assertEqual((row["self_gap"], row["checkin"]["effort"]), (2.0, 4))

        self.call("POST", f"/api/players/{self.ava}/goals", {"kind": "free", "title": "Steal more bases"})
        self.store.data["goals"][-1].update(approval="suggested", origin="player")
        status, mom = self.call("POST", "/api/contacts", {"name": "Lin", "phone": "555-123-4567", "player_ids": [self.ava]})
        self.call("PUT", f"/api/contacts/{mom['id']}/login", {"username": "lin", "password": "family-pass"})
        self.sign_out()
        status, _ = self.login_player("lin", "family-pass")
        self.assertEqual(status, 200)
        status, data = self.call("GET", f"/api/players/{self.ava}/goals")
        self.assertEqual(status, 200, data)
        self.assertEqual(data["self_ratings"][0]["checkin"]["note"], "Felt good")
        self.assertEqual([g["title"] for g in data["goals"]], ["Steal more bases"])
        status, idea = self.call("POST", f"/api/players/{self.ava}/goals", {"kind": "free", "title": "Hit off a tee daily"})
        self.assertEqual((status, idea["approval"], idea["by_parent"]), (201, "suggested", "Lin"), idea)
        status, entry = self.call("POST", f"/api/players/{self.ava}/self-ratings", {"skills": {self.skill: 3}, "checkin": {"effort": 5}})
        self.assertEqual((status, entry["by_parent"]), (201, "Lin"), entry)
        status, _ = self.call("PUT", f"/api/players/{self.ava}/goals/{idea['id']}", {"approval": "approved"})
        self.assertEqual(status, 403)

    def test_checkin_requests_on_demand_and_on_schedule(self) -> None:
        self.seed()
        status, sent = self.call("POST", "/api/goals/checkins", {"team_id": self.team, "kind": "checkin", "message": "After the tournament"})
        self.assertEqual((status, sent["sent"]), (201, 1), sent)
        self.assertIn("check-in", self.store.data["alarms"][-1]["text"])
        status, data = self.call("GET", f"/api/players/{self.ava}/goals")
        self.assertEqual(data["request"]["kind"], "checkin")

        status, sched = self.call("PUT", f"/api/teams/{self.team}/checkins", {"every": "week", "kind": "both"})
        self.assertEqual((status, sched["every"]), (200, "week"))
        self.assertEqual(self.store.deliver_checkin_prompts(), 0)
        self.assertEqual(self.store.deliver_checkin_prompts(datetime.now().astimezone() + timedelta(days=8)), 1)

        self.call("PUT", f"/api/teams/{self.team}/checkins", {"every": "game", "kind": "both"})
        today = datetime.now()
        self.store.data["events"].append({"id": "event-gamegame01", "team_id": self.team, "type": "game", "title": "vs. Hawks", "date": today.strftime("%Y-%m-%d"), "end_date": today.strftime("%Y-%m-%d"), "start_time": "00:00", "end_time": "00:01", "all_day": False, "cancelled": False})
        self.assertEqual(self.store.deliver_checkin_prompts(), 1)
        self.assertEqual(self.store.deliver_checkin_prompts(), 0)
        self.assertIn("vs. Hawks", self.store.data["alarms"][-1]["text"])

    def test_read_only_staff_can_look_but_not_change(self) -> None:
        self.seed()
        self.make_staff("Robin", "Read-only", "robin-pass")
        self.sign_out()
        self.login_staff("Robin", "robin-pass")
        status, _ = self.call("GET", f"/api/players/{self.ava}/goals")
        self.assertEqual(status, 200)
        status, _ = self.call("POST", f"/api/players/{self.ava}/goals", {"kind": "free", "title": "x"})
        self.assertEqual(status, 403)
        status, _ = self.call("POST", "/api/goals/checkins", {"team_id": self.team})
        self.assertEqual(status, 403)

    def test_team_goal_reached_notice_report_and_notify(self) -> None:
        self.seed()
        bea = self.store.add_player({"name": "Bea Diaz", "team_id": self.team, "position": "Catcher", "exit_velo": 60})["id"]
        status, made = self.call("POST", "/api/goals/team", {"team_id": self.team, "kind": "metric", "metric_key": "exit_velo", "target": 62})
        self.assertEqual((status, made["created"]), (201, 2), made)
        starts = sorted(g["start"] for g in self.store.data["goals"])
        self.assertEqual(starts, [55, 60])

        status, overview = self.call("GET", "/api/goals")
        self.assertEqual(overview["reached"], [])
        self.store.update_player(bea, {"exit_velo": 63})
        self.assertTrue(self.store.check_goals_reached())
        status, overview = self.call("GET", "/api/goals")
        self.assertEqual([(g["player_name"], g["new"]) for g in overview["reached"]], [("Bea Diaz", True)])
        self.call("POST", "/api/goals/seen", {})
        status, overview = self.call("GET", "/api/goals")
        self.assertFalse(overview["reached"][0]["new"])

        status, report = self.call("GET", f"/api/players/{bea}/report")
        self.assertEqual((report["goals"][0]["title"], report["goals"][0]["reached"]), ("Exit Velo 62 MPH", True))

        status, sent = self.call("POST", "/api/goals/checkins", {"player_ids": [bea], "notify": True})
        self.assertEqual(status, 201)
        self.assertTrue(self.store.data["alarms"][-1].get("notify"))
        status, sched = self.call("PUT", f"/api/teams/{self.team}/checkins", {"every": "week", "kind": "both", "notify": True})
        self.assertTrue(sched["notify"])


if __name__ == "__main__":
    unittest.main()
