"""Chase checks on the pack. Run: python3 -m unittest wafy.tests.test_chase"""
import shutil
import unittest
from decimal import Decimal
from pathlib import Path

from wafy import chase

PACK = Path("pack")


@unittest.skipUnless((PACK / "firm").exists(), "the pack is not downloaded")
@unittest.skipUnless(shutil.which("pdftotext") and shutil.which("tesseract"),
                     "install poppler (pdftotext) and tesseract: without them statements and receipt photos are not read")
class Chase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = {c["folder"]: c for c in chase.run(PACK, with_replies=False)["clients"]}
        cls.after = {c["folder"]: c for c in chase.run(PACK)["clients"]}

    def item(self, state, folder, item_id):
        return next(i for i in state[folder]["items"] if i["id"] == item_id)

    def test_nothing_is_cleared_before_replies(self):
        for c in self.before.values():
            self.assertTrue(all(i["status"] == "open" for i in c["items"]))

    def test_every_item_has_evidence(self):
        for c in self.after.values():
            for i in c["items"]:
                self.assertTrue(i["evidence"], i["id"])
                self.assertTrue(all((PACK / x["file"]).exists() for x in i["evidence"]), i["id"])

    def test_photo_clears_only_on_zero_difference(self):
        for item_id, total in (("larkhall-q3a", "68.40"), ("larkhall-q3b", "126.00")):
            i = self.item(self.after, "larkhall", item_id)
            self.assertEqual(i["status"], "cleared")
            self.assertEqual(i["proof"]["document_total"], Decimal(total))
            self.assertEqual(i["proof"]["difference"], Decimal("0.00"))

    def test_words_never_clear_an_item(self):
        self.assertEqual(self.item(self.after, "larkhall", "larkhall-q1")["status"], "answered")
        self.assertEqual(self.item(self.after, "larkhall", "larkhall-q2")["status"], "acknowledged")
        for c in self.after.values():
            for i in c["items"]:
                if i["status"] == "cleared":
                    self.assertIsNotNone(i["proof"], i["id"])

    def test_receipts_still_missing(self):
        still = {i["id"] for i in self.after["larkhall"]["items"]
                 if i["origin"] == "query list" and i["status"] == "open"}
        self.assertEqual(still, {"larkhall-q3c", "larkhall-q3d", "larkhall-q3e"})

    def test_two_different_answers_go_to_the_reviewer(self):
        i = self.item(self.after, "jordan-lee", "jordan-lee-q1")
        self.assertEqual(i["status"], "conflict")
        self.assertEqual(len({r["who"] for r in i["replies"]}), 2)

    def test_assistant_answers_are_unverified(self):
        i = self.item(self.after, "jordan-lee", "jordan-lee-q2")
        self.assertEqual(i["status"], "unverified")
        self.assertFalse(i["replies"][0]["verified_sender"])

    def test_spoken_amounts(self):
        self.assertIn(Decimal(300), chase.spoken_amounts("the three hundred quid in cash"))
        self.assertIn(Decimal(3000), chase.spoken_amounts("The three grand on the sixth"))
        self.assertTrue(chase.mentions(chase.spoken_amounts("the two hundred and twelve"), Decimal("212.40")))

    def test_message_lists_only_what_is_still_needed(self):
        msg = self.after["larkhall"]["next_message"]
        self.assertIn("Hi Maya", msg)
        self.assertIn("Petrol Station Brixton", msg)
        self.assertNotIn("1. Receipt photo: Vauxhall", msg)

    def test_jordan_answer_key(self):
        c = self.after["jordan-lee"]
        status = {i["id"][-2:]: i["status"] for i in c["items"]}
        self.assertEqual(status, {"q1": "conflict", "q2": "unverified", "q3": "still_open", "q4": "still_open", "q5": "needs_fiona"})
        self.assertEqual([self.item(self.after, "jordan-lee", f"jordan-lee-q{n}")["rule"] for n in (1, 2, 3, 4)], ["R1", "R3", "R2", "R4"])
        self.assertEqual((c["gaps"]["matched"], c["gaps"]["asked"]), (4, 4))

    def test_conflict_carries_the_bank_evidence(self):
        i = self.item(self.after, "jordan-lee", "jordan-lee-q1")
        self.assertEqual(i["evidence"][0]["line_id"], "jor-bank-202611-0025")
        self.assertEqual(i["evidence"][0]["row"], 25)
        self.assertIn("jor-bank-202609-0062", i["bank_view"]["lines"])
        self.assertIn("supports Jordan", i["bank_view"]["text"])

    def test_attachments_clear_only_on_a_penny_match(self):
        i = self.item(self.after, "jordan-lee", "jordan-lee-q4")
        checks = {k["name"]: k["result"] for k in i["receipt_checks"]}
        self.assertEqual(len(checks), 14)
        self.assertEqual(checks["Renderforge_RFG-8941_copy.pdf"], "duplicate")
        self.assertEqual(checks["Renderforge_RFG-8972.pdf"], "cleared")
        self.assertEqual(len(i["lines_cleared"]), len(set(i["lines_cleared"])))
        self.assertTrue(i["lines_open"])

    def test_same_reply_twice_changes_nothing(self):
        replies = chase.read_replies(PACK, "jordan-lee", None, {"Fiona", "Tom"})
        twice = sorted(replies + replies, key=lambda r: r["when"])
        seen = {(r["who"], r["channel"], r["text"]) for r in replies}
        self.assertEqual(len(replies), len(seen))
        self.assertEqual(len({(r["who"], r["channel"], r["text"]) for r in twice}), len(replies))

    def test_same_result_twice(self):
        again = {c["folder"]: c["counts"] for c in chase.run(PACK)["clients"]}
        self.assertEqual(again, {f: c["counts"] for f, c in self.after.items()})


if __name__ == "__main__":
    unittest.main()
