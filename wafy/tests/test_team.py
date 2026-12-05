import unittest
from decimal import Decimal

from wafy import team


class Books(unittest.TestCase):
    def test_totals_are_whole_pence_from_the_unified_file(self):
        t = team.book_totals("larkhall")
        if t is None:
            self.skipTest("unified file not present")
        pence = [r["amount_pence"] for r in team.unified("larkhall") if r["kind"] == "transaction"]
        self.assertEqual(t["lines"], 214)
        self.assertEqual(t["in"] - t["out"], Decimal(sum(pence)) / 100)

    def test_worked_examples_stay_out_of_a_clients_books(self):
        self.assertTrue(all(r["period"] in ("open", "this-week") for r in team.unified("larkhall")))

    def test_a_call_never_changes_status(self):
        self.assertNotIn("status", team.record_call.__code__.co_names)

    def test_only_the_reviewer_signs_off(self):
        self.assertTrue(team.can(team.MEMBERS["fiona"], "decide"))
        self.assertFalse(team.can(team.MEMBERS["jordan"], "decide"))

    def test_the_client_has_one_page_and_can_only_answer(self):
        from wafy import ui
        jordan = team.MEMBERS["jordan"]
        self.assertNotIn("class='tabs'", team.bar(jordan, "", "", 0))
        i = {"id": "x-q1", "title": "t", "question": "What was this?", "status": "open", "replies": []}
        html = ui.client_view({"name": "Jordan Lee", "items": [i]}, "")[1]
        self.assertIn("What was this?", html)
        self.assertIn("action='/answer'", html)  # his own words, the only thing he can send
        for tag in ("action='/decide'", "action='/send'", "<a "):
            self.assertNotIn(tag, html)

    def test_wafy_never_calls_the_accountant(self):
        fiona, jordan = team.MEMBERS["fiona"], team.MEMBERS["jordan"]
        self.assertFalse(team.can(fiona, "call"))
        i = {"id": "x-q1", "title": "t", "question": "What was this?", "amount": None, "status": "unverified", "folder": "x",
             "replies": [{"who": "Jordan's assistant", "text": "income", "verified_sender": False}]}
        scope = {**i, "id": "x-q2", "status": "needs_fiona"}
        s = {"clients": [{"name": "Jordan Lee", "contact": "Jordan Lee", "folder": "x", "items": [i, scope]}]}
        self.assertEqual(team.calls_for(s, fiona), [])
        self.assertEqual([c["id"] for c in team.calls_for(s, jordan)], ["x-q1"])  # never the accountant-only item

    def test_a_call_answer_from_the_client_replaces_the_assistants(self):
        from wafy import chase
        i = {"id": "x-q1", "title": "t", "question": "q", "amount": None, "status": "unverified", "replies": []}
        r = {"when": None, "who": "Jordan Lee", "channel": "call", "kind": "text", "text": "They were personal.", "item": "x-q1", "source": {}}
        chase.apply_replies([i], {}, [r], "Jordan Lee")
        self.assertEqual(i["status"], "answered")  # his own words, and still not cleared
        self.assertTrue(i["replies"][0]["verified_sender"])

    def test_cookie_cannot_be_forged(self):
        self.assertIsNone(team.who("wafy_user=fiona.deadbeef"))
        self.assertEqual(team.who(team.cookie_for("jordan").split(";")[0])["id"], "jordan")
