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

    def test_the_client_has_one_page_with_nothing_to_act_on(self):
        from wafy import ui
        jordan = team.MEMBERS["jordan"]
        self.assertNotIn("class='tabs'", team.bar(jordan, "", "", 0))
        i = {"id": "x-q1", "title": "t", "question": "What was this?", "status": "open", "replies": []}
        html = ui.client_view({"name": "Jordan Lee", "items": [i]}, "")[1]
        self.assertIn("What was this?", html)
        for tag in ("<form", "<button", "<a "):
            self.assertNotIn(tag, html)

    def test_cookie_cannot_be_forged(self):
        self.assertIsNone(team.who("wafy_user=fiona.deadbeef"))
        self.assertEqual(team.who(team.cookie_for("jordan").split(";")[0])["id"], "jordan")
