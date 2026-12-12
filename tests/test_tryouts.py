import sys
import unittest
from unittest import mock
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

    def test_templates_are_built_in_copied_edited_and_logged(self) -> None:
        status, data = self.call("GET", "/api/tryout-templates")
        self.assertEqual(status, 200, data)
        self.assertEqual(sorted(t["kind"] for t in data["templates"]), ["cut", "offer"])
        made = next(t for t in data["templates"] if t["kind"] == "offer")
        self.assertTrue(made["builtin"])
        self.assertIn("has been selected for our {team} team", made["body"])

        status, copy = self.call("POST", "/api/tryout-templates", {"copy_of": made["id"]})
        self.assertEqual((status, copy["name"], copy["kind"], copy["body"]), (201, "Made the team (copy)", "offer", made["body"]), copy)
        status, edited = self.call("PUT", f"/api/tryout-templates/{copy['id']}", {"name": "14U offer", "subject": "Welcome, {player}!"})
        self.assertEqual((status, edited["subject"]), (200, "Welcome, {player}!"), edited)
        status, _ = self.call("PUT", f"/api/tryout-templates/{made['id']}", {"sign_name": "Coach Lee"})
        self.assertEqual(status, 200)
        status, restored = self.call("POST", f"/api/tryout-templates/{made['id']}/restore")
        self.assertEqual((status, restored["sign_name"]), (200, "Tom Harrop"))
        status, _ = self.call("DELETE", f"/api/tryout-templates/{made['id']}")
        self.assertEqual(status, 400)
        status, _ = self.call("DELETE", f"/api/tryout-templates/{copy['id']}")
        self.assertEqual(status, 200)

        log = self.call("GET", "/api/tryout-templates")[1]["log"]
        self.assertEqual([e["action"] for e in log], ["deleted", "restored the original", "edited", "edited", "copied from Made the team"])
        self.assertEqual(log[2]["fields"], ["sign_name"])
        self.assertTrue(all(e["by"] for e in log))

        self.make_staff("Robin", "Read-only", "robin-pass")
        self.sign_out()
        self.login_staff("Robin", "robin-pass")
        status, _ = self.call("PUT", f"/api/tryout-templates/{made['id']}", {"sign_name": "Robin"})
        self.assertIn(status, (401, 403))

    def test_letters_update_the_board_and_record_who_sent_them(self) -> None:
        fake = test_parents.FakeNotifier()
        html_sent = []
        fake.send_email = lambda to, subject, body, html_body="", images=(), **_kw: (fake.sent.append(("email", to, subject)), html_sent.append((body, html_body)))
        self.store.notifier = fake
        self.store.notify_async = False
        tryout = self.make_tryout()
        tid = tryout["id"]
        _s, team = self.call("POST", "/api/teams", {"name": "Alpha-2033"})
        self.call("POST", f"/api/tryouts/{tid}/entries", {"name": "Mya Saenz", "parent_name": "Will and Jillian Saenz", "email": "saenz@example.com", "phone": "555-123-4567"})
        self.call("POST", f"/api/tryouts/{tid}/entries", {"name": "Khloi Day", "parent_name": "Michael Day", "email": "day@example.com"})
        self.call("POST", f"/api/tryouts/{tid}/entries", {"name": "Zed Kim"})
        entries = {e["name"]: e for e in self.call("GET", f"/api/tryouts/{tid}")[1]["entries"]}

        status, result = self.call("POST", f"/api/tryouts/{tid}/offers", {
            "kind": "offer", "template_id": "tpl-made-the-team", "team_id": team["id"], "team_label": "Alpha, 1st Year 12U Fall Ball",
            "entry_ids": [entries["Mya Saenz"]["id"], entries["Zed Kim"]["id"]], "channels": ["email", "text"],
        })
        self.assertEqual((status, result["sent"], result["skipped"]), (200, 1, ["Zed Kim"]), result)
        body, page = html_sent[0]
        self.assertIn("Dear Will, Jillian and Mya,", body)
        self.assertIn("Mya has been selected for our Alpha, 1st Year 12U Fall Ball team!", body)
        self.assertIn("Accept the spot", page)
        self.assertIn("Tom Harrop", page)
        self.assertIn("4819 Golden Foothills Pkwy", page)
        text = next(m[2] for m in fake.sent if m[0] == "text")
        self.assertIn("/static/offer.html?t=", text)

        status, result = self.call("POST", f"/api/tryouts/{tid}/offers", {
            "kind": "cut", "template_id": "tpl-not-selected", "entry_ids": [entries["Khloi Day"]["id"]], "channels": ["email"],
            "body": "Unfortunately, {player} did not make the final roster for this season.",
        })
        self.assertEqual(result["sent"], 1, result)
        self.assertIn("Dear Michael and Khloi,", html_sent[1][0])
        self.assertNotIn("Accept the spot", html_sent[1][1])

        board = {e["name"]: e for e in self.call("GET", f"/api/tryouts/{tid}")[1]["entries"]}
        mya, khloi, zed = board["Mya Saenz"], board["Khloi Day"], board["Zed Kim"]
        self.assertEqual((mya["offer"]["status"], khloi["offer"]["status"]), ("offered", "not_selected"))
        sent = mya["history"][-1]
        self.assertEqual((sent["kind"], sent["template"], sent["by"]), ("offer", "Made the team", "Coach"), sent)
        self.assertEqual(sorted((d["channel"], d["status"]) for d in sent["deliveries"]), [("email", "sent"), ("text", "sent")])
        self.assertTrue(zed["history"][-1]["skipped"])
        self.assertEqual(self.call("GET", "/api/tryouts")[1]["tryouts"][0]["offers"], 1)

        token = mya["offer"]["token"]
        self.sign_out()
        status, info = self.call("GET", f"/api/public/offer?t={token}")
        self.assertEqual((status, info["player"], info["team"], info["status"]), (200, "Mya", "Alpha, 1st Year 12U Fall Ball", "offered"), info)
        self.assertNotIn("email", info)
        status, info = self.call("POST", f"/api/public/offer?t={token}", {"answer": "accept"})
        self.assertEqual((status, info["status"]), (200, "accepted"), info)
        status, _ = self.call("GET", "/api/public/offer?t=not-a-real-token")
        self.assertEqual(status, 404)

        self.login_coach()
        mya = next(e for e in self.call("GET", f"/api/tryouts/{tid}")[1]["entries"] if e["name"] == "Mya Saenz")
        self.assertEqual((mya["offer"]["status"], mya["history"][-1]["kind"], mya["history"][-1]["by"]), ("accepted", "response", "Will and Jillian Saenz (reply link)"))
        self.call("PUT", f"/api/tryouts/{tid}/entries/{mya['id']}", {"offer_status": "declined"})
        mya = next(e for e in self.call("GET", f"/api/tryouts/{tid}")[1]["entries"] if e["name"] == "Mya Saenz")
        self.assertEqual((mya["history"][-1]["kind"], mya["history"][-1]["status"]), ("status", "declined"))

    def test_letters_can_copy_staff_with_cc_and_bcc(self) -> None:
        fake = test_parents.FakeNotifier()
        self.store.notifier = fake
        self.store.notify_async = False
        tid = self.make_tryout()["id"]
        _s, team = self.call("POST", "/api/teams", {"name": "Alpha-2033"})
        self.call("POST", f"/api/tryouts/{tid}/entries", {"name": "Mya Saenz", "email": "saenz@example.com", "phone": "555-123-4567"})
        entry = self.call("GET", f"/api/tryouts/{tid}")[1]["entries"][0]
        base = {"kind": "offer", "template_id": "tpl-made-the-team", "team_id": team["id"], "entry_ids": [entry["id"]], "channels": ["email", "text"]}
        status, result = self.call("POST", f"/api/tryouts/{tid}/offers", {**base, "cc": ["coach@example.com", "Coach@example.com"], "bcc": "ad@example.com, gm@example.com"})
        self.assertEqual(status, 200, result)
        self.assertEqual(fake.copies, [("saenz@example.com", ("coach@example.com",), ("ad@example.com", "gm@example.com"))])
        event = self.call("GET", f"/api/tryouts/{tid}")[1]["entries"][0]["history"][-1]
        self.assertEqual((event["cc"], event["bcc"]), (["coach@example.com"], ["ad@example.com", "gm@example.com"]))
        status, result = self.call("POST", f"/api/tryouts/{tid}/offers", {**base, "cc": ["not an email"]})
        self.assertEqual(status, 400, result)

    def test_returning_players_reach_their_roster_family(self) -> None:
        fake = test_parents.FakeNotifier()
        self.store.notifier = fake
        self.store.notify_async = False
        tryout = self.make_tryout()
        tid = tryout["id"]
        _s, team = self.call("POST", "/api/teams", {"name": "Alpha-2033"})
        whitney = self.store.add_player({"name": "Whitney Wallace", "team_id": team["id"], "position": "Utility"})["id"]
        self.store.add_player({"name": "Sam Twin", "team_id": team["id"], "position": "Pitcher"})
        self.store.add_player({"name": "Sam Twin", "team_id": team["id"], "position": "Pitcher"})
        self.call("POST", f"/api/tryouts/{tid}/entries", {"player_ids": [whitney]})
        self.call("POST", f"/api/tryouts/{tid}/entries", {"name": "Sam Twin"})
        self.sign_out()
        self.call("POST", f"/api/public/tryout?t={tryout['signup_token']}", {"name": "whitney  wallace", "parent_name": "Kyle Wallace", "email": "kyle@example.com"})
        self.login_coach()
        self.call("POST", "/api/contacts", {"name": "Kyle Wallace", "email": "Kyle@example.com", "phone": "555-123-4567", "player_ids": [whitney]})
        self.call("POST", "/api/contacts", {"name": "Amy Wallace", "email": "amy@example.com", "player_ids": [whitney]})

        entries = self.call("GET", f"/api/tryouts/{tid}")[1]["entries"]
        added, signed_up = sorted((e for e in entries if "allace" in e["name"]), key=lambda e: e["source"])
        self.assertEqual(added["reach"], {"emails": ["Kyle@example.com", "amy@example.com"], "phones": ["+15551234567"], "from_family": ["Kyle@example.com", "+15551234567", "amy@example.com"]})
        self.assertEqual((signed_up["reach"]["emails"], signed_up["reach"]["phones"]), (["kyle@example.com", "amy@example.com"], ["+15551234567"]))
        twin = next(e for e in entries if e["name"] == "Sam Twin")
        self.assertEqual(twin["reach"], {"emails": [], "phones": [], "from_family": []})

        status, result = self.call("POST", f"/api/tryouts/{tid}/offers", {
            "kind": "offer", "template_id": "tpl-made-the-team", "team_id": team["id"],
            "entry_ids": [added["id"], twin["id"]], "channels": ["email", "text"],
        })
        self.assertEqual((status, result["sent"], result["skipped"]), (200, 1, ["Sam Twin"]), result)
        self.assertEqual(sorted((m[0], m[1]) for m in fake.sent), [("email", "Kyle@example.com"), ("email", "amy@example.com"), ("text", "+15551234567")])
        with self.store.lock:
            entry = next(e for e in self.store._tryout_entries_unlocked() if e["id"] == signed_up["id"])
            self.assertEqual(self.store._tryout_family_names_unlocked(entry), ["Kyle Wallace", "Amy Wallace"])

    def test_a_send_uses_the_saved_template_when_wording_is_not_changed(self) -> None:
        _s, copy = self.call("POST", "/api/tryout-templates", {"copy_of": "tpl-made-the-team", "name": "Spring 2027"})
        self.call("PUT", f"/api/tryout-templates/{copy['id']}", {"body": "Spring body for {player}.", "closing": "Spring closing"})
        status, letter = self.call("POST", "/api/tryout-templates/preview", {"kind": "offer", "template_id": copy["id"]})
        self.assertEqual(status, 200, letter)
        self.assertIn("Spring body for Jordan.", letter["text"])
        self.assertIn("Spring closing", letter["text"])

    def test_links_in_a_letter_are_clickable_in_the_email(self) -> None:
        template = {"subject": "Gear", "greeting": "", "closing": "",
                    "body": "Order at [our store](https://shop.example.com/a?x=1&y=2) or see www.alpha.org.\n\n(Details: https://alpha.org/info).",
                    "text": "Order: [store](https://shop.example.com)"}
        letter = app.tryout_letter({"club_name": "Alpha"}, template, {"player": "Ava"})
        self.assertIn('<a href="https://shop.example.com/a?x=1&amp;y=2" style="color:#0b57d0;text-decoration:underline">our store</a>', letter["html"])
        self.assertIn('<a href="https://www.alpha.org" style="color:#0b57d0;text-decoration:underline">www.alpha.org</a>.', letter["html"])
        self.assertIn('(Details: <a href="https://alpha.org/info" style="color:#0b57d0;text-decoration:underline">https://alpha.org/info</a>).', letter["html"])
        self.assertIn("Order at our store (https://shop.example.com/a?x=1&y=2) or see www.alpha.org.", letter["text"])
        self.assertEqual(letter["sms"], "Alpha: Order: store (https://shop.example.com)")
        tricky = app.tryout_letter({"club_name": "Alpha"}, {**template, "body": 'See [x](javascript:alert(1)) and https://a.org/"><b>'}, {})
        self.assertNotIn("javascript:alert(1)\"", tricky["html"])
        self.assertNotIn("<b>", tricky["html"])
        self.assertIn('<a href="https://a.org/" style="color:#0b57d0;text-decoration:underline">https://a.org/</a>&quot;&gt;&lt;b&gt;', tricky["html"])

    def test_links_in_a_message_email_are_clickable(self) -> None:
        page = app.branded_email_html({"club_name": "Alpha"}, "Sign up at https://alpha.org/signup.\n\nThanks", "")
        self.assertIn('Sign up at <a href="https://alpha.org/signup" style="color:#0b57d0;text-decoration:underline">https://alpha.org/signup</a>.', page)

    def test_pasted_images_show_in_the_preview_and_go_inline_in_the_email(self) -> None:
        png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40
        conn = test_app.HTTPConnection(self.host, self.port, timeout=5)
        try:
            conn.request("POST", "/api/tryout-templates/images", body=png, headers={"Cookie": self.cookie, "X-CSRF-Token": self.csrf, "Content-Type": "application/octet-stream"})
            response = conn.getresponse()
            image = app.json.loads(response.read())
        finally:
            conn.close()
        self.assertEqual((response.status, image["type"]), (201, "image/png"), image)
        self.assertEqual(image["marker"], f"[image:{image['id']}]")
        body = f"Welcome {{player}}!\n\n{image['marker']}\n\nSee you soon.\n\n[image:timg-{'0' * 24}]"
        status, letter = self.call("POST", "/api/tryout-templates/preview", {"kind": "general", "template": {"subject": "Hi", "body": body}})
        self.assertEqual(status, 200, letter)
        self.assertNotIn("[image:", letter["text"])
        self.assertIn("Welcome Jordan!\n\nSee you soon.", letter["text"])
        self.assertEqual(letter["html"].count("<img src=\"data:image/png;base64,"), 1)
        self.assertNotIn("[image:", letter["html"])

        fake = test_parents.FakeNotifier()
        sent = []
        fake.send_email = lambda to, subject, text, html_body="", images=(), **_kw: sent.append((html_body, images))
        self.store.notifier = fake
        self.store.notify_async = False
        _s, tpl = self.call("POST", "/api/tryout-templates", {"name": "Not this time", "kind": "cut", "subject": "Tryouts", "body": body})
        tid = self.make_tryout()["id"]
        self.call("POST", f"/api/tryouts/{tid}/entries", {"name": "Mya Saenz", "email": "saenz@example.com"})
        entry = self.call("GET", f"/api/tryouts/{tid}")[1]["entries"][0]
        status, result = self.call("POST", f"/api/tryouts/{tid}/offers", {"kind": "cut", "template_id": tpl["id"], "entry_ids": [entry["id"]], "channels": ["email"]})
        self.assertEqual(status, 200, result)
        [(html_body, images)] = sent
        self.assertIn(f'<img src="cid:{image["id"]}"', html_body)
        self.assertIn((png, "png", image["id"]), images)

        with self.assertRaisesRegex(ValueError, "PNG, JPG or GIF"):
            self.store.save_template_image(app.io.BytesIO(b"RIFF\x00\x00\x00\x00WEBPVP8 "), 16)
        with self.assertRaisesRegex(ValueError, "at most 3 MB"):
            self.store.save_template_image(app.io.BytesIO(b""), app.MAX_TEMPLATE_IMAGE_BYTES + 1)
        with self.assertRaisesRegex(ValueError, "empty"):
            self.store.save_template_image(app.io.BytesIO(b""), 0)
        self.sign_out()
        conn = test_app.HTTPConnection(self.host, self.port, timeout=5)
        try:
            conn.request("POST", "/api/tryout-templates/images", body=png, headers={"Content-Type": "application/octet-stream"})
            self.assertIn(conn.getresponse().status, (401, 403))
        finally:
            conn.close()

    def test_only_a_head_coach_sends_letters(self) -> None:
        fake = test_parents.FakeNotifier()
        self.store.notifier = fake
        self.store.notify_async = False
        _s, gold = self.call("POST", "/api/teams", {"name": "12U Gold"})
        _s, blue = self.call("POST", "/api/teams", {"name": "12U Blue"})
        tryout = self.make_tryout()
        tid = tryout["id"]
        self.call("PUT", f"/api/tryouts/{tid}", {"team_ids": [gold["id"]]})
        self.call("POST", f"/api/tryouts/{tid}/entries", {"name": "Rae Lopez", "email": "ana@example.com"})
        entry = self.call("GET", f"/api/tryouts/{tid}")[1]["entries"][0]
        letter = {"kind": "cut", "template_id": "tpl-not-selected", "entry_ids": [entry["id"]], "channels": ["email"]}
        self.assertTrue(self.call("GET", f"/api/tryouts/{tid}")[1]["can_send_letters"])
        assistant = self.make_staff("Morgan", "Manager", "manager-pass")
        head = self.make_staff("Casey", "Manager", "casey-pass")
        with self.store.lock:
            for member in self.store.data["staff"]:
                if member["id"] == head:
                    member["role"] = "Head Coach"
                    member["team_ids"] = [blue["id"]]
        self.sign_out()
        self.login_staff("Morgan", "manager-pass")
        self.assertFalse(self.call("GET", f"/api/tryouts/{tid}")[1]["can_send_letters"])
        status, body = self.call("POST", f"/api/tryouts/{tid}/offers", letter)
        self.assertEqual(status, 403, body)
        self.assertIn("head coach", body["error"])
        status, body = self.call("POST", f"/api/tryouts/{tid}/offers", {"kind": "message", "message": "See you Saturday", "entry_ids": [entry["id"]], "channels": ["email"]})
        self.assertEqual(status, 200, body)
        self.sign_out()
        self.login_staff("Casey", "casey-pass")
        self.assertEqual(self.call("POST", f"/api/tryouts/{tid}/offers", letter)[0], 403)
        with self.store.lock:
            next(m for m in self.store.data["staff"] if m["id"] == head)["team_ids"] = [gold["id"]]
        self.assertTrue(self.call("GET", f"/api/tryouts/{tid}")[1]["can_send_letters"])
        status, body = self.call("POST", f"/api/tryouts/{tid}/offers", letter)
        self.assertEqual(status, 200, body)
        self.assertNotEqual(assistant, head)

    def test_signup_link_has_a_qr_code(self) -> None:
        tryout = self.make_tryout()
        status, detail = self.call("GET", f"/api/tryouts/{tryout['id']}")
        self.assertEqual(status, 200)
        self.assertTrue(detail["signup_url"].endswith(f"/static/tryout.html?t={tryout['signup_token']}"))
        self.assertTrue(detail["signup_local"])
        self.assertGreaterEqual(len(detail["signup_qr"]), 21)
        self.assertEqual(len(detail["signup_qr"]), len(detail["signup_qr"][0]))
        with mock.patch.object(app, "PUBLIC_URL_ENV", "https://idev.example.org"):
            detail = self.call("GET", f"/api/tryouts/{tryout['id']}")[1]
        self.assertTrue(detail["signup_url"].startswith("https://idev.example.org/static/tryout.html?t="))
        self.assertFalse(detail["signup_local"])

    def test_template_keeps_its_team_name(self) -> None:
        fake = test_parents.FakeNotifier()
        self.store.notifier = fake
        self.store.notify_async = False
        _s, copy = self.call("POST", "/api/tryout-templates", {"copy_of": "tpl-made-the-team", "name": "Fall ball"})
        status, saved = self.call("PUT", f"/api/tryout-templates/{copy['id']}", {"team_name": "Alpha, 1st Year 12U Fall Ball"})
        self.assertEqual((status, saved["team_name"]), (200, "Alpha, 1st Year 12U Fall Ball"), saved)
        letter = self.call("POST", "/api/tryout-templates/preview", {"kind": "offer", "template_id": copy["id"]})[1]
        self.assertIn("Alpha, 1st Year 12U Fall Ball", letter["text"])
        letter = self.call("POST", "/api/tryout-templates/preview", {"kind": "offer", "template_id": copy["id"], "team_label": "Spring Gold"})[1]
        self.assertIn("Spring Gold", letter["text"])
        self.assertNotIn("1st Year 12U Fall Ball", letter["text"])
        tryout = self.make_tryout()
        tid = tryout["id"]
        _s, team = self.call("POST", "/api/teams", {"name": "Spring 12U"})
        self.call("POST", f"/api/tryouts/{tid}/entries", {"name": "Rae Lopez", "email": "ana@example.com"})
        entry = self.call("GET", f"/api/tryouts/{tid}")[1]["entries"][0]
        status, result = self.call("POST", f"/api/tryouts/{tid}/offers", {"kind": "offer", "template_id": copy["id"], "team_id": team["id"], "entry_ids": [entry["id"]], "channels": ["email"]})
        self.assertEqual(status, 200, result)
        rae = self.call("GET", f"/api/tryouts/{tid}")[1]["entries"][0]
        self.assertEqual(rae["offer"]["team_label"], "Alpha, 1st Year 12U Fall Ball")

    def test_preview_uses_a_sample_family(self) -> None:
        status, letter = self.call("POST", "/api/tryout-templates/preview", {"kind": "cut", "template_id": "tpl-not-selected"})
        self.assertEqual(status, 200, letter)
        self.assertIn("Dear Alex, Sam and Jordan,", letter["text"])
        self.assertNotIn("Mya", letter["text"])
        self.assertIn("did not make the final roster", letter["html"])

    def upload_letter(self, name: str, data: bytes) -> tuple[int, dict]:
        import json
        from http.client import HTTPConnection
        from urllib.parse import quote
        conn = HTTPConnection(self.host, self.port, timeout=5)
        conn.request("POST", "/api/tryout-templates/import-file", body=data, headers={
            "Cookie": self.cookie, "X-CSRF-Token": self.csrf, "X-File-Name": quote(name), "Content-Type": "application/octet-stream",
        })
        response = conn.getresponse()
        body = json.loads(response.read() or b"{}")
        conn.close()
        return response.status, body

    def test_import_a_word_letter_and_save_it(self) -> None:
        import io
        import zipfile
        paras = ["Friday, Jul 24th, 2026", "", "Dear Michael and Khloi,", "",
                 "Thank you for coming to our 12U tryout. We loved seeing Khloi compete.", "",
                 "Unfortunately, Khloi did not make the final roster for this season.", "",
                 "Best regards,", "", "Tom Harrop", "Head Coach, Alpha 12u", "916-871-9536", "tharrop@yahoo.com"]
        ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
        xml = f'<w:document {ns}><w:body>' + "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paras) + "</w:body></w:document>"
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("word/document.xml", xml)
        status, result = self.upload_letter("Not selected 2026.docx", buf.getvalue())
        self.assertEqual(status, 200, result)
        draft = result["draft"]
        self.assertEqual((draft["kind"], draft["name"], draft["greeting"], draft["closing"]), ("cut", "Not selected 2026", "Dear {family},", "Best regards,"))
        self.assertEqual((draft["sign_name"], draft["sign_title"], draft["sign_phone"], draft["sign_email"]), ("Tom Harrop", "Head Coach, Alpha 12u", "916-871-9536", "tharrop@yahoo.com"))
        self.assertIn("Unfortunately, {player} did not make", draft["body"])
        self.assertNotIn("2026", draft["body"])

        status, saved = self.call("POST", "/api/tryout-templates", draft)
        self.assertEqual((status, saved["imported_from"]), (201, "Not selected 2026.docx"), saved)
        log = self.call("GET", "/api/tryout-templates")[1]["log"]
        self.assertEqual(log[0]["action"], "imported from Not selected 2026.docx")

        status, pasted = self.call("POST", "/api/tryout-templates/import", {"text": "Hi Sam and Ava,\n\nWelcome to the club! Ava's first practice is Monday.\n\nGo Alpha!\nCoach Lee"})
        self.assertEqual(status, 200, pasted)
        self.assertEqual((status, pasted["draft"]["kind"], pasted["draft"]["closing"], pasted["draft"]["sign_name"]), (200, "offer", "Go Alpha!", "Coach Lee"), pasted)
        self.assertIn("{player}'s first practice", pasted["draft"]["body"])
        status, bad = self.upload_letter("old.doc", b"\xd0\xcf\x11\xe0 not a docx")
        self.assertEqual(status, 400, bad)

    def test_pdf_and_html_text(self) -> None:
        import letter_import
        content = b"BT /F1 12 Tf 72 700 Td (Dear Pat and Lee,) Tj 0 -40 Td (Lee made the team!) Tj 0 -40 Td (Best,) Tj 0 -14 Td (Coach Kim) Tj ET"
        pdf = (b"%PDF-1.4\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
               b"3 0 obj << /Type /Page /Parent 2 0 R /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n"
               b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n"
               + f"5 0 obj << /Length {len(content)} >> stream\n".encode() + content + b"\nendstream endobj\n%%EOF")
        text = letter_import.extract_text("offer.pdf", pdf)
        self.assertEqual(text.split("\n"), ["Dear Pat and Lee,", "", "Lee made the team!", "", "Best,", "Coach Kim"])
        parsed = letter_import.parse_letter(letter_import.extract_text("x.html", b"<html><body><p>Dear Jo,</p><p>Hello there.</p><style>p{}</style></body></html>"))
        self.assertEqual(parsed["fields"]["body"], "Hello there.")

    def test_letter_footer_wraps_on_phones_and_links_contacts(self) -> None:
        foot = app.letter_footer_html(["1 Main St\nTown, CA", "1-916-999-5815", "club@example.com", "www.example.com"])
        self.assertEqual(foot.count("display:inline-block"), 4)
        self.assertIn('href="tel:19169995815"', foot)
        self.assertIn('href="mailto:club@example.com"', foot)
        self.assertIn('href="https://www.example.com"', foot)
        self.assertIn("1 Main St<br>Town, CA", foot)
        self.assertIn("<!--[if mso]>", foot)
        self.assertEqual(app.letter_footer_html(["", "", "", ""]), "")
        self.assertNotIn("href", app.letter_footer_html(["", "call the office", "not an email", "the website"]))

    def test_letter_helpers(self) -> None:
        from datetime import datetime
        self.assertEqual(app.letter_date(datetime(2026, 9, 10))[0], "Thursday, Sept 10th, 2026")
        self.assertEqual(app.letter_date(datetime(2026, 7, 22))[0], "Wednesday, Jul 22nd, 2026")
        self.assertEqual(app.family_greeting(["Michael Day"], "Khloi"), "Michael and Khloi")
        self.assertEqual(app.family_greeting([], "Khloi"), "Khloi")
        self.assertEqual(app.family_greeting(["Will & Jillian Saenz", "Jillian Saenz"], "Mya"), "Will, Jillian and Mya")


if __name__ == "__main__":
    unittest.main()
