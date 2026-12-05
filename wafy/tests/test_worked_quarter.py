"""Check the approach against the closed June to August quarter.

The expected values are Tom Harlow's, from
pack/worked-examples/larkhall/tom-working-papers/Larkhall Working Papers Q2 Aug 2026.pdf
(W5 query Q2, and W7 accounts 1220 and 1223). They were written down before this code ran.
"""
import unittest
from decimal import Decimal as D
from pathlib import Path

from wafy import close

PACK = Path(__file__).resolve().parents[2] / "pack"


def worked():
    rules = close.load_rules("larkhall")
    rules["period"] = {"label": "VAT quarter ended 31 August 2026", "start": "2026-06-01", "end": "2026-08-31"}
    rules["bank_folder"] = "worked-examples/larkhall/bank"
    return close.run(PACK, "larkhall", rules=rules)


@unittest.skipUnless(PACK.exists(), "pack not downloaded: run `make pack-data`")
class WorkedQuarter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = worked()

    def test_tom_q2_payout_3_july(self):
        p = next(p for p in self.r["payouts"] if p["date"].isoformat() == "2026-07-03")
        self.assertEqual(p["status"], "proved")
        self.assertEqual(p["net"], D("1838.60"))
        self.assertEqual(p["components"]["sales"], D("1920.00"))
        self.assertEqual(p["components"]["refunds"], D("-45.00"))
        self.assertEqual(p["components"]["fees"], D("-36.40"))
        self.assertEqual(p["bank"]["amount"], D("1838.60"))

    def test_stripe_clearing_at_quarter_end(self):
        in_transit = self.r["bridge"]["rows"][2]["amount"]
        self.assertEqual(in_transit, D("1000.50"))  # W7 account 1220

    def test_bridge_ties_to_zero(self):
        self.assertEqual(self.r["bridge"]["total"], self.r["bridge"]["target"])
        self.assertTrue(all(c["ok"] for c in self.r["checks"]))

    def test_every_stripe_and_till_credit_is_proved(self):
        self.assertTrue(all(p["status"] == "proved" for p in self.r["payouts"]))
        self.assertTrue(all(s["status"] == "proved" for s in self.r["settlements"]))


@unittest.skipUnless(PACK.exists(), "pack not downloaded: run `make pack-data`")
class OpenQuarter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = close.run(PACK, "larkhall")

    def test_bank_holiday_settlement(self):
        # Sat 29 Aug's takings settle on Tue 1 Sep because Mon 31 Aug is a bank holiday (W5 Q4, account 1223).
        s = next(s for s in self.r["settlements"] if s["market_date"].isoformat() == "2026-08-29")
        self.assertEqual(s["bank"]["amount"], D("695.41"))
        self.assertEqual(s["bank"]["date"].isoformat(), "2026-09-01")

    def test_chargeback_is_asked_not_absorbed(self):
        kinds = [q["kind"] for q in self.r["queue"]]
        self.assertIn("dispute", kinds)
        self.assertIn("cash", kinds)

    def test_running_twice_gives_the_same_result(self):
        again = close.run(PACK, "larkhall")
        self.assertEqual(self.r["figures"], again["figures"])
        self.assertEqual(self.r["coverage"], again["coverage"])

    def test_same_file_twice_does_not_double_count(self):
        dup = sorted((PACK / "clients/larkhall/stripe").glob("*.csv"))
        again = close.run(PACK, "larkhall", inbox=dup)
        self.assertEqual(self.r["figures"], again["figures"])


if __name__ == "__main__":
    unittest.main()
