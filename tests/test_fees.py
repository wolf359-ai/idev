import sys
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app  # noqa: E402
import test_app  # noqa: E402
import test_parents as test_app_parents  # noqa: E402


def days(n: int) -> str:
    return (date.today() + timedelta(days=n)).isoformat()


class FakeStripe:
    def __init__(self) -> None:
        self.created: list[dict] = []
        self.sessions: dict[str, dict] = {}

    def create_session(self, key: str, info: dict) -> dict:
        sid = f"cs_test_{len(self.created) + 1:08d}"
        self.created.append({"key": key, **info})
        self.sessions[sid] = {"payment_status": "unpaid", "status": "open", "amount_total": info["amount"]}
        return {"id": sid, "url": f"https://checkout.stripe.test/{sid}"}

    def get_session(self, key: str, session_id: str) -> dict:
        if session_id not in self.sessions:
            raise KeyError("Payment not found")
        return self.sessions[session_id]


class FeeTests(unittest.TestCase):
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
        self.store.stripe = FakeStripe()
        status, team = self.call("POST", "/api/teams", {"name": "13U Gold"})
        self.assertEqual(status, 201, team)
        self.team = team["id"]
        self.ava = self.store.add_player({"name": "Ava Chen", "team_id": self.team, "position": "Pitcher"})["id"]
        self.ben = self.store.add_player({"name": "Ben Chen", "team_id": self.team, "position": "Pitcher"})["id"]
        self.cy = self.store.add_player({"name": "Cy Diaz", "team_id": self.team, "position": "Pitcher"})["id"]
        self.store.add_contact({"kind": "family", "name": "Lin Chen", "email": "lin@example.com", "player_ids": [self.ava, self.ben]})

    def add_dues(self, **extra) -> dict:
        body = {
            "title": "Spring dues", "kind": "dues", "target": "team", "team_id": self.team,
            "amount": "300", "family_discount": True,
            "installments": [{"due": days(-5), "amount": "150"}, {"due": days(20), "amount": "150"}],
        }
        body.update(extra)
        status, fee = self.call("POST", "/api/fees", body)
        self.assertEqual(status, 201, fee)
        return fee

    def lines(self, fee_id: str) -> dict:
        status, data = self.call("GET", "/api/fees")
        self.assertEqual(status, 200, data)
        fee = next(f for f in data["fees"] if f["id"] == fee_id)
        return {line["player_id"]: line for line in fee["lines"]}

    def test_installments_sibling_discount_and_overdue(self) -> None:
        self.seed()
        fee = self.add_dues()
        lines = self.lines(fee["id"])
        self.assertEqual(lines[self.ava]["due_total"], 30000)
        self.assertEqual(lines[self.ben]["sibling_discount"], 3000)
        self.assertEqual(lines[self.ben]["due_total"], 27000)
        self.assertEqual(lines[self.cy]["status"], "overdue")
        self.assertEqual(lines[self.cy]["overdue_amount"], 15000)

        status, _ = self.call("POST", "/api/fees/payments", {"fee_id": fee["id"], "player_id": self.cy, "amount": "150", "method": "venmo", "date": days(0)})
        self.assertEqual(status, 201)
        cy = self.lines(fee["id"])[self.cy]
        self.assertEqual(cy["status"], "partial")
        self.assertEqual(cy["balance"], 15000)
        self.assertEqual(cy["next_due"], days(20))

        status, _ = self.call("PUT", f"/api/fees/{fee['id']}/players/{self.ava}", {"waived": True, "note": "Scholarship"})
        self.assertEqual(status, 200)
        self.assertEqual(self.lines(fee["id"])[self.ava]["status"], "waived")

    def test_installments_must_add_up(self) -> None:
        self.seed()
        status, data = self.call("POST", "/api/fees", {
            "title": "Dues", "target": "team", "team_id": self.team, "amount": "300",
            "installments": [{"due": days(1), "amount": "100"}],
        })
        self.assertEqual(status, 400)
        self.assertIn("add up", data["error"])
        status, _ = self.call("POST", "/api/fees", {
            "title": "Tournament", "kind": "one_off", "target": "players", "player_ids": [self.cy],
            "amount": "45.50", "due": days(3),
        })
        self.assertEqual(status, 201)

    def test_staff_see_fees_read_only_until_given_access(self) -> None:
        self.seed()
        fee = self.add_dues()
        robin = self.make_staff("Robin", "Full", "robin-pass")
        sam = self.make_staff("Sam", "Assistant", "sam-pass-1")
        status, other = self.call("POST", "/api/teams", {"name": "10U Blue"})
        self.store.add_player({"name": "Dee Fox", "team_id": other["id"], "position": "Pitcher"})
        self.call("POST", "/api/fees", {"title": "Blue dues", "target": "team", "team_id": other["id"], "amount": "50", "due": days(9)})
        self.call("PUT", f"/api/staff/{sam}", {"team_ids": [other["id"]]})
        self.call("PUT", f"/api/fees/access/{sam}", {"fees_access": "none"})
        self.sign_out()

        self.login_staff("Robin", "robin-pass")
        status, data = self.call("GET", "/api/fees")
        self.assertEqual((status, data["access"], data["detail"]), (200, "view", "status"), data)
        self.assertNotIn("staff", data)
        self.assertNotIn("stripe_key_hint", data["settings"])
        line = data["fees"][0]["lines"][0]
        self.assertIn("status", line)
        self.assertNotIn("balance", line)
        self.assertNotIn("expected", data["totals"])
        self.assertEqual(data["payments"], [])
        status, _ = self.call("GET", "/api/fees/export?kind=payments")
        self.assertEqual(status, 403)
        status, _ = self.call("POST", "/api/fees", {"title": "X", "target": "team", "team_id": self.team, "amount": "1", "due": days(1)})
        self.assertEqual(status, 403)
        status, _ = self.call("POST", "/api/fees/payments", {"fee_id": fee["id"], "player_id": self.cy, "amount": "5", "method": "cash"})
        self.assertEqual(status, 403)
        status, _ = self.call("PUT", f"/api/fees/access/{robin}", {"fees_access": "manage"})
        self.assertEqual(status, 403)
        status, csv_text = self.call("GET", "/api/fees/export?kind=balances")
        self.assertEqual(status, 200)
        self.assertIn("Spring dues", csv_text)

        self.sign_out()
        self.login_coach()
        self.call("PUT", "/api/fees/settings", {"staff_view": "amounts"})
        self.sign_out()
        self.login_staff("Robin", "robin-pass")
        status, data = self.call("GET", "/api/fees")
        self.assertIn("balance", data["fees"][0]["lines"][0])
        self.sign_out()
        self.login_coach()
        self.call("PUT", "/api/fees/settings", {"staff_view": "totals"})
        self.sign_out()
        self.login_staff("Robin", "robin-pass")
        status, data = self.call("GET", "/api/fees")
        self.assertEqual((data["fees"][0]["lines"], data["totals"]["expected"] > 0), ([], True))
        status, _ = self.call("GET", "/api/fees/export?kind=balances")
        self.assertEqual(status, 403)

        self.sign_out()
        self.login_staff("Sam", "sam-pass-1")
        status, _ = self.call("GET", "/api/fees")
        self.assertEqual(status, 403)
        self.sign_out()
        self.login_coach()
        self.call("PUT", f"/api/fees/access/{sam}", {"fees_access": "view"})
        self.sign_out()
        self.login_staff("Sam", "sam-pass-1")
        status, data = self.call("GET", "/api/fees")
        self.assertEqual([f["title"] for f in data["fees"]], ["Blue dues"])

        self.sign_out()
        self.login_coach()
        status, data = self.call("GET", "/api/fees")
        self.assertEqual({m["name"]: m["fees_access"] for m in data["staff"]}, {"Robin": "view", "Sam": "view"})
        status, _ = self.call("PUT", f"/api/fees/access/{robin}", {"fees_access": "manage"})
        self.assertEqual(status, 200)
        self.sign_out()
        self.login_staff("Robin", "robin-pass")
        status, _ = self.call("POST", "/api/fees/payments", {"fee_id": fee["id"], "player_id": self.cy, "amount": "5", "method": "cash"})
        self.assertEqual(status, 201)
        status, data = self.call("GET", "/api/fees")
        self.assertEqual(data["access"], "manage")

    def test_sibling_order_and_third_child_discount(self) -> None:
        self.seed()
        self.store.update_player(self.ava, {"grad_year": "2031"})
        self.store.update_player(self.ben, {"grad_year": "2029"})
        dee = self.store.add_player({"name": "Dee Chen", "team_id": self.team, "position": "Pitcher", "grad_year": "2033"})["id"]
        lin = next(c for c in self.store.data["contacts"] if c.get("name") == "Lin Chen")
        lin["player_ids"].append(dee)
        self.call("PUT", "/api/fees/settings", {"sibling": {"kind": "percent", "value": 10, "value3": 25, "order": "oldest"}})
        fee = self.add_dues()
        lines = self.lines(fee["id"])
        self.assertEqual([lines[p]["sibling_discount"] for p in (self.ben, self.ava, dee)], [0, 3000, 7500])
        self.call("PUT", "/api/fees/settings", {"sibling": {"kind": "amount", "value": "40", "order": "youngest"}})
        lines = self.lines(fee["id"])
        self.assertEqual([lines[p]["sibling_discount"] for p in (dee, self.ava, self.ben)], [0, 4000, 4000])
        status, _ = self.call("PUT", f"/api/fees/{fee['id']}", {"sibling": {"kind": "percent", "value": 50}})
        self.assertEqual(status, 200)
        self.assertEqual(self.lines(fee["id"])[self.ben]["sibling_discount"], 15000)

    def test_card_fee_added_for_family_and_receipt_sent(self) -> None:
        self.seed()
        notifier = test_app_parents.FakeNotifier()
        self.store.notifier = notifier
        self.store.notify_async = False
        lin = next(c for c in self.store.data["contacts"] if c.get("name") == "Lin Chen")
        lin.update(notify_email=True)
        fee = self.add_dues(family_discount=False)
        self.call("PUT", "/api/fees/settings", {"stripe_key": "sk_test_abcdefghijklmnop", "card_fee": {"mode": "add", "percent": 2.9, "fixed": "0.30"}})
        user, password = self.give_player_login(self.ava, "ava1", "ava-pass-1")
        self.sign_out()
        self.login_player(user, password)
        status, started = self.call("POST", "/api/fees/card", {"fee_id": fee["id"], "player_id": self.ava, "amount": "100"})
        self.assertEqual(status, 200, started)
        self.assertEqual(started["surcharge"], 330)
        made = self.store.stripe.created[0]
        self.assertEqual((made["amount"], made["surcharge"]), (10000, 330))
        sid = next(iter(self.store.stripe.sessions))
        self.store.stripe.sessions[sid].update(payment_status="paid", amount_total=10330)
        status, pay = self.call("POST", "/api/fees/card/confirm", {"session_id": sid})
        self.assertEqual((pay["status"], pay["amount"]), ("confirmed", 10000))
        self.assertEqual(notifier.sent, [("email", "lin@example.com", "Payment received: Spring dues")])

    def test_payment_links_and_export(self) -> None:
        self.seed()
        fee = self.add_dues()
        status, data = self.call("PUT", "/api/fees/settings", {"links": [{"label": "Zeffy", "url": "javascript:alert(1)"}]})
        self.assertEqual(status, 400)
        status, data = self.call("PUT", "/api/fees/settings", {"links": [{"label": "Zeffy", "url": "https://www.zeffy.com/en-US/ticketing/gold"}]})
        self.assertEqual((status, data["links"][0]["label"]), (200, "Zeffy"), data)
        status, _ = self.call("POST", "/api/fees/payments", {"fee_id": fee["id"], "player_id": self.cy, "amount": "50", "method": "online", "provider": "Zeffy", "note": "=HYPERLINK(1)"})
        self.assertEqual(status, 201)
        status, text = self.call("GET", "/api/fees/export?kind=payments")
        self.assertEqual(status, 200)
        self.assertIn("Zeffy", text)
        self.assertIn("'=HYPERLINK(1)", text)

    def test_family_sees_own_balance_and_reports_payment(self) -> None:
        self.seed()
        fee = self.add_dues()
        self.call("PUT", "/api/fees/settings", {"methods": {"venmo": "@gold-baseball"}})
        user, password = self.give_player_login(self.cy, "cy1", "cy-pass-1")
        self.sign_out()
        self.login_player(user, password)
        status, data = self.call("GET", "/api/fees")
        self.assertEqual(status, 200, data)
        self.assertEqual({item["player_id"] for item in data["items"]}, {self.cy})
        self.assertEqual(data["settings"]["methods"]["venmo"], "@gold-baseball")
        self.assertNotIn("stripe_key_hint", data["settings"])

        status, _ = self.call("POST", "/api/fees/report", {"fee_id": fee["id"], "player_id": self.ava, "amount": "10", "method": "venmo"})
        self.assertEqual(status, 403)
        status, pay = self.call("POST", "/api/fees/report", {"fee_id": fee["id"], "player_id": self.cy, "amount": "150", "method": "venmo"})
        self.assertEqual(status, 201, pay)
        status, _ = self.call("POST", "/api/fees/payments", {"fee_id": fee["id"], "player_id": self.cy, "amount": "150", "method": "cash", "date": days(0)})
        self.assertEqual(status, 403)

        self.sign_out()
        self.login_coach()
        status, data = self.call("GET", "/api/fees")
        self.assertEqual([p["id"] for p in data["to_confirm"]], [pay["id"]])
        self.assertEqual(self.lines(fee["id"])[self.cy]["awaiting"], 15000)
        status, _ = self.call("PUT", f"/api/fees/payments/{pay['id']}", {"action": "confirm"})
        self.assertEqual(status, 200)
        cy = self.lines(fee["id"])[self.cy]
        self.assertEqual((cy["paid"], cy["awaiting"]), (15000, 0))

    def test_card_payment_round_trip(self) -> None:
        self.seed()
        fee = self.add_dues()
        status, data = self.call("PUT", "/api/fees/settings", {"stripe_key": "not-a-key"})
        self.assertEqual(status, 400)
        status, data = self.call("PUT", "/api/fees/settings", {"stripe_key": "sk_test_abcdefghijklmnop"})
        self.assertEqual(status, 200, data)
        self.assertTrue(data["card_ready"])
        self.assertNotIn("stripe_key", data)
        user, password = self.give_player_login(self.cy, "cy1", "cy-pass-1")
        self.sign_out()
        self.login_player(user, password)
        status, started = self.call("POST", "/api/fees/card", {"fee_id": fee["id"], "player_id": self.cy})
        self.assertEqual(status, 200, started)
        made = self.store.stripe.created[0]
        self.assertEqual(made["amount"], 30000)
        self.assertIn("#fees?card={CHECKOUT_SESSION_ID}", made["success_url"])
        status, again = self.call("POST", "/api/fees/card", {"fee_id": fee["id"], "player_id": self.cy})
        self.assertEqual(status, 400, again)

        sid = next(iter(self.store.stripe.sessions))
        self.store.stripe.sessions[sid].update(payment_status="paid", status="complete")
        status, pay = self.call("POST", "/api/fees/card/confirm", {"session_id": sid})
        self.assertEqual(status, 200, pay)
        self.assertEqual(pay["status"], "confirmed")
        status, data = self.call("GET", "/api/fees")
        self.assertEqual([i["status"] for i in data["items"]], ["paid"])

    def test_automatic_reminders_once_before_and_repeat_overdue(self) -> None:
        self.seed()
        fee = self.add_dues(installments=[{"due": days(2), "amount": "300"}], family_discount=False)
        sent = self.store.deliver_fee_reminders()
        self.assertEqual(sent, 3)
        self.assertEqual(self.store.deliver_fee_reminders(), 0)
        texts = [a["text"] for a in self.store.data["alarms"]]
        self.assertTrue(all("Spring dues" in t and "is due" in t for t in texts), texts)

        later = datetime.now() + timedelta(days=4)
        self.assertEqual(self.store.deliver_fee_reminders(later), 3)
        self.assertEqual(self.store.deliver_fee_reminders(later + timedelta(days=1)), 0)
        self.assertEqual(self.store.deliver_fee_reminders(later + timedelta(days=7)), 3)
        self.assertIn("overdue", self.store.data["alarms"][-1]["text"])

        status, data = self.call("POST", f"/api/fees/{fee['id']}/remind", {"player_ids": [self.cy]})
        self.assertEqual((status, data["sent"]), (200, 1))

    def test_fees_hidden_from_families(self) -> None:
        self.seed()
        fee = self.add_dues(installments=[{"due": days(2), "amount": "300"}], family_discount=False)
        status, data = self.call("PUT", "/api/fees/settings", {"family_visible": "no"})
        self.assertEqual(status, 400)
        status, session = self.call("GET", "/api/session")
        self.assertTrue(session["can"]["fees_shown"])
        status, data = self.call("PUT", "/api/fees/settings", {"family_visible": False})
        self.assertEqual(status, 200, data)
        self.assertFalse(data["family_visible"])
        status, session = self.call("GET", "/api/session")
        self.assertEqual((session["can"]["fees"], session["can"]["fees_shown"]), ("manage", False))
        self.assertEqual(self.store.deliver_fee_reminders(), 0)
        status, data = self.call("POST", f"/api/fees/{fee['id']}/remind", {"player_ids": [self.cy]})
        self.assertEqual(status, 400, data)
        status, _ = self.call("POST", "/api/fees/payments", {"fee_id": fee["id"], "player_id": self.cy, "amount": "20", "method": "cash", "date": days(0)})
        self.assertEqual(status, 201)

        user, password = self.give_player_login(self.cy, "cy1", "cy-pass-1")
        self.sign_out()
        self.login_player(user, password)
        status, session = self.call("GET", "/api/session")
        self.assertEqual(session["can"]["fees"], "none")
        status, _ = self.call("GET", "/api/fees")
        self.assertEqual(status, 403)
        status, _ = self.call("POST", "/api/fees/report", {"fee_id": fee["id"], "player_id": self.cy, "amount": "10", "method": "venmo"})
        self.assertEqual(status, 403)

        self.sign_out()
        self.login_coach()
        self.call("PUT", "/api/fees/settings", {"family_visible": True})
        self.sign_out()
        self.login_player(user, password)
        status, data = self.call("GET", "/api/fees")
        self.assertEqual(status, 200, data)
        self.assertEqual(data["items"][0]["paid"], 2000)

    def test_site_admin_staff_can_hide_fees_from_families(self) -> None:
        self.seed()
        tom = self.make_staff("Tom", "Full", "tom-pass-1")
        self.make_staff("Dee", "Manager", "dee-pass-1")
        self.sign_out()
        self.login_staff("Tom", "tom-pass-1")
        status, data = self.call("GET", "/api/fees")
        self.assertEqual((status, data["access"], data["settings"]["family_visible"]), (200, "view", True))
        # Full access alone only looks at payment settings.
        status, _ = self.call("PUT", "/api/fees/settings", {"family_visible": False})
        self.assertEqual(status, 403)
        self.sign_out()
        self.login_coach()
        self.assertEqual(self.call("PUT", f"/api/staff/{tom}", {"site_admin": True})[0], 200)
        self.sign_out()
        self.login_staff("Tom", "tom-pass-1")
        status, data = self.call("PUT", "/api/fees/settings", {"family_visible": False})
        self.assertEqual((status, data), (200, {"family_visible": False}))
        status, _ = self.call("PUT", "/api/fees/settings", {"family_visible": True, "receipts": False})
        self.assertEqual(status, 403)
        status, _ = self.call("PUT", "/api/fees/settings", {"methods": {"venmo": "@x"}})
        self.assertEqual(status, 403)
        self.sign_out()
        self.login_staff("Dee", "dee-pass-1")
        status, _ = self.call("PUT", "/api/fees/settings", {"family_visible": True})
        self.assertEqual(status, 403)
        self.assertFalse(self.store.data["fee_settings"]["family_visible"])

    def test_fee_with_payments_cannot_be_deleted(self) -> None:
        self.seed()
        fee = self.add_dues()
        self.call("POST", "/api/fees/payments", {"fee_id": fee["id"], "player_id": self.cy, "amount": "20", "method": "cash", "date": days(0)})
        status, _ = self.call("DELETE", f"/api/fees/{fee['id']}")
        self.assertEqual(status, 400)
        status, _ = self.call("PUT", f"/api/fees/{fee['id']}", {"archived": True})
        self.assertEqual(status, 200)


if __name__ == "__main__":
    unittest.main()
